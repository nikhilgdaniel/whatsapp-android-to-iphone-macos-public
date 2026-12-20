"""Targeted, catalog-bound SQLite Size research; never repairs or waives a backup.

This is an internal research API, not a restore eligibility decision. Source
payloads are opened through no-follow descriptors; SQLite sees temporary private
copies only. No app tables, identities, filenames or raw errors enter the report.
"""
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import plistlib
import shutil
import sqlite3
import stat
import tempfile
import time

from ..database.inspect import inspect_database
from ..local import MigrationError, new_run, open_regular
from .catalog import _json, _outside, _signature
from .compare import MAX_CATALOG_BYTES, _bound, _entries, _remaining
from .reader import (FILE_ID, MAX_FILES_ROWS, MODE_FLAGS, REQUIRED_FILES, SQLITE_MAGIC,
                     _open_payload, _owned_directory, _plist, decode_mbfile)


def sqlite_header(header, actual_size):
    """Classify a header without assuming its page count is authoritative."""
    if len(header) < 100 or header[:16] != SQLITE_MAGIC:
        return {'sqlite_header': False}
    size = int.from_bytes(header[16:18], 'big')
    size = 65536 if size == 1 else size
    valid = size in (512, 1024, 2048, 4096, 8192, 16384, 32768, 65536)
    pages = int.from_bytes(header[28:32], 'big')
    trusted = valid and pages > 0 and header[24:28] == header[92:96]
    return {'sqlite_header': True, 'page_size_valid': valid,
            'page_count_valid': trusted,
            'payload_page_aligned': valid and actual_size % size == 0,
            'header_length_matches_payload': trusted and pages * size == actual_size}


def _sqlite_failure(error):
    """Fixed failure labels only; SQLite messages may contain private schema data."""
    text = str(error).lower()
    if any(part in text for part in ('no such collation sequence', 'unknown collation')):
        return 'missing_collation'
    if any(part in text for part in ('no such module', 'unknown tokenizer', 'no such tokenizer')):
        return 'missing_module_or_tokenizer'
    code = getattr(error, 'sqlite_errorcode', 0) & 255
    return {sqlite3.SQLITE_CORRUPT: 'corrupt_reported', sqlite3.SQLITE_NOTADB: 'not_database_reported',
            sqlite3.SQLITE_INTERRUPT: 'interrupted'}.get(code, 'other_sqlite_error')


def _snapshot_check(file, expected, deadline, max_bytes):
    """Hash, freeze and inspect one payload. Failed SQLite checks remain data."""
    before = _signature(os.fstat(file.fileno()))
    if before[5] > max_bytes:
        raise MigrationError('Size audit payload exceeds its byte limit.')
    digest, sha1, copied = hashlib.sha256(), hashlib.sha1(), 0
    with tempfile.TemporaryDirectory(prefix='wamigrate-size-') as folder:
        if shutil.disk_usage(folder).free < before[5] + 64 * 1024**2:
            raise MigrationError('Insufficient local space for a size audit snapshot.')
        snapshot = Path(folder) / 'snapshot.sqlite'
        fd = os.open(snapshot, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'wb') as out:
            while block := file.read(1024 * 1024):
                _remaining(deadline)
                copied += len(block)
                if copied > before[5]:
                    raise MigrationError('Size audit payload changed during its read.')
                digest.update(block); sha1.update(block); out.write(block)
        if copied != before[5] or _signature(os.fstat(file.fileno())) != before:
            raise MigrationError('Size audit payload changed during its read.')
        if digest.digest() != expected[0] or sha1.digest() != expected[1]:
            raise MigrationError('Size audit payload differs from the saved catalog.')
        os.chmod(snapshot, 0o400)
        result = {'integrity': 'unavailable', 'foreign_key_check': 'unavailable'}
        connection = None
        try:
            connection = sqlite3.connect(snapshot.as_uri() + '?mode=ro&immutable=1', uri=True)
            connection.execute('PRAGMA trusted_schema=OFF')
            connection.execute('PRAGMA query_only=ON')
            connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 8 * 1024**2)
            connection.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)
            result['integrity'] = ('ok' if connection.execute('PRAGMA integrity_check').fetchmany(2) == [('ok',)]
                                   else 'not_ok')
            # No schema identifiers or violation rows are exported.
            result['foreign_key_check'] = ('violations' if connection.execute('PRAGMA foreign_key_check').fetchone()
                                          else 'no_declared_violations')
        except sqlite3.Error as error:
            result['sqlite_failure'] = _sqlite_failure(error)
        finally:
            if connection is not None:
                connection.close()
        _remaining(deadline)
    return result, sha1.digest()


