"""Guarded restore: dry run by default, every precondition enforced, typed confirmation, one transport call.

No real device or restore tool is used: the device is a dict and the transport is a recording fake.
"""
from datetime import datetime
import json
import os
import plistlib

import pytest

from backup_fixture import SECRET
from test_backup_builder import phone_backup, pipeline  # noqa: F401
from test_converter_v0 import android  # noqa: F401  (fixture)
from test_interpretation import source  # noqa: F401  (fixture)
from wamigrate.cli import main
from wamigrate.doctor import Result
from wamigrate.local import MigrationError
from wamigrate.restore import guarded
from wamigrate.restore.guarded import FORBIDDEN_FLAGS, plan_restore, restore_candidate

NOW = datetime(2026, 10, 17, 12, 0)
DEVICE = {"udid": SECRET, "pairing": "validated", "model": "iPhone17,1", "ios_version": "26.0.1", "ios_build": "23A355",
          "find_my": False, "backup_encrypted": False, "whatsapp_build": "2.26.40.77"}


class Transport:
    def __init__(self, code=0):
        self.calls, self.code = [], code

    def __call__(self, argv, timeout=0):
        self.calls.append(argv)
        return Result(self.code, "transport output", "")


@pytest.fixture
def setup(android, tmp_path):
    # The backup folder is named after the device, as real MobileSync backups are.
    root = phone_backup(tmp_path, name=SECRET)
    *_, (candidate, _) = pipeline(android, tmp_path, root)
    (tmp_path / "safety").mkdir()
    safety = phone_backup(tmp_path / "safety", name=SECRET)
    return candidate, safety


def run(setup, tmp_path, *, device=None, reader=lambda _: "", transport=None, execute=False, safety=None, now=NOW):
    candidate, default_safety = setup
    lines = []
    result = restore_candidate(candidate, safety or default_safety, tmp_path / "work", execute_restore=execute,
                               reader=reader, writer=lines.append, runner=transport or Transport(),
                               device=dict(device or DEVICE), now=now, min_safety_files=1)
    return result, lines


def phrase(setup):
    return plan_restore(setup[0], setup[1], device=DEVICE, now=NOW, min_safety_files=1)["phrase"]


def test_dry_run_is_the_default_and_sends_nothing(setup, tmp_path):
    transport = Transport()
    (record, report), lines = run(setup, tmp_path, transport=transport)
    assert record is None and report["executed"] is False and transport.calls == []
    assert report["restore_flags"] == ["--skip-apps"] and report["device_reboots_after"] is True
    assert all(c["passed"] for c in report["checks"]) and len(report["checks"]) >= 12
    assert any("Dry run only" in line for line in lines)
    assert SECRET not in json.dumps(report) and not any(SECRET in line for line in lines)


def test_execute_needs_the_exact_phrase_and_calls_the_transport_once(setup, tmp_path):
    transport = Transport()
    (record, report), _ = run(setup, tmp_path, transport=transport, execute=True, reader=lambda _: phrase(setup))
    assert len(transport.calls) == 1
    argv = transport.calls[0]
    assert argv[:2] == ["idevicebackup2", "-u"] and "restore" in argv and "--skip-apps" in argv
    assert not FORBIDDEN_FLAGS & set(argv)
    assert argv[-1] == str(setup[0] / "backup") and argv[argv.index("-s") + 1] == SECRET
    assert report["executed"] is True and report["transport_exit_code"] == 0 and report["retried"] is False
    assert (record / "transport.private.log").stat().st_mode & 0o777 == 0o600
    assert report["app_visibility_verified"] is False


@pytest.mark.parametrize("answer", ["", "yes", "RESTORE 00000000", "restore"])
def test_wrong_confirmation_sends_nothing(setup, tmp_path, answer):
    transport = Transport()
    with pytest.raises(MigrationError, match="Confirmation did not match"):
        run(setup, tmp_path, transport=transport, execute=True, reader=lambda _: answer)
    assert transport.calls == [] and not list((tmp_path / "work").glob("restore-*"))


@pytest.mark.parametrize("change,match", [
    ({"find_my": True}, "Find My"), ({"find_my": None}, "Find My"),
    ({"udid": "00000000-0000000000000000"}, "not the device"),
    ({"ios_version": "26.1"}, "iOS version changed"), ({"ios_build": "23B1"}, "iOS version changed"),
    ({"whatsapp_build": "2.26.41.1"}, "different build"), ({"whatsapp_build": None}, "different build"),
    ({"backup_encrypted": True}, "backup encryption"),
    ({"backup_encrypted": None}, "backup encryption"),
])
def test_device_preconditions_refuse(setup, tmp_path, change, match):
    transport = Transport()
    with pytest.raises(MigrationError, match=match):
        run(setup, tmp_path, transport=transport, device={**DEVICE, **change}, execute=True, reader=lambda _: phrase(setup))
    assert transport.calls == []


