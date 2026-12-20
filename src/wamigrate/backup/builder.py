"""Extract WhatsApp's store from a local backup and build a small WhatsApp-only candidate backup.

Nothing here writes into the source backup or contacts a phone. The candidate is a new directory
under the private work folder; restoring it is a separate, explicitly approved step.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import plistlib
import shutil
import sqlite3
import tempfile

from .. import __version__
from ..doctor import write_report
from ..local import MigrationError, new_run, open_regular, sha256_file
from .reader import REQUIRED_FILES, _open_payload, decode_mbfile, inspect_backup

# Blockers that do not affect the selected store: the capture's known Size-metadata discrepancies.
TOLERATED_SOURCE_BLOCKERS = {"payload_size_mismatch"}
SIDECARS = ("-wal", "-shm")
STORE_LIMIT = 8 * 1024 ** 3


def _private_json(path: Path, data: dict) -> None:
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w") as file:
        json.dump(data, file, indent=2, sort_keys=True)


def _read_private_json(path: Path) -> dict:
    with open_regular(path) as file:
        info = os.fstat(file.fileno())
        if info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_nlink != 1:
            raise MigrationError("Private run files must be owned, 0600/0400 and not hard-linked.")
        data = file.read(1024 ** 2 + 1)
    if len(data) > 1024 ** 2:
        raise MigrationError("A private run file exceeds its size limit.")
    return json.loads(data)


def _manifest_digest(backup: Path) -> dict:
    return {name: sha256_file(backup / name) for name in REQUIRED_FILES}


def _select(backup: Path, timeout_seconds: float) -> tuple[dict, dict]:
    selection: list = []
    report = inspect_backup(backup, timeout_seconds=timeout_seconds, _selection=selection)
    if report["backup"]["encrypted"] is not False:
        raise MigrationError("The backup builder supports unencrypted backups only for now.")
    other = [b for b in report["blockers"] if b not in TOLERATED_SOURCE_BLOCKERS]
    if other:
        raise MigrationError("The source backup has blockers that affect store selection: " + ", ".join(sorted(other)))
    chosen = selection[0] if selection else None
    if not chosen:
        raise MigrationError("No single regular WhatsApp store was selected in this backup; nothing was extracted.")
    return report, chosen


def extract_store(backup: Path, work: Path, *, timeout_seconds: float = 600) -> tuple[Path, dict]:
    """Copy the selected ChatStorage.sqlite out of a backup into a private, hash-bound file."""
    report, chosen = _select(backup, timeout_seconds)
    before = _manifest_digest(backup)
    run = new_run(work, "store-extract")
    try:
        target = run / "ChatStorage.sqlite"
        digest, size = hashlib.sha256(), 0
        fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "wb") as out, _open_payload(backup, chosen["file_id"]) as source:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                size += len(block)
                if size > STORE_LIMIT:
                    raise MigrationError("The WhatsApp store exceeds the extraction limit.")
                digest.update(block)
                out.write(block)
            out.flush()
            os.fsync(out.fileno())
        os.chmod(target, 0o400)
        if _manifest_digest(backup) != before:
            raise MigrationError("The backup changed during extraction.")
        db = sqlite3.connect(target.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
        try:
            if db.execute("PRAGMA integrity_check").fetchmany(2) != [("ok",)]:
                raise MigrationError("The extracted WhatsApp store failed its SQLite integrity check.")
        finally:
            db.close()
        binding = {"backup_dir": str(backup.resolve()), "backup_metadata_sha256": before,
                   "domain": chosen["domain"], "relative_path": chosen["path"], "file_id": chosen["file_id"],
                   "recorded_size": chosen["recorded_size"], "store_sha256": digest.hexdigest(), "store_bytes": size}
        _private_json(run / "binding.private.json", binding)
        summary = {"tool": "wamigrate", "version": __version__, "report_schema": 1, "stage": "store_extraction",
                   "store_sha256": digest.hexdigest(), "store_bytes": size,
                   "recorded_size_matches": chosen["recorded_size"] == size,
                   "active_account_state": report["whatsapp"]["active_account_state"],
                   "source_blockers_tolerated": sorted(set(report["blockers"]) & TOLERATED_SOURCE_BLOCKERS),
                   "integrity_check": "ok", "backup_modified": False, "phone_data_modified": False,
                   "file_paths_included": False, "chat_content_included": False}
        write_report(run / "migration-report.json", summary)
        return run, summary
    except BaseException as error:
        shutil.rmtree(run)
        if isinstance(error, (MigrationError, KeyboardInterrupt)):
            raise
        raise MigrationError("Store extraction failed; nothing was published and the backup was unchanged.") from None


def _mbfile(blob: bytes, *, size: int, relative_path: str | None = None, content: bytes | None = None) -> bytes:
    """Rewrite Size (and RelativePath/Digest when asked) in a keyed archive, keeping every other object."""
    archive = plistlib.loads(blob)
    objects = list(archive["$objects"])
    root = dict(objects[archive["$top"]["root"].data])
    root["Size"] = size
    if relative_path is not None:
        objects.append(relative_path)
        root["RelativePath"] = plistlib.UID(len(objects) - 1)
    if "Digest" in root:
        if content is None:
            del root["Digest"]
        else:
            objects.append(hashlib.sha1(content).digest())
            root["Digest"] = plistlib.UID(len(objects) - 1)
    objects[archive["$top"]["root"].data] = root
    archive["$objects"] = objects
    return plistlib.dumps(archive, fmt=plistlib.FMT_BINARY)


def build_candidate(backup: Path, extraction: Path, conversion: Path, work: Path, *, empty_sidecars: bool = True,
                    timeout_seconds: float = 600) -> tuple[Path, dict]:
    """Build a WhatsApp-only backup that carries the converted store in place of the original one."""
    binding = _read_private_json(extraction / "binding.private.json")
    converted = _read_private_json(conversion / "migration-report.json")
    candidate_store = conversion / "ChatStorage.candidate.sqlite"
    if Path(binding["backup_dir"]) != backup.resolve():
        raise MigrationError("The extraction belongs to a different backup.")
    if _manifest_digest(backup) != binding["backup_metadata_sha256"]:
        raise MigrationError("The backup changed since the store was extracted.")
    if converted.get("stage") != "conversion_candidate" or converted.get("baseline_sha256") != binding["store_sha256"]:
        raise MigrationError("The conversion was not made from this extracted store.")
    if sha256_file(extraction / "ChatStorage.sqlite") != binding["store_sha256"]:
        raise MigrationError("The extracted store changed.")
    if sha256_file(candidate_store) != converted.get("candidate_sha256"):
        raise MigrationError("The converted store no longer matches its conversion report.")
    _, chosen = _select(backup, timeout_seconds)
    if (chosen["domain"], chosen["path"], chosen["file_id"]) != (binding["domain"], binding["relative_path"], binding["file_id"]):
        raise MigrationError("The backup now selects a different WhatsApp store.")
    content = candidate_store.read_bytes()
    run = new_run(work, "backup-candidate")
    try:
        out = run / "backup" / backup.name
        out.mkdir(parents=True, mode=0o700)
        for name in ("Info.plist", "Manifest.plist", "Status.plist"):
            shutil.copyfile(backup / name, out / name)
        domain, path = chosen["domain"], chosen["path"]
        with tempfile.TemporaryDirectory(prefix="wamigrate-builder-") as private:
            manifest_copy = Path(private) / "Manifest.db"
            shutil.copyfile(backup / "Manifest.db", manifest_copy)
            src = sqlite3.connect(manifest_copy.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
            dst = sqlite3.connect(out / "Manifest.db")
            try:
                for (sql,) in src.execute("SELECT sql FROM sqlite_schema WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' ORDER BY type DESC, name"):
                    dst.execute(sql)
                dst.executemany("INSERT INTO Properties SELECT ?, ?", src.execute("SELECT key, value FROM Properties"))
                # Directory records the store lives under, copied verbatim (domain root first).
                parents = [""] + ["/".join(path.split("/")[:i]) for i in range(1, path.count("/") + 1)]
                copied_dirs = 0
                for parent in parents:
                    row = src.execute("SELECT fileID, domain, relativePath, flags, file FROM Files WHERE domain=? AND relativePath=? AND flags=2", (domain, parent)).fetchone()
                    if row:
                        dst.execute("INSERT INTO Files VALUES (?,?,?,?,?)", row)
                        copied_dirs += 1
                store = src.execute("SELECT fileID, domain, relativePath, flags, file FROM Files WHERE fileID=?", (chosen["file_id"],)).fetchone()
                if store is None or store[1:4] != (domain, path, 1):
                    raise MigrationError("The store's manifest record could not be found.")
                files = [(store[0], domain, path, 1, _mbfile(store[4], size=len(content), content=content), content)]
                if empty_sidecars:
                    for suffix in SIDECARS:
                        side_path = path + suffix
                        side_id = hashlib.sha1(f"{domain}-{side_path}".encode()).hexdigest()
                        existing = src.execute("SELECT 1 FROM Files WHERE fileID=?", (side_id,)).fetchone()
                        if existing:
                            raise MigrationError("The source backup already contains store sidecars; this case is not supported yet.")
                        files.append((side_id, domain, side_path, 1, _mbfile(store[4], size=0, relative_path=side_path), b""))
                for ident, d, p, flags, blob, data in files:
                    dst.execute("INSERT INTO Files VALUES (?,?,?,?,?)", (ident, d, p, flags, blob))
                    shard = out / ident[:2]
                    shard.mkdir(mode=0o700, exist_ok=True)
                    (shard / ident).write_bytes(data)
                dst.commit()
            finally:
                src.close()
                dst.close()
        # Independent check with the normal reader: the candidate must be a consistent backup.
        selection: list = []
        check = inspect_backup(out, timeout_seconds=timeout_seconds, _selection=selection)
        if check["status"] != "consistent" or not selection or selection[0]["file_id"] != chosen["file_id"]:
            raise MigrationError("The candidate backup did not pass inspection: " + ", ".join(check["blockers"] or ["store not selected"]))
        with _open_payload(out, chosen["file_id"]) as file:
            if hashlib.sha256(file.read()).hexdigest() != converted["candidate_sha256"]:
                raise MigrationError("The candidate backup does not carry the converted store.")
        check_db = sqlite3.connect((out / "Manifest.db").resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
        try:
            record = decode_mbfile(check_db.execute("SELECT file FROM Files WHERE fileID=?", (chosen["file_id"],)).fetchone()[0])
        finally:
            check_db.close()
        if record["size"] != len(content) or record["relative_path"] != path:
            raise MigrationError("The candidate manifest record is inconsistent.")
        if _manifest_digest(backup) != binding["backup_metadata_sha256"]:
            raise MigrationError("The source backup changed while the candidate was built.")
        total = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
        report = {"tool": "wamigrate", "version": __version__, "report_schema": 1, "stage": "backup_candidate",
                  "scope": "whatsapp_store_only", "files": len(files), "directory_records": copied_dirs,
                  "empty_sidecars_included": empty_sidecars, "candidate_backup_bytes": total,
                  "store_sha256": converted["candidate_sha256"], "converted_messages_added": converted.get("messages_added"),
                  "source_store_sha256": binding["store_sha256"], "candidate_inspection_status": check["status"],
                  "source_backup_modified": False, "phone_data_modified": False, "file_paths_included": False,
                  "restore_attempted": False, "restore_scope_verified": False, "app_visibility_verified": False,
                  "ready_for_restore": False}
        write_report(run / "migration-report.json", report)
        return run, report
    except BaseException as error:
        shutil.rmtree(run)
        if isinstance(error, (MigrationError, KeyboardInterrupt)):
            raise
        raise MigrationError("Building the candidate backup failed; nothing was published and the source was unchanged.") from None
