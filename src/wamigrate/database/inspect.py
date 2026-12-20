"""Bounded, local-only Android schema/aggregate inspection. Never select chat bodies."""
from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import sqlite3
import tempfile
import time
from pathlib import Path

from .. import __version__
from ..local import MigrationError, open_regular, signature

NAMESPACES = ("s.whatsapp.net", "lid", "g.us", "broadcast", "newsletter",
              "hosted", "hosted.lid", "c.us")
MAX_OBJECTS = 4000
MAX_COLUMNS = 20000
MAX_SCHEMA_BYTES = 8 * 1024 ** 2


class InspectionConnection(sqlite3.Connection):
    deadline: float | None = None

    def execute(self, sql, parameters=(), /):
        if self.deadline is not None and time.monotonic() > self.deadline:
            raise MigrationError("SQLite inspection exceeded its time limits; no report was published.")
        return super().execute(sql, parameters)


def quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def sidecars(path: Path) -> bool:
    return any(Path(str(path) + suffix).exists() or Path(str(path) + suffix).is_symlink()
               for suffix in ("-wal", "-shm", "-journal"))


def affinity(declared: str) -> str:
    value = declared.upper()
    if "INT" in value:
        return "INTEGER"
    if any(part in value for part in ("CHAR", "CLOB", "TEXT")):
        return "TEXT"
    if "BLOB" in value or not value:
        return "BLOB"
    if any(part in value for part in ("REAL", "FLOA", "DOUB")):
        return "REAL"
    return "NUMERIC"


