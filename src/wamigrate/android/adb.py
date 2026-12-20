"""Bounded read-only Android operations and verified encrypted-backup extraction."""
from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path, PurePosixPath

from ..doctor import parse_adb, text_value, write_report
from ..local import MigrationError, new_run, publish_without_overwrite, sha256_file

ROOT = "/sdcard/Android/media/com.whatsapp"
FULL_BACKUP = re.compile(r"msgstore(?:-\d{4}-\d{2}-\d{2}\.\d+)?\.db\.crypt(?:14|15)")


class Android:
    def __init__(self, serial: str | None = None, runner=subprocess.run):
        self.runner = runner
        self.exe = shutil.which("adb")
        if not self.exe:
            raise MigrationError("ADB is not installed or is not on PATH.")
        listing = self._run("devices", "-l")
        rows = parse_adb(listing)
        selected = next((row for row in rows if row[0] == serial), None) if serial else (rows[0] if len(rows) == 1 else None)
        if not selected:
            raise MigrationError("Connect one Android phone, or select it with --android-serial.")
        if selected[1] != "device" or selected[0].startswith("emulator-"):
            raise MigrationError("An authorized physical Android phone is required.")
        self.serial = selected[0]

    def _run(self, *args: str, timeout: int = 20) -> str:
        try:
            result = self.runner([self.exe, *args], stdin=subprocess.DEVNULL, capture_output=True,
                                 text=True, errors="replace", timeout=timeout, check=False)
        except (OSError, subprocess.TimeoutExpired):
            raise MigrationError("ADB operation failed or timed out; no output is verified.") from None
        if result.returncode:
            raise MigrationError("ADB operation failed; check authorization and accessible storage.")
        return result.stdout

    def shell(self, *argv: str) -> str:
        return self._run("-s", self.serial, "shell", shlex.join(argv))

    def metadata(self) -> dict:
        result = {}
        for key, prop in [("manufacturer", "ro.product.manufacturer"), ("model", "ro.product.model"),
                          ("android_version", "ro.build.version.release"), ("android_sdk", "ro.build.version.sdk")]:
            result[key] = text_value(self.shell("getprop", prop))
        if (result.get("android_version") or "").split(".")[0] not in {"15", "16"}:
            raise MigrationError("Source extraction currently targets Android 15/16 only.")
        package = self.shell("dumpsys", "package", "com.whatsapp")
        version = re.search(r"\bversionName=([^\s]+)", package)
        build = re.search(r"\bversionCode=(\d+)", package)
        if not version:
            raise MigrationError("Regular WhatsApp is not discoverable for the active Android user.")
        result["whatsapp"] = {"package": "com.whatsapp", "version": text_value(version[1]),
                              "version_code": build[1] if build else None}
        return result

    @staticmethod
    def validate_path(value: str) -> str:
        path = PurePosixPath(value)
        if any(part in {".", ".."} for part in value.split("/")) or "\x00" in value or "\n" in value or "\r" in value:
            raise MigrationError("Invalid source path.")
        allowed = value.startswith(ROOT + "/") or bool(re.match(
            r"/storage/(?:emulated/\d+|[A-Fa-f0-9-]+)/Android/media/com\.whatsapp/", value))
        if not allowed or not FULL_BACKUP.fullmatch(path.name):
            raise MigrationError("Select a full msgstore crypt14/15 backup inside accessible WhatsApp media storage.")
        return str(path)

    def discover(self) -> list[dict]:
        # No media names, message contents or key files are read or returned.
        output = self.shell("find", ROOT, "-maxdepth", "6", "-type", "f", "-name", "msgstore*.crypt*")
        candidates = []
        for line in output.splitlines():
            try:
                path = self.validate_path(line)
            except MigrationError:
                continue
            size, modified = self.remote_stat(path)
            candidates.append({"path": path, "format": PurePosixPath(path).suffix[1:],
                               "bytes": size, "modified_unix": modified})
        return sorted(candidates, key=lambda item: item["path"])

    def remote_stat(self, path: str) -> tuple[int, int]:
        output = self.shell("stat", "-c", "%s %Y", path).strip()
        match = re.fullmatch(r"(\d+) (\d+)", output)
        if not match:
            raise MigrationError("Could not verify remote backup size and modification time.")
        return int(match[1]), int(match[2])

    def remote_hash(self, path: str) -> str:
        output = self.shell("sha256sum", path)
        match = re.match(r"([0-9a-fA-F]{64})\s", output)
        if not match:
            raise MigrationError("Remote SHA-256 verification is unavailable; extraction is not verified.")
        return match[1].lower()

    def pull(self, source: str, work: Path, max_bytes: int = 4 * 1024 ** 3) -> tuple[Path, dict]:
        source = self.validate_path(source)
        if not source.endswith(".crypt15"):
            raise MigrationError("crypt14 requires an inaccessible private key. Prepare a fresh exported-key crypt15 backup first.")
        metadata = self.metadata()
        before = self.remote_stat(source)
        if not 32 <= before[0] <= max_bytes:
            raise MigrationError("The encrypted backup is empty, truncated or exceeds the configured input limit.")
        digest = self.remote_hash(source)
        if self.remote_stat(source) != before:
            raise MigrationError("The phone backup changed during inspection; wait until backup generation finishes.")
        if shutil.disk_usage(work if work.exists() else work.parent).free < before[0] + 64 * 1024 ** 2:
            raise MigrationError("Insufficient disk space for the encrypted backup and extraction headroom.")
        run = new_run(work, "pull")
        temporary = run / ".encrypted.part"
        destination = run / "msgstore.db.crypt15"
        try:
            with temporary.open("xb") as file:
                os.fchmod(file.fileno(), 0o600)
            self._run("-s", self.serial, "pull", source, str(temporary),
                      timeout=min(600, max(30, 30 + before[0] // (1024 ** 2))))
            temporary.chmod(0o600)
            if temporary.stat().st_size != before[0] or sha256_file(temporary) != digest:
                raise MigrationError("The copied encrypted backup does not match the phone's source hash.")
            if self.remote_stat(source) != before or self.remote_hash(source) != digest:
                raise MigrationError("The phone backup changed during copying; this copy is not verified.")
            report = {"tool": "wamigrate", "report_schema": 1, "phase": 1, "stage": "pull",
                      "android": metadata, "encrypted_bytes": before[0], "encrypted_sha256": digest,
                      "source_stable": True, "remote_hash_verified": True,
                      "chat_content_included": False, "phone_data_modified": False, "ready_for_restore": False}
            write_report(run / "migration-report.json", report)
            publish_without_overwrite(temporary, destination)
            destination.chmod(0o400)
            return destination, report
        except BaseException:
            temporary.unlink(missing_ok=True)
            if not destination.exists():
                (run / "migration-report.json").unlink(missing_ok=True)
                run.rmdir()
            raise
