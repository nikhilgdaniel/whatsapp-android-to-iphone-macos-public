"""One explicitly authorized full USB backup into a new SSD folder. Never restore or delete files.

Research capture helper, separate from the unimplemented wamigrate backup-manager CLI.
Only fixed aggregate events reach stdout. Private identifiers stay in protected local files.
"""
from __future__ import annotations

import argparse
import asyncio
import contextlib
from datetime import datetime, timezone
import fcntl
import json
import logging
import math
import os
from pathlib import Path
import plistlib
import shutil
import sys
import time
import warnings

from pymobiledevice3 import usbmux
from pymobiledevice3.lockdown import create_using_usbmux
from pymobiledevice3.services import mobilebackup2
from pymobiledevice3.services.device_link import DeviceLink, resolve_device_path
from wamigrate.backup.operations import CaptureOperations, OperationStop


class SafetyStop(Exception):
    pass


class MoveCollision(SafetyStop):
    def __init__(self, moves):
        # These device paths can contain identifiers: retain privately, never stringify them.
        self.moves = dict(moves)
        super().__init__("move_would_overwrite")


class NoDeleteDeviceLink(DeviceLink):
    async def receive_message(self):
        message = await super().receive_message()
        if (isinstance(message, (list, tuple)) and len(message) > 1
                and message[0] == "DLMessageProcessMessage" and isinstance(message[1], dict)
                and message[1].get("ErrorCode")):
            detail = message[1]
            code = detail.get("ErrorCode")
            code = code if type(code) is int else None
            # Fixed hints only: never echo device-provided descriptions, paths or identifiers.
            description = str(detail.get("ErrorDescription", "")).lower()
            hint = next((label for needle, label in (
                ("passcode", "device_passcode_required"), ("locked", "device_locked"),
                ("password", "backup_password_related"), ("space", "storage_related"),
                ("cancel", "cancelled"), ("disconnect", "disconnected"),
            ) if needle in description), "unclassified_device_error")
            raise DeviceBackupError(code, hint)
        return message

    async def remove_items(self, message):
        # A request for absent paths is a no-op. Existing files must never be deleted.
        for name in message[1]:
            path = resolve_device_path(self.root_path, name)
            if path.exists() or path.is_symlink():
                raise SafetyStop("deletion_requested")
        await self.status_response(0)

    async def move_items(self, message):
        for source, destination in message[1].items():
            resolve_device_path(self.root_path, source)
            resolve_device_path(self.root_path, destination)
        for destination in message[1].values():
            target = resolve_device_path(self.root_path, destination)
            if target.exists() or target.is_symlink():
                raise MoveCollision(message[1])
        await super().move_items(message)

    async def copy_item(self, message):
        resolve_device_path(self.root_path, message[1])
        target = resolve_device_path(self.root_path, message[2])
        if target.exists() or target.is_symlink():
            raise SafetyStop("copy_would_overwrite")
        await super().copy_item(message)

    def cleanup_discarded_files(self):
        if self._discarded_files:
            raise SafetyStop("unexpected_filter_cleanup")
        # No filter is installed; there must be nothing to clean up or delete.


class DeviceBackupError(Exception):
    def __init__(self, code, hint):
        self.code = code
        self.hint = hint
        super().__init__("device_backup_error")


class PreservingDeviceLink(NoDeleteDeviceLink):
    """Fresh full-backup request and preserving host operations; no old-run reopen."""
    def __init__(self, *args, operations, **kwargs):
        super().__init__(*args, **kwargs)
        operations._bound()
        if self.root_path != operations.data:
            raise SafetyStop("protocol_root_binding_mismatch")
        self.operations = operations

    async def send_process_message(self, message):
        if message.get("MessageName") == "Backup":
            options = message.get("Options")
            if options is not None and not isinstance(options, dict):
                raise SafetyStop("backup_request_options_invalid")
            # The pinned library's full=True resets local state but omits this wire option.
            # Match libimobiledevice's --full request without modifying the caller's mapping.
            message = {**message, "Options": {**(options or {}), "ForceFullBackup": True}}
        await super().send_process_message(message)

    async def move_items(self, message):
        self.operations.move_many(message[1])
        await self.status_response(0)

    async def remove_items(self, message):
        self.operations.remove_many(message[1])
        await self.status_response(0)

    async def copy_item(self, message):
        self.operations.copy(message[1], message[2])
        await self.status_response(0)


