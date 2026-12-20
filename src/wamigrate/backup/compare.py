"""Compare saved catalog contents, never current source bytes or recovery readiness."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import time

from ..database.inspect import inspect_database
from ..local import MigrationError, new_run, open_regular, signature
from .catalog import MAX_ENTRIES, _json, _outside

MAX_CATALOG_BYTES = 512 * 1024**2


def _remaining(deadline):
    value = deadline - time.monotonic()
    if value <= 0:
        raise MigrationError('Catalog comparison exceeded its time limit.')
    return value


def _private_hash(path, limit, deadline):
    digest, count = hashlib.sha256(), 0
    with open_regular(path) as file:
        info = os.fstat(file.fileno()); before = signature(file)
        if (info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_nlink != 1 or info.st_size > limit):
            raise MigrationError('Comparison requires owned private single-link input files within its size limit.')
        while block := file.read(1024 * 1024):
            _remaining(deadline)
            count += len(block)
            if count > limit:
                raise MigrationError('Catalog comparison input exceeds its size limit.')
            digest.update(block)
        if signature(file) != before or count != info.st_size:
            raise MigrationError('Comparison input changed while reading.')
    return digest.hexdigest(), before


@dataclass(repr=False)
class _Bound:
    run: Path
    binding: dict
    binding_hash: tuple
    catalog_hash: tuple

    def unchanged(self, deadline):
        if (_private_hash(self.run / 'binding.private.json', 65536, deadline) != self.binding_hash or
                _private_hash(self.run / 'catalog.sqlite', MAX_CATALOG_BYTES, deadline) != self.catalog_hash):
            raise MigrationError('Catalog or binding changed during comparison.')


def _bound(run, deadline):
    run = Path(run).absolute()
    if run.is_symlink() or not run.is_dir():
        raise MigrationError('Use a real catalog run directory.')
    binding_hash = _private_hash(run / 'binding.private.json', 65536, deadline)
    with open_regular(run / 'binding.private.json') as file:
        encoded = file.read(65537)
    if len(encoded) > 65536 or hashlib.sha256(encoded).hexdigest() != binding_hash[0]:
        raise MigrationError('Catalog binding changed or exceeds its limit.')
    try:
        binding = json.loads(encoded)
    except Exception:
        raise MigrationError('Catalog binding is invalid.') from None
    if (not isinstance(binding, dict) or type(binding.get('schema')) is not int or binding['schema'] != 1
            or binding.get('status') != 'created' or not isinstance(binding.get('source'), str)
            or not binding['source'].startswith('/') or '\x00' in binding['source']
            or not isinstance(binding.get('catalog_sha256'), str)
            or re.fullmatch('[0-9a-f]{64}', binding['catalog_sha256']) is None):
        raise MigrationError('Catalog binding is incomplete or unsupported.')
    identity = binding.get('root_identity'); counts = binding.get('counts')
    if (not isinstance(identity, list) or len(identity) != 2 or any(type(n) is not int or n < 0 for n in identity)
            or not isinstance(counts, dict) or set(counts) != {'files_hashed', 'directories', 'bytes_hashed'}
            or any(type(n) is not int or n < 0 for n in counts.values())
            or not 1 <= counts['files_hashed'] + counts['directories'] <= MAX_ENTRIES):
        raise MigrationError('Catalog counts or source identity are invalid.')
    catalog_hash = _private_hash(run / 'catalog.sqlite', MAX_CATALOG_BYTES, deadline)
    if catalog_hash[0] != binding['catalog_sha256']:
        raise MigrationError('Catalog changed after creation.')
    return _Bound(run, binding, binding_hash, catalog_hash)


def _entries(db, inspection, bound, deadline):
    tables = inspection['schema']['tables']
    if (len(tables) != 1 or tables[0]['name'] != 'entries'
            or {c['name'] for c in tables[0]['columns']} != {'path', 'kind', 'signature', 'sha256', 'sha1'}
            or any(o['kind'] not in ('table', 'index') for o in inspection['schema']['objects'])):
        raise MigrationError('Catalog ordinary-table schema is unsupported.')
    if tables[0]['rows'] > MAX_ENTRIES:
        raise MigrationError('Catalog comparison exceeds its entry limit.')
    counts = {'files_hashed': 0, 'directories': 0, 'bytes_hashed': 0}
    previous = None; root_seen = False
    for path, kind, encoded, sha256, sha1 in db.execute('SELECT path,kind,signature,sha256,sha1 FROM entries ORDER BY path'):
        _remaining(deadline)
        if (not isinstance(path, bytes) or b'\x00' in path or path.startswith(b'/')
                or (path and any(p in (b'', b'.', b'..') for p in path.split(b'/')))
                or previous is not None and path <= previous or kind not in ('file', 'directory')
                or not isinstance(encoded, str) or len(encoded) > 512):
            raise MigrationError('Catalog entry shape or relative path is invalid.')
        previous = path
        try:
            info = json.loads(encoded)
        except Exception:
            raise MigrationError('Catalog entry metadata is invalid.') from None
        if (not isinstance(info, list) or len(info) != 8 or any(type(n) is not int for n in info)
                or any(not -(2**63) <= n < 2**63 for n in info)
                or any(info[i] < 0 for i in range(6)) or info[0] != bound.binding['root_identity'][0]
                or (kind == 'file' and (not stat.S_ISREG(info[2]) or info[4] != 1))
                or (kind == 'directory' and not stat.S_ISDIR(info[2]))):
            raise MigrationError('Catalog entry metadata is unsupported.')
        if path == b'':
            if kind != 'directory' or info[:2] != bound.binding['root_identity']:
                raise MigrationError('Catalog root does not match its binding.')
            root_seen = True
        else:
            parent = path.rsplit(b'/', 1)[0] if b'/' in path else b''
            if db.execute('SELECT kind FROM entries WHERE path=?', (parent,)).fetchall() != [('directory',)]:
                raise MigrationError('Catalog parent directory is missing or ambiguous.')
        if kind == 'file':
            if not isinstance(sha256, bytes) or len(sha256) != 32 or not isinstance(sha1, bytes) or len(sha1) != 20:
                raise MigrationError('Catalog file digests are invalid.')
            counts['files_hashed'] += 1; counts['bytes_hashed'] += info[5]
        else:
            if sha256 is not None or sha1 is not None:
                raise MigrationError('Catalog directory unexpectedly has file digests.')
            counts['directories'] += 1
        yield path, kind, info, sha256, sha1
    if not root_seen or counts != bound.binding['counts']:
        raise MigrationError('Catalog entries do not reconcile with their binding.')


def compare_catalogs(left_run, right_run, work, *, timeout_seconds=120):
    import math
    if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
        raise MigrationError('Comparison time limit must be finite and positive.')
    deadline = time.monotonic() + timeout_seconds
    left, right = _bound(left_run, deadline), _bound(right_run, deadline)
    if (os.path.samefile(left.run / 'catalog.sqlite', right.run / 'catalog.sqlite')
            or left.binding['root_identity'] == right.binding['root_identity']
            or Path(left.binding['source']) == Path(right.binding['source'])):
        raise MigrationError('Use catalogs with different source bindings; aliases do not demonstrate a copy.')
    for bound in (left, right):
        _outside(bound.run, work); _outside(bound.binding['source'], work)
    totals = dict.fromkeys(('matched_files', 'matched_directories', 'changed_files', 'kind_mismatches',
                           'left_only_paths', 'right_only_paths', 'file_metadata_differences',
                           'directory_metadata_differences'), 0)
    def analyze_left(ldb, li):
        def analyze_right(rdb, ri):
            lrows, rrows = _entries(ldb, li, left, deadline), _entries(rdb, ri, right, deadline)
            a, b = next(lrows, None), next(rrows, None)
            while a is not None or b is not None:
                _remaining(deadline)
                if b is None or a is not None and a[0] < b[0]:
                    totals['left_only_paths'] += 1; a = next(lrows, None)
                elif a is None or b[0] < a[0]:
                    totals['right_only_paths'] += 1; b = next(rrows, None)
                else:
                    if a[1] != b[1]:
                        totals['kind_mismatches'] += 1
                    elif a[1] == 'file':
                        same = a[2][5] == b[2][5] and a[3:] == b[3:]
                        totals['matched_files' if same else 'changed_files'] += 1
                        totals['file_metadata_differences'] += a[2] != b[2]
                    else:
                        totals['matched_directories'] += 1
                        totals['directory_metadata_differences'] += a[2] != b[2]
                    a, b = next(lrows, None), next(rrows, None)
        inspect_database(right.run / 'catalog.sqlite', timeout_seconds=_remaining(deadline),
                         max_input_bytes=MAX_CATALOG_BYTES, _analyze=analyze_right)
    inspect_database(left.run / 'catalog.sqlite', timeout_seconds=_remaining(deadline),
                     max_input_bytes=MAX_CATALOG_BYTES, _analyze=analyze_left)
    left.unchanged(deadline); right.unchanged(deadline)
    same = not any(totals[k] for k in ('changed_files', 'kind_mismatches', 'left_only_paths', 'right_only_paths'))
    report = {'stage': 'backup_catalog_compare', 'report_schema': 1,
        'status': 'saved_catalog_contents_match' if same else 'saved_catalog_contents_differ',
        'contents_match': same, **totals,
        'left_recorded_counts': left.binding['counts'], 'right_recorded_counts': right.binding['counts'],
        'source_bytes_revalidated': False, 'source_metadata_match_required': False,
        'copy_protection_verified': False, 'independent_failure_domain_verified': False,
        'source_modified': False, 'identifiers_included': False, 'full_backup_verified': False,
        'recovery_verified': False, 'ready_for_restore': False}
    run = new_run(Path(work), 'backup-catalog-compare')
    _json(run / 'provenance.private.json', {
        'left_catalog_run': str(left.run), 'right_catalog_run': str(right.run),
        'left_catalog_sha256': left.catalog_hash[0], 'right_catalog_sha256': right.catalog_hash[0],
        'left_binding_sha256': left.binding_hash[0], 'right_binding_sha256': right.binding_hash[0]})
    _json(run / 'comparison-report.json', report)
    return run, report
