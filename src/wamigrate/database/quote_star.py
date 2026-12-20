"""Aggregate-only observations, scoped to the native same-chat example.

No normalization rules live here. Bodies are compared inside SQLite, never
returned to Python, and identifiers are used only transiently for exact lookups.
The caller supplies the shared inspector's frozen, bounded connection.
"""
from __future__ import annotations

from collections import Counter

from ..local import MigrationError
from .inspect import quote

OBSERVER = "android-quote-star-observer-v1"
MAX_QUOTES = 100_000
MAX_MESSAGES = 2_000_000
STAR_CASE = """CASE
    WHEN typeof(starred)='integer' AND starred=0 THEN 'raw_zero_rows'
    WHEN typeof(starred)='integer' AND starred=1 THEN 'raw_one_rows'
    WHEN starred IS NULL THEN 'null_rows' ELSE 'unexpected_rows' END"""
MESSAGE = {"_id", "chat_row_id", "key_id", "from_me", "sender_jid_row_id",
           "timestamp", "message_type", "text_data"}
QUOTED = {"message_row_id", "parent_message_chat_row_id"} | (MESSAGE - {"_id"})
FIELDS = ("key_id", "chat_row_id", "from_me", "sender_jid_row_id",
          "timestamp", "message_type", "text_data")
OUTCOMES = (
    "invalid_reference_shape", "conflicting_quote_rows", "missing_reply",
    "unresolved_chat_identity", "outside_same_chat_scope", "missing_target",
    "ambiguous_target", "self_reference", "field_mismatch",
    "outside_observed_shape", "consistent_observed_shape",
)


def _integer(value, minimum=0):
    return type(value) is int and value >= minimum


