"""Scratch-only converter v0: prepend interpreted Android direct texts into existing iOS chat sessions.

Scope is deliberately narrow (see docs/CONVERTER_V0.md):
- only rows that interpretation v1 marks `interpreted` (direct text, incoming peer fallback or owner role);
- only into chat sessions that already exist in the target store (matched by exact JID or a private map);
- only history strictly older than the session's earliest native message, so no session field,
  last-message pointer, preview or counter changes; rows are placed below the native ZSORT range,
  the way WhatsApp itself stores synced history;
- every other table and every pre-existing row stays byte-identical, which the verifier checks.
The source archive, interpretation evidence and target baseline are never modified.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile

from .. import __version__
from ..doctor import write_report
from ..local import MigrationError, new_run, open_regular, sha256_file
from ..database.archive import copy_private
from ..database.inspect import inspect_database, quote
from ..database.interpretation import Profile, interpret_archive

PROFILE_ID = "ios-whatsapp-26.40-direct-text-prepend-v0"
COCOA_EPOCH = 978307200
MESSAGE_ENTITY = "WAMessage"
# Exact column sets observed on WhatsApp 26.40.77 (companion reference). Any other layout is refused.
MESSAGE_COLUMNS = (
    "Z_PK", "Z_ENT", "Z_OPT", "ZCHILDMESSAGESDELIVEREDCOUNT", "ZCHILDMESSAGESPLAYEDCOUNT", "ZCHILDMESSAGESREADCOUNT",
    "ZDATAITEMVERSION", "ZDOCID", "ZENCRETRYCOUNT", "ZFILTEREDRECIPIENTCOUNT", "ZFLAGS", "ZGROUPEVENTTYPE", "ZISFROMME",
    "ZMESSAGEERRORSTATUS", "ZMESSAGESTATUS", "ZMESSAGETYPE", "ZSORT", "ZSPOTLIGHTSTATUS", "ZSTARRED", "ZCHATSESSION",
    "ZGROUPMEMBER", "ZLASTSESSION", "ZMEDIAITEM", "ZMESSAGEINFO", "ZPARENTMESSAGE", "ZMESSAGEDATE", "ZSENTDATE", "ZFROMJID",
    "ZMEDIASECTIONID", "ZPHASH", "ZPUSHNAME", "ZSTANZAID", "ZTEXT", "ZTOJID")
SESSION_COLUMNS = (
    "Z_PK", "Z_ENT", "Z_OPT", "ZARCHIVED", "ZCONTACTABID", "ZFLAGS", "ZHIDDEN", "ZIDENTITYVERIFICATIONEPOCH",
    "ZIDENTITYVERIFICATIONSTATE", "ZMESSAGECOUNTER", "ZREMOVED", "ZSESSIONTYPE", "ZSPOTLIGHTSTATUS", "ZUNREADCOUNT",
    "ZGROUPINFO", "ZLASTMESSAGE", "ZPROPERTIES", "ZLASTMESSAGEDATE", "ZLOCATIONSHARINGENDDATE", "ZCONTACTIDENTIFIER",
    "ZCONTACTJID", "ZETAG", "ZLASTMESSAGETEXT", "ZPARTNERNAME", "ZSAVEDINPUT")
# Constants shared by every native direct text row of this build (dominant value where a few differ).
NATIVE_CONSTANTS = {"Z_OPT": 1, "ZCHILDMESSAGESDELIVEREDCOUNT": 0, "ZCHILDMESSAGESPLAYEDCOUNT": 0,
                    "ZCHILDMESSAGESREADCOUNT": 0, "ZDATAITEMVERSION": 3, "ZENCRETRYCOUNT": 0,
                    "ZFILTEREDRECIPIENTCOUNT": 0, "ZFLAGS": 16777216, "ZGROUPEVENTTYPE": 2, "ZMESSAGEERRORSTATUS": 0,
                    "ZMESSAGETYPE": 0, "ZSPOTLIGHTSTATUS": -32768}
IMPORTED_STATUS = 8          # dominant for read history in both directions; meaning unverified
INCOMING_METADATA = base64.b64encode(b"\x20\x00").decode()   # minimal native shape {4: 0} (72% of native incoming)
DIRECT_SERVERS = ("lid", "s.whatsapp.net")


def _ro(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    db.execute("PRAGMA query_only=ON")
    db.execute("PRAGMA trusted_schema=OFF")
    db.text_factory = lambda value: value.decode("utf-8", "surrogateescape")
    return db


def _columns(db, table) -> tuple:
    return tuple(r[1] for r in db.execute(f"PRAGMA table_info({quote(table)})"))


def _check_target_profile(db) -> int:
    if _columns(db, "ZWAMESSAGE") != MESSAGE_COLUMNS or _columns(db, "ZWACHATSESSION") != SESSION_COLUMNS:
        raise MigrationError("The target store's message/session layout differs from the converter profile; nothing was written.")
    entities = db.execute("SELECT Z_ENT, Z_SUPER, Z_MAX FROM Z_PRIMARYKEY WHERE Z_NAME=?", (MESSAGE_ENTITY,)).fetchall()
    if len(entities) != 1 or entities[0][1] != 0:
        raise MigrationError("The target's message entity is missing or inherits; this profile supports root entities only.")
    if db.execute("SELECT COUNT(*) FROM sqlite_schema WHERE type='trigger'").fetchone()[0]:
        raise MigrationError("The target store has triggers; this profile was reviewed on a trigger-free store.")
    if db.execute("SELECT COUNT(*) FROM ZWAMESSAGE WHERE Z_ENT IS NOT ?", (entities[0][0],)).fetchone()[0]:
        raise MigrationError("Unexpected entity IDs in the target message table.")
    return entities[0][0]


def _outgoing_metadata(db) -> tuple[str, str]:
    """The target account's own constant minimal metadata for sent text, if it clearly has one."""
    counts = {}
    for (value,) in db.execute("""SELECT m.ZPUSHNAME FROM ZWAMESSAGE m JOIN ZWACHATSESSION s ON s.Z_PK=m.ZCHATSESSION
            WHERE s.ZSESSIONTYPE=0 AND m.ZMESSAGETYPE=0 AND m.ZISFROMME=1 AND m.ZPUSHNAME IS NOT NULL"""):
        try:
            raw = base64.b64decode(value, validate=True)
        except ValueError:
            continue
        # Minimal shape: field 3 (bytes) then field 4 = 0, nothing else.
        if len(raw) >= 4 and raw[0] == 0x1A and raw[1] < 0x80 and len(raw) == raw[1] + 4 and raw[-2:] == b"\x20\x00":
            counts[value] = counts.get(value, 0) + 1
    if counts:
        value, n = max(counts.items(), key=lambda item: item[1])
        if n >= 2 and n * 10 >= sum(counts.values()) * 9:
            return value, "target_account_constant"
    # A young account may have no minimal record yet. Take its own field 3 (account data, constant in
    # mature stores) from native sent texts and compose the dominant native minimal shape {3: …, 4: 0}.
    fields = set()
    for (value,) in db.execute("""SELECT m.ZPUSHNAME FROM ZWAMESSAGE m JOIN ZWACHATSESSION s ON s.Z_PK=m.ZCHATSESSION
            WHERE s.ZSESSIONTYPE=0 AND m.ZMESSAGETYPE=0 AND m.ZISFROMME=1 AND m.ZPUSHNAME IS NOT NULL"""):
        field = _field3(value)
        if field is not None:
            fields.add(field)
    if len(fields) == 1:
        field = fields.pop()
        return base64.b64encode(b"\x1a" + bytes([len(field)]) + field + b"\x20\x00").decode(), "target_account_field3_minimal"
    return INCOMING_METADATA, "fallback_minimal_unverified"


