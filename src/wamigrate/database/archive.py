"""Private source archive. This schema is ours, never an iOS WhatsApp schema."""
from __future__ import annotations

import base64
from functools import lru_cache
import hashlib
from itertools import zip_longest
import json
import math
import os
from pathlib import Path
import re
import shutil
import sqlite3
import tempfile
import time
import uuid

from .. import __version__
from ..local import MigrationError, new_run, open_regular, publish_without_overwrite, sha256_file, signature
from .inspect import inspect_database, quote
from .normalization import _plan, disposition_rows

SCHEMA_VERSION = 1
APPLICATION_ID = 0x57414D41
REPORT_LIMIT = 64 * 1024
SCHEMA = """
CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE identity (id TEXT PRIMARY KEY, source_row_id INTEGER NOT NULL UNIQUE, payload_json TEXT NOT NULL);
CREATE TABLE chat (id TEXT PRIMARY KEY, source_row_id INTEGER NOT NULL UNIQUE,
    identity_id TEXT REFERENCES identity(id), group_candidate INTEGER NOT NULL, payload_json TEXT NOT NULL);
CREATE TABLE message (id TEXT PRIMARY KEY, source_row_id INTEGER NOT NULL UNIQUE,
    chat_id TEXT REFERENCES chat(id), sender_identity_id TEXT REFERENCES identity(id),
    disposition TEXT NOT NULL CHECK(disposition IN ('supported','unsupported','unresolved','sentinel_candidate')),
    reasons_json TEXT NOT NULL, payload_json TEXT NOT NULL);
CREATE TABLE alias (id TEXT PRIMARY KEY, source_ordinal INTEGER NOT NULL UNIQUE,
    lid_identity_id TEXT REFERENCES identity(id), phone_identity_id TEXT REFERENCES identity(id),
    evidence_state TEXT NOT NULL CHECK(evidence_state='unverified'), payload_json TEXT NOT NULL);
CREATE TABLE media (id TEXT PRIMARY KEY, source_ordinal INTEGER NOT NULL UNIQUE,
    message_id TEXT REFERENCES message(id), chat_id TEXT REFERENCES chat(id), payload_json TEXT NOT NULL);
CREATE TABLE membership (id TEXT PRIMARY KEY, source_table TEXT NOT NULL, source_ordinal INTEGER NOT NULL,
    group_identity_id TEXT REFERENCES identity(id), user_identity_id TEXT REFERENCES identity(id),
    payload_json TEXT NOT NULL, UNIQUE(source_table,source_ordinal));
CREATE TABLE source_table (name TEXT PRIMARY KEY, ordinary_row_count INTEGER, projection_name TEXT);
"""
PROJECTIONS = {"jid": "identity", "chat": "chat", "message": "message", "jid_map": "alias",
               "message_media": "media", "group_participant_user": "membership", "group_past_participant_user": "membership"}
ORDER = {"metadata": "key", "identity": "source_row_id", "chat": "source_row_id", "message": "source_row_id",
         "alias": "source_ordinal", "media": "source_ordinal", "membership": "source_table,source_ordinal", "source_table": "name"}


def payload(values: dict) -> str:
    def typed(value):
        if value is None:
            return {"type": "null"}
        if isinstance(value, bytes):
            return {"type": "blob", "base64": base64.b64encode(value).decode("ascii")}
        if isinstance(value, str):
            return {"type": "text", "utf8_base64": base64.b64encode(value.encode("utf-8", "surrogateescape")).decode("ascii")}
        if isinstance(value, int):
            return {"type": "integer", "decimal": str(value)}
        if isinstance(value, float):
            return {"type": "real", "hex": value.hex()}
        raise MigrationError("Unsupported SQLite value type; no archive was published.")
    result = json.dumps({name: typed(value) for name, value in values.items()}, sort_keys=True, separators=(",", ":"))
    if len(result) > 16 * 1024 ** 2:
        raise MigrationError("A source row exceeds the archive payload limit.")
    return result


