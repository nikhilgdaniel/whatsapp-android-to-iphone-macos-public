from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from wamigrate import doctor
from wamigrate.cli import main
from wamigrate.doctor import Doctor, Options, Result, execute, parse_adb, write_report

SERIAL = "SYNTHETICANDROID"
UDID = "00000000-0000000000000000"


@pytest.fixture
def environment(monkeypatch, tmp_path):
    monkeypatch.setattr(doctor.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(doctor.platform, "machine", lambda: "arm64")
    monkeypatch.setattr(doctor.importlib.metadata, "version", lambda name: "test-version")
    calls = []
    responses = {
        ("adb", "devices", "-l"): Result(0, f"List of devices attached\n{SERIAL}\tdevice usb:1 model:Synthetic\n"),
        ("idevice_id", "-l"): Result(0, UDID + "\n"),
    }

    def runner(argv, timeout=12):
        calls.append(argv)
        key = tuple(argv)
        if key in responses:
            return responses[key]
        if "wamigrate.iphone.probe" in argv:
            return Result(0, json.dumps({"pairing": "validated", "model": "iPhone18,1", "device_class": "iPhone",
                                        "ios_version": "26.0", "whatsapp_version": "26.1.1", "supervised": False,
                                        "find_my": True, "backup_encrypted": True}))
        if "getprop" in argv:
            values = {"ro.product.manufacturer": "Synthetic", "ro.product.model": "Test phone",
                      "ro.build.version.release": "16", "ro.build.version.sdk": "36"}
            return Result(0, values[argv[-1]])
        if "dumpsys" in argv:
            return Result(0, "versionName=2.26.1.1\n versionCode=260101")
        if argv[0] == "adb" and "find " in argv[-1]:
            return Result(0, "/sdcard/Android/media/com.whatsapp/WhatsApp/Databases/msgstore.db.crypt15\n")
        if argv[0] == "sw_vers":
            return Result(0, "15.7.9\n")
        return Result(0, "test-version\n")

    def build(**kwargs):
        return Doctor(Options(workspace=tmp_path, **kwargs), runner=runner, which=lambda name: name)
    return build, responses, calls


def test_read_only_success_preserves_versions_and_redacts_identifiers(environment):
    build, _, calls = environment
    report = build().run()
    assert report["ready_for_android_extraction"]
    assert not report["ready_for_restore"]
    assert report["devices"]["android"][0]["whatsapp"]["version"] == "2.26.1.1"
    assert report["devices"]["iphone"][0]["backup_encrypted"] is True
    encoded = json.dumps(report)
    assert SERIAL not in encoded and UDID not in encoded
    # No mutating phone utilities or commands are part of a successful diagnostic path.
    assert not any(call[0] in {"idevicebackup2", "idevicepair", "ideviceinstaller"} and call[1:] != ["--version"] for call in calls)
    for call in calls:
        if call[0] == "adb":
            assert call[1:] in (["version"], ["devices", "-l"]) or (
                call[1:4] == ["-s", SERIAL, "shell"] and
                (call[4] in {"getprop", "dumpsys"} or call[4].startswith("find /sdcard/Android/media/com.whatsapp ")))


def test_unauthorized_android_never_opens_shell(environment):
    build, responses, calls = environment
    responses[("adb", "devices", "-l")] = Result(0, f"List of devices attached\n{SERIAL}\tunauthorized\n")
    report = build().run()
    assert not report["ready_for_android_extraction"]
    assert not any("shell" in call for call in calls)


def test_multiple_devices_require_selection(environment):
    build, responses, calls = environment
    responses[("adb", "devices", "-l")] = Result(0, f"List of devices attached\n{SERIAL}\tdevice\nOTHER\tdevice\n")
    assert not build().run()["ready_for_android_extraction"]
    assert not any("shell" in call for call in calls)
    calls.clear()
    assert build(android_serial=SERIAL).run()["ready_for_android_extraction"]
    assert all(call[2] == SERIAL for call in calls if "shell" in call)


def test_offline_makes_no_device_queries(environment):
    build, _, calls = environment
    report = build(offline=True).run()
    assert not report["ready_for_android_extraction"]
    assert not any("shell" in call or "-l" in call or "wamigrate.iphone.probe" in call for call in calls)


def test_errors_do_not_leak_raw_device_output(environment):
    build, responses, _ = environment
    responses[("adb", "devices", "-l")] = Result(1, SERIAL, "key=PRIVATE key value " + SERIAL)
    responses[("idevice_id", "-l")] = Result(1, UDID, "sensitive " + UDID)
    report = json.dumps(build().run())
    assert SERIAL not in report and UDID not in report and "PRIVATE" not in report


def test_explicit_identifier_opt_in(environment):
    build, _, _ = environment
    report = json.dumps(build(include_identifiers=True).run())
    assert SERIAL in report and UDID in report


def test_missing_software_is_a_failure(environment):
    build, _, _ = environment
    instance = build()
    instance.which = lambda name: None
    report = instance.run()
    assert not report["ready_for_android_extraction"]
    assert any(c["id"] == "software.adb" and c["status"] == "fail" for c in report["checks"])


def test_malformed_iphone_probe_does_not_crash(environment):
    build, _, _ = environment
    instance = build()
    original = instance.runner
    instance.runner = lambda argv, timeout=12: Result(0, "not JSON") if "wamigrate.iphone.probe" in argv else original(argv, timeout)
    report = instance.run()
    assert any(c["id"] == "iphone.trust" and c["status"] == "fail" for c in report["checks"])


def test_missing_visible_backup_blocks_extraction(environment):
    build, _, _ = environment
    instance = build()
    original = instance.runner
    instance.runner = lambda argv, timeout=12: Result(1, "", "Permission denied") if argv[0] == "adb" and "find " in argv[-1] else original(argv, timeout)
    report = instance.run()
    assert not report["ready_for_android_extraction"]
    assert any(c["id"] == "android.backup_visibility" and c["status"] == "fail" for c in report["checks"])


def test_report_private_atomic_and_refuses_unrelated_files(tmp_path):
    path = tmp_path / "report.json"
    report = {"tool": "wamigrate", "value": 1}
    write_report(path, report)
    assert os.stat(path).st_mode & 0o777 == 0o600
    write_report(path, {**report, "value": 2})
    assert json.loads(path.read_text())["value"] == 2
    other = tmp_path / "unrelated.json"
    other.write_text('{"other": true}')
    with pytest.raises(ValueError):
        write_report(other, report)
    link = tmp_path / "link.json"
    link.symlink_to(path)
    with pytest.raises(ValueError):
        write_report(link, report)
    assert not list(tmp_path.glob(".wamigrate-report-*"))


def test_subprocess_timeout_is_bounded_and_redacted(monkeypatch):
    def timeout(*args, **kwargs):
        assert kwargs["stdin"] == subprocess.DEVNULL
        assert kwargs.get("shell") is None
        raise subprocess.TimeoutExpired("secret command", 12, output="private")
    monkeypatch.setattr(subprocess, "run", timeout)
    result = execute(["fake"], timeout=12)
    assert result.timed_out and result.code == 124 and not result.stdout and not result.stderr


def test_cli_rejects_unimplemented_actions_and_invalid_identifiers():
    with pytest.raises(SystemExit) as error:
        main(["restore"])
    assert error.value.code == 2
    with pytest.raises(SystemExit):
        main(["doctor", "--android-serial", ";touch hacked"])
    with pytest.raises(SystemExit):
        main(["doctor", "--required-free-gib", "nan"])


def test_parse_adb_handles_no_permissions_and_ignores_daemon_messages():
    assert parse_adb("* daemon started successfully\nList of devices attached\nA no permissions\nB offline\n") == [("A", "no permissions"), ("B", "offline")]
