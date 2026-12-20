from __future__ import annotations

import datetime as dt
import importlib.metadata
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import __version__

GIB = 1024 ** 3


@dataclass(frozen=True)
class Result:
    code: int
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False


def execute(argv: list[str], timeout: float = 12) -> Result:
    """No shell, inherited stdin, raw logging, or indefinite subprocess waits."""
    try:
        completed = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True,
                                   text=True, errors="replace", timeout=timeout, check=False)
        return Result(completed.returncode, completed.stdout, completed.stderr)
    except subprocess.TimeoutExpired:
        return Result(124, timed_out=True)
    except OSError:
        return Result(127)


@dataclass(frozen=True)
class Options:
    offline: bool = False
    workspace: Path = Path(".")
    required_free_gib: float | None = None
    android_serial: str | None = None
    iphone_udid: str | None = None
    include_identifiers: bool = False


def text_value(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    value = "".join(c for c in value if c.isprintable()).strip()[:180]
    return value or None


def parse_adb(output: str) -> list[tuple[str, str]]:
    rows = []
    for line in output.splitlines():
        bits = line.split()
        if len(bits) >= 2 and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", bits[0]):
            if bits[1] in {"device", "unauthorized", "offline", "recovery", "sideload", "bootloader", "no"}:
                rows.append((bits[0], "no permissions" if bits[1] == "no" else bits[1]))
    return rows


class Doctor:
    def __init__(self, options: Options, runner: Callable = execute, which: Callable = shutil.which):
        self.options, self.runner, self.which = options, runner, which
        self.checks: list[dict] = []
        self.devices: dict = {"android": [], "iphone": []}
        self.software: dict = {}
        self.host: dict = {}

    def add(self, name: str, status: str, message: str, *, required: bool = True, stage: str = "host"):
        self.checks.append({"id": name, "status": status, "message": message, "required": required, "stage": stage})

    def call(self, *args: str, timeout: float = 12) -> Result:
        executable = self.which(args[0])
        return self.runner([executable or args[0], *args[1:]], timeout=timeout)

    def software_check(self, name: str, args: tuple[str, ...], required: bool = True):
        if not self.which(name):
            self.add(f"software.{name}", "fail" if required else "warn", "not installed or not on PATH", required=required)
            return
        result = self.call(name, *args)
        # Only version output is retained; never retain general subprocess stdout/stderr.
        version = text_value(result.stdout.splitlines()[0]) if result.stdout.splitlines() else None
        self.software[name] = version if result.code == 0 else None
        self.add(f"software.{name}", "pass" if result.code == 0 else ("fail" if required else "warn"),
                 version or ("probe timed out" if result.timed_out else "version probe failed"), required=required)

    def package_check(self, name: str, imports: str, *, required: bool = True):
        try:
            version = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            self.add(f"python.{name}", "fail" if required else "warn", "not installed in this Python environment", required=required)
            return
        result = self.runner([sys.executable, "-c", imports], timeout=15)
        self.software[name] = version
        self.add(f"python.{name}", "pass" if result.code == 0 else ("fail" if required else "warn"),
                 f"{version}; import check {'passed' if result.code == 0 else 'failed'}", required=required)

    def host_checks(self):
        self.host = {"system": platform.system(), "architecture": platform.machine(), "python": platform.python_version()}
        mac = self.host["system"] == "Darwin"
        self.add("host.macos", "pass" if mac else "fail", self.host["system"])
        if mac:
            version = self.call("sw_vers", "-productVersion")
            self.host["macos_version"] = text_value(version.stdout) if version.code == 0 else None
            self.add("host.macos_version", "pass" if self.host["macos_version"] else "fail", self.host["macos_version"] or "unavailable")
        self.add("host.architecture", "pass" if platform.machine() == "arm64" else "warn", platform.machine(), required=False)
        self.add("host.python", "pass" if sys.version_info >= (3, 11) else "fail", platform.python_version())
        self.host["sqlite_library"] = __import__("sqlite3").sqlite_version
        if not self.options.workspace.is_dir():
            raise ValueError("workspace must be an existing directory")
        free = shutil.disk_usage(self.options.workspace).free
        self.host["free_bytes"] = free
        budget = self.options.required_free_gib
        floor = (budget if budget is not None else 5) * GIB
        self.add("host.storage", "pass" if free >= floor else "fail",
                 f"{free / GIB:.1f} GiB available; {'specified budget' if budget else 'research floor only'} {floor / GIB:.1f} GiB")
        self.add("host.backup_capacity", "warn", "Full safety/working backup capacity is unverified; measure it before backup work", required=False)
        for name, args, required in [
            ("brew", ("--version",), True), ("git", ("--version",), True),
            ("adb", ("version",), True), ("sqlite3", ("--version",), True),
            ("idevice_id", ("--version",), True), ("ideviceinfo", ("--version",), True),
            ("idevicepair", ("--version",), True), ("idevicebackup2", ("--version",), True),
            ("ideviceinstaller", ("--version",), True), ("ipatool", ("--version",), False),
        ]:
            self.software_check(name, args, required)
        selected = self.call("xcode-select", "-p") if mac else Result(127)
        xcode = self.call("xcodebuild", "-version") if mac else Result(127)
        self.software["xcode_developer_directory"] = text_value(selected.stdout) if selected.code == 0 else None
        self.software["xcode"] = text_value(xcode.stdout) if xcode.code == 0 else None
        self.add("software.xcode", "pass" if xcode.code == 0 else "warn",
                 self.software["xcode"] or "Full Xcode is unavailable; needed only for the Core Data comparison experiment", required=False)
        self.package_check("wa-crypt-tools", "from wa_crypt_tools.lib.db.db15 import Database15; from wa_crypt_tools.lib.key.keyfactory import KeyFactory")
        self.package_check("pymobiledevice3", "from pymobiledevice3.lockdown import create_using_usbmux; from pymobiledevice3.services.installation_proxy import InstallationProxyService")
        self.add("software.crypto_compatibility", "warn", "Installed crypto imports do not establish compatibility with the phone's backup format", required=False)

    def android_checks(self):
        if not self.which("adb"):
            self.add("android.connection", "fail", "ADB is unavailable", stage="android")
            return
        listing = self.call("adb", "devices", "-l")
        if listing.code:
            self.add("android.connection", "fail", "ADB enumeration failed; check host permissions/daemon and USB", stage="android")
            return
        rows = parse_adb(listing.stdout)
        self.devices["android"] = [{"reference": f"android-{i+1}", "authorization": state,
                                    **({"serial": serial} if self.options.include_identifiers else {})}
                                   for i, (serial, state) in enumerate(rows)]
        wanted = self.options.android_serial
        selected = next((row for row in rows if row[0] == wanted), None) if wanted else (rows[0] if len(rows) == 1 else None)
        if not selected:
            message = "No Android detected; connect USB and enable debugging" if not rows else "Select one connected Android with --android-serial"
            self.add("android.connection", "fail", message, stage="android")
            return
        serial, state = selected
        info = self.devices["android"][rows.index(selected)]
        if state != "device" or serial.startswith("emulator-"):
            self.add("android.connection", "fail", f"Device status: {state}; an authorized physical phone is required", stage="android")
            return
        self.add("android.connection", "pass", "ADB target authorized", stage="android")
        for key, prop in [("manufacturer", "ro.product.manufacturer"), ("model", "ro.product.model"),
                          ("android_version", "ro.build.version.release"), ("android_sdk", "ro.build.version.sdk")]:
            result = self.call("adb", "-s", serial, "shell", "getprop", prop)
            info[key] = text_value(result.stdout) if result.code == 0 else None
        observed = info.get("android_version")
        self.add("android.version", "pass" if observed in {"15", "16"} else "fail",
                 f"Android {observed or 'unknown'}; initial target is 15/16", stage="android")
        package = self.call("adb", "-s", serial, "shell", "dumpsys", "package", "com.whatsapp")
        version = re.search(r"\bversionName=([^\s]+)", package.stdout) if package.code == 0 else None
        code = re.search(r"\bversionCode=(\d+)", package.stdout) if package.code == 0 else None
        info["whatsapp"] = {"package": "com.whatsapp", "version": text_value(version[1]) if version else None,
                            "version_code": code[1] if code else None}
        self.add("android.whatsapp", "pass" if version else "fail",
                 f"com.whatsapp {info['whatsapp']['version']}" if version else "Regular WhatsApp version not discoverable for the current Android user", stage="android")
        # Discover children under the accessible package media root; no database contents are opened.
        find = self.call("adb", "-s", serial, "shell",
                         "find /sdcard/Android/media/com.whatsapp -maxdepth 6 -type f -name '*.crypt15'", timeout=15)
        candidates = [line for line in find.stdout.splitlines() if re.fullmatch(
            r"/sdcard/Android/media/com\.whatsapp/[^\r\n]*/msgstore[^/]*\.crypt15", line)]
        info["crypt15_candidates"] = len(candidates)
        self.add("android.backup_visibility", "pass" if candidates and find.code == 0 else "fail",
                 f"{len(candidates)} crypt15 candidate(s) visible; key, completeness and freshness still unverified" if candidates
                 else "No accessible crypt15 found in the scoped media root; permissions, work profiles and other volumes need inspection",
                 stage="android")

    def iphone_checks(self):
        if not self.which("idevice_id"):
            self.add("iphone.connection", "fail", "idevice_id is unavailable", stage="iphone")
            return
        listing = self.call("idevice_id", "-l")
        if listing.code:
            self.add("iphone.connection", "fail", "USB device enumeration failed; check usbmuxd/host access", stage="iphone")
            return
        ids = [line.strip() for line in listing.stdout.splitlines()
               if re.fullmatch(r"[A-Fa-f0-9-]{8,80}", line.strip())]
        self.devices["iphone"] = [{"reference": f"iphone-{i+1}", **({"udid": udid} if self.options.include_identifiers else {})}
                                  for i, udid in enumerate(ids)]
        wanted = self.options.iphone_udid
        selected = wanted if wanted in ids else None
        if not wanted and len(ids) == 1:
            selected = ids[0]
        if not selected:
            self.add("iphone.connection", "fail", "No iPhone detected over USB" if not ids else "Select one iPhone with --iphone-udid", stage="iphone")
            return
        self.add("iphone.connection", "pass", "USB target detected", stage="iphone")
        # idevicepair validate can auto-pair internally. Use an explicitly no-pair Python probe.
        result = self.runner([sys.executable, "-m", "wamigrate.iphone.probe", selected], timeout=30)
        try:
            info = json.loads(result.stdout) if result.code == 0 else {}
        except (ValueError, TypeError):
            info = {}
        if not isinstance(info, dict):
            info = {}
        allowed = {"pairing", "model", "ios_version", "ios_build", "device_class", "supervised", "find_my",
                   "backup_encrypted", "used_bytes", "whatsapp_version", "whatsapp_build", "whatsapp_installed"}
        info = {k: text_value(v) if isinstance(v, str) else v for k, v in info.items() if k in allowed}
        self.devices["iphone"][ids.index(selected)].update(info)
        paired = info.get("pairing") == "validated"
        self.add("iphone.trust", "pass" if paired else "fail",
                 "Existing trust/session validated; no pairing requested" if paired else "Existing trust could not be validated; unlock/trust manually in Finder", stage="iphone")
        if not paired:
            return
        ios = info.get("ios_version") or "unknown"
        in_target = info.get("device_class") == "iPhone" and str(ios).split(".")[0] in {"26", "27"}
        self.add("iphone.version", "pass" if in_target else "fail", f"{info.get('model') or 'unknown model'}, iOS {ios}; target 26/27; restore unvalidated", stage="iphone")
        wa = info.get("whatsapp_version")
        self.add("iphone.whatsapp", "pass" if wa else "warn", f"Regular WhatsApp {wa}; build {info.get('whatsapp_build') or 'unknown'}" if wa
                 else "WhatsApp installation/version not discoverable; inspect a future backup", required=False, stage="iphone")
        self.add("iphone.find_my", "pass" if info.get("find_my") is False else "warn",
                 "Find My reported off" if info.get("find_my") is False else "Find My on or unknown; leave unchanged in Phase 0", required=False, stage="iphone")
        if info.get("supervised") is not False:
            self.add("iphone.supervision", "warn", "Supervision on or unknown; future restore experiments blocked pending investigation", required=False, stage="iphone")

    def run(self) -> dict:
        self.host_checks()
        if self.options.offline:
            self.add("devices", "skip", "Host-only mode; phone prerequisites remain unknown", required=False, stage="devices")
        else:
            self.android_checks()
            self.iphone_checks()
        source_checks = [c for c in self.checks if c["required"] and c["stage"] in {"host", "android"}]
        ready = not self.options.offline and any(c["stage"] == "android" for c in source_checks) and all(c["status"] == "pass" for c in source_checks)
        return {"tool": "wamigrate", "version": __version__, "report_schema": 1,
                "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(), "phase": 0,
                "host": self.host, "software": self.software, "devices": self.devices, "checks": self.checks,
                "identifiers_included": self.options.include_identifiers,
                "ready_for_android_extraction": ready, "ready_for_restore": False,
                "migration_compatibility": "unvalidated", "phone_data_modified": False}


def write_report(path: Path, report: dict) -> None:
    """Atomic private report; refuse symlinks and unrelated existing files."""
    if path.suffix.lower() != ".json" or path.is_symlink():
        raise ValueError("report must be a regular JSON file")
    if path.exists():
        previous = json.loads(path.read_text())
        if not isinstance(previous, dict) or previous.get("tool") != "wamigrate":
            raise ValueError("refusing to overwrite an unrelated file")
    fd, temporary = tempfile.mkstemp(prefix=".wamigrate-report-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as file:
            os.fchmod(file.fileno(), 0o600)
            json.dump(report, file, indent=2)
            file.write("\n")
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