def schema_digest(db) -> str:
    rows, size = [], 0
    for row in db.execute("SELECT type,substr(name,1,129),substr(tbl_name,1,129),substr(sql,1,65537) FROM sqlite_schema ORDER BY type,name LIMIT 65"):
        size += sum(len(v.encode()) for v in row if v is not None)
        if len(rows) >= 64 or len(row[1]) > 128 or len(row[2]) > 128 or len(row[3] or "") > 65536 or size > 256 * 1024:
            raise MigrationError("Canonical archive schema metadata exceeds its limits.")
        rows.append(row)
    return hashlib.sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()


def copy_private(source_path: Path, destination: Path, maximum: int) -> tuple[str, int]:
    with open_regular(source_path) as source:
        before = signature(source)
        if before[2] > maximum:
            raise MigrationError("Archive file exceeds its size limit.")
        fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        digest, count = hashlib.sha256(), 0
        with os.fdopen(fd, "wb") as out:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                count += len(block)
                if count > before[2]:
                    raise MigrationError("Archive source changed during copying.")
                digest.update(block)
                out.write(block)
            out.flush()
            os.fsync(out.fileno())
        if count != before[2] or signature(source) != before:
            raise MigrationError("Archive source changed during copying.")
        os.chmod(destination, 0o400)
        return digest.hexdigest(), count


class Projection:
    def __init__(self, source, inspection, source_hash: str, writer_version: str):
        self.source, self.inspection = source, inspection
        self.tables = {t["name"]: t for t in inspection["schema"]["tables"]}
        self.dataset = uuid.uuid5(uuid.NAMESPACE_URL, "wamigrate:source-v1:" + source_hash)
        self.metadata = {"archive_schema_version": str(SCHEMA_VERSION), "dataset_id": str(self.dataset),
                         "source_sha256": source_hash, "source_schema_fingerprint": inspection["schema"]["fingerprint_sha256"],
                         "writer_version": writer_version, "payload_encoding": "sqlite-tagged-v1"}
        for name in ("jid", "chat", "message"):
            columns = self.tables.get(name, {}).get("columns", [])
            pk = [c for c in columns if c["primary_key_position"]]
            if len(pk) != 1 or pk[0]["name"] != "_id" or pk[0]["affinity"] != "INTEGER":
                raise MigrationError("The archive profile requires unique integer source primary keys.")
            if source.execute(f"SELECT COUNT(*) FROM {quote(name)} WHERE typeof(_id)!='integer'").fetchone()[0]:
                raise MigrationError("The archive profile requires unique integer source primary keys.")
        self.reference = lru_cache(maxsize=8192)(self._reference)

    def identifier(self, table: str, key: int) -> str:
        return str(uuid.uuid5(self.dataset, table + ":" + str(key)))

    def _reference(self, table: str, key) -> str | None:
        if type(key) is int and self.source.execute(f"SELECT 1 FROM {quote(table)} WHERE _id=?", (key,)).fetchone():
            return self.identifier(table, key)
        return None

    def rows(self, table: str):
        if table not in self.tables:
            return
        columns = [c["name"] for c in self.tables[table]["columns"] if c["hidden"] == 0]
        order = quote("_id") if table in {"jid", "chat", "message"} else ",".join(map(quote, columns))
        for ordinal, row in enumerate(self.source.execute(
            f"SELECT {','.join(map(quote, columns))} FROM {quote(table)} ORDER BY {order}"), 1):
            if time.monotonic() > self.source.deadline:
                raise MigrationError("Archive projection exceeded its time limit.")
            yield ordinal, dict(zip(columns, row))

    def records(self, table: str):
        if table == "metadata":
            yield from sorted(self.metadata.items())
        elif table == "source_table":
            for obj in sorted(self.inspection["schema"]["objects"], key=lambda o: o["name"]):
                if obj["kind"] == "table":
                    yield obj["name"], self.tables.get(obj["name"], {}).get("rows"), PROJECTIONS.get(obj["name"]) if obj["name"] in self.tables else None
        elif table in {"identity", "chat", "message"}:
            source_table = {"identity": "jid", "chat": "chat", "message": "message"}[table]
            ledger = iter(disposition_rows(self.source, self.inspection)) if table == "message" else None
            for _, row in self.rows(source_table):
                key, data = row["_id"], payload(row)
                prefix = self.identifier(source_table, key), key
                if table == "identity":
                    yield *prefix, data
                elif table == "chat":
                    is_group = self.source.execute("SELECT EXISTS(SELECT 1 FROM jid WHERE _id=? AND server='g.us')", (row.get("jid_row_id"),)).fetchone()[0]
                    yield *prefix, self.reference("jid", row.get("jid_row_id")), is_group, data
                else:
                    entry = next(ledger, None)
                    if entry is None or entry[0] != key:
                        raise MigrationError("Archive message ledger failed to reconcile.")
                    yield *prefix, self.reference("chat", row.get("chat_row_id")), self.reference("jid", row.get("sender_jid_row_id")), entry[1], json.dumps(entry[2], separators=(",", ":")), data
            if ledger is not None and next(ledger, None) is not None:
                raise MigrationError("Archive message ledger failed to reconcile.")
        else:
            sources = {"alias": ["jid_map"], "media": ["message_media"],
                       "membership": ["group_participant_user", "group_past_participant_user"]}[table]
            for source_table in sorted(sources):
                for ordinal, row in self.rows(source_table):
                    ident, data = self.identifier(source_table, ordinal), payload(row)
                    if table == "alias":
                        yield ident, ordinal, self.reference("jid", row.get("lid_row_id")), self.reference("jid", row.get("jid_row_id")), "unverified", data
                    elif table == "media":
                        yield ident, ordinal, self.reference("message", row.get("message_row_id")), self.reference("chat", row.get("chat_row_id")), data
                    else:
                        yield ident, source_table, ordinal, self.reference("jid", row.get("group_jid_row_id")), self.reference("jid", row.get("user_jid_row_id")), data


