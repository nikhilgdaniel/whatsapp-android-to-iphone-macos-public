"""Generated files only; exercise real kernel no-replace renames on the test host."""
import errno
import json
import os
from pathlib import Path

import pytest

from wamigrate.backup import operations as module
from wamigrate.backup.operations import CaptureOperations, OperationStop

DEVICE = 'SYNTHETIC-DEVICE'


@pytest.fixture
def session(tmp_path):
    value = CaptureOperations.create(tmp_path / 'attempt', DEVICE)
    (value.data / DEVICE).mkdir()
    yield value
    value.close()


def put(session, name, data=b'NEW'):
    path = session.data / DEVICE / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def relative(name): return DEVICE + '/' + name


def kept(session):
    return [p.read_bytes() for p in (session.root / 'retained').rglob('*') if p.is_file()]


def journal(session):
    return [json.loads(line) for line in (session.root / 'journal' / 'operations.private.jsonl').read_text().splitlines()]


def test_existing_attempt_and_neighbor_cannot_be_reopened_or_changed(tmp_path):
    neighbor = tmp_path / 'important'; neighbor.write_bytes(b'KEEP')
    first = CaptureOperations.create(tmp_path / 'data', DEVICE)
    try:
        with pytest.raises(FileExistsError): CaptureOperations.create(first.root, DEVICE)
        assert neighbor.read_bytes() == b'KEEP'
        assert (first.root / 'journal' / 'operations.private.jsonl').stat().st_mode & 0o777 == 0o600
        first.remove_many([])  # Root named data must not confuse identity bindings.
    finally: first.close()


def test_manifest_placeholder_is_retained_before_exact_promotion(session):
    source = put(session, 'Snapshot/Manifest.plist', b'FINAL-MANIFEST')
    target = put(session, 'Manifest.plist', b'')
    session.move_many({relative('Snapshot/Manifest.plist'): relative('Manifest.plist')})
    assert not source.exists() and target.read_bytes() == b'FINAL-MANIFEST'
    assert kept(session) == [b'']
    stages = [row['stage'] for row in journal(session)]
    assert stages.index('retain_intent') < stages.index('retained') < stages.index('move_intent')
    assert stages[-1] == 'host_operation_complete'


@pytest.mark.parametrize('source_kind', ['file', 'directory'])
@pytest.mark.parametrize('target_kind', ['file', 'directory'])
def test_replacement_preserves_entire_previous_object_without_directory_nesting(session, source_kind, target_kind):
    source = session.data / DEVICE / 'Snapshot' / 'aa'
    source.parent.mkdir()
    if source_kind == 'directory': source.mkdir(); (source / 'new').write_bytes(b'NEW')
    else: source.write_bytes(b'NEW')
    target = session.data / DEVICE / 'aa'
    if target_kind == 'directory': target.mkdir(); (target / 'old').write_bytes(b'OLD')
    else: target.write_bytes(b'OLD')
    session.move_many({relative('Snapshot/aa'): relative('aa')})
    assert not source.exists() and kept(session) == [b'OLD']
    assert (target / 'new').read_bytes() == b'NEW' if source_kind == 'directory' else target.read_bytes() == b'NEW'
    assert not (target / 'aa').exists()


def test_empty_directory_replacement_preserves_empty_previous_directory(session):
    target = session.data / DEVICE / 'aa'; target.mkdir()
    source = session.data / DEVICE / 'Snapshot' / 'aa'; source.mkdir(parents=True)
    session.move_many({relative('Snapshot/aa'): relative('aa')})
    assert target.is_dir() and not source.exists()
    assert (session.root / 'retained' / '00000001' / 'previous-00000000').is_dir()


def test_ordered_move_chain_preserves_every_replaced_generation(session):
    for name in ('a','b','c'): put(session, name, name.encode())
    session.move_many({relative('a'): relative('b'), relative('b'): relative('c')})
    assert (session.data / DEVICE / 'c').read_bytes() == b'a'
    assert sorted(kept(session)) == [b'b', b'c']


def test_ordered_swap_with_intermediate_path(session):
    put(session, 'a', b'A'); put(session, 'b', b'B')
    session.move_many({relative('a'):relative('tmp'), relative('b'):relative('a'), relative('tmp'):relative('b')})
    assert (session.data / DEVICE / 'a').read_bytes() == b'B'
    assert (session.data / DEVICE / 'b').read_bytes() == b'A'
    assert kept(session) == []