def _field3(value: str) -> bytes | None:
    """Field 3 (length-delimited, < 128 bytes) of a metadata protobuf, or None if absent/ambiguous/malformed."""
    try:
        raw = base64.b64decode(value, validate=True)
    except ValueError:
        return None
    i, found = 0, []
    try:
        while i < len(raw):
            key, i = _varint(raw, i)
            number, wire = key >> 3, key & 7
            if wire == 0:
                _, i = _varint(raw, i)
            elif wire == 2:
                size, i = _varint(raw, i)
                if number == 3:
                    found.append(raw[i:i + size])
                i += size
            elif wire in (1, 5):
                i += 8 if wire == 1 else 4
            else:
                return None
            if i > len(raw):
                return None
    except IndexError:
        return None
    return found[0] if len(found) == 1 and 0 < len(found[0]) < 128 else None


def _varint(raw: bytes, i: int) -> tuple[int, int]:
    value = shift = 0
    while True:
        byte = raw[i]
        i += 1
        value |= (byte & 0x7F) << shift
        shift += 7
        if not byte & 0x80 or shift > 63:
            return value, i


def _source_texts(source: Path, ledger: Path, timeout_seconds: float) -> list[dict]:
    """Interpreted direct texts with the private fields the target needs, read from the verified archive source."""
    with _ro(ledger) as interp:
        rows = {r[0]: r[1] for r in interp.execute(
            "SELECT source_row_id, direction FROM interpretation WHERE outcome='interpreted' AND category='text' AND session_kind='direct'")}

    def collect(db, inspection):
        previous = db.text_factory
        db.text_factory = lambda value: value.decode("utf-8", "surrogateescape")
        try:
            out = []
            for ident, key, stamp, text, chat, jid_user, jid_server, raw in db.execute("""
                    SELECT m._id, m.key_id, m.timestamp, m.text_data, m.chat_row_id, j.user, j.server, j.raw_string
                    FROM message m JOIN chat c ON c._id=m.chat_row_id JOIN jid j ON j._id=c.jid_row_id ORDER BY m._id"""):
                if ident in rows:
                    out.append({"source_row_id": ident, "direction": rows[ident], "key_id": key, "timestamp_ms": stamp,
                                "text": text, "chat_row_id": chat,
                                "jid": raw if isinstance(raw, str) and "@" in raw else (f"{jid_user}@{jid_server}" if jid_user and jid_server in DIRECT_SERVERS else None)})
            return out
        finally:
            db.text_factory = previous

    texts = inspect_database(source, timeout_seconds=timeout_seconds, _analyze=collect)["analysis"]
    if len(texts) != len(rows):
        raise MigrationError("Interpreted rows and archive source rows did not reconcile.")
    return texts