def private_json(path, value):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as file:
        json.dump(value, file, indent=2)
        file.flush()
        os.fsync(file.fileno())


def allocate_attempt(path):
    if path.exists() or path.is_symlink():
        raise SafetyStop("destination_already_exists")
    path.mkdir(mode=0o700)  # Never reuse a folder or create parents speculatively.
    (path / "data").mkdir(mode=0o700)
    return path / "data"


def storage_budget(settings):
    # Earlier used-space metadata underestimated an actual capture. Capacity is a
    # conservative proxy; it is not a promise of a maximum backup/retention size.
    capacity = settings.get("summary", {}).get("phone_data_capacity_gib")
    used = settings.get("phone_used_bytes")
    observed = settings.get("observed_payload_bytes", 0)
    if (type(capacity) not in (int, float) or not math.isfinite(capacity) or capacity <= 0
            or type(used) is not int or used <= 0 or type(observed) is not int or observed < 0):
        raise SafetyStop("storage_estimate_evidence_missing")
    baseline = max(math.ceil(capacity * 1024**3), used, observed)
    return baseline * 2 + 10 * 1024**3


async def capture(preflight, destination):
    settings = json.loads(preflight.read_text())
    serial = settings["device_udid"]
    devices = [d for d in await usbmux.list_devices() if d.connection_type == "USB"]
    if len(devices) != 1 or devices[0].serial != serial:
        raise SafetyStop("connected_device_changed")
    required_bytes = storage_budget(settings)
    if shutil.disk_usage(destination.parent).free < required_bytes:
        raise SafetyStop("storage_budget_not_met")
    cache = preflight.parent / ("capture-pair-cache-" + destination.name.rsplit("-", 1)[-1])
    cache.mkdir(mode=0o700)
    client = await asyncio.wait_for(create_using_usbmux(
        serial=serial, autopair=False, connection_type="USB", pairing_records_cache_folder=cache), 15)
    data = None
    operations = None
    started = time.monotonic()
    event_file = None
    last_emit = 0.0
    warning_count = 0
    transport_complete = False
    completion = {"status": "failed", "ready_for_restore": False}
    old_link = mobilebackup2.DeviceLink
    old_warning = warnings.showwarning
    try:
        if not client.paired:
            raise SafetyStop("existing_trust_not_validated")
        if client.udid != serial:
            raise SafetyStop("trusted_device_binding_changed")
        operations = CaptureOperations.create(destination, serial)
        data = operations.data
        destination = operations.root
        private_json(destination / "capture-plan.json", {
            "stage": "full_usb_backup", "device_udid": serial, "preflight": settings["summary"],
            "new_destination_only": True, "deletions_permitted": False,
            "wire_force_full_backup": True,
            "host_finalization": "journaled_retention_before_replacement",
            "required_free_bytes_at_start": required_bytes,
            "encryption_settings_changed": False, "filtering": False, "restore": False,
            "capture_started_utc": datetime.now(timezone.utc).isoformat(),
        })
        event_file = (destination / "capture-events.jsonl").open("x", encoding="utf-8")

        def event(status, **values):
            nonlocal last_emit
            value = {"stage": status, "elapsed_seconds": round(time.monotonic() - started), **values}
            event_file.write(json.dumps(value) + "\n")
            event_file.flush()
            print(json.dumps(value), flush=True)
            last_emit = time.monotonic()

        def progress(value):
            if type(value) in (int, float) and 0 <= value <= 100 and time.monotonic() - last_emit >= 20:
                event("receiving_backup", percent=value)

        def capture_warning(*args, **kwargs):
            nonlocal warning_count
            warning_count += 1  # Do not print upstream warning contents or private paths.

        warnings.showwarning = capture_warning
        def link_factory(*args, **kwargs):
            return PreservingDeviceLink(*args, operations=operations, **kwargs)
        mobilebackup2.DeviceLink = link_factory
        event("connecting_backup_service")
        async def heartbeat():
            while True:
                await asyncio.sleep(30)
                if time.monotonic() - last_emit >= 25:
                    event("backup_in_progress", transport_complete=False)
        heartbeat_task = asyncio.create_task(heartbeat())
        try:
            async with mobilebackup2.Mobilebackup2Service(client) as service:
                # Fresh per-device folder has no Manifest.plist to remove. Encryption stays device-controlled.
                await service.backup(full=True, backup_directory=data, progress_callback=progress,
                                     filter_callback=None, password="", unback=False, patch_manifest=False)
            transport_complete = True
        finally:
            heartbeat_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await heartbeat_task
        manifest = data / serial / "Manifest.plist"
        encrypted = None
        try:
            with manifest.open("rb") as file:
                parsed = plistlib.load(file)
            if type(parsed.get("IsEncrypted")) is bool:
                encrypted = parsed["IsEncrypted"]
        except Exception:
            pass
        completion = {"status": "transport_completed_requires_verification", "transport_complete": True,
                      "warnings": warning_count, "backup_encrypted": encrypted,
                      "elapsed_seconds": round(time.monotonic() - started),
                      "independently_verified": False, "ready_for_restore": False}
        event(completion["status"], backup_encrypted=encrypted, warnings=warning_count)
    except BaseException as error:
        reason = str(error) if isinstance(error, (SafetyStop, OperationStop)) else type(error).__name__
        completion = {"status": "stopped_incomplete", "reason": reason, "transport_complete": transport_complete,
                      "elapsed_seconds": round(time.monotonic() - started),
                      "warnings": warning_count,
                      "partial_files_retained": True, "ready_for_restore": False}
        if isinstance(error, OSError):
            completion["host_errno"] = error.errno
        if isinstance(error, MoveCollision) and data is not None:
            try:
                private_json(destination / "blocked-move.private.json", {"moves": error.moves})
                completion["private_move_diagnostic_saved"] = True
            except OSError:
                completion["private_move_diagnostic_saved"] = False
        if isinstance(error, DeviceBackupError):
            completion.update(device_error_code=error.code, device_error_hint=error.hint)
        if event_file:
            diagnostic = ({"device_error_code": error.code, "device_error_hint": error.hint}
                          if isinstance(error, DeviceBackupError) else {})
            event("stopped_incomplete", reason=reason, **diagnostic)
        else:
            print(json.dumps({"stage": "stopped_incomplete", "reason": reason}), flush=True)
    finally:
        mobilebackup2.DeviceLink = old_link
        warnings.showwarning = old_warning
        with contextlib.suppress(Exception):
            await asyncio.wait_for(client.close(), 5)
        if event_file:
            event_file.close()
        if operations is not None:
            completion.update(host_operations=operations.completed_operations,
                              retained_objects=operations.retained_objects)
            try:
                operations.close()
            except Exception:
                completion["host_journal_close_failed"] = True
                if completion.get("status") == "transport_completed_requires_verification":
                    completion["status"] = "transport_completed_host_journal_incomplete"
        if data is not None:
            private_json(destination / "capture-result.json", completion)
    return 0 if completion.get("status") == "transport_completed_requires_verification" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preflight", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    logging.disable(logging.CRITICAL)
    lock_path = args.preflight.parent.parent / "iphone-capture.lock"
    with lock_path.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print('{"stage":"stopped_incomplete","reason":"capture_already_running"}', flush=True)
            return 1
        try:
            return asyncio.run(capture(args.preflight, args.destination))
        except BaseException as error:
            reason = str(error) if isinstance(error, (SafetyStop, OperationStop)) else type(error).__name__
            print(json.dumps({"stage": "stopped_incomplete", "reason": reason}), flush=True)
            return 1


if __name__ == "__main__":
    raise SystemExit(main())
