"""Explicit current-content audit after remount; never rebinds a historical catalog."""
import json
import math
from pathlib import Path
import time

from ..database.inspect import inspect_database
from ..local import MigrationError, new_run
from .catalog import _TreeRead, _json, _outside
from .compare import MAX_CATALOG_BYTES, _bound, _entries, _remaining


def audit_remount(source, catalog_run, work, *, timeout_seconds=10800, progress=None):
    if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
        raise MigrationError('Remount audit time limit must be finite and positive.')
    deadline = time.monotonic() + timeout_seconds
    bound = _bound(catalog_run, deadline)
    source = Path(source).absolute()
    if source != Path(bound.binding['source']):
        raise MigrationError('Remount audit requires the original recorded source path.')
    _outside(source, work); _outside(bound.run, work)
    reader = _TreeRead(source, _remaining(deadline), progress)
    reader.deadline = deadline
    old_device, old_inode = bound.binding['root_identity']
    if reader.initial.st_ino != old_inode:
        raise MigrationError('Remount audit source inode differs from the historical binding.')
    if reader.initial.st_dev == old_device:
        raise MigrationError('OS device number is unchanged; use strict catalog verify instead.')

    def analyze(db, inspection):
        # Validate every saved entry/count/root before hashing any source payload.
        for _ in _entries(db, inspection, bound, deadline):
            pass
        checked = 0
        for current in reader.walk():
            _remaining(deadline)
            saved = db.execute('SELECT path,kind,signature,sha256,sha1 FROM entries WHERE path=?',
                               (current[0],)).fetchone()
            if (saved is None or saved[:2] != current[:2] or saved[3:] != current[3:]
                    or json.loads(saved[2])[1:] != json.loads(current[2])[1:]):
                raise MigrationError('Remount audit found changed source bytes, paths or non-device metadata.')
            checked += 1
        if checked != inspection['schema']['tables'][0]['rows'] or reader.counts() != bound.binding['counts']:
            raise MigrationError('Remount audit source entries do not reconcile with the historical catalog.')

    inspect_database(bound.run / 'catalog.sqlite', timeout_seconds=_remaining(deadline),
                     max_input_bytes=MAX_CATALOG_BYTES, _analyze=analyze)
    bound.unchanged(deadline)
    report = {'stage': 'backup_catalog_remount_audit', 'report_schema': 1,
              'status': 'remount_content_audit_match', **reader.counts(),
              'current_source_bytes_match_saved_catalog': True,
              'metadata_excluding_os_device_number_match': True,
              'recorded_path_and_root_inode_match': True, 'os_device_number_changed': True,
              'stable_volume_identity_verified': False, 'historical_binding_modified': False,
              'strict_catalog_verification_passed': False, 'source_modified': False,
              'identifiers_included': False, 'full_backup_verified': False,
              'copy_protection_verified': False, 'recovery_verified': False, 'ready_for_restore': False}
    run = new_run(Path(work), 'backup-remount-audit')
    _json(run / 'provenance.private.json', {
        'catalog_run': str(bound.run), 'catalog_sha256': bound.catalog_hash[0],
        'binding_sha256': bound.binding_hash[0], 'source': str(source),
        'historical_root_identity': bound.binding['root_identity'],
        'current_root_identity': [reader.initial.st_dev, reader.initial.st_ino]})
    _json(run / 'audit-report.json', report)
    return run, report