def test_protocol_removal_relocates_files_and_whole_directory_without_deleting_bytes(session):
    put(session, 'file', b'FILE'); put(session, 'tree/deep/child', b'CHILD')
    session.remove_many([relative('file'), relative('tree'), relative('absent/child')])
    assert sorted(kept(session)) == [b'CHILD', b'FILE']
    assert not (session.data / DEVICE / 'tree').exists()
    assert not (session.data / DEVICE / 'file').exists()
    assert journal(session)[-1]['stage'] == 'host_operation_complete'


@pytest.mark.parametrize('kind', ['file','directory'])
def test_copy_replaces_exact_target_and_keeps_previous_bytes_with_distinct_inodes(session, kind):
    if kind == 'directory': source = put(session, 'source/child', b'SOURCE').parent
    else: source = put(session, 'source', b'SOURCE')
    target = put(session, 'target', b'TARGET')
    session.copy(relative('source'), relative('target'))
    actual = target / 'child' if kind == 'directory' else target
    original = source / 'child' if kind == 'directory' else source
    assert original.read_bytes() == actual.read_bytes() == b'SOURCE'
    assert original.stat().st_ino != actual.stat().st_ino
    assert kept(session) == [b'TARGET']


@pytest.mark.parametrize('path', ['../escape','/absolute',DEVICE,'OTHER/file',DEVICE+'/../file',
                                  DEVICE+'/./file',DEVICE+'//file',DEVICE+'/x\\y',DEVICE+'/x:y',DEVICE+'/x\x00y'])
def test_unsafe_paths_fail_before_any_original_object_changes(session, path):
    original = put(session, 'keep', b'KEEP')
    with pytest.raises(OperationStop): session.move_many({relative('keep'):path})
    assert original.read_bytes() == b'KEEP' and kept(session) == []


@pytest.mark.parametrize('case', ['source_link','target_link','parent_link','descendant_link','hardlink','fifo'])
def test_aliases_links_and_special_objects_refused(session, tmp_path, case):
    outside = tmp_path / 'outside'; outside.write_bytes(b'OUTSIDE')
    source = put(session, 'source', b'SOURCE')
    target = put(session, 'target', b'TARGET')
    if case == 'source_link': source.unlink(); source.symlink_to(outside)
    elif case == 'target_link': target.unlink(); target.symlink_to(outside)
    elif case == 'parent_link':
        (session.data / DEVICE / 'linked').symlink_to(tmp_path, target_is_directory=True)
        with pytest.raises(OSError): session.move_many({relative('source'):relative('linked/elsewhere')})
        assert source.read_bytes() == b'SOURCE' and outside.read_bytes() == b'OUTSIDE'
        return
    elif case == 'descendant_link':
        source.unlink(); source.mkdir(); (source/'link').symlink_to(outside)
    elif case == 'hardlink': source.unlink(); os.link(outside,source)
    else: source.unlink(); os.mkfifo(source)
    with pytest.raises(OperationStop): session.move_many({relative('source'):relative('target')})
    assert outside.read_bytes() == b'OUTSIDE' and kept(session) == []


def test_overlapping_ancestor_paths_and_same_object_are_refused(session):
    child = put(session, 'tree/child', b'KEEP')
    with pytest.raises(OperationStop, match='overlapping'):
        session.move_many({relative('tree'):relative('tree/new')})
    assert child.read_bytes() == b'KEEP'


def test_same_source_and_destination_refused(session):
    source = put(session, 'file', b'KEEP')
    with pytest.raises(OperationStop, match='same_object'):
        session.copy(relative('file'),relative('file'))
    assert source.read_bytes() == b'KEEP'


def test_binding_replacement_and_closed_session_fail_closed(session):
    root = session.root; moved = root.with_name('retained-original')
    root.rename(moved); root.mkdir()
    (root/'important').write_bytes(b'KEEP')
    with pytest.raises(OperationStop, match='binding_changed'): session.remove_many([relative('x')])
    assert (root/'important').read_bytes() == b'KEEP'


def test_closed_session_cannot_mutate_or_reopen(session):
    source = put(session, 'file', b'KEEP'); session.close()
    with pytest.raises(OperationStop, match='not_active'): session.remove_many([relative('file')])
    assert source.read_bytes() == b'KEEP'