def observe_quote_star(db, inspection, *, max_quotes=MAX_QUOTES, max_messages=MAX_MESSAGES, _record=None):
    for value, cap in ((max_quotes, MAX_QUOTES), (max_messages, MAX_MESSAGES)):
        if type(value) is not int or not 1 <= value <= cap:
            raise MigrationError("Quote/star observation limits must be positive bounded integers.")
    tables = {t["name"]: t for t in inspection["schema"]["tables"]}
    columns = {name: {c["name"] for c in t["columns"] if c["hidden"] == 0}
               for name, t in tables.items()}
    rows = tables.get("message", {}).get("rows", 0)
    quote_rows = tables.get("message_quoted", {}).get("rows")
    if rows > max_messages or (quote_rows is not None and quote_rows > max_quotes):
        raise MigrationError("Quote/star observation exceeds its row limit; no partial report was published.")
    result = {"observer": OBSERVER, "report_schema": 1, "star_state": {"available": False},
              "quotes": {"available": False, "reason": "schema_unavailable"},
              "numeric_meanings_globally_verified": False, "self_identity_verified": False,
              "normalization_rules_changed": False, "ready_for_conversion": False,
              "ready_for_restore": False}
    if "starred" in columns.get("message", set()):
        counts = dict(db.execute(f"SELECT {STAR_CASE},COUNT(*) FROM message GROUP BY 1"))
        result["star_state"] = {"available": True, "message_rows": rows,
                                **{k: counts.get(k, 0) for k in
                                   ("raw_zero_rows", "raw_one_rows", "null_rows", "unexpected_rows")}}
    required = {"message": MESSAGE, "message_quoted": QUOTED,
                "chat": {"_id", "jid_row_id"}, "jid": {"_id", "server"}}
    if any(not fields <= columns.get(name, set()) for name, fields in required.items()):
        return result
    # Do not silently pick a child, chat or identity from a duplicate identifier.
    for name in ("message", "chat", "jid"):
        keys = [c for c in tables[name]["columns"] if c["primary_key_position"]]
        if len(keys) != 1 or keys[0]["name"] != "_id" or keys[0]["affinity"] != "INTEGER":
            result["quotes"]["reason"] = "unique_integer_primary_keys_required"
            return result
    outcomes, mismatches = Counter(), Counter()
    namespaces = Counter()
    zero_identity_exists = bool(db.execute("SELECT EXISTS(SELECT 1 FROM jid WHERE _id=0)").fetchone()[0])
    target_sql = """SELECT _id FROM message WHERE typeof(key_id)='text'
        AND key_id COLLATE BINARY=? COLLATE BINARY
        AND typeof(from_me)='integer' AND from_me=?
        AND typeof(chat_row_id)='integer' AND chat_row_id=? ORDER BY _id LIMIT 2"""
    comparisons = ",".join(
        f"(typeof(q.{quote(f)})=typeof(t.{quote(f)}) AND "
        f"q.{quote(f)} COLLATE BINARY IS t.{quote(f)} COLLATE BINARY)" for f in FIELDS)
    compare_sql = f"""SELECT {comparisons} FROM message_quoted q JOIN message t ON t._id=?
        WHERE q.message_row_id=?"""
    message_sql = """SELECT chat_row_id,from_me,sender_jid_row_id,message_type,
        (typeof(text_data)='text' AND length(CAST(text_data AS BLOB))>0),
        (typeof(timestamp)='integer' AND timestamp>0)
        FROM message WHERE typeof(_id)='integer' AND _id=?"""
    # Keys are bounded before crossing the SQL/Python boundary; no body is selected.
    cursor = db.execute("""SELECT message_row_id,chat_row_id,parent_message_chat_row_id,
        from_me,sender_jid_row_id,timestamp,message_type,
        CASE WHEN typeof(key_id)='text' AND length(CAST(key_id AS BLOB)) BETWEEN 1 AND 4096
                  AND instr(key_id,char(0))=0 THEN key_id END AS _wamigrate_key_projection
        FROM message_quoted ORDER BY message_row_id COLLATE BINARY,chat_row_id COLLATE BINARY,
        parent_message_chat_row_id COLLATE BINARY,from_me COLLATE BINARY,
        sender_jid_row_id COLLATE BINARY,timestamp COLLATE BINARY,message_type COLLATE BINARY,
        _wamigrate_key_projection COLLATE BINARY""")
    for ordinal, (child, chat, parent_chat, direction, sender, timestamp, code, key) in enumerate(cursor, 1):
        event = {"ordinal": ordinal, "references": {
            "message_row_id": child, "chat_row_id": chat, "parent_message_chat_row_id": parent_chat,
            "from_me": direction, "sender_jid_row_id": sender, "timestamp": timestamp,
            "message_type": code, "key_projection": key},
            "candidate_ids": [], "namespace": None, "field_mismatches": []}

        def record(outcome):
            outcomes[outcome] += 1
            if _record is not None:
                _record({**event, "outcome": outcome})
        if (not all(_integer(v, 1) for v in (child, chat, parent_chat)) or
                not _integer(direction) or direction not in (0, 1) or key is None):
            record("invalid_reference_shape")
            continue
        duplicates = db.execute(
            "SELECT 1 FROM message_quoted WHERE message_row_id=? LIMIT 2", (child,)).fetchall()
        if len(duplicates) != 1:
            record("conflicting_quote_rows")
            continue
        reply = db.execute(message_sql, (child,)).fetchone()
        if reply is None:
            record("missing_reply")
            continue
        context = db.execute("""SELECT CASE j.server COLLATE BINARY
            WHEN 'lid' THEN 'lid' WHEN 's.whatsapp.net' THEN 's.whatsapp.net'
            WHEN 'g.us' THEN 'g.us' ELSE 'other' END
            FROM chat c JOIN jid j ON j._id=c.jid_row_id
            WHERE typeof(c._id)='integer' AND c._id=? AND typeof(c.jid_row_id)='integer'
            AND typeof(j._id)='integer'""", (reply[0],)).fetchone()
        if context is None:
            record("unresolved_chat_identity")
            continue
        # Export only a fixed namespace bucket, never an unexpected source value.
        namespace = context[0] if context[0] in ("lid", "s.whatsapp.net", "g.us") else "other"
        namespaces[namespace] += 1
        event["namespace"] = namespace
        if not _integer(reply[0], 1) or chat != parent_chat or chat != reply[0]:
            record("outside_same_chat_scope")
            continue
        candidates = db.execute(target_sql, (key, direction, parent_chat)).fetchall()
        event["candidate_ids"] = [row[0] for row in candidates]
        if not candidates:
            record("missing_target")
            continue
        if len(candidates) != 1:
            record("ambiguous_target")
            continue
        target_id = candidates[0][0]
        if target_id == child:
            record("self_reference")
            continue
        target = db.execute(message_sql, (target_id,)).fetchone()
        if target is None or not _integer(target_id, 1):
            record("invalid_reference_shape")
            continue
        equal = db.execute(compare_sql, (target_id, child)).fetchone()
        failed = [f for f, same in zip(FIELDS, equal) if same != 1]
        if failed:
            event["field_mismatches"] = failed
            mismatches.update(failed)
            record("field_mismatch")
            continue
        # Only the raw outgoing/zero-sender/type-0 LID example was observed.
        def observed_shape(row):
            return all(type(v) is int for v in row[:4]) and row[1:4] == (1, 0, 0) and row[4] == 1 and row[5] == 1
        if (namespace != "lid" or zero_identity_exists or not observed_shape(reply) or not observed_shape(target) or
                not _integer(timestamp, 1) or not _integer(sender) or not _integer(code)):
            record("outside_observed_shape")
            continue
        record("consistent_observed_shape")
    if sum(outcomes.values()) != quote_rows:
        raise MigrationError("Quote observation counts do not reconcile; no partial report was published.")
    result["quotes"] = {"available": True, "rows": quote_rows,
                        "outcomes": {k: outcomes[k] for k in OUTCOMES},
                        "field_mismatches": {k: mismatches[k] for k in FIELDS},
                        "context_rows": {k: namespaces[k] for k in ("lid", "s.whatsapp.net", "g.us", "other")},
                        "counts_reconciled": sum(outcomes.values()) == quote_rows,
                        "semantics_verified": False}
    return result
