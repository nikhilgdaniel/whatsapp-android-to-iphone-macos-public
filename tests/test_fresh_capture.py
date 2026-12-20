"""No live device calls: guard failures retain all generated source/target bytes."""
import asyncio
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('fresh_capture', Path(__file__).parents[1] / 'scripts/start_fresh_iphone_backup.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def link_at(path):
    return module.NoDeleteDeviceLink(None, path)


def test_fresh_destination_and_existing_neighbor_untouched(tmp_path):
    neighbor = tmp_path / 'existing.txt'
    neighbor.write_bytes(b'KEEP')
    target = tmp_path / 'new'
    data = module.allocate_attempt(target)
    assert data.is_dir() and neighbor.read_bytes() == b'KEEP'
    assert list(data.iterdir()) == []
    with pytest.raises(module.SafetyStop, match='destination_already_exists'):
        module.allocate_attempt(target)
    assert neighbor.read_bytes() == b'KEEP'


@pytest.mark.parametrize('kind', ['file', 'directory', 'symlink'])
def test_delete_request_stops_and_retains_everything(tmp_path, kind):
    target = tmp_path / 'keep'
    if kind == 'directory':
        target.mkdir()
        (target / 'child').write_bytes(b'KEEP')
    elif kind == 'symlink':
        (tmp_path / 'source').write_bytes(b'KEEP')
        target.symlink_to(tmp_path / 'source')
    else:
        target.write_bytes(b'KEEP')
    with pytest.raises(module.SafetyStop, match='deletion_requested'):
        asyncio.run(link_at(tmp_path).remove_items(['DLMessageRemoveItems', ['keep']]))
    assert target.exists()
    assert (target / 'child').read_bytes() == b'KEEP' if kind == 'directory' else target.read_bytes() == b'KEEP'


def test_absent_remove_is_acknowledged_without_deletion(tmp_path):
    link = link_at(tmp_path)
    responses = []
    async def response(value): responses.append(value)
    link.status_response = response
    asyncio.run(link.remove_items(['DLMessageRemoveItems', ['absent']]))
    assert responses == [0] and list(tmp_path.iterdir()) == []


@pytest.mark.parametrize('method', ['move_items', 'copy_item'])
def test_overwrite_request_stops_and_retains_both_files(tmp_path, method):
    (tmp_path / 'source').write_bytes(b'SOURCE')
    (tmp_path / 'target').write_bytes(b'TARGET')
    message = ['DLMessageMoveItems', {'source': 'target'}] if method == 'move_items' else ['DLMessageCopyItem', 'source', 'target']
    with pytest.raises(module.SafetyStop, match='would_overwrite'):
        asyncio.run(getattr(link_at(tmp_path), method)(message))
    assert (tmp_path / 'source').read_bytes() == b'SOURCE'
    assert (tmp_path / 'target').read_bytes() == b'TARGET'


def test_unexpected_filter_cleanup_never_deletes_file(tmp_path):
    target = tmp_path / 'keep'
    target.write_bytes(b'KEEP')
    link = link_at(tmp_path)
    link._discarded_files.add(Path('keep'))
    with pytest.raises(module.SafetyStop, match='unexpected_filter_cleanup'):
        link.cleanup_discarded_files()
    assert target.read_bytes() == b'KEEP'


def test_private_json_is_exclusive_and_retains_existing_report(tmp_path):
    p = tmp_path / 'report.json'
    module.private_json(p, {'initial': True})
    old = p.read_bytes()
    with pytest.raises(FileExistsError):
        module.private_json(p, {'initial': False})
    assert p.read_bytes() == old and p.stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize('description,hint', [
    ('PRIVATE: device is locked /secret/path', 'device_locked'),
    ('PRIVATE: passcode required', 'device_passcode_required'),
    ('PRIVATE opaque explanation', 'unclassified_device_error'),
])
def test_device_error_keeps_only_code_and_fixed_hint(tmp_path, description, hint):
    class Service:
        async def recv_plist(self):
            return ['DLMessageProcessMessage', {'ErrorCode': 123, 'ErrorDescription': description}]
    link = module.NoDeleteDeviceLink(Service(), tmp_path)
    with pytest.raises(module.DeviceBackupError) as caught:
        asyncio.run(link.receive_message())
    assert caught.value.code == 123 and caught.value.hint == hint
    assert 'PRIVATE' not in str(caught.value)


def test_move_collision_retains_mapping_privately_without_stringifying_it(tmp_path):
    (tmp_path / 'PRIVATE-source').write_bytes(b'SOURCE')
    (tmp_path / 'PRIVATE-target').write_bytes(b'TARGET')
    moves = {'PRIVATE-source': 'PRIVATE-target'}
    with pytest.raises(module.MoveCollision) as caught:
        asyncio.run(link_at(tmp_path).move_items(['DLMessageMoveItems', moves]))
    assert caught.value.moves == moves and 'PRIVATE' not in str(caught.value)
    moves.clear()
    assert caught.value.moves == {'PRIVATE-source': 'PRIVATE-target'}


def test_move_map_paths_are_validated_before_retaining_a_collision(tmp_path):
    (tmp_path / 'target').write_bytes(b'KEEP')
    with pytest.raises(Exception) as caught:
        asyncio.run(link_at(tmp_path).move_items(['DLMessageMoveItems', {'a': 'target', '../escape': 'x'}]))
    assert not isinstance(caught.value, module.MoveCollision)
    assert (tmp_path / 'target').read_bytes() == b'KEEP'


def test_capture_budget_does_not_use_the_underestimated_used_storage_alone():
    gib=1024**3
    settings={'phone_used_bytes':47*gib,'summary':{'phone_data_capacity_gib':224}}
    assert module.storage_budget(settings)==458*gib
    settings['observed_payload_bytes']=250*gib
    assert module.storage_budget(settings)==510*gib


@pytest.mark.parametrize('capacity', [None,False,0,float('nan'),float('inf')])
def test_capture_budget_refuses_missing_or_nonfinite_capacity_evidence(capacity):
    with pytest.raises(module.SafetyStop,match='evidence_missing'):
        module.storage_budget({'phone_used_bytes':100,'summary':{'phone_data_capacity_gib':capacity}})
