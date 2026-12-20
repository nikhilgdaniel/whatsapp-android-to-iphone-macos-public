"""Authenticate and inventory a local crypt15 ZIP; never apply incremental data."""
from collections import Counter
import hashlib
import math
import os
from pathlib import Path
import shutil
import stat
import struct
import time
import zipfile
import zlib

from .. import __version__
from ..backup.catalog import _json
from ..local import MigrationError, new_run, open_regular, publish_without_overwrite, sha256_file, signature
from .crypt15 import CHUNK, SQLITE_HEADER, normalize_key, _header_and_key, _layout, _authenticated_pass


def _check(deadline):
    if time.monotonic() > deadline:
        raise MigrationError('Incremental inspection exceeded its time limit.')


class _ZipSink:
    def __init__(self, output, maximum, deadline):
        self.output, self.maximum, self.deadline = output, maximum, deadline
        self.prefix, self.mode, self.written = bytearray(), None, 0

    def write(self, data):
        _check(self.deadline)
        if self.written + len(data) > self.maximum:
            raise MigrationError('Authenticated archive exceeds its size limit.')
        self.output.write(data); self.written += len(data)

    def consume(self, data):
        _check(self.deadline)
        if self.mode is None:
            self.prefix.extend(data)
            if len(self.prefix) < 4:
                return
            data = bytes(self.prefix); self.prefix.clear()
            self.mode = 'raw' if data.startswith(b'PK\x03\x04') else 'zlib'
            if self.mode == 'zlib':
                self.decoder = zlib.decompressobj()
        if self.mode == 'raw':
            self.write(data)
        else:
            try:
                while data:
                    self.write(self.decoder.decompress(data, min(CHUNK, self.maximum-self.written+1)))
                    data = self.decoder.unconsumed_tail
                if self.decoder.unused_data:
                    raise MigrationError('Authenticated archive has unsupported compressed trailing data.')
            except zlib.error:
                raise MigrationError('Authenticated payload is not a supported ZIP or zlib archive.') from None

    def finish(self):
        if self.mode is None or self.written < 22 or self.mode == 'zlib' and not self.decoder.eof:
            raise MigrationError('Authenticated archive is empty or incomplete.')


def _directory_guard(file, max_entries):
    """Bound central-directory allocation before ZipFile parses it. No ZIP64/multidisk."""
    file.seek(0, 2); size = file.tell()
    file.seek(max(0, size-65557)); tail = file.read(65557)
    start = len(tail)
    while True:
        pos = tail.rfind(b'PK\x05\x06', 0, start)
        if pos < 0:
            raise MigrationError('ZIP directory is incomplete or unsupported.')
        if len(tail)-pos >= 22:
            _, disk, cd_disk, on_disk, count, cd_size, cd_offset, comment = struct.unpack('<4s4H2LH',tail[pos:pos+22])
            if pos+22+comment == len(tail):
                break
        start = pos
    absolute = size-len(tail)+pos
    if (disk or cd_disk or on_disk != count or not 1 <= count <= max_entries or count == 65535
            or cd_size > 8*1024**2 or cd_offset+cd_size != absolute):
        raise MigrationError('ZIP directory exceeds supported layout or entry limits.')
    file.seek(0)
    if file.read(4) != b'PK\x03\x04':
        raise MigrationError('Authenticated payload is not a standalone ZIP archive.')
    file.seek(0)
    return count


def _inventory(path, *, maximum, max_entries, deadline):
    counts = Counter(); inventory = []; seen = set()
    with open_regular(path) as file:
        expected_count = _directory_guard(file, max_entries)
        try:
            with zipfile.ZipFile(file) as archive:
                entries = archive.infolist()
                if len(entries) != expected_count or len(entries) > max_entries:
                    raise MigrationError('ZIP entry limit exceeded.')
                for entry in entries:
                    _check(deadline)
                    name = entry.filename
                    components = name.rstrip('/').split('/')
                    mode = entry.external_attr >> 16
                    if (not name or len(name.encode('utf-8')) > 4096 or name != entry.orig_filename
                            or '\\' in name or '\x00' in name or ':' in name or name.startswith('/')
                            or any(p in ('', '.', '..') for p in components) or name in seen
                            or stat.S_IFMT(mode) not in (0, stat.S_IFREG, stat.S_IFDIR)
                            or bool(entry.flag_bits & 1) or entry.compress_type not in (0,8)):
                        raise MigrationError('ZIP contains unsafe or unsupported member metadata.')
                    seen.add(name)
                    if entry.is_dir():
                        if entry.file_size or entry.CRC:
                            raise MigrationError('ZIP directory entry has unexpected data.')
                        counts['directories'] += 1
                        continue
                    if counts['expanded_bytes'] + entry.file_size > maximum:
                        raise MigrationError('ZIP expanded data exceeds its size limit.')
                    digest = hashlib.sha256(); length = 0; prefix = b''
                    with archive.open(entry) as member:
                        while data := member.read(min(CHUNK, maximum-counts['expanded_bytes']+1)):
                            _check(deadline)
                            length += len(data); counts['expanded_bytes'] += len(data)
                            if counts['expanded_bytes'] > maximum or length > entry.file_size:
                                raise MigrationError('ZIP expanded data exceeds its size limit.')
                            prefix = (prefix+data[:16])[:16]; digest.update(data)
                    if length != entry.file_size:
                        raise MigrationError('ZIP member length disagrees with its directory.')
                    counts['files'] += 1
                    counts['sqlite_header_candidates'] += prefix == SQLITE_HEADER
                    inventory.append({'name':name,'bytes':length,'sha256':digest.hexdigest(),
                                      'sqlite_header_candidate':prefix == SQLITE_HEADER})
        except (zipfile.BadZipFile, NotImplementedError, RuntimeError, EOFError, zlib.error, UnicodeError):
            raise MigrationError('ZIP validation failed; no valid archive report was published.') from None
    return dict(counts), inventory