def _mb_digest(blob):
    """Read an optional Digest through the keyed archive root, not fixed offsets."""
    archive = plistlib.loads(blob)
    objects = archive['$objects']
    root = objects[archive['$top']['root'].data]
    value = root.get('Digest')
    if isinstance(value, plistlib.UID):
        if not 0 < value.data < len(objects):
            raise MigrationError('Size audit found an invalid digest reference.')
        value = objects[value.data]
    if value is None:
        return None
    # NSData keyed objects occur in native backups.
    if isinstance(value, dict):
        value = value.get('NS.data')
    if not isinstance(value, bytes) or len(value) != 20:
        raise MigrationError('Size audit found an unsupported digest encoding.')
    return value


def audit_sqlite_sizes(backup, catalog_run, work, *, timeout_seconds=1800,
                       max_payload_bytes=2 * 1024**3, max_total_bytes=8 * 1024**3, progress=None):
    """Check mismatching files only; match-size payload content is not re-read."""
    if (not math.isfinite(timeout_seconds) or timeout_seconds <= 0
            or any(type(n) is not int or n <= 0 for n in (max_payload_bytes, max_total_bytes))):
        raise MigrationError('Size audit limits must be finite and positive.')
    deadline = time.monotonic() + timeout_seconds
    bound = _bound(catalog_run, deadline)
    source, backup = Path(bound.binding['source']), Path(backup).absolute()
    _outside(source, work); _outside(bound.run, work)
    try:
        relative = backup.relative_to(source)
    except ValueError:
        raise MigrationError('Size audit backup must be inside the recorded capture.') from None
    if '..' in relative.parts:
        raise MigrationError('Size audit path must not contain parent traversal.')
    # Reject linked ancestors, even when a final component itself is ordinary.
    for path in [source, *[source.joinpath(*relative.parts[:i]) for i in range(1, len(relative.parts)+1)]]:
        if path.is_symlink() or not path.is_dir():
            raise MigrationError('Size audit input ancestors must be real directories.')
    root_before = _signature(source.lstat())
    if root_before[1] != bound.binding['root_identity'][1]:
        raise MigrationError('Size audit capture root differs from the saved binding.')
    _owned_directory(backup)
    counts = Counter()
    pending = []
    observations = []
    metadata = {}
    signatures = {}

    def analyze_catalog(catalog, inspection):
        for _ in _entries(catalog, inspection, bound, deadline):
            pass

        def saved(path, info):
            _remaining(deadline)
            record = catalog.execute('SELECT kind,signature,sha256,sha1 FROM entries WHERE path=?',
                                     (os.fsencode(path.relative_to(source)),)).fetchone()
            if (record is None or record[0] != 'file' or _signature(info)[1:] != tuple(json.loads(record[1]))[1:]
                    or info.st_dev != root_before[0]):
                raise MigrationError('Size audit input metadata differs from the saved catalog.')
            signatures[path] = _signature(info)
            return record[2:]

        # Bind every control file to the catalog. Never print its contents.
        for name in REQUIRED_FILES:
            path = backup / name
            expected = saved(path, path.lstat())
            sha256, sha1 = hashlib.sha256(), hashlib.sha1()
            with open_regular(path) as file:
                if _signature(os.fstat(file.fileno())) != signatures[path]:
                    raise MigrationError('Size audit control file changed.')
                for block in iter(lambda: file.read(1024 * 1024), b''):
                    _remaining(deadline); sha256.update(block); sha1.update(block)
                if _signature(os.fstat(file.fileno())) != signatures[path]:
                    raise MigrationError('Size audit control file changed.')
            if (sha256.digest(), sha1.digest()) != expected:
                raise MigrationError('Size audit control file differs from the saved catalog.')
        metadata.update(_plist(backup / 'Status.plist'))
        if _plist(backup / 'Manifest.plist').get('IsEncrypted') is not False:
            raise MigrationError('Size audit requires an unencrypted manifest; do not change backup encryption.')

        def analyze_manifest(db, _inspection):
            # Require ordinary tables, not a Files view supplied by a fixture or damaged backup.
            tables = {t['name']: {c['name'] for c in t['columns']} for t in _inspection['schema']['tables']}
            if not {'fileID','domain','relativePath','flags','file'} <= tables.get('Files', set()):
                raise MigrationError('Size audit manifest schema is unsupported.')
            for ident, domain, path, flags, blob in db.execute('SELECT fileID,domain,relativePath,flags,file FROM Files'):
                _remaining(deadline)
                counts['manifest_rows'] += 1
                if counts['manifest_rows'] > MAX_FILES_ROWS:
                    raise MigrationError('Size audit manifest exceeds its row limit.')
                if (not isinstance(ident, str) or not FILE_ID.fullmatch(ident) or not isinstance(domain, str)
                        or not isinstance(path, str) or type(flags) is not int or flags not in (1,2,4)
                        or hashlib.sha1((domain+'-'+path).encode('utf-8','surrogateescape')).hexdigest() != ident):
                    raise MigrationError('Size audit found an unsupported manifest record.')
                mb = decode_mbfile(blob)
                if mb['relative_path'] != path or MODE_FLAGS.get(stat.S_IFMT(mb['mode'])) != flags:
                    raise MigrationError('Size audit found inconsistent manifest metadata.')
                if flags != 1:
                    continue
                counts['referenced_files'] += 1
                payload = backup / ident[:2] / ident
                with _open_payload(backup, ident) as file:
                    info = os.fstat(file.fileno()); expected = saved(payload, info)
                    if info.st_size == mb['size']:
                        continue
                    counts['size_mismatches'] += 1
                    counts['mismatch_bytes'] += info.st_size
                    if counts['mismatch_bytes'] > max_total_bytes:
                        raise MigrationError('Size audit exceeds its total byte limit.')
                    header = sqlite_header(file.read(100), info.st_size)
                pending.append((ident, expected, header, mb['size'], _mb_digest(blob)))
            return {}

        manifest_report = inspect_database(backup / 'Manifest.db', timeout_seconds=_remaining(deadline),
                                          _analyze=analyze_manifest)
        if bytes.fromhex(manifest_report['input_sha256']) != saved(backup/'Manifest.db', (backup/'Manifest.db').lstat())[0]:
            raise MigrationError('Size audit manifest differs from the saved catalog.')
        for ident, expected, header, recorded_size, digest in pending:
            with _open_payload(backup, ident) as file:
                before = _signature(os.fstat(file.fileno()))
                if before != signatures[backup/ident[:2]/ident]:
                    raise MigrationError('Size audit payload changed before validation.')
                result, actual_digest = _snapshot_check(file, expected, deadline, max_payload_bytes)
                if _signature(os.fstat(file.fileno())) != before:
                    raise MigrationError('Size audit payload changed during validation.')
            for key, value in header.items():
                counts[key] += int(value)
            counts['payload_larger' if before[5] > recorded_size else 'payload_smaller'] += 1
            counts['integrity_'+result['integrity']] += 1
            counts['foreign_keys_'+result['foreign_key_check']] += 1
            if 'sqlite_failure' in result:
                counts['sqlite_failure_'+result['sqlite_failure']] += 1
            counts['mbfile_digest_absent' if digest is None else
                   'mbfile_digest_match' if digest == actual_digest else 'mbfile_digest_mismatch'] += 1
            counts['mismatch_payloads_checked'] += 1
            observations.append({'payload_id': ident, 'header': header, 'sqlite': result,
                                 'recorded_size': recorded_size, 'actual_size': before[5],
                                 'mbfile_digest_present': digest is not None,
                                 'mbfile_digest_matches': None if digest is None else digest == actual_digest})
            if progress:
                progress(dict(counts))
        for path, signature in signatures.items():
            _remaining(deadline)
            if _signature(path.lstat()) != signature:
                raise MigrationError('Size audit input metadata changed during validation.')

    inspect_database(bound.run / 'catalog.sqlite', timeout_seconds=_remaining(deadline),
                     max_input_bytes=MAX_CATALOG_BYTES, _analyze=analyze_catalog)
    if _signature(source.lstat()) != root_before:
        raise MigrationError('Size audit capture root changed.')
    bound.unchanged(deadline)
    report = {'stage': 'backup_sqlite_size_audit', 'report_schema': 1, 'status': 'diagnostics_completed',
              'counts': dict(counts), 'returned_is_full_backup': metadata.get('IsFullBackup')
              if type(metadata.get('IsFullBackup')) is bool else None,
              'catalog_bound_mismatch_payloads_verified': True,
              'match_size_payload_contents_rechecked': False, 'size_mismatches_waived': False,
              'backup_modified': False, 'phone_data_modified': False, 'identifiers_included': False,
              'full_backup_verified': False, 'copy_protection_verified': False,
              'recovery_verified': False, 'ready_for_conversion': False, 'ready_for_restore': False}
    run = new_run(Path(work), 'backup-size-audit')
    _json(run / 'provenance.private.json', {'backup': str(backup), 'catalog_run': str(bound.run),
          'catalog_sha256': bound.catalog_hash[0], 'binding_sha256': bound.binding_hash[0]})
    _json(run / 'payload-observations.private.json', observations)
    _json(run / 'audit-report.json', report)
    return run, report