class Inspector:
    def __init__(self, connection: sqlite3.Connection):
        self.db = connection
        self.tables: dict[str, set[str]] = {}
        self.rows: dict[str, int] = {}
        self.unavailable: set[str] = set()

    def scalar(self, sql: str, parameters=()) -> int:
        return self.db.execute(sql, parameters).fetchone()[0]

    def has(self, table: str, *columns: str) -> bool:
        present = table in self.tables and set(columns) <= self.tables[table]
        if not present:
            # Feature/schema names only, never row values.
            self.unavailable.add(table + (":" + ",".join(columns) if columns else ""))
        return present

    def schema(self) -> dict:
        catalog = []
        schema_bytes = 0
        for kind, name, owner, definition in self.db.execute(
            "SELECT type, name, tbl_name, sql FROM sqlite_schema ORDER BY type, name"
        ):
            if len(catalog) >= MAX_OBJECTS:
                raise MigrationError("SQLite schema exceeds the inspection object limit.")
            schema_bytes += sum(len(v.encode()) for v in (kind, name, owner, definition or ""))
            if schema_bytes > MAX_SCHEMA_BYTES:
                raise MigrationError("SQLite schema exceeds the inspection metadata size limit.")
            catalog.append((kind, name, owner, hashlib.sha256((definition or "").encode()).hexdigest()))
        kinds = {r[1]: r[2] for r in self.db.execute("PRAGMA table_list") if r[0] == "main"}
        structures, objects = [], []
        column_total = 0
        for kind, name, owner, definition_hash in catalog:
            # Raw SQL/defaults/triggers can contain private literals: hash, never export.
            objects.append({"kind": kind, "name": name, "table": owner,
                            "definition_sha256": definition_hash})
            if kind != "table" or kinds.get(name) != "table":
                continue  # No querying views, virtual tables or module-owned shadow tables.
            columns = self.db.execute("SELECT cid, name, type, [notnull], pk, hidden FROM pragma_table_xinfo(?)", (name,)).fetchall()
            column_total += len(columns)
            if column_total > MAX_COLUMNS:
                raise MigrationError("SQLite schema exceeds the inspection column limit.")
            self.tables[name] = {r[1] for r in columns if r[5] == 0}
            self.rows[name] = self.scalar(f"SELECT COUNT(*) FROM {quote(name)}")
            indexes = []
            for _, index, unique, origin, partial in self.db.execute("SELECT * FROM pragma_index_list(?)", (name,)):
                indexes.append({"name": index, "unique": bool(unique), "origin": origin, "partial": bool(partial),
                                "columns": [{"position": r[0], "column_id": r[1], "name": r[2], "descending": bool(r[3]), "key": bool(r[5])}
                                            for r in self.db.execute("SELECT * FROM pragma_index_xinfo(?)", (index,))]})
            foreign_keys = [{"id": r[0], "sequence": r[1], "table": r[2], "from": r[3], "to": r[4],
                             "on_update": r[5], "on_delete": r[6], "match": r[7]}
                            for r in self.db.execute("SELECT * FROM pragma_foreign_key_list(?)", (name,))]
            structures.append({"name": name, "rows": self.rows[name],
                               "columns": [{"position": r[0], "name": r[1], "affinity": affinity(r[2]),
                                            "not_null": bool(r[3]), "primary_key_position": r[4], "hidden": r[5]} for r in columns],
                               "indexes": sorted(indexes, key=lambda i: i["name"]), "foreign_keys": foreign_keys})
        # Counts are data, not schema; defaults/expressions influence only opaque hashes.
        fingerprint = {"objects": objects, "tables": [{k: v for k, v in t.items() if k != "rows"} for t in structures]}
        encoded = json.dumps(fingerprint, sort_keys=True, separators=(",", ":")).encode()
        return {"fingerprint_sha256": hashlib.sha256(encoded).hexdigest(), "fingerprint_version": 1,
                "application_id": self.scalar("PRAGMA application_id"), "user_version": self.scalar("PRAGMA user_version"),
                "objects": objects, "tables": structures, "ordinary_table_count": len(structures),
                "table_object_count": sum(1 for kind, *_ in catalog if kind == "table"),
                "excluded_table_counts": {kind: sum(1 for n, k in kinds.items() if k == kind and n != "sqlite_schema")
                                          for kind in ("virtual", "shadow")}}

    def histogram(self, table: str, column: str, *, subset: str = "1") -> dict | None:
        if not self.has(table, column):
            return None
        t, c = quote(table), quote(column)
        valid = f"typeof({c})='integer' AND {c} BETWEEN -2147483648 AND 2147483647"
        # Never return an unexpected text/blob value from a purported numeric column.
        buckets = self.db.execute(f"SELECT {c}, COUNT(*) FROM {t} WHERE ({subset}) AND {valid} GROUP BY {c} ORDER BY {c} LIMIT 100").fetchall()
        valid_rows = self.scalar(f"SELECT COUNT(*) FROM {t} WHERE ({subset}) AND {valid}")
        null_rows = self.scalar(f"SELECT COUNT(*) FROM {t} WHERE ({subset}) AND {c} IS NULL")
        total_rows = self.rows[table] if subset == "1" else self.scalar(f"SELECT COUNT(*) FROM {t} WHERE {subset}")
        return {"codes": [{"code": code, "rows": count} for code, count in buckets],
                "null_rows": null_rows, "invalid_rows": total_rows - valid_rows - null_rows,
                "omitted_integer_rows": valid_rows - sum(r[1] for r in buckets), "meanings_verified": False}

    def relation(self, source: str, column: str, target: str, key: str = "_id") -> dict | None:
        if not self.has(source, column) or not self.has(target, key):
            return None
        s, c, t, k = map(quote, (source, column, target, key))
        # EXISTS measures source coverage without multiplying it by duplicate target keys.
        match = f"EXISTS(SELECT 1 FROM {t} t WHERE t.{k}=s.{c})"
        matched = self.scalar(f"SELECT COUNT(*) FROM {s} s WHERE s.{c} IS NOT NULL AND {match}")
        nulls = self.scalar(f"SELECT COUNT(*) FROM {s} WHERE {c} IS NULL")
        joined = self.scalar(f"SELECT COUNT(*) FROM {s} s JOIN {t} t ON t.{k}=s.{c}")
        return {"source": source, "column": column, "target": target, "target_column": key,
                "interpretation": "candidate relationship; sentinel semantics unverified",
                "source_rows": self.rows[source], "null_rows": nulls, "matched_source_rows": matched,
                "unmatched_nonnull_rows": self.rows[source] - nulls - matched,
                "zero_rows": self.scalar(f"SELECT COUNT(*) FROM {s} WHERE typeof({c})='integer' AND {c}=0"),
                "negative_integer_rows": self.scalar(f"SELECT COUNT(*) FROM {s} WHERE typeof({c})='integer' AND {c}<0"),
                "noninteger_nonnull_rows": self.scalar(f"SELECT COUNT(*) FROM {s} WHERE {c} IS NOT NULL AND typeof({c})!='integer'"),
                "joined_rows": joined, "join_extra_rows": joined - matched}

    def namespaces(self, table: str = "jid") -> dict | None:
        if not self.has("jid", "_id", "server"):
            return None
        if table == "jid":
            source, server = '"jid" j', 'j."server"'
        elif self.has("chat", "jid_row_id"):
            source, server = '"chat" c LEFT JOIN "jid" j ON j."_id"=c."jid_row_id"', 'j."server"'
        else:
            return None
        # Known domain labels only; unknown domains become a fixed bucket.
        placeholders = ",".join("?" for _ in NAMESPACES)
        sql = f"SELECT CASE WHEN {server} IN ({placeholders}) THEN {server} WHEN {server} IS NULL THEN 'null_or_missing' ELSE 'other' END, COUNT(*) FROM {source} GROUP BY 1"
        return dict(self.db.execute(sql, NAMESPACES).fetchall())

    def messages(self) -> dict:
        result = {"rows": self.rows.get("message"), "type_codes": self.histogram("message", "message_type"),
                  "direction_codes": self.histogram("message", "from_me"), "starred_codes": self.histogram("message", "starred")}
        if self.has("message", "timestamp"):
            row = self.db.execute("SELECT MIN(timestamp), MAX(timestamp), COUNT(*) FROM message WHERE typeof(timestamp)='integer'").fetchone()
            result["timestamps"] = {"minimum_raw_integer": row[0], "maximum_raw_integer": row[1], "integer_rows": row[2],
                                    "noninteger_or_null_rows": self.rows["message"] - row[2], "unit": "milliseconds candidate; semantic validation pending"}
        if self.has("message", "chat_row_id") and self.has("chat", "_id"):
            result["chats_with_messages"] = self.scalar("SELECT COUNT(*) FROM chat c WHERE EXISTS(SELECT 1 FROM message m WHERE m.chat_row_id=c._id)")
            result["chats_without_messages"] = self.rows["chat"] - result["chats_with_messages"]
        if self.has("message", "chat_row_id", "from_me", "key_id"):
            result["duplicate_candidate_key_groups"] = self.scalar(
                "SELECT COUNT(*) FROM (SELECT 1 FROM message WHERE chat_row_id IS NOT NULL AND from_me IS NOT NULL AND key_id IS NOT NULL GROUP BY chat_row_id, from_me, key_id HAVING COUNT(*)>1)")
            result["null_or_empty_key_rows"] = self.scalar("SELECT COUNT(*) FROM message WHERE key_id IS NULL OR key_id=''")
        return result

    def identities(self) -> dict:
        result = {"jid_rows": self.rows.get("jid"), "jid_namespaces": self.namespaces(),
                  "chat_namespace_join_rows": self.namespaces("chat"), "mapping_rows": self.rows.get("jid_map")}
        if self.has("jid", "device"):
            result["nonzero_device_rows"] = self.scalar("SELECT COUNT(*) FROM jid WHERE typeof(device)='integer' AND device<>0")
            if self.has("jid", "user", "server"):
                result["namespace_user_groups_with_multiple_device_values"] = self.scalar("SELECT COUNT(*) FROM (SELECT 1 FROM jid WHERE server IN ('lid','s.whatsapp.net') GROUP BY server,user HAVING COUNT(DISTINCT device)>1)")
        if self.has("jid_map", "lid_row_id", "jid_row_id") and self.has("jid", "_id", "server"):
            result["lids_with_multiple_targets"] = self.scalar("SELECT COUNT(*) FROM (SELECT lid_row_id FROM jid_map GROUP BY lid_row_id HAVING COUNT(DISTINCT jid_row_id)>1)")
            result["targets_with_multiple_lids"] = self.scalar("SELECT COUNT(*) FROM (SELECT jid_row_id FROM jid_map GROUP BY jid_row_id HAVING COUNT(DISTINCT lid_row_id)>1)")
            result["duplicate_mapping_pair_groups"] = self.scalar("SELECT COUNT(*) FROM (SELECT 1 FROM jid_map GROUP BY lid_row_id,jid_row_id HAVING COUNT(*)>1)")
            result["expected_namespace_pair_rows"] = self.scalar("SELECT COUNT(*) FROM jid_map x WHERE EXISTS(SELECT 1 FROM jid l WHERE l._id=x.lid_row_id AND l.server='lid') AND EXISTS(SELECT 1 FROM jid p WHERE p._id=x.jid_row_id AND p.server='s.whatsapp.net')")
            result["other_or_unresolved_pair_rows"] = self.rows["jid_map"] - result["expected_namespace_pair_rows"]
            result["lids_without_phone_namespace_target"] = self.scalar("SELECT COUNT(*) FROM jid l WHERE l.server='lid' AND NOT EXISTS(SELECT 1 FROM jid_map x JOIN jid p ON p._id=x.jid_row_id WHERE x.lid_row_id=l._id AND p.server='s.whatsapp.net')")
            if self.has("chat", "jid_row_id"):
                result["lid_chats_without_phone_namespace_target"] = self.scalar("SELECT COUNT(*) FROM chat c WHERE EXISTS(SELECT 1 FROM jid l WHERE l._id=c.jid_row_id AND l.server='lid') AND NOT EXISTS(SELECT 1 FROM jid_map x JOIN jid p ON p._id=x.jid_row_id WHERE x.lid_row_id=c.jid_row_id AND p.server='s.whatsapp.net')")
            if self.has("message", "sender_jid_row_id"):
                result["messages_with_unmapped_lid_sender"] = self.scalar("SELECT COUNT(*) FROM message m WHERE EXISTS(SELECT 1 FROM jid l WHERE l._id=m.sender_jid_row_id AND l.server='lid') AND NOT EXISTS(SELECT 1 FROM jid_map x JOIN jid p ON p._id=x.jid_row_id WHERE x.lid_row_id=m.sender_jid_row_id AND p.server='s.whatsapp.net')")
        return result

    def groups(self) -> dict:
        result = {"definition": "jid.server equals g.us; membership roles/states not inferred",
                  "participant_rows": self.rows.get("group_participant_user"),
                  "past_participant_rows": self.rows.get("group_past_participant_user"),
                  "rank_codes": self.histogram("group_participant_user", "rank"),
                  "pending_codes": self.histogram("group_participant_user", "pending"),
                  "chat_group_type_codes": self.histogram("chat", "group_type")}
        if self.has("chat", "_id", "jid_row_id") and self.has("jid", "_id", "server"):
            condition = "EXISTS(SELECT 1 FROM jid j WHERE j._id=c.jid_row_id AND j.server='g.us')"
            result["group_chat_rows"] = self.scalar("SELECT COUNT(*) FROM chat c WHERE " + condition)
            if self.has("message", "chat_row_id"):
                result["group_message_rows"] = self.scalar("SELECT COUNT(*) FROM message m WHERE EXISTS(SELECT 1 FROM chat c WHERE c._id=m.chat_row_id AND " + condition + ")")
                result["group_chats_with_messages"] = self.scalar("SELECT COUNT(*) FROM chat c WHERE " + condition + " AND EXISTS(SELECT 1 FROM message m WHERE m.chat_row_id=c._id)")
        return result

    def companions(self) -> list[dict]:
        result = []
        for table in sorted(self.tables):
            if not table.startswith("message_") or "message_row_id" not in self.tables[table]:
                continue
            link = self.relation(table, "message_row_id", "message")
            subset = f'EXISTS(SELECT 1 FROM {quote(table)} c WHERE c."message_row_id"="message"."_id")'
            types = self.histogram("message", "message_type", subset=subset) if self.has("message", "_id") else None
            result.append({"table": table, "rows": self.rows[table], "message_link": link,
                           "linked_message_type_codes": types})
        return result

    def run(self) -> dict:
        schema = self.schema()
        core = self.has("message", "_id", "chat_row_id") and self.has("chat", "_id", "jid_row_id") and self.has("jid", "_id", "server")
        relations = []
        for table, column, target in [
            ("message", "chat_row_id", "chat"), ("message", "sender_jid_row_id", "jid"),
            ("chat", "jid_row_id", "jid"), ("jid_map", "lid_row_id", "jid"), ("jid_map", "jid_row_id", "jid"),
            ("message_media", "message_row_id", "message"), ("message_media", "chat_row_id", "chat"),
            ("group_participant_user", "group_jid_row_id", "jid"), ("group_participant_user", "user_jid_row_id", "jid"),
            ("group_past_participant_user", "group_jid_row_id", "jid"), ("group_past_participant_user", "user_jid_row_id", "jid"),
            ("chat", "last_message_row_id", "message"), ("chat", "display_message_row_id", "message")]:
            relation = self.relation(table, column, target)
            if relation is not None:
                relations.append(relation)
        messages, identities, groups = self.messages(), self.identities(), self.groups()
        companions = self.companions()
        warnings = ["Message type meanings, sentinel references and membership ranks require controlled-account validation.",
                    "Counts do not establish migration eligibility, identity equivalence or attachment availability."]
        if not core:
            warnings.append("Core profile incomplete; unsupported features are unavailable, never assumed zero.")
        if groups.get("group_message_rows") == 0:
            warnings.append("No group messages in this snapshot; group migration cannot be validated with this corpus.")
        if any(r["join_extra_rows"] for r in relations):
            warnings.append("Candidate joins multiply source rows; do not normalize using unchecked joins.")
        if any(r["unmatched_nonnull_rows"] for r in relations):
            warnings.append("Unmatched non-null references exist; inspect sentinel semantics before treating them as corruption.")
        if identities.get("lids_without_phone_namespace_target", 0):
            warnings.append("Some LIDs lack a phone-namespace target; preserve unresolved namespaced identities.")
        return {"schema": schema, "core_profile_present": core, "messages": messages, "identities": identities,
                "chats": {"rows": self.rows.get("chat"), "archived_codes": self.histogram("chat", "archived"),
                          "hidden_codes": self.histogram("chat", "hidden")},
                "groups": groups, "relations": relations, "message_companions": companions,
                "unavailable_features": sorted(self.unavailable), "warnings": warnings}


