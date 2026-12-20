"""Scripted DeviceLink conversation over generated files, without a connected phone."""
import asyncio
import errno
import importlib.util
import json
from pathlib import Path

import pytest

from wamigrate.backup.operations import CaptureOperations

spec = importlib.util.spec_from_file_location('capture_protocol', Path(__file__).parents[1] / 'scripts/start_fresh_iphone_backup.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
DEVICE = 'SYNTHETIC-DEVICE'


class Wire:
    def __init__(self, session, messages): self.session, self.messages, self.responses = session, list(messages), []
    async def recv_plist(self): return self.messages.pop(0)
    async def send_plist(self, value):
        if value[0] == 'DLMessageStatusResponse' and value[1] == 0:
            rows = [json.loads(line) for line in (self.session.root/'journal'/'operations.private.jsonl').read_text().splitlines()]
            assert rows[-1]['stage'] == 'host_operation_complete'
        self.responses.append(value)


def setup(tmp_path, messages):
    session=CaptureOperations.create(tmp_path/'attempt', DEVICE)
    (session.data/DEVICE/'Snapshot').mkdir(parents=True)
    wire=Wire(session,messages)
    link=module.PreservingDeviceLink(wire,session.data,operations=session)
    return session,wire,link


def path(name):return DEVICE+'/'+name


def test_simulated_finalization_gets_host_acknowledgements_then_device_completion(tmp_path):
    messages=[['DLMessageMoveItems',{path('Snapshot/Manifest.plist'):path('Manifest.plist'),
                                    path('Snapshot/Manifest.db'):path('Manifest.db')},0,99.99],
              ['DLMessageRemoveItems',[path('Snapshot')],0,100],
              ['DLMessageProcessMessage',{'ErrorCode':0,'Content':'synthetic-complete'}]]
    session,wire,link=setup(tmp_path,messages)
    try:
        (session.data/DEVICE/'Manifest.plist').write_bytes(b'')
        (session.data/DEVICE/'Snapshot'/'Manifest.plist').write_bytes(b'FINAL')
        (session.data/DEVICE/'Snapshot'/'Manifest.db').write_bytes(b'DATABASE')
        result=asyncio.run(link.dl_loop())
        assert result=='synthetic-complete' and len(wire.responses)==2
        assert session.completed_operations==2 and session.retained_objects==2
        assert (session.data/DEVICE/'Manifest.plist').read_bytes()==b'FINAL'
        assert (session.data/DEVICE/'Manifest.db').read_bytes()==b'DATABASE'
        assert not (session.data/DEVICE/'Snapshot').exists()
    finally:session.close()


def test_failed_host_operation_sends_no_success_ack_or_device_completion(tmp_path,monkeypatch):
    session,wire,link=setup(tmp_path,[])
    try:
        source=session.data/DEVICE/'Snapshot'/'Manifest.plist';source.write_bytes(b'NEW')
        (session.data/DEVICE/'Manifest.plist').write_bytes(b'OLD')
        def failed(*args):raise OSError(errno.EIO,'synthetic')
        monkeypatch.setattr(session,'_preserve',failed)
        with pytest.raises(OSError):asyncio.run(link.move_items(['DLMessageMoveItems',{path('Snapshot/Manifest.plist'):path('Manifest.plist')}]))
        assert wire.responses==[] and session.failed and source.read_bytes()==b'NEW'
    finally:session.close()


def test_copy_protocol_retains_previous_target_and_acknowledges_after_journal(tmp_path):
    session,wire,link=setup(tmp_path,[])
    try:
        (session.data/DEVICE/'source').write_bytes(b'SOURCE')
        (session.data/DEVICE/'target').write_bytes(b'TARGET')
        asyncio.run(link.copy_item(['DLMessageCopyItem',path('source'),path('target')]))
        assert len(wire.responses)==1
        assert (session.data/DEVICE/'target').read_bytes()==b'SOURCE'
        assert (session.root/'retained'/'00000001'/'previous-00000000').read_bytes()==b'TARGET'
    finally:session.close()


def test_device_failure_after_host_finalization_is_still_failure(tmp_path):
    session,wire,link=setup(tmp_path,[['DLMessageMoveItems',{path('Snapshot/Manifest.plist'):path('Manifest.plist')},0,99],
                                    ['DLMessageProcessMessage',{'ErrorCode':208,'ErrorDescription':'PRIVATE locked'}]])
    try:
        (session.data/DEVICE/'Snapshot'/'Manifest.plist').write_bytes(b'FINAL')
        (session.data/DEVICE/'Manifest.plist').write_bytes(b'')
        with pytest.raises(module.DeviceBackupError) as caught:asyncio.run(link.dl_loop())
        assert caught.value.code==208 and 'PRIVATE' not in str(caught.value)
        assert len(wire.responses)==1 and session.completed_operations==1
    finally:session.close()


def test_protocol_root_must_match_the_fresh_owned_data_tree(tmp_path):
    session,wire,link=setup(tmp_path,[])
    try:
        with pytest.raises(module.SafetyStop,match='root_binding_mismatch'):
            module.PreservingDeviceLink(wire,tmp_path,operations=session)
    finally:session.close()


def test_empty_removal_is_journaled_before_success_ack(tmp_path):
    session,wire,link=setup(tmp_path,[])
    try:
        asyncio.run(link.remove_items(['DLMessageRemoveItems',[]]))
        assert len(wire.responses)==1 and session.completed_operations==1
    finally:session.close()


def test_lost_connection_after_host_finalization_never_returns_completion(tmp_path):
    session,wire,link=setup(tmp_path,[['DLMessageMoveItems',{path('Snapshot/Manifest.plist'):path('Manifest.plist')},0,99],
                                    ['DLMessageProcessMessage',{'ErrorCode':0}]])
    try:
        (session.data/DEVICE/'Snapshot'/'Manifest.plist').write_bytes(b'FINAL')
        (session.data/DEVICE/'Manifest.plist').write_bytes(b'')
        async def disconnected(value):raise OSError(errno.EPIPE,'synthetic disconnected wire')
        wire.send_plist=disconnected
        with pytest.raises(OSError):asyncio.run(link.dl_loop())
        assert session.completed_operations==1 and len(wire.messages)==1
        assert (session.data/DEVICE/'Manifest.plist').read_bytes()==b'FINAL'
    finally:session.close()


@pytest.mark.parametrize("options", [None, {}, {"ForceFullBackup": False, "SyntheticOption": "preserved"}])
def test_full_backup_option_is_sent_on_wire_without_mutating_request(tmp_path, options):
    session, wire, link = setup(tmp_path, [])
    request = {"MessageName": "Backup", "TargetIdentifier": DEVICE}
    if options is not None:
        request["Options"] = options
    before = json.loads(json.dumps(request))
    try:
        asyncio.run(link.send_process_message(request))
        sent = wire.responses[0]
        assert sent[0] == "DLMessageProcessMessage"
        assert sent[1]["Options"] == {**(options or {}), "ForceFullBackup": True}
        assert sent[1]["TargetIdentifier"] == DEVICE and request == before
    finally:
        session.close()


def test_handshake_passes_unchanged_and_invalid_options_send_nothing(tmp_path):
    session, wire, link = setup(tmp_path, [])
    try:
        hello = {"MessageName": "Hello", "SupportedProtocolVersions": [2.0, 2.1]}
        asyncio.run(link.send_process_message(hello))
        assert wire.responses == [["DLMessageProcessMessage", hello]]
        with pytest.raises(module.SafetyStop, match="backup_request_options_invalid"):
            asyncio.run(link.send_process_message({"MessageName": "Backup", "Options": []}))
        assert len(wire.responses) == 1
    finally:
        session.close()
