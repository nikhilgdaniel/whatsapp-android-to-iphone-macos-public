"""Read-only research audit of a capture interrupted before Snapshot promotion.

This deliberately does not finalize a backup, rewrite status, or establish transport
completion. Only unencrypted staged manifests with payloads wholly in one location
(root or Snapshot shards) are supported. Mixed layouts require separate work.
"""
from __future__ import annotations

import math
import os
from pathlib import Path
import re
import time

from .reader import MAX_FILES_ROWS, _Scan, _plist, _state, _stores
from ..database.inspect import inspect_database
from ..local import MigrationError, open_regular


def inspect_staged_backup(backup: Path, *, timeout_seconds: float = 600) -> dict:
    if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
        raise MigrationError("Staging audit requires a finite positive time limit.")
    deadline = time.monotonic() + timeout_seconds
    staged = backup / "Snapshot"
    before = (_state(backup, deadline=deadline), _state(staged, deadline=deadline))
    status = _plist(backup / "Status.plist", 1024 ** 2)
    info = _plist(backup / "Info.plist")
    manifest = _plist(staged / "Manifest.plist")
    try:
        with open_regular(backup / "Manifest.plist") as stub:
            stub_size = os.fstat(stub.fileno()).st_size
    except OSError:
        raise MigrationError("Interrupted manifest placeholder is missing or unsafe.") from None
    if (not isinstance(status, dict) or status.get("SnapshotState") != "moving"
            or not isinstance(info, dict) or not isinstance(manifest, dict)
            or (backup / "Manifest.db").exists()
            or stub_size != 0):
        raise MigrationError("Interrupted layout is outside the observed staged-manifest profile.")
    if manifest.get("IsEncrypted") is not False:
        raise MigrationError("Encrypted or unknown-encryption staging is not supported.")

    def has_payload_entries(directory):
        for shard in directory.iterdir():
            if time.monotonic() > deadline:
                raise MigrationError("Staging audit exceeded its time limit.")
            if re.fullmatch("[0-9a-f]{2}", shard.name):
                # _state already rejects shard links, nested directories and source changes.
                with os.scandir(shard) as entries:
                    if next(entries, None) is not None:
                        return True
        return False

    root_payloads, staged_payloads = has_payload_entries(backup), has_payload_entries(staged)
    if root_payloads and staged_payloads:
        raise MigrationError("Mixed root/staged payloads require separate reconciliation; no report was published.")
    payload_root = staged if staged_payloads else backup
    scan = _Scan(payload_root, deadline)

    def analyze(db, inspection):
        db.deadline = min(db.deadline, deadline)
        columns = {table["name"]: {c["name"] for c in table["columns"]}
                   for table in inspection["schema"]["tables"]}
        if not {"fileID", "domain", "relativePath", "flags", "file"} <= columns.get("Files", set()):
            raise MigrationError("Staged manifest lacks the observed Files layout.")
        db.text_factory = lambda value: value.decode("utf-8", "surrogateescape")
        for row in db.execute("SELECT fileID,domain,relativePath,flags,file FROM Files"):
            if scan.rows >= MAX_FILES_ROWS or time.monotonic() > deadline:
                raise MigrationError("Staging audit exceeded its row or time limit.")
            scan.row(*row)
        scan.parents(db)

    checked = inspect_database(staged / "Manifest.db", _analyze=analyze,
                               timeout_seconds=max(0.001, deadline - time.monotonic()))
    blockers = ["capture_transport_incomplete", "snapshot_not_promoted"]
    for name in ("file_row_malformed", "unknown_file_flags", "file_id_mismatch", "mbfile_decode_failure",
                 "relative_path_mismatch", "mode_flag_mismatch", "payload_missing", "payload_not_regular",
                 "payload_size_mismatch"):
        if scan.problems[name]:
            blockers.append(name)
    whatsapp = _stores(scan, payload_root, blockers) if scan.domains else None
    orphans = scan.orphans()
    after = (_state(backup, deadline=deadline), _state(staged, deadline=deadline))
    if before != after:
        raise MigrationError("Interrupted backup changed during audit; no report was published.")
    return {
        "stage": "interrupted_staging_audit", "report_schema": 1,
        "snapshot_state": "moving", "backup_encrypted": False,
        "payload_location": "snapshot" if staged_payloads else "root",
        "manifest_integrity_check": checked["integrity_check"],
        "manifest_foreign_key_violations": checked["foreign_key_violations"],
        "manifest_rows": scan.rows, "record_kinds": dict(scan.kinds),
        "payload_problems": dict(scan.problems), "unreferenced_payload_entries": orphans,
        "whatsapp": whatsapp, "blockers": blockers,
        "payload_checks": "presence_regular_file_and_size_only",
        "payload_hashes_verified": False, "source_capture_complete": False,
        "source_modified": False, "phone_data_modified": False,
        "chat_content_included": False, "row_identities_included": False,
        "ready_for_conversion": False, "ready_for_restore": False,
    }
