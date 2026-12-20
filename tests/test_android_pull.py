from __future__ import annotations

import hashlib
import json
import shlex
import subprocess
from pathlib import Path

import pytest

from wamigrate.android.adb import Android, ROOT
from wamigrate.local import MigrationError

SOURCE = ROOT + "/WhatsApp/Databases/msgstore.db.crypt15"
DATA = b"Synthetic encrypted fixture bytes, never real WhatsApp data." * 10


@pytest.fixture
def android(monkeypatch):
    import wamigrate.android.adb as module
    monkeypatch.setattr(module.shutil, "which", lambda name: "adb")
    calls = []
    state = {"hash_changed": False, "bad_copy": False, "hash_count": 0}

    def runner(argv, **kwargs):
        calls.append(argv)
        assert kwargs["stdin"] == subprocess.DEVNULL and kwargs["timeout"] > 0
        output = ""
        if argv[1:] == ["devices", "-l"]:
            output = "List of devices attached\nSYNTHETIC\tdevice usb:1\n"
        elif argv[3] == "pull":
            Path(argv[-1]).write_bytes(DATA[:-2] if state["bad_copy"] else DATA)
        elif argv[3] == "shell":
            command = shlex.split(argv[4])
            if command[0] == "getprop":
                output = {"ro.product.manufacturer": "Synthetic", "ro.product.model": "Fixture",
                          "ro.build.version.release": "16", "ro.build.version.sdk": "36"}[command[1]]
            elif command[0] == "dumpsys":
                output = "versionName=2.26.40.76\nversionCode=260000"
            elif command[0] == "find":
                output = SOURCE + "\n" + SOURCE.replace("msgstore.db", "msgstore-increment-1.db")
            elif command[0] == "stat":
                output = f"{len(DATA)} 1700000000"
            elif command[0] == "sha256sum":
                state["hash_count"] += 1
                digest = "0" * 64 if state["hash_changed"] and state["hash_count"] > 1 else hashlib.sha256(DATA).hexdigest()
                output = digest + "  " + SOURCE
            else:
                pytest.fail("Unexpected or mutating Android shell command")
        else:
            pytest.fail("Unexpected Android operation")
        return subprocess.CompletedProcess(argv, 0, output, "")
    return Android(runner=runner), state, calls


def test_discover_lists_full_backups_without_reading_contents(android):
    device, _, calls = android
    candidates = device.discover()
    assert [item["path"] for item in candidates] == [SOURCE]
    assert not any("pull" in argv for argv in calls)


def test_verified_pull_preserves_read_only_source_copy(android, tmp_path):
    device, _, calls = android
    destination, report = device.pull(SOURCE, tmp_path / "work")
    assert destination.read_bytes() == DATA
    assert destination.stat().st_mode & 0o777 == 0o400
    assert destination.parent.stat().st_mode & 0o777 == 0o700
    assert report["remote_hash_verified"] and report["source_stable"]
    assert not report["ready_for_restore"]
    assert "SYNTHETIC" not in json.dumps(report)
    assert (destination.parent / "migration-report.json").stat().st_mode & 0o777 == 0o600
    for argv in calls:
        if len(argv) > 3 and argv[3] == "shell":
            assert shlex.split(argv[4])[0] in {"getprop", "dumpsys", "stat", "sha256sum"}


@pytest.mark.parametrize("issue", ["hash_changed", "bad_copy"])
def test_changing_source_or_bad_copy_never_promoted(android, tmp_path, issue):
    device, state, _ = android
    state[issue] = True
    with pytest.raises(MigrationError):
        device.pull(SOURCE, tmp_path / "work")
    assert not list((tmp_path / "work").glob("pull-*"))


@pytest.mark.parametrize("source", ["/data/data/com.whatsapp/msgstore.db.crypt15", SOURCE + ";touch hacked",
                                    SOURCE.replace("/WhatsApp/", "/../WhatsApp/"), SOURCE + "\n"])
def test_remote_paths_cannot_escape_package_storage_or_inject_shell(source):
    with pytest.raises(MigrationError):
        Android.validate_path(source)


def test_crypt14_rejected_before_copy(android, tmp_path):
    device, _, calls = android
    with pytest.raises(MigrationError, match="crypt14"):
        device.pull(SOURCE.replace("crypt15", "crypt14"), tmp_path / "work")
    assert not any("pull" in argv for argv in calls)


def test_insecure_work_directory_rejected(android, tmp_path):
    device, _, _ = android
    work = tmp_path / "work"
    work.mkdir(mode=0o755)
    with pytest.raises(MigrationError, match="private"):
        device.pull(SOURCE, work)


def test_ambiguous_device_selection_fails(monkeypatch):
    import wamigrate.android.adb as module
    monkeypatch.setattr(module.shutil, "which", lambda name: "adb")
    def runner(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 0, "List of devices attached\nONE device\nTWO device\n", "")
    with pytest.raises(MigrationError, match="one Android"):
        Android(runner=runner)