def _load_map(path: Path | None) -> dict[int, int]:
    if path is None:
        return {}
    with open_regular(path) as file:
        info = os.fstat(file.fileno())
        if info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_nlink != 1:
            raise MigrationError("The session map must be an owned private file (0600) without hard links.")
        data = file.read(65537)
    if len(data) > 65536:
        raise MigrationError("The session map exceeds its size limit.")
    try:
        raw = json.loads(data)
        mapping = {int(k): int(v) for k, v in raw.items()} if isinstance(raw, dict) else None
    except (ValueError, TypeError):
        mapping = None
    if mapping is None or len(set(mapping.values())) != len(mapping):
        raise MigrationError("The session map must be a JSON object mapping source chat IDs one-to-one to target session IDs.")
    return mapping


def plan(texts: list[dict], target: sqlite3.Connection, mapping: dict[int, int]) -> tuple[list[dict], dict]:
    """Decide every interpreted row's outcome before any write. Returns insert rows and per-row dispositions."""
    entity = _check_target_profile(target)
    outgoing_metadata, metadata_policy = _outgoing_metadata(target)
    sessions = {pk: jid for pk, jid in target.execute("SELECT Z_PK, ZCONTACTJID FROM ZWACHATSESSION WHERE ZSESSIONTYPE=0")}
    by_jid = {}
    for pk, jid in sessions.items():
        by_jid.setdefault(jid, []).append(pk)
    stanzas = {s for (s,) in target.execute("SELECT ZSTANZAID FROM ZWAMESSAGE WHERE ZSTANZAID IS NOT NULL")}
    dispositions, chosen = {}, {}
    for chat in sorted({t["chat_row_id"] for t in texts}):
        sample = next(t for t in texts if t["chat_row_id"] == chat)
        if chat in mapping:
            target_pk = mapping[chat]
            chosen[chat] = target_pk if target_pk in sessions else ("missing", None)
        else:
            matches = by_jid.get(sample["jid"], []) if sample["jid"] else []
            chosen[chat] = matches[0] if len(matches) == 1 else ("ambiguous" if matches else "absent", None)
    used = [pk for pk in chosen.values() if isinstance(pk, int)]
    if len(used) != len(set(used)):
        raise MigrationError("Two source chats would land in the same target session; give an explicit one-to-one session map.")
    max_pk = max(target.execute("SELECT MAX(Z_PK) FROM ZWAMESSAGE").fetchone()[0] or 0,
                 target.execute("SELECT Z_MAX FROM Z_PRIMARYKEY WHERE Z_NAME=?", (MESSAGE_ENTITY,)).fetchone()[0] or 0)
    next_doc = (target.execute("SELECT MAX(ZDOCID) FROM ZWAMESSAGE").fetchone()[0] or 0) + 1
    inserts = []
    for chat, target_pk in sorted(chosen.items()):
        rows = sorted((t for t in texts if t["chat_row_id"] == chat), key=lambda t: (t["timestamp_ms"], t["source_row_id"]))
        if not isinstance(target_pk, int):
            reason = {"missing": "mapped_session_missing", "ambiguous": "target_session_ambiguous"}.get(target_pk[0], "target_session_absent")
            dispositions.update({t["source_row_id"]: reason for t in rows})
            continue
        earliest, low = target.execute("SELECT MIN(ZMESSAGEDATE), MIN(ZSORT) FROM ZWAMESSAGE WHERE ZCHATSESSION=?", (target_pk,)).fetchone()
        accepted = []
        for t in rows:
            date = t["timestamp_ms"] / 1000 - COCOA_EPOCH
            if t["key_id"] in stanzas:
                dispositions[t["source_row_id"]] = "already_present_in_target"
            elif not isinstance(t["text"], str) or not t["text"]:
                dispositions[t["source_row_id"]] = "text_unavailable"
            elif earliest is not None and date >= earliest:
                dispositions[t["source_row_id"]] = "not_older_than_existing_history"
            else:
                accepted.append((t, date))
        start = (low if low is not None else 1) - len(accepted)
        for offset, (t, date) in enumerate(accepted):
            max_pk += 1
            outgoing = t["direction"] == "outgoing"
            row = dict.fromkeys(MESSAGE_COLUMNS)
            row.update(NATIVE_CONSTANTS)
            row.update({"Z_PK": max_pk, "Z_ENT": entity, "ZDOCID": next_doc, "ZISFROMME": int(outgoing),
                        "ZMESSAGESTATUS": IMPORTED_STATUS, "ZSORT": start + offset, "ZCHATSESSION": target_pk,
                        "ZMESSAGEDATE": date, "ZSTANZAID": t["key_id"], "ZTEXT": t["text"],
                        "ZFROMJID": None if outgoing else sessions[target_pk], "ZTOJID": sessions[target_pk] if outgoing else None,
                        "ZPUSHNAME": outgoing_metadata if outgoing else INCOMING_METADATA})
            next_doc += 1
            inserts.append(row)
            stanzas.add(t["key_id"])
            dispositions[t["source_row_id"]] = "inserted"
    if set(dispositions) != {t["source_row_id"] for t in texts}:
        raise MigrationError("Converter planning did not account for every interpreted row.")
    return inserts, {"dispositions": dispositions, "outgoing_metadata_policy": metadata_policy,
                     "message_entity": entity, "new_z_max": max_pk}