def edit_status(backup, **values):
    path = backup / "Status.plist"
    data = plistlib.loads(path.read_bytes())
    data.update(values)
    path.write_bytes(plistlib.dumps(data, fmt=plistlib.FMT_BINARY))


def test_safety_backup_must_be_complete_recent_later_and_separate(setup, tmp_path):
    candidate, safety = setup
    edit_status(safety, Date=datetime(2026, 10, 16))
    with pytest.raises(MigrationError, match="after the backup"):
        run(setup, tmp_path)
    edit_status(safety, Date=datetime(2026, 10, 17))
    with pytest.raises(MigrationError, match="older than 24 hours"):
        run(setup, tmp_path, now=datetime(2026, 10, 19))
    edit_status(safety, SnapshotState="uploading")
    with pytest.raises(MigrationError, match="did not finish"):
        run(setup, tmp_path)
    edit_status(safety, SnapshotState="finished")
    with pytest.raises(MigrationError, match="separate full backup"):
        run(setup, tmp_path, safety=candidate / "backup" / SECRET)
    (tmp_path / "other").mkdir()
    other = phone_backup(tmp_path / "other", name="other-device")
    manifest = plistlib.loads((other / "Manifest.plist").read_bytes())
    manifest["Lockdown"]["UniqueDeviceID"] = "OTHER"
    (other / "Manifest.plist").write_bytes(plistlib.dumps(manifest, fmt=plistlib.FMT_BINARY))
    with pytest.raises(MigrationError, match="different device"):
        run(setup, tmp_path, safety=other)


def test_tampered_candidate_is_refused(setup, tmp_path):
    candidate, _ = setup
    from backup_fixture import GROUP, file_id
    ident = file_id(GROUP, "ChatStorage.sqlite")
    payload = candidate / "backup" / SECRET / ident[:2] / ident
    payload.write_bytes(payload.read_bytes()[:-1] + b"\x01")
    with pytest.raises(MigrationError):
        run(setup, tmp_path)


def test_transport_failure_is_recorded_and_never_retried(setup, tmp_path):
    transport = Transport(code=1)
    (record, report), lines = run(setup, tmp_path, transport=transport, execute=True, reader=lambda _: phrase(setup))
    assert len(transport.calls) == 1 and report["transport_exit_code"] == 1 and report["retried"] is False
    assert any("NOT be retried" in line for line in lines)


def test_cli_execute_refuses_without_an_interactive_person(setup, tmp_path, capsys, monkeypatch):
    candidate, safety = setup
    monkeypatch.setattr(guarded, "connected_device", lambda runner=None: dict(DEVICE))
    monkeypatch.setattr(guarded, "plan_restore", lambda *a, **k: _plan(a, k))
    calls = []
    monkeypatch.setattr(guarded, "execute", lambda argv, timeout=0: calls.append(argv))
    assert main(["restore-candidate", str(candidate), "--safety-backup", str(safety), "--execute",
                 "--work-dir", str(tmp_path / "work")]) == 1
    assert "interactive Terminal" in capsys.readouterr().err and calls == []


_real_plan = guarded.plan_restore


def _plan(args, kwargs):
    kwargs["min_safety_files"] = 1
    kwargs["now"] = NOW
    return _real_plan(*args, **kwargs)


def test_connected_device_requires_exactly_one_trusted_iphone():
    def runner(argv, timeout=0):
        if argv[0] == "idevice_id":
            return Result(0, "\n".join(ids), "")
        return Result(0, json.dumps(probe), "")
    ids, probe = [], {}
    with pytest.raises(MigrationError, match="exactly one"):
        guarded.connected_device(runner)
    ids, probe = ["00000000-0000000000000001", "00000000-0000000000000002"], {}
    with pytest.raises(MigrationError, match="exactly one"):
        guarded.connected_device(runner)
    ids, probe = ["00000000-0000000000000001"], {"pairing": "unvalidated"}
    with pytest.raises(MigrationError, match="trust"):
        guarded.connected_device(runner)
    probe = {"pairing": "validated", "find_my": False}
    assert guarded.connected_device(runner)["udid"] == ids[0]