def validate_projection(source, inspection, canonical: Path, source_hash: str, writer_version: str) -> dict:
    expected = sqlite3.connect(":memory:")
    try:
        expected.executescript(SCHEMA)
        expected_digest = schema_digest(expected)
    finally:
        expected.close()
    db = sqlite3.connect(canonical.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    try:
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 32 * 1024 ** 2)
        db.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 1024 ** 2)
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        db.set_progress_handler(lambda: int(time.monotonic() > source.deadline), 1000)
        if schema_digest(db) != expected_digest or db.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION or db.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID:
            raise MigrationError("Unsupported or modified canonical archive schema.")
        if db.execute("PRAGMA integrity_check").fetchmany(2) != [("ok",)] or db.execute("PRAGMA foreign_key_check").fetchone():
            raise MigrationError("Canonical archive integrity or relationship checking failed.")
        projection = Projection(source, inspection, source_hash, writer_version)
        counts = {}
        missing = object()
        for table, order in ORDER.items():
            count = 0
            stored = db.execute(f"SELECT * FROM {quote(table)} ORDER BY {order}")
            for actual, wanted in zip_longest(stored, projection.records(table), fillvalue=missing):
                if actual != wanted:
                    raise MigrationError("Canonical records do not match the preserved source projection.")
                count += 1
            counts[table] = count
        dispositions = dict(db.execute("SELECT disposition,COUNT(*) FROM message GROUP BY disposition"))
        plan = _plan(source, inspection)
        if any(dispositions.get(k, 0) != v for k, v in plan["dispositions"].items()):
            raise MigrationError("Canonical archive disposition counts failed reconciliation.")
        return {"counts": counts, "dispositions": plan["dispositions"], "dataset_id": str(projection.dataset),
                "source_schema_fingerprint_sha256": inspection["schema"]["fingerprint_sha256"],
                "source_foreign_key_violations": sum(1 for _ in source.execute("PRAGMA foreign_key_check"))}
    finally:
        db.close()