def _digests(db, table) -> dict:
    columns = _columns(db, table)
    key = "Z_PK" if "Z_PK" in columns else ("Z_ENT" if "Z_ENT" in columns else columns[0])
    out = {}
    for row in db.execute(f"SELECT * FROM {quote(table)} ORDER BY {quote(key)}"):
        out.setdefault(row[columns.index(key)], []).append(hashlib.sha256(repr(row).encode("utf-8", "surrogateescape")).hexdigest())
    return out


def verify_candidate(baseline: Path, candidate: Path, inserts: list[dict], new_z_max: int) -> dict:
    """Independent read-only checks: everything pre-existing unchanged; only the planned rows added."""
    with _ro(baseline) as before, _ro(candidate) as after:
        if after.execute("PRAGMA integrity_check").fetchmany(2) != [("ok",)] or after.execute("PRAGMA foreign_key_check").fetchone():
            raise MigrationError("The candidate failed SQLite integrity or foreign-key checks.")
        tables = [r[0] for r in before.execute("SELECT name FROM sqlite_schema WHERE type='table' ORDER BY name")]
        if tables != [r[0] for r in after.execute("SELECT name FROM sqlite_schema WHERE type='table' ORDER BY name")]:
            raise MigrationError("The candidate's table set differs from the baseline.")
        if list(before.execute("SELECT type,name,sql FROM sqlite_schema ORDER BY type,name")) != list(after.execute("SELECT type,name,sql FROM sqlite_schema ORDER BY type,name")):
            raise MigrationError("The candidate's schema differs from the baseline.")
        for table in tables:
            if table in ("ZWAMESSAGE", "Z_PRIMARYKEY"):
                continue
            if _digests(before, table) != _digests(after, table):
                raise MigrationError("A table other than messages changed in the candidate.")
        old, new = _digests(before, "ZWAMESSAGE"), _digests(after, "ZWAMESSAGE")
        added = set(new) - set(old)
        if any(new.get(pk) != rows for pk, rows in old.items()) or added != {r["Z_PK"] for r in inserts}:
            raise MigrationError("Pre-existing messages changed, or the added messages differ from the plan.")
        for row in inserts:
            stored = after.execute(f"SELECT {','.join(MESSAGE_COLUMNS)} FROM ZWAMESSAGE WHERE Z_PK=?", (row["Z_PK"],)).fetchone()
            if stored != tuple(row[c] for c in MESSAGE_COLUMNS):
                raise MigrationError("An added message does not match its planned values.")
        pk_before = dict(before.execute("SELECT Z_NAME, Z_MAX FROM Z_PRIMARYKEY"))
        pk_after = dict(after.execute("SELECT Z_NAME, Z_MAX FROM Z_PRIMARYKEY"))
        expected = {**pk_before, MESSAGE_ENTITY: new_z_max if inserts else pk_before[MESSAGE_ENTITY]}
        if pk_after != expected or (after.execute("SELECT MAX(Z_PK) FROM ZWAMESSAGE").fetchone()[0] or 0) > pk_after[MESSAGE_ENTITY]:
            raise MigrationError("Primary-key counters are inconsistent in the candidate.")
        if after.execute("SELECT COUNT(*) FROM (SELECT ZCHATSESSION, ZSORT FROM ZWAMESSAGE GROUP BY 1,2 HAVING COUNT(*)>1)").fetchone()[0]:
            raise MigrationError("Duplicate sort positions within a chat in the candidate.")
        if after.execute("SELECT COUNT(*) FROM (SELECT ZSTANZAID FROM ZWAMESSAGE WHERE ZSTANZAID IS NOT NULL GROUP BY 1 HAVING COUNT(*)>1)").fetchone()[0] > \
                before.execute("SELECT COUNT(*) FROM (SELECT ZSTANZAID FROM ZWAMESSAGE WHERE ZSTANZAID IS NOT NULL GROUP BY 1 HAVING COUNT(*)>1)").fetchone()[0]:
            raise MigrationError("The candidate introduced duplicate stanza IDs.")
        for session in {r["ZCHATSESSION"] for r in inserts}:
            mine = sorted((r for r in inserts if r["ZCHATSESSION"] == session), key=lambda r: r["ZSORT"])
            native_low = before.execute("SELECT MIN(ZSORT), MIN(ZMESSAGEDATE) FROM ZWAMESSAGE WHERE ZCHATSESSION=?", (session,)).fetchone()
            if native_low[0] is not None and (mine[-1]["ZSORT"] >= native_low[0] or mine[-1]["ZMESSAGEDATE"] >= native_low[1]):
                raise MigrationError("Imported history is not strictly below native history.")
            if any(a["ZMESSAGEDATE"] > b["ZMESSAGEDATE"] for a, b in zip(mine, mine[1:])):
                raise MigrationError("Imported history is out of date order.")
            jid, kind, counter = after.execute("SELECT ZCONTACTJID, ZSESSIONTYPE, ZMESSAGECOUNTER FROM ZWACHATSESSION WHERE Z_PK=?", (session,)).fetchone()
            top = after.execute("SELECT MAX(ZSORT) FROM ZWAMESSAGE WHERE ZCHATSESSION=?", (session,)).fetchone()[0]
            if kind != 0 or (counter is not None and top is not None and top >= counter):
                raise MigrationError("A touched chat is not a direct session, or its counter no longer exceeds its sort positions.")
            for r in mine:
                expected = (None, jid) if r["ZISFROMME"] else (jid, None)
                if (r["ZFROMJID"], r["ZTOJID"]) != expected or r["ZMESSAGETYPE"] != 0 or not r["ZTEXT"]:
                    raise MigrationError("An added message's direction, JIDs or type are inconsistent with its chat.")
    return {"integrity_check": "ok", "unchanged_tables": len(tables) - 2, "preexisting_messages_unchanged": len(old),
            "messages_added": len(added)}


