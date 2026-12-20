"""Source-bound structural evidence and opt-in local Terminal observations."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys

from .. import __version__
from ..doctor import write_report
from ..local import MigrationError, new_run, open_regular, publish_without_overwrite, sha256_file
from .archive import payload
from .inspect import inspect_database, quote
from .normalization import REQUIRED
from .quote_star import observe_quote_star

EXCLUDED_COMPANIONS = (
    "message_system", "message_media", "message_template", "message_location", "message_vcard",
    "message_poll", "message_question", "message_quoted", "message_revoked", "message_view_once_media",
    "message_event", "message_event_invite", "message_order", "message_invoice", "message_payment", "message_call_log",
)
FIELDS = ("_id", "chat_row_id", "sender_jid_row_id", "from_me", "timestamp", "message_type", "text_data")
OBSERVATION_KEYS = {"source_row_id", "row_sha256", "raw_type_code", "raw_from_me_code", "observed_kind", "observed_direction"}
ROOT_KEYS = {"tool", "evidence_schema", "method", "input_sha256", "schema_fingerprint_sha256", "observations"}
# Schema 2: the same human observations, re-bound to a later snapshot after proving the observed
# rows and their chat, identity and companion records are identical. Provenance is mandatory.
REBOUND_METHOD = "human_offline_ui_match_rebound_unchanged_rows"
DERIVED_KEYS = {"input_sha256", "schema_fingerprint_sha256", "observations_sha256", "method", "rows_rechecked"}
RESPONSES = {"s": ("plain_text", "outgoing"), "r": ("plain_text", "incoming"),
             "n": ("not_plain_text", "unknown"), "k": ("not_found", "unknown")}


def _profile(inspection):
    tables = {t["name"]: {c["name"] for c in t["columns"] if c["hidden"] == 0}
              for t in inspection["schema"]["tables"]}
    if any(not cols <= tables.get(name, set()) for name, cols in REQUIRED.items()) or "text_data" not in tables.get("message", set()):
        raise MigrationError("The source schema lacks required semantic-evidence fields.")
    return tables


def _eligibility(tables):
    conditions = ["m.message_type=0", "typeof(m.message_type)='integer'", "typeof(m.text_data)='text'", "length(m.text_data) BETWEEN 1 AND 1000",
                  "typeof(m.timestamp)='integer'", "typeof(m._id)='integer'", "m.from_me IN (0,1)",
                  "typeof(m.from_me)='integer'", "typeof(m.sender_jid_row_id)='integer'", "m.sender_jid_row_id=0",
                  "typeof(m.chat_row_id)='integer'", "NOT EXISTS(SELECT 1 FROM jid z WHERE z._id=m.sender_jid_row_id)",
                  "(SELECT COUNT(*) FROM message x WHERE x._id=m._id)=1",
                  "(SELECT COUNT(*) FROM chat c JOIN jid j ON j._id=c.jid_row_id WHERE c._id=m.chat_row_id)=1",
                  "EXISTS(SELECT 1 FROM chat c JOIN jid j ON j._id=c.jid_row_id WHERE c._id=m.chat_row_id AND j.server IN ('lid','s.whatsapp.net'))",
                  # Do not ask a person to distinguish identical text/time samples from different chats.
                  "(SELECT COUNT(*) FROM message x WHERE x.text_data=m.text_data AND typeof(x.timestamp)='integer' AND x.timestamp/60000=m.timestamp/60000)=1"]
    for table in EXCLUDED_COMPANIONS:
        if table in tables:
            if "message_row_id" not in tables[table]:
                raise MigrationError("A source companion layout is unsupported for plain-text review.")
            conditions.append(f"NOT EXISTS(SELECT 1 FROM {quote(table)} x WHERE x.message_row_id=m._id)")
    return " AND ".join(conditions)


def _fingerprint(row):
    return hashlib.sha256(payload(dict(zip(FIELDS, row))).encode()).hexdigest()


def _shape_audit(db, inspection):
    tables = _profile(inspection)
    eligible = _eligibility(tables)
    code = "CASE WHEN typeof(m.message_type)='integer' AND m.message_type BETWEEN -2147483648 AND 2147483647 THEN m.message_type END"
    direction = "CASE WHEN typeof(m.from_me)='integer' AND m.from_me IN (0,1) THEN m.from_me END"
    sender = "CASE WHEN m.sender_jid_row_id IS NULL THEN 'null' WHEN typeof(m.sender_jid_row_id)!='integer' THEN 'noninteger' WHEN m.sender_jid_row_id=0 THEN 'zero' WHEN (SELECT COUNT(*) FROM jid j WHERE j._id=m.sender_jid_row_id)=1 THEN 'explicit_unique' ELSE 'missing_or_ambiguous' END"
    cross = db.execute(f"SELECT {code},{direction},{sender},COUNT(*) FROM message m GROUP BY 1,2,3 ORDER BY 1,2,3 LIMIT 1001").fetchall()
    if len(cross) > 1000:
        raise MigrationError("Semantic cross-counts exceed the report limit.")
    candidates = dict(db.execute(f"SELECT m.from_me,COUNT(*) FROM message m WHERE {eligible} GROUP BY m.from_me"))
    family = []
    for bucket in inspection["messages"]["type_codes"]["codes"]:
        number = bucket["code"]
        item = {"code": number, "rows": bucket["rows"], "companion_rows": {}}
        for table in ("message_system", "message_call_log", "message_template", "message_media"):
            if "message_row_id" in tables.get(table, set()):
                item["companion_rows"][table] = db.execute(
                    f"SELECT COUNT(*) FROM message m WHERE m.message_type=? AND EXISTS(SELECT 1 FROM {quote(table)} c WHERE c.message_row_id=m._id)", (number,)).fetchone()[0]
            else:
                item["companion_rows"][table] = None
        family.append(item)
    outgoing_system = None
    if "message_row_id" in tables.get("message_system", set()):
        outgoing_system = db.execute("SELECT COUNT(*) FROM message m WHERE m.from_me=1 AND EXISTS(SELECT 1 FROM message_system s WHERE s.message_row_id=m._id)").fetchone()[0]
    alias_available = {"lid_row_id", "jid_row_id"} <= tables.get("jid_map", set())
    alias_case = "WHEN EXISTS(SELECT 1 FROM jid_map x WHERE (x.lid_row_id=m.sender_jid_row_id AND x.jid_row_id=c.jid_row_id) OR (x.jid_row_id=m.sender_jid_row_id AND x.lid_row_id=c.jid_row_id)) THEN 'direct_alias_evidence'" if alias_available else ""
    peer_relations = dict(db.execute(f'''SELECT CASE WHEN m.sender_jid_row_id=c.jid_row_id THEN 'exact_source_peer'
        {alias_case} ELSE 'different_or_unresolved' END,COUNT(*) FROM message m JOIN chat c ON c._id=m.chat_row_id
        WHERE m.from_me=0 AND typeof(m.sender_jid_row_id)='integer' AND m.sender_jid_row_id<>0
        AND (SELECT COUNT(*) FROM jid j WHERE j._id=m.sender_jid_row_id)=1
        AND (SELECT COUNT(*) FROM chat x WHERE x._id=m.chat_row_id)=1
        AND (SELECT COUNT(*) FROM jid j WHERE j._id=c.jid_row_id)=1
        AND EXISTS(SELECT 1 FROM jid j WHERE j._id=c.jid_row_id AND j.server IN ('lid','s.whatsapp.net'))
        GROUP BY 1'''))
    return {"raw_message_rows": inspection["messages"]["rows"], "type_code_shapes": family,
            "cross_counts": [{"code": r[0], "from_me_code": r[1], "sender_shape": r[2], "rows": r[3]} for r in cross],
            "plain_text_zero_sender_review_candidates": {"from_me_0": candidates.get(0, 0), "from_me_1": candidates.get(1, 0)},
            "outgoing_flag_rows_with_system_companion": outgoing_system,
            "explicit_incoming_direct_sender_relations": peer_relations, "alias_relation_evidence_available": alias_available,
            "group_message_rows": inspection["groups"].get("group_message_rows"),
            "numeric_meanings_globally_verified": False}


def _load_evidence(path):
    try:
        with open_regular(path) as file:
            info = os.fstat(file.fileno())
            if info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_nlink != 1:
                raise MigrationError("Use an owned private observation file without hard links.")
            value = file.read(65537)
        if len(value) > 65536:
            raise MigrationError("Observation file exceeds its size limit.")
        result = json.loads(value)
        _check_evidence_format(result)
        return result
    except (OSError, ValueError, TypeError, RecursionError):
        raise MigrationError("Observation file is invalid or unreadable; no raw contents were logged.") from None


def _check_evidence_format(evidence):
    if not isinstance(evidence, dict) or type(evidence.get("evidence_schema")) is not int:
        raise MigrationError("Unsupported observation evidence format.")
    direct = evidence["evidence_schema"] == 1 and set(evidence) == ROOT_KEYS and evidence.get("method") == "human_offline_ui_match"
    rebound = evidence["evidence_schema"] == 2 and set(evidence) == ROOT_KEYS | {"derived_from"} and evidence.get("method") == REBOUND_METHOD
    if not (direct or rebound) or evidence["tool"] != "wamigrate":
        raise MigrationError("Unsupported observation evidence format.")
    hexes = [evidence["input_sha256"], evidence["schema_fingerprint_sha256"]]
    if rebound:
        origin = evidence["derived_from"]
        if (not isinstance(origin, dict) or set(origin) != DERIVED_KEYS or origin["method"] != "human_offline_ui_match"
                or type(origin["rows_rechecked"]) is not int or origin["rows_rechecked"] != len(evidence["observations"] or [])
                or origin["schema_fingerprint_sha256"] != evidence["schema_fingerprint_sha256"]
                or origin["input_sha256"] == evidence["input_sha256"]):
            raise MigrationError("Invalid rebound observation provenance.")
        hexes += [origin["input_sha256"], origin["schema_fingerprint_sha256"], origin["observations_sha256"]]
    if not all(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) for value in hexes):
        raise MigrationError("Invalid observation source binding.")
    observations = evidence["observations"]
    if not isinstance(observations, list) or not 1 <= len(observations) <= 2:
        raise MigrationError("The text review supports one or two observations per file.")
    ids = set()
    for item in observations:
        if not isinstance(item, dict) or set(item) != OBSERVATION_KEYS:
            raise MigrationError("Invalid observation fields.")
        ident = item["source_row_id"]
        if type(ident) is not int or not -(2**63) <= ident < 2**63 or ident in ids:
            raise MigrationError("Invalid or duplicate observation sample.")
        ids.add(ident)
        if type(item["raw_type_code"]) is not int or item["raw_type_code"] != 0 or type(item["raw_from_me_code"]) is not int or item["raw_from_me_code"] not in (0, 1):
            raise MigrationError("Observation codes are outside the review profile.")
        if (item["observed_kind"], item["observed_direction"]) not in RESPONSES.values():
            raise MigrationError("Invalid human observation response.")
        if not isinstance(item["row_sha256"], str) or not re.fullmatch("[0-9a-f]{64}", item["row_sha256"]):
            raise MigrationError("Invalid observation sample fingerprint.")


def _replay_evidence(db, inspection, evidence):
    eligible = _eligibility(_profile(inspection))
    counts = {"samples": 0, "plain_text_matches": 0, "direction_matches": 0, "direction_conflicts": 0,
              "not_plain_text": 0, "not_found": 0, "incoming_zero_sender_matches": 0, "outgoing_zero_sender_matches": 0}
    for item in evidence["observations"]:
        row = db.execute(f"SELECT {','.join('m.' + quote(f) for f in FIELDS)} FROM message m WHERE m._id=? AND {eligible}", (item["source_row_id"],)).fetchone()
        if row is None or _fingerprint(row) != item["row_sha256"] or row[3] != item["raw_from_me_code"]:
            raise MigrationError("An observation no longer matches its eligible source sample.")
        counts["samples"] += 1
        kind, observed = item["observed_kind"], item["observed_direction"]
        if kind != "plain_text":
            counts[kind] += 1
            continue
        counts["plain_text_matches"] += 1
        if observed != ("outgoing" if row[3] else "incoming"):
            counts["direction_conflicts"] += 1
        else:
            counts["direction_matches"] += 1
            counts[("outgoing" if row[3] else "incoming") + "_zero_sender_matches"] += 1
    corroborated = bool(counts["incoming_zero_sender_matches"] and counts["outgoing_zero_sender_matches"] and not counts["direction_conflicts"] and not counts["not_plain_text"])
    return {**counts, "status": "contradicted" if counts["direction_conflicts"] or counts["not_plain_text"] else ("corroborated_on_this_snapshot" if corroborated else "partial"),
            "type_0_plain_direct_text_corroborated": corroborated,
            "derivation": "direct" if evidence["evidence_schema"] == 1 else "rebound_unchanged_rows",
            "evidence_level": "human_reported_matching_text_and_time; not independent app instrumentation"}


def audit_semantics(path: Path, evidence_path: Path | None = None, *, timeout_seconds: float = 60, max_input_bytes: int = 4 * 1024 ** 3) -> dict:
    evidence = _load_evidence(evidence_path) if evidence_path is not None else None
    def analyze(db, inspection):
        shape = _shape_audit(db, inspection)
        shape["quote_star"] = observe_quote_star(db, inspection)
        shape["human_observations"] = _replay_evidence(db, inspection, evidence) if evidence else {"status": "not_provided"}
        return shape
    result = inspect_database(path, timeout_seconds=timeout_seconds, max_input_bytes=max_input_bytes, _analyze=analyze)
    fingerprint = result["schema"]["fingerprint_sha256"]
    if evidence and (evidence["input_sha256"] != result["input_sha256"] or evidence["schema_fingerprint_sha256"] != fingerprint):
        raise MigrationError("Observations belong to a different source snapshot or schema; no report was published.")
    return {"tool": "wamigrate", "version": __version__, "report_schema": 2, "stage": "semantic_evidence",
            "input_sha256": result["input_sha256"], "schema_fingerprint_sha256": fingerprint,
            "integrity_check": result["integrity_check"], **result["analysis"],
            "self_identity_verified": False, "group_semantics_verified": False,
            "normalization_rules_changed": False, "source_modified": False, "phone_data_modified": False,
            "chat_content_included": False, "row_identities_included": False,
            "ready_for_conversion": False, "ready_for_restore": False}


def _interactive_terminal():
    return sys.stdin.isatty() and sys.stdout.isatty()


def _terminal_body(value):
    # Escape terminal controls, bidi controls and line breaks; never execute data.
    return "".join(char if char.isprintable() else f"\\u{ord(char):04x}" for char in value)


def interactive_text_review(path: Path, work: Path, *, timeout_seconds: float = 60,
                            max_input_bytes: int = 4 * 1024 ** 3, reader=None, writer=None):
    if not _interactive_terminal():
        raise MigrationError("Run review-text yourself in a local interactive Terminal; redirected/automated content display is disabled.")
    reader, writer = reader or input, writer or print
    samples = []
    def collect(db, inspection):
        eligible = _eligibility(_profile(inspection))
        for direction in (0, 1):
            row = db.execute(f"SELECT {','.join('m.' + quote(f) for f in FIELDS)} FROM message m WHERE m.from_me=? AND {eligible} ORDER BY m.timestamp DESC,m._id DESC LIMIT 1", (direction,)).fetchone()
            if row is not None:
                samples.append(row)
        return {"sample_count": len(samples)}  # Never return bodies in the inspection report.
    inspected = inspect_database(path, timeout_seconds=timeout_seconds, max_input_bytes=max_input_bytes, _analyze=collect)
    if not samples:
        raise MigrationError("No unambiguous short plain-text candidates are available for this review profile.")
    writer("LOCAL PRIVATE REVIEW — keep the phone offline. Message text is shown only in this Terminal.")
    writer("Find the matching text AND date/time in a one-to-one chat on the phone. No names/numbers need to be shared.")
    writer("Expected direction/type codes are hidden to reduce confirmation bias. Choose k if unsure.")
    observations = []
    for index, row in enumerate(sorted(samples, key=_fingerprint), 1):
        writer(f"Sample {index}/{len(samples)}")
        try:
            stamp = datetime.fromtimestamp(row[4] / 1000, timezone.utc)
            writer("Candidate time if Unix milliseconds: " + stamp.astimezone().isoformat(timespec="minutes") + " (Mac local), " + stamp.isoformat(timespec="minutes") + " (UTC)")
        except (ValueError, OSError, OverflowError):
            writer("Timestamp cannot be rendered; skip if the match is uncertain.")
        writer("TEXT: " + _terminal_body(row[6]))
        writer("s = matching plain text sent by you; r = matching plain text received; n = matching item is not plain text; k = cannot confidently match; q = cancel")
        response = None
        for _ in range(5):
            try:
                answer = reader("Observation [s/r/n/k/q]: ").strip().lower()
            except EOFError:
                raise MigrationError("Review input ended; no observations were saved.") from None
            if answer == "q":
                raise KeyboardInterrupt
            if answer in RESPONSES:
                response = RESPONSES[answer]
                break
            writer("Enter s, r, n, k or q.")
        if response is None:
            raise MigrationError("Review response limit reached; no observations were saved.")
        observations.append({"source_row_id": row[0], "row_sha256": _fingerprint(row), "raw_type_code": row[5],
                             "raw_from_me_code": row[3], "observed_kind": response[0], "observed_direction": response[1]})
    if sha256_file(path) != inspected["input_sha256"]:
        raise MigrationError("The source changed during human review; no observations were saved.")
    evidence = {"tool": "wamigrate", "evidence_schema": 1, "method": "human_offline_ui_match",
                "input_sha256": inspected["input_sha256"], "schema_fingerprint_sha256": inspected["schema"]["fingerprint_sha256"],
                "observations": observations}
    _check_evidence_format(evidence)
    run = new_run(work, "text-review")
    try:
        temporary = run / ".observations.part"
        fd = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "w") as file:
            json.dump(evidence, file, indent=2)
            file.flush()
            os.fsync(file.fileno())
        publish_without_overwrite(temporary, run / "observations.json")
        report = audit_semantics(path, run / "observations.json", timeout_seconds=timeout_seconds, max_input_bytes=max_input_bytes)
        write_report(run / "migration-report.json", report)
        return run, report
    except BaseException:
        shutil.rmtree(run)
        raise