def _report(stats: dict, files: dict, writer_version: str) -> dict:
    return {"tool": "wamigrate", "version": writer_version, "report_schema": 1, "stage": "archive",
            "archive_schema_version": SCHEMA_VERSION, **stats, "files": files,
            "integrity_check": "ok", "canonical_foreign_key_violations": 0,
            "source_snapshot_preserved": True, "canonical_archive_created": True,
            "semantic_normalization_complete": False, "self_identity_verified": False,
            "chat_content_included": False, "row_identities_included": False,
            "bundle_contains_plaintext_chats": True, "source_modified": False, "phone_data_modified": False,
            "ready_for_conversion": False, "ready_for_restore": False}


def _files(bundle: Path) -> dict:
    return {name: {"sha256": sha256_file(bundle / name), "bytes": (bundle / name).stat().st_size}
            for name in ("source.sqlite", "archive.sqlite")}


def create_archive(path: Path, work: Path, *, timeout_seconds: float = 60, max_input_bytes: int = 4 * 1024 ** 3,
                   max_archive_bytes: int = 8 * 1024 ** 3) -> tuple[Path, dict]:
    if max_archive_bytes <= REPORT_LIMIT or not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
        raise MigrationError("Archive limits must be finite and positive with report headroom.")
    bundle = new_run(work, "archive")
    try:
        def build(source, inspection):
            # Source is the inspector's owned immutable snapshot, never the live path.
            snapshot = Path(source.execute("PRAGMA database_list").fetchone()[2])
            if shutil.disk_usage(bundle).free < snapshot.stat().st_size + 64 * 1024 ** 2:
                raise MigrationError("Insufficient local space for the archive source snapshot.")
            source_hash, source_bytes = copy_private(snapshot, bundle / "source.sqlite", min(max_input_bytes, max_archive_bytes - REPORT_LIMIT))
            projection = Projection(source, inspection, source_hash, __version__)
            canonical = bundle / "archive.sqlite"
            fd = os.open(canonical, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)
            db = sqlite3.connect(canonical)
            previous_factory = source.text_factory
            source.text_factory = lambda value: value.decode("utf-8", "surrogateescape")
            try:
                db.execute("PRAGMA foreign_keys=ON")
                db.execute("PRAGMA temp_store=MEMORY")
                pages = (max_archive_bytes - source_bytes - REPORT_LIMIT) // db.execute("PRAGMA page_size").fetchone()[0]
                if pages < 1:
                    raise MigrationError("Archive exceeds the configured output size limit.")
                db.execute(f"PRAGMA max_page_count={pages}")
                db.executescript(SCHEMA)
                db.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
                db.execute(f"PRAGMA application_id={APPLICATION_ID}")
                for table in ORDER:
                    width = len(db.execute(f"PRAGMA table_info({quote(table)})").fetchall())
                    db.executemany(f"INSERT INTO {quote(table)} VALUES ({','.join('?' for _ in range(width))})", projection.records(table))
                db.commit()
            finally:
                db.close()
                source.text_factory = previous_factory
            os.chmod(canonical, 0o400)
            source.text_factory = lambda value: value.decode("utf-8", "surrogateescape")
            try:
                return validate_projection(source, inspection, canonical, source_hash, __version__)
            finally:
                source.text_factory = previous_factory
        inspected = inspect_database(path, timeout_seconds=timeout_seconds, max_input_bytes=max_input_bytes, _analyze=build)
        files = _files(bundle)
        if files["source.sqlite"]["sha256"] != inspected["input_sha256"]:
            raise MigrationError("Archive source snapshot failed hash verification.")
        report = _report(inspected["analysis"], files, __version__)
        encoded = (json.dumps(report, indent=2) + "\n").encode()
        if len(encoded) > REPORT_LIMIT or sum(f["bytes"] for f in files.values()) + len(encoded) > max_archive_bytes:
            raise MigrationError("Archive exceeds the configured output size limit.")
        temporary = bundle / ".report.part"
        fd = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "wb") as file:
            file.write(encoded)
            file.flush()
            os.fsync(file.fileno())
        publish_without_overwrite(temporary, bundle / "migration-report.json")
        return bundle, report
    except BaseException as error:
        shutil.rmtree(bundle)
        if isinstance(error, (MigrationError, KeyboardInterrupt)):
            raise
        raise MigrationError("Archive creation failed; private staging was removed and source data was unchanged.") from None


