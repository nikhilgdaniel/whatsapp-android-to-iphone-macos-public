"""Generated staged captures; no real backup files or connected devices."""
import json
from pathlib import Path
import plistlib

import pytest

from backup_fixture import SECRET, standard, file_id
from wamigrate.backup.staging import inspect_staged_backup
from wamigrate.local import MigrationError


def staged_at(tmp_path):
    root = tmp_path / 'attempt'
    root.mkdir()
    staged = standard(root / 'Snapshot').write()
    for name in ('Info.plist', 'Status.plist'):
        (root / name).write_bytes((staged / name).read_bytes())
        (staged / name).unlink()  # Generated fixture preparation only.
    (root / 'Status.plist').write_bytes(plistlib.dumps({'SnapshotState': 'moving'}))
    (root / 'Manifest.plist').write_bytes(b'')
    return root


def inventory(root):
    return {str(p.relative_to(root)): (p.read_bytes(), p.stat().st_mtime_ns)
            for p in root.rglob('*') if p.is_file()}


def test_audit_preserves_incomplete_state_and_every_source_byte(tmp_path):
    root = staged_at(tmp_path)
    before = inventory(root)
    result = inspect_staged_backup(root)
    assert result['manifest_integrity_check'] == 'ok'
    assert result['record_kinds']['file'] == 7
    assert not any(result['payload_problems'].values())
    assert result['blockers'] == ['capture_transport_incomplete', 'snapshot_not_promoted']
    assert result['source_capture_complete'] is False
    assert result['payload_hashes_verified'] is False
    assert result['ready_for_restore'] is False
    assert SECRET not in json.dumps(result)
    assert inventory(root) == before


@pytest.mark.parametrize('change', ['missing', 'truncated'])
def test_missing_or_wrong_sized_payload_is_counted(tmp_path, change):
    root = staged_at(tmp_path)
    ident = file_id('CameraRollDomain', 'Media/DCIM/100APPLE/IMG_0001.JPG')
    path = root / 'Snapshot' / ident[:2] / ident
    if change == 'missing': path.unlink()
    else: path.write_bytes(b'x')
    result = inspect_staged_backup(root)
    expected = 'payload_missing' if change == 'missing' else 'payload_size_mismatch'
    assert result['payload_problems'][expected] == 1 and expected in result['blockers']


@pytest.mark.parametrize('change', ['encrypted', 'finished', 'root_manifest', 'linked_snapshot'])
def test_other_layouts_are_refused(tmp_path, change):
    root = staged_at(tmp_path)
    if change == 'encrypted':
        p = root / 'Snapshot' / 'Manifest.plist'
        value = plistlib.loads(p.read_bytes()); value['IsEncrypted'] = True
        p.write_bytes(plistlib.dumps(value))
    elif change == 'finished':
        (root / 'Status.plist').write_bytes(plistlib.dumps({'SnapshotState': 'finished'}))
    elif change == 'root_manifest':
        (root / 'Manifest.db').write_bytes(b'other')
    else:
        (root / 'Snapshot').rename(root / 'private')
        (root / 'Snapshot').symlink_to(root / 'private')
    with pytest.raises(MigrationError): inspect_staged_backup(root)


def test_same_size_payload_mutation_during_audit_is_refused(tmp_path, monkeypatch):
    import wamigrate.backup.staging as module
    root = staged_at(tmp_path)
    original = module._stores
    def changed(*args):
        ident = file_id('CameraRollDomain', 'Media/DCIM/100APPLE/IMG_0001.JPG')
        p = root / 'Snapshot' / ident[:2] / ident
        p.write_bytes(b'x' * p.stat().st_size)
        return original(*args)
    monkeypatch.setattr(module, '_stores', changed)
    with pytest.raises(MigrationError, match='changed during audit'):
        inspect_staged_backup(root)


def test_staged_manifest_with_already_promoted_payload_shards(tmp_path):
    root = staged_at(tmp_path)
    for shard in list((root / 'Snapshot').iterdir()):
        if shard.is_dir(): shard.rename(root / shard.name)
    result = inspect_staged_backup(root)
    assert result['payload_location'] == 'root'
    assert not any(result['payload_problems'].values())
    assert result['whatsapp']['stores'][0]['sqlite_header'] is True
    assert result['source_capture_complete'] is False


def test_mixed_payload_locations_refused_without_guessing(tmp_path):
    root = staged_at(tmp_path)
    shard = next(p for p in (root / 'Snapshot').iterdir() if p.is_dir())
    shard.rename(root / shard.name)
    with pytest.raises(MigrationError, match='Mixed root/staged'):
        inspect_staged_backup(root)


@pytest.mark.parametrize('change', ['missing', 'linked'])
def test_manifest_placeholder_must_be_an_existing_regular_file(tmp_path, change):
    root = staged_at(tmp_path)
    p = root / 'Manifest.plist'
    p.unlink()
    if change == 'linked': p.symlink_to(root / 'Snapshot' / 'Manifest.plist')
    with pytest.raises(MigrationError, match='missing or unsafe'):
        inspect_staged_backup(root)