def convert(archive: Path, observations: Path, profile: Profile, target: Path, work: Path, *,
            session_map: Path | None = None, timeout_seconds: float = 120) -> tuple[Path, dict]:
    if any(target.with_name(target.name + suffix).exists() for suffix in ("-wal", "-shm", "-journal")):
        raise MigrationError("Use a standalone target store without WAL/SHM/journal sidecars.")
    mapping = _load_map(session_map)
    run = new_run(work, "convert")
    try:
        with tempfile.TemporaryDirectory(prefix="wamigrate-convert-") as private:
            scratch = Path(private)
            baseline = scratch / "baseline.sqlite"
            baseline_hash, _ = copy_private(target, baseline, 8 * 1024 ** 3)
            if baseline.read_bytes()[:16] != b"SQLite format 3\x00":
                raise MigrationError("The target is not a SQLite store.")
            interp_run, interp = interpret_archive(archive, scratch / "interp", profile, observations, timeout_seconds=timeout_seconds)
            texts = _source_texts(archive / "source.sqlite", interp_run / "interpretation.sqlite", timeout_seconds)
            with _ro(baseline) as db:
                inserts, decided = plan(texts, db, mapping)
            candidate = run / "ChatStorage.candidate.sqlite"
            shutil.copyfile(baseline, candidate)
            os.chmod(candidate, 0o600)
            out = sqlite3.connect(candidate)
            try:
                out.execute("BEGIN IMMEDIATE")
                out.executemany(f"INSERT INTO ZWAMESSAGE ({','.join(MESSAGE_COLUMNS)}) VALUES ({','.join('?' * len(MESSAGE_COLUMNS))})",
                                [tuple(r[c] for c in MESSAGE_COLUMNS) for r in inserts])
                if inserts:
                    out.execute("UPDATE Z_PRIMARYKEY SET Z_MAX=? WHERE Z_NAME=?", (decided["new_z_max"], MESSAGE_ENTITY))
                out.commit()
                # Keep the native WAL journal mode in the header, but leave a single self-contained file.
                out.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            finally:
                out.close()
            if any(candidate.with_name(candidate.name + s).exists() for s in ("-wal", "-shm", "-journal")):
                raise MigrationError("The candidate left SQLite sidecars behind.")
            checks = verify_candidate(baseline, candidate, inserts, decided["new_z_max"])
            if sha256_file(baseline) != baseline_hash or sha256_file(target) != baseline_hash:
                raise MigrationError("The target baseline changed during conversion.")
            os.chmod(candidate, 0o400)
            ledger = {"source_dispositions": {str(k): v for k, v in sorted(decided["dispositions"].items())},
                      "inserted_target_pks": [r["Z_PK"] for r in inserts]}
            fd = os.open(run / "ledger.private.json", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, "w") as file:
                json.dump(ledger, file, indent=2)
        counts = {}
        for value in decided["dispositions"].values():
            counts[value] = counts.get(value, 0) + 1
        report = {"tool": "wamigrate", "version": __version__, "report_schema": 1, "stage": "conversion_candidate",
                  "converter_profile": PROFILE_ID, "interpretation_profile": profile.profile_id,
                  "human_observations": interp["human_observations"],
                  "baseline_sha256": baseline_hash, "candidate_sha256": sha256_file(run / "ChatStorage.candidate.sqlite"),
                  "interpreted_rows": len(texts), "dispositions": dict(sorted(counts.items())),
                  "inserted_by_direction": {d: sum(1 for r in inserts if r["ZISFROMME"] == int(d == "outgoing")) for d in ("incoming", "outgoing")},
                  "target_sessions_touched": len({r["ZCHATSESSION"] for r in inserts}),
                  "outgoing_metadata_policy": decided["outgoing_metadata_policy"] if any(r["ZISFROMME"] for r in inserts) else "not_used",
                  "explicit_session_map_entries": len(mapping), **checks,
                  "session_fields_changed": False, "unverified_choices": ["ZMESSAGESTATUS=8", "ZFLAGS/ZGROUPEVENTTYPE dominant values",
                                                                            "ZPUSHNAME metadata", "NULL ZMEDIAITEM/ZMESSAGEINFO/ZSENTDATE"],
                  "chat_content_included": False, "row_identities_included": False,
                  "source_modified": False, "baseline_modified": False, "phone_data_modified": False,
                  "app_visibility_verified": False, "ready_for_restore": False}
        write_report(run / "migration-report.json", report)
        return run, report
    except BaseException as error:
        shutil.rmtree(run)
        if isinstance(error, (MigrationError, KeyboardInterrupt)):
            raise
        raise MigrationError("Conversion failed; nothing was published and inputs were unchanged.") from None