def inspect_database(path: Path, *, timeout_seconds: float = 60, max_input_bytes: int = 4 * 1024 ** 3,
                     _analyze=None) -> dict:
    if not math.isfinite(timeout_seconds) or timeout_seconds <= 0 or max_input_bytes <= 0:
        raise MigrationError("Inspection limits must be finite and positive.")
    if sidecars(path):
        raise MigrationError("Inspect a frozen standalone database without WAL/SHM/journal sidecars.")
    # Inspect an owned temporary snapshot, never an externally replaceable SQLite pathname.
    with open_regular(path) as source, tempfile.TemporaryDirectory(prefix="wamigrate-inspect-") as directory:
        before = signature(source)
        if not 100 <= before[2] <= max_input_bytes or source.read(16) != b"SQLite format 3\x00":
            raise MigrationError("Input is not SQLite or exceeds the inspection size limit.")
        if shutil.disk_usage(directory).free < before[2] + 64 * 1024 ** 2:
            raise MigrationError("Insufficient local space for a private inspection snapshot.")
        snapshot = Path(directory) / "snapshot.sqlite"
        source.seek(0)
        digest = hashlib.sha256()
        copied = 0
        fd = os.open(snapshot, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as output:
            while block := source.read(1024 * 1024):
                copied += len(block)
                if copied > before[2]:
                    raise MigrationError("Input changed while taking the inspection snapshot.")
                digest.update(block)
                output.write(block)
        if copied != before[2] or signature(source) != before or sidecars(path):
            raise MigrationError("Input changed while taking the inspection snapshot.")
        os.chmod(snapshot, 0o400)
        connection = sqlite3.connect(snapshot.as_uri() + "?mode=ro&immutable=1", uri=True, factory=InspectionConnection)
        try:
            deadline = time.monotonic() + timeout_seconds
            connection.deadline = deadline
            connection.execute("PRAGMA trusted_schema=OFF")
            connection.execute("PRAGMA query_only=ON")
            connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 8 * 1024 ** 2)
            connection.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 1024 ** 2)
            connection.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)
            if connection.execute("PRAGMA integrity_check").fetchmany(2) != [("ok",)]:
                raise MigrationError("SQLite integrity check failed; inspection report was not published.")
            violations = 0
            for _ in connection.execute("PRAGMA foreign_key_check"):
                violations += 1  # No row identifiers or values escape this loop.
            report = Inspector(connection).run()
            if violations:
                report["warnings"].append("Declared foreign-key violations exist; normalization requires investigation.")
            # Internal engine analyses share this exact validated, frozen snapshot.
            # The CLI exposes neither callbacks nor arbitrary SQL.
            if _analyze is not None:
                report["analysis"] = _analyze(connection, report)
        except sqlite3.Error:
            raise MigrationError("SQLite inspection failed or exceeded its limits; no report was published.") from None
        finally:
            connection.close()
        source.seek(0)
        final_digest = hashlib.sha256()
        final_bytes = 0
        for block in iter(lambda: source.read(1024 * 1024), b""):
            final_bytes += len(block)
            if final_bytes > before[2]:
                raise MigrationError("Input changed during inspection; no report was published.")
            final_digest.update(block)
        if signature(source) != before or final_digest.digest() != digest.digest() or sidecars(path):
            raise MigrationError("Input changed during inspection; no report was published.")
        return {"tool": "wamigrate", "version": __version__, "report_schema": 1, "phase": 2, "stage": "inspect",
                "input_sha256": digest.hexdigest(), "input_bytes": copied,
                "integrity_check": "ok", "foreign_key_violations": violations, **report,
                "chat_content_included": False, "row_identities_included": False,
                "schema_identifiers_included": True, "source_modified": False, "phone_data_modified": False,
                "ready_for_normalization": False, "ready_for_restore": False}
