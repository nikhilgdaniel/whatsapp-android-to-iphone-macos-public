"""Conservative normalization planning, with no canonical/archive or target writes."""
from __future__ import annotations

from pathlib import Path
import sqlite3

from .inspect import inspect_database
from ..local import MigrationError

REQUIRED = {
    "message": {"_id", "chat_row_id", "sender_jid_row_id", "from_me", "key_id", "timestamp", "message_type"},
    "chat": {"_id", "jid_row_id"},
    "jid": {"_id", "server"},
}


def _queries(inspection: dict):
    tables = {t["name"]: {c["name"] for c in t["columns"] if c["hidden"] == 0}
              for t in inspection["schema"]["tables"]}
    if any(not columns <= tables.get(table, set()) for table, columns in REQUIRED.items()):
        raise MigrationError("This schema lacks required normalization-planning fields; no plan was published.")
    jid_map_available = {"lid_row_id", "jid_row_id"} <= tables.get("jid_map", set())
    membership_available = {"group_jid_row_id", "user_jid_row_id"} <= tables.get("group_participant_user", set())

    def session_domain(domain: str) -> str:
        # All arguments are static engine-owned domains, never user input.
        return f"EXISTS(SELECT 1 FROM chat c JOIN jid j ON j._id=c.jid_row_id WHERE c._id=m.chat_row_id AND j.server='{domain}')"

    chat_ref = "(SELECT c.jid_row_id FROM chat c WHERE c._id=m.chat_row_id LIMIT 1)"

    def mapping_unresolved(reference: str) -> str:
        if not jid_map_available:
            return "1"
        # Alias evidence must be unique in both directions. Preserve unresolved
        # LIDs rather than collapsing them into guessed phone-number identities.
        return f'''(
            (SELECT COUNT(*) FROM jid_map x WHERE x.lid_row_id={reference}) != 1
            OR (SELECT COUNT(*) FROM jid_map x JOIN jid p ON p._id=x.jid_row_id
                WHERE x.lid_row_id={reference} AND p.server='s.whatsapp.net') != 1
            OR EXISTS(SELECT 1 FROM jid_map x WHERE x.lid_row_id={reference}
                AND (SELECT COUNT(*) FROM jid_map y WHERE y.jid_row_id=x.jid_row_id) != 1)
        )'''

    group = session_domain("g.us")
    phone, lid = session_domain("s.whatsapp.net"), session_domain("lid")
    sender_lid = "EXISTS(SELECT 1 FROM jid j WHERE j._id=m.sender_jid_row_id AND j.server='lid')"
    sender_count = "(SELECT COUNT(*) FROM jid j WHERE j._id=m.sender_jid_row_id)"
    flags = {
        "sentinel_shape_candidate": "typeof(m.chat_row_id)='integer' AND m.chat_row_id<0 AND m.message_type IS NULL AND m.timestamp IS NULL",
        "chat_reference_not_unique_or_missing": "(SELECT COUNT(*) FROM chat c WHERE c._id=m.chat_row_id)!=1",
        "session_identity_not_unique_or_missing": "(SELECT COUNT(*) FROM chat c JOIN jid j ON j._id=c.jid_row_id WHERE c._id=m.chat_row_id)!=1",
        "message_row_identity_not_unique": "m._id IS NULL OR (SELECT COUNT(*) FROM message x WHERE x._id=m._id)!=1",
        "message_row_identity_not_integer": "typeof(m._id)!='integer'",
        "chat_reference_not_integer": "typeof(m.chat_row_id)!='integer'",
        "session_reference_not_integer": "EXISTS(SELECT 1 FROM chat c WHERE c._id=m.chat_row_id AND typeof(c.jid_row_id)!='integer')",
        "sender_reference_not_integer": "m.sender_jid_row_id IS NOT NULL AND typeof(m.sender_jid_row_id)!='integer'",
        "direction_code_invalid": "typeof(m.from_me)!='integer' OR m.from_me NOT IN (0,1)",
        "timestamp_not_integer": "typeof(m.timestamp)!='integer'",
        "message_type_not_integer": "typeof(m.message_type)!='integer'",
        "key_missing_empty_or_not_text": "typeof(m.key_id)!='text' OR m.key_id=''",
        "candidate_message_key_collision": "(SELECT COUNT(*) FROM message x WHERE x.chat_row_id=m.chat_row_id AND x.from_me=m.from_me AND x.key_id=m.key_id)>1",
        "session_lid_alias_unresolved": f"({lid}) AND {mapping_unresolved(chat_ref)}",
        "sender_lid_alias_unresolved": f"({sender_lid}) AND {mapping_unresolved('m.sender_jid_row_id')}",
        "sender_reference_not_unique_or_missing": f"m.sender_jid_row_id IS NOT NULL AND m.sender_jid_row_id<>0 AND {sender_count}!=1",
        "group_sender_rule_unresolved": f"m.from_me=0 AND ({group}) AND (m.sender_jid_row_id IS NULL OR m.sender_jid_row_id=0 OR {sender_count}!=1)",
        "peer_sender_rule_unverified": f"m.from_me=0 AND NOT ({group}) AND (m.sender_jid_row_id IS NULL OR m.sender_jid_row_id=0)",
        "self_identity_unverified": "m.from_me=1",
        "session_namespace_unsupported": f"NOT (({phone}) OR ({lid}) OR ({group}))",
        "message_type_semantics_unverified": "typeof(m.message_type)='integer'",
    }
    structural_reasons = [name for name in flags if name not in {
        "sentinel_shape_candidate", "session_namespace_unsupported", "message_type_semantics_unverified"}]
    # Columns consist of fixed flag names, never identity/key/body values.
    definitions = ",".join(f"COALESCE(({sql}),0) AS {name}" for name, sql in flags.items())
    cte = f"WITH flags AS (SELECT m._id AS source_row_id,{definitions} FROM message m) "
    structural = " OR ".join(structural_reasons)
    disposition = f"CASE WHEN sentinel_shape_candidate THEN 'sentinel_candidate' WHEN {structural} THEN 'unresolved' ELSE 'unsupported' END"
    return flags, cte, disposition, group, sender_count, jid_map_available, membership_available