def test_failure_after_preservation_keeps_both_generations_and_poisoned_session(session, monkeypatch):
    source = put(session,'source',b'SOURCE');target=put(session,'target',b'TARGET')
    rename = module.rename_exclusive
    def fail_second(src,name,dst,dest):
        if name=='source': raise OSError(errno.EIO,'synthetic failure')
        rename(src,name,dst,dest)
    monkeypatch.setattr(module,'rename_exclusive',fail_second)
    with pytest.raises(OSError): session.move_many({relative('source'):relative('target')})
    assert source.read_bytes()==b'SOURCE' and not target.exists() and kept(session)==[b'TARGET']
    assert session.failed and journal(session)[-1]['stage']=='host_operation_failed'
    with pytest.raises(OperationStop,match='not_active'):session.remove_many([relative('source')])


@pytest.mark.parametrize('failure_stage', ['operation_intent','retained','move_intent'])
def test_journal_failure_preserves_both_generations_and_stops(session, monkeypatch, failure_stage):
    source=put(session,'source',b'SOURCE');target=put(session,'target',b'TARGET')
    record=session._record
    def fail(stage,**values):
        if stage==failure_stage:raise OSError(errno.ENOSPC,'synthetic full journal')
        record(stage,**values)
    monkeypatch.setattr(session,'_record',fail)
    with pytest.raises(OSError):session.move_many({relative('source'):relative('target')})
    assert source.read_bytes()==b'SOURCE'
    if failure_stage=='operation_intent':assert target.read_bytes()==b'TARGET'
    else:assert not target.exists() and kept(session)==[b'TARGET']
    assert session.failed


def test_full_disk_during_copy_keeps_source_target_and_partial_copy(session, monkeypatch):
    source=put(session,'source',b'SOURCE');target=put(session,'target',b'TARGET')
    def full(*args):raise OSError(errno.ENOSPC,'synthetic full disk')
    monkeypatch.setattr(module.os,'write',full)
    with pytest.raises(OSError):session.copy(relative('source'),relative('target'))
    assert source.read_bytes()==b'SOURCE' and target.read_bytes()==b'TARGET'
    assert (session.root/'retained'/'00000001'/'incoming').is_file()


def test_atomic_publish_refuses_a_destination_created_after_preservation(session, monkeypatch):
    source=put(session,'source',b'SOURCE');target=put(session,'target',b'TARGET')
    rename=module.rename_exclusive
    def race(src,name,dst,dest):
        if name=='source': target.write_bytes(b'RACER')
        rename(src,name,dst,dest)
    monkeypatch.setattr(module,'rename_exclusive',race)
    with pytest.raises(FileExistsError):session.move_many({relative('source'):relative('target')})
    assert target.read_bytes()==b'RACER' and source.read_bytes()==b'SOURCE'
    assert kept(session)==[b'TARGET']


def test_source_mutation_during_copy_refused_before_target_preservation(session, monkeypatch):
    source=put(session,'source',b'SOURCE');target=put(session,'target',b'TARGET')
    copy=session._copy_tree
    def changed(*args):
        copy(*args);source.write_bytes(b'CHANGE')
    monkeypatch.setattr(session,'_copy_tree',changed)
    with pytest.raises(OperationStop,match='source_changed'):session.copy(relative('source'),relative('target'))
    assert target.read_bytes()==b'TARGET' and b'SOURCE' in kept(session)


def test_missing_remove_does_not_swallow_host_rename_failure(session, monkeypatch):
    source=put(session,'source',b'SOURCE')
    def failed(*args):raise FileNotFoundError(errno.ENOENT,'synthetic rename failure')
    monkeypatch.setattr(module,'rename_exclusive',failed)
    with pytest.raises(FileNotFoundError):session.remove_many([relative('source')])
    assert source.read_bytes()==b'SOURCE' and session.failed


def test_modified_journal_blocks_further_data_operations(session):
    source=put(session,'source',b'SOURCE')
    (session.root/'journal'/'operations.private.jsonl').write_bytes(b'changed')
    with pytest.raises(OperationStop,match='journal_binding_changed'):
        session.remove_many([relative('source')])
    assert source.read_bytes()==b'SOURCE'


def test_tree_entry_budget_stops_without_preserving_or_moving_objects(session, monkeypatch):
    source=put(session,'tree/child',b'SOURCE').parent
    put(session,'tree/another',b'ANOTHER')
    target=put(session,'target',b'TARGET')
    monkeypatch.setattr(module,'MAX_ENTRIES',2)
    with pytest.raises(OperationStop,match='budget_exceeded'):
        session.move_many({relative('tree'):relative('target')})
    assert (source/'child').read_bytes()==b'SOURCE' and target.read_bytes()==b'TARGET'