def verify_archive(bundle: Path, *, timeout_seconds: float = 60, max_input_bytes: int = 4 * 1024 ** 3,
                   max_archive_bytes: int = 8 * 1024 ** 3) -> dict:
    try:
        info = bundle.lstat()
        if bundle.is_symlink() or not bundle.is_dir() or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise MigrationError("Use an owned private archive directory without a symlink.")
        if {p.name for p in bundle.iterdir()} != {"source.sqlite", "archive.sqlite", "migration-report.json"}:
            raise MigrationError("Archive is incomplete or contains unexpected files.")
        signatures = {}
        for name in ("source.sqlite", "archive.sqlite", "migration-report.json"):
            with open_regular(bundle / name) as file:
                stat = os.fstat(file.fileno())
                if stat.st_uid != os.getuid() or stat.st_mode & 0o077 or stat.st_nlink != 1:
                    raise MigrationError("Archive files must be private owned regular files without hard links.")
                signatures[name] = signature(file)
        if sum(s[2] for s in signatures.values()) > max_archive_bytes:
            raise MigrationError("Archive exceeds the verification size limit.")
        with open_regular(bundle / "migration-report.json") as file:
            encoded = file.read(REPORT_LIMIT + 1)
        if len(encoded) > REPORT_LIMIT:
            raise MigrationError("Archive report exceeds the verification size limit.")
        manifest = json.loads(encoded)
        writer = manifest.get("version")
        if not isinstance(writer, str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", writer) or len(writer) > 32:
            raise MigrationError("Unsupported archive report version.")
        files = _files(bundle)
        if files != manifest.get("files"):
            raise MigrationError("Archive file hashes or sizes no longer match its report.")
        with tempfile.TemporaryDirectory(prefix="wamigrate-archive-verify-") as directory:
            canonical = Path(directory) / "archive.sqlite"
            copy_hash, _ = copy_private(bundle / "archive.sqlite", canonical, max_archive_bytes)
            if copy_hash != files["archive.sqlite"]["sha256"]:
                raise MigrationError("Archive changed during verification.")
            def analyze(source, inspection):
                previous = source.text_factory
                source.text_factory = lambda value: value.decode("utf-8", "surrogateescape")
                try:
                    return validate_projection(source, inspection, canonical, files["source.sqlite"]["sha256"], writer)
                finally:
                    source.text_factory = previous
            inspected = inspect_database(bundle / "source.sqlite", timeout_seconds=timeout_seconds,
                                         max_input_bytes=max_input_bytes, _analyze=analyze)
        expected = _report(inspected["analysis"], files, writer)
        if manifest != expected:
            raise MigrationError("Archive report does not match the preserved source and canonical records.")
        for name, before in signatures.items():
            with open_regular(bundle / name) as file:
                if signature(file) != before:
                    raise MigrationError("Archive changed during verification.")
        if _files(bundle) != files:
            raise MigrationError("Archive changed during verification.")
        return expected
    except (OSError, ValueError, TypeError, AttributeError, sqlite3.Error):
        raise MigrationError("Archive verification failed; check completeness, privacy, format and file integrity.") from None