def disposition_rows(connection: sqlite3.Connection, inspection: dict):
    """Private archive ledger; no row identities cross the public report boundary."""
    flags, cte, disposition, *_ = _queries(inspection)
    names = list(flags)
    sql = cte + f"SELECT source_row_id,{disposition}," + ",".join(names) + " FROM flags ORDER BY source_row_id"
    for row in connection.execute(sql):
        reasons = [name for name, present in zip(names, row[2:]) if present]
        if row[1] == "sentinel_candidate":
            reasons = ["sentinel_shape_candidate"]
        yield row[0], row[1], reasons


def _plan(connection: sqlite3.Connection, inspection: dict) -> dict:
    flags, cte, disposition, group, sender_count, jid_map_available, membership_available = _queries(inspection)
    buckets = dict(connection.execute(cte + f"SELECT {disposition},COUNT(*) FROM flags GROUP BY 1").fetchall())
    dispositions = {key: buckets.get(key, 0) for key in ("supported", "unsupported", "unresolved", "sentinel_candidate")}
    sums = connection.execute(cte + "SELECT " + ",".join(
        f"COALESCE(SUM(CASE WHEN NOT sentinel_shape_candidate THEN {name} ELSE 0 END),0)" for name in flags if name != "sentinel_shape_candidate"
    ) + " FROM flags").fetchone()
    reasons = dict(zip((n for n in flags if n != "sentinel_shape_candidate"), sums))
    raw = inspection["messages"]["rows"]
    accounted = sum(dispositions.values())
    if raw != accounted:
        raise MigrationError("Normalization planning did not reconcile all source rows; no plan was published.")
    # Historical senders do not have to be in the current roster. This diagnostic
    # is deliberately excluded from blocking reasons and disposition decisions.
    historical_roster_gap = None
    if membership_available:
        historical_roster_gap = connection.execute(f'''SELECT COUNT(*) FROM message m
            WHERE m.from_me=0 AND ({group}) AND {sender_count}=1
            AND NOT EXISTS(SELECT 1 FROM group_participant_user p JOIN chat c ON c.jid_row_id=p.group_jid_row_id
                WHERE c._id=m.chat_row_id AND p.user_jid_row_id=m.sender_jid_row_id)''').fetchone()[0]
    return {
        "plan_version": 1, "structural_profile": "android-relational-candidate-v1",
        "raw_message_rows": raw, "accounted_message_rows": accounted, "counts_reconciled": raw == accounted,
        "dispositions": dispositions, "overlapping_reason_counts_non_sentinel": reasons,
        "group_incoming_sender_absent_current_roster_rows": historical_roster_gap,
        "alias_evidence_available": jid_map_available, "current_roster_evidence_available": membership_available,
        "self_identity_verified": False, "message_type_semantics_verified": False,
        "canonical_archive_created": False,
        "rules": [
            "Every raw row has exactly one primary disposition; reason counts overlap and exclude sentinel candidates.",
            "Sentinel candidates are preserved for investigation, not discarded or confirmed as metadata.",
            "Zero sender references require a validated peer/group/self rule; no sender is invented.",
            "Alias links retain full source namespace/device provenance; no identities are merged in this dry run.",
            "Missing current-roster membership does not invalidate a historical sender.",
            "No message types are verified; supported is zero until a separately tested semantic profile exists.",
        ],
    }


def plan_normalization(path: Path, *, timeout_seconds: float = 60, max_input_bytes: int = 4 * 1024 ** 3) -> dict:
    inspected = inspect_database(path, timeout_seconds=timeout_seconds, max_input_bytes=max_input_bytes, _analyze=_plan)
    return {"tool": inspected["tool"], "version": inspected["version"], "report_schema": 1,
            "phase": 3, "stage": "normalization_plan", "dry_run": True,
            "input_sha256": inspected["input_sha256"], "input_bytes": inspected["input_bytes"],
            "schema_fingerprint_sha256": inspected["schema"]["fingerprint_sha256"],
            "integrity_check": inspected["integrity_check"], "foreign_key_violations": inspected["foreign_key_violations"],
            **inspected["analysis"], "warnings": inspected["warnings"],
            "chat_content_included": False, "row_identities_included": False,
            "source_modified": False, "phone_data_modified": False,
            "ready_for_archive": False, "ready_for_normalization": False, "ready_for_restore": False}