def inspect_incremental(source_path, key, work, *, max_input_bytes=64*1024**2,
                        max_archive_bytes=256*1024**2, max_expanded_bytes=512*1024**2,
                        max_entries=1000, timeout_seconds=120):
    """Local research only. A valid ZIP is not proof of delta applicability or messages."""
    if (any(type(n) is not int or not 0 < n <= 1024**3 for n in
            (max_input_bytes,max_archive_bytes,max_expanded_bytes))
            or type(max_entries) is not int or not 0 < max_entries <= 1000
            or not math.isfinite(timeout_seconds) or timeout_seconds <= 0):
        raise MigrationError('Incremental inspection limits are invalid.')
    key = normalize_key(key); deadline = time.monotonic()+timeout_seconds; run = None
    try:
        with open_regular(Path(source_path)) as source:
            info = os.fstat(source.fileno()); before = signature(source)
            if info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_nlink != 1:
                raise MigrationError('Use an owned private single-link encrypted input.')
            if not 32 <= before[2] <= max_input_bytes:
                raise MigrationError('Encrypted incremental input exceeds its size limits.')
            offset, iv, aes_key = _header_and_key(source, key)
            length, tag, layout, encrypted_hash = _layout(source,before[2],offset)
            _authenticated_pass(source,offset,length,tag,iv,aes_key,lambda _: _check(deadline))
            if signature(source) != before:
                raise MigrationError('Incremental input changed during authentication.')
            if shutil.disk_usage(Path(work) if Path(work).exists() else Path(work).parent).free < max_archive_bytes+64*1024**2:
                raise MigrationError('Insufficient space for the configured archive limit.')
            run = new_run(Path(work),'incremental-inspect'); temporary = run/'.archive.part'
            fd = os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            with os.fdopen(fd,'wb') as output:
                sink = _ZipSink(output,max_archive_bytes,deadline)
                _authenticated_pass(source,offset,length,tag,iv,aes_key,sink.consume)
                sink.finish();output.flush();os.fsync(output.fileno())
            counts, inventory = _inventory(temporary,maximum=max_expanded_bytes,max_entries=max_entries,deadline=deadline)
            if signature(source) != before or sha256_file(Path(source_path)) != encrypted_hash:
                raise MigrationError('Incremental input changed during inspection.')
            _check(deadline)
            report = {'tool':'wamigrate','version':__version__,'stage':'incremental_archive_inspection',
                      'report_schema':1,'status':'authenticated_zip_inventory_only','counts':counts,
                      'authentication_verified_before_disk_plaintext':True,'authentication_verified_twice':True,
                      'zip_members_read_and_crc_checked':True,'member_names_included':False,
                      'message_content_included':False,'archive_contains_sensitive_plaintext':True,
                      'members_extracted':False,'sqlite_integrity_verified':False,'is_full_database':False,
                      'incremental_apply_supported':False,'new_test_messages_verified':False,
                      'source_modified':False,'phone_data_modified':False,
                      'ready_for_conversion':False,'ready_for_restore':False}
            _json(run/'inventory.private.json',inventory)
            _json(run/'provenance.private.json',{'source':str(Path(source_path).absolute()),
                  'encrypted_sha256':encrypted_hash,'encrypted_bytes':before[2], 'format_layout':layout,
                  'archive_sha256':sha256_file(temporary),'archive_bytes':temporary.stat().st_size})
            publish_without_overwrite(temporary,run/'archive.zip')
            os.chmod(run/'archive.zip',0o400)
            _json(run/'migration-report.json',report)
            return run, report
    except BaseException as error:
        if run is not None:
            _json(run/'failure.private.json',{'status':'failed_partial_run_retained',
                                            'error_class':type(error).__name__})
        if isinstance(error,(MigrationError,KeyboardInterrupt)):
            raise
        raise MigrationError('Local incremental inspection failed; any partial run remains private and retained.') from None
