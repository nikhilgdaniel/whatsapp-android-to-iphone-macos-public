"""Versioned source interpretation over a verified archive v1; archive files are never rewritten."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from itertools import zip_longest
import json
import math
import os
from pathlib import Path
import shutil
import sqlite3
import time

from .. import __version__
from ..doctor import write_report
from ..local import MigrationError, new_run, sha256_file
from .archive import Projection, verify_archive
from .inspect import inspect_database, quote
from .normalization import REQUIRED, disposition_rows
from .semantics import _load_evidence, audit_semantics

SCHEMA_VERSION = 1
APPLICATION_ID = 0x57414D49
DIRECT_SERVERS = ("s.whatsapp.net", "lid")
# Archive v1 reasons that make a row structurally unsafe to interpret at all. The
# remaining v1 reasons (self/peer/type/namespace/alias) are what this layer decides.
STRUCTURAL = frozenset({
    "chat_reference_not_unique_or_missing", "session_identity_not_unique_or_missing",
    "message_row_identity_not_unique", "message_row_identity_not_integer", "chat_reference_not_integer",
    "session_reference_not_integer", "sender_reference_not_integer", "direction_code_invalid",
    "timestamp_not_integer", "message_type_not_integer", "key_missing_empty_or_not_text",
    "candidate_message_key_collision", "sender_reference_not_unique_or_missing",
})
SCHEMA = """
CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE interpretation (
    message_id TEXT PRIMARY KEY, source_row_id INTEGER NOT NULL UNIQUE,
    archive_disposition TEXT NOT NULL,
    category TEXT NOT NULL CHECK(category IN ('text','system','call_log','structured_or_unreviewed','unknown','unclassified','sentinel_candidate')),
    session_kind TEXT NOT NULL CHECK(session_kind IN ('direct','group','other','unresolved')),
    raw_from_me INTEGER,
    direction TEXT NOT NULL CHECK(direction IN ('incoming','outgoing','not_interpreted')),
    sender_resolution TEXT NOT NULL CHECK(sender_resolution IN ('account_owner_role','explicit_peer','direct_peer_fallback','unresolved','not_interpreted')),
    sender_identity_id TEXT,
    peer_alias_state TEXT CHECK(peer_alias_state IN ('phone','lid_with_unique_phone_alias','lid_without_unique_phone_alias')),
    outcome TEXT NOT NULL CHECK(outcome IN ('interpreted','unsupported','unresolved','sentinel_candidate')),
    evidence_basis TEXT NOT NULL CHECK(evidence_basis IN ('human_observed_sample','corroborated_shape_rule','none')),
    reasons_json TEXT NOT NULL);
"""
COLUMNS = ("message_id", "source_row_id", "archive_disposition", "category", "session_kind", "raw_from_me", "direction",
           "sender_resolution", "sender_identity_id", "peer_alias_state", "outcome", "evidence_basis", "reasons_json")


@dataclass(frozen=True)
class Profile:
    """A reviewed contract binding interpretation rules to exact source schemas and evidence."""
    profile_id: str
    version: int
    schema_fingerprints: frozenset
    validated_on: str
    # Companions present on the human-observed text samples; they do not change record category.
    metadata_companions: frozenset


PROFILES = {
    "android-direct-text-v1": Profile(
        "android-direct-text-v1", 1,
        frozenset({"0dee1d458037e897401b6fc76b673e5e0fac0ba48d67141ffbdb838c07b48380"}),
        "realme Android 16 / regular WhatsApp 2.26.40.76; one snapshot, two human-observed samples",
        frozenset({"message_details", "message_secret", "message_send_count", "receipt_device", "receipt_user"})),
}


def _companions(db, inspection) -> dict:
    found = {}
    for table in inspection["schema"]["tables"]:
        names = {c["name"] for c in table["columns"] if c["hidden"] == 0}
        if "message_row_id" not in names or not table["rows"]:
            continue
        for (row_id,) in db.execute(f"SELECT DISTINCT message_row_id FROM {quote(table['name'])} WHERE typeof(message_row_id)='integer'"):
            found.setdefault(row_id, set()).add(table["name"])
    return found


def _lids_with_unique_phone_alias(db, inspection) -> set:
    columns = {t["name"]: {c["name"] for c in t["columns"]} for t in inspection["schema"]["tables"]}
    if not {"lid_row_id", "jid_row_id"} <= columns.get("jid_map", set()):
        return set()
    edges = db.execute("""SELECT x.lid_row_id, x.jid_row_id, p.server='s.whatsapp.net' FROM jid_map x
        LEFT JOIN jid p ON p._id=x.jid_row_id""").fetchall()
    by_lid, by_phone = Counter(e[0] for e in edges), Counter(e[1] for e in edges)
    # Same uniqueness rule as archive v1: one edge per LID, one per phone, phone namespace verified.
    return {lid for lid, phone, is_phone in edges if is_phone and by_lid[lid] == 1 and by_phone[phone] == 1}


def classify(row, disposition, reasons, companions, profile, *, corroborated, observed, zero_identity_exists, aliased_lids):
    """Pure dispatch: record category first, then session, then direction and sender."""
    ident, sender, from_me, code, has_text, server, peer = row
    raw_from_me = from_me if type(from_me) is int else None
    result = {"category": "unclassified", "session_kind": "unresolved", "raw_from_me": raw_from_me,
              "direction": "not_interpreted", "sender_resolution": "not_interpreted", "sender": None,
              "peer_alias_state": None, "outcome": "unresolved", "evidence_basis": "none", "reasons": []}
    if disposition == "sentinel_candidate":
        return {**result, "category": "sentinel_candidate", "outcome": "sentinel_candidate", "reasons": ["sentinel_shape_candidate"]}
    structural = sorted(STRUCTURAL.intersection(reasons))
    if structural:
        return {**result, "reasons": structural}
    result["session_kind"] = "direct" if server in DIRECT_SERVERS else "group" if server == "g.us" else "other"
    tables = companions.get(ident, set())
    system = any(t.startswith("message_system") for t in tables)
    call = "message_call_log" in tables
    other = sorted(t for t in tables if not t.startswith("message_system") and t != "message_call_log"
                   and t not in profile.metadata_companions)
    if system and call:
        return {**result, "reasons": ["conflicting_category_companions"]}
    if system:
        return {**result, "category": "system", "outcome": "unsupported", "reasons": ["system_record_not_in_profile"]}
    if call:
        return {**result, "category": "call_log", "outcome": "unsupported", "reasons": ["call_log_not_in_profile"]}
    if other:
        return {**result, "category": "structured_or_unreviewed", "outcome": "unsupported",
                "reasons": ["companion:" + t for t in other]}
    if code != 0:
        return {**result, "category": "unknown", "outcome": "unsupported", "reasons": ["type_code_not_in_profile"]}
    if not has_text:
        return {**result, "category": "unknown", "outcome": "unsupported", "reasons": ["type_0_without_text"]}
    result["category"] = "text"
    if result["session_kind"] == "group":
        return {**result, "outcome": "unsupported", "reasons": ["group_semantics_unverified"]}
    if result["session_kind"] == "other":
        return {**result, "outcome": "unsupported", "reasons": ["session_namespace_not_in_profile"]}
    result["peer_alias_state"] = "phone" if server == "s.whatsapp.net" else (
        "lid_with_unique_phone_alias" if peer in aliased_lids else "lid_without_unique_phone_alias")
    shape = "zero" if type(sender) is int and sender == 0 else "null" if sender is None else "explicit"
    if from_me == 1:
        result["direction"] = "outgoing"
        if shape == "explicit":
            return {**result, "reasons": ["outgoing_with_explicit_sender"]}
        # The account owner is a role, not a guessed identity row; no self JID is needed here.
        result["sender_resolution"] = "account_owner_role"
    else:
        result["direction"] = "incoming"
        if shape == "explicit" and sender != peer:
            return {**result, "reasons": ["sender_differs_from_direct_peer"]}
        if shape == "zero" and zero_identity_exists:
            return {**result, "reasons": ["zero_sender_matches_real_identity"]}
        result["sender_resolution"] = "explicit_peer" if shape == "explicit" else "direct_peer_fallback"
        result["sender"] = peer
    if shape != "zero":
        return {**result, "reasons": ["sender_shape_outside_corroborated_scope"]}
    if not corroborated:
        return {**result, "reasons": ["text_shape_not_corroborated_for_snapshot"]}
    basis = "human_observed_sample" if ident in observed else "corroborated_shape_rule"
    return {**result, "outcome": "interpreted", "evidence_basis": basis}


def derive(db, inspection, profile, source_hash, *, corroborated, observed):
    tables = {t["name"]: {c["name"] for c in t["columns"] if c["hidden"] == 0} for t in inspection["schema"]["tables"]}
    if any(not cols <= tables.get(name, set()) for name, cols in REQUIRED.items()) or "text_data" not in tables["message"]:
        raise MigrationError("The source schema lacks fields required by this interpretation profile.")
    projection = Projection(db, inspection, source_hash, __version__)
    companions = _companions(db, inspection)
    aliased = _lids_with_unique_phone_alias(db, inspection)
    zero_identity = bool(db.execute("SELECT EXISTS(SELECT 1 FROM jid WHERE _id=0)").fetchone()[0])
    features = db.execute("""SELECT m._id, m.sender_jid_row_id, m.from_me, m.message_type,
        typeof(m.text_data)='text' AND length(m.text_data)>0,
        (SELECT j.server FROM chat c JOIN jid j ON j._id=c.jid_row_id WHERE c._id=m.chat_row_id),
        (SELECT c.jid_row_id FROM chat c WHERE c._id=m.chat_row_id)
        FROM message m ORDER BY m._id""")
    for row, ledger in zip_longest(features, disposition_rows(db, inspection)):
        if time.monotonic() > db.deadline:
            raise MigrationError("Interpretation exceeded its time limit.")
        if row is None or ledger is None or row[0] != ledger[0]:
            raise MigrationError("Interpretation failed to reconcile with the archive ledger.")
        item = classify(row, ledger[1], ledger[2], companions, profile, corroborated=corroborated, observed=observed,
                        zero_identity_exists=zero_identity, aliased_lids=aliased)
        yield (projection.identifier("message", row[0]), row[0], ledger[1], item["category"], item["session_kind"],
               item["raw_from_me"], item["direction"], item["sender_resolution"],
               projection.reference("jid", item["sender"]) if item["sender"] is not None else None,
               item["peer_alias_state"], item["outcome"], item["evidence_basis"],
               json.dumps(item["reasons"], separators=(",", ":")))


def _aggregate(ledger: sqlite3.Connection) -> dict:
    def grouped(column, where=""):
        return dict(ledger.execute(f"SELECT {column},COUNT(*) FROM interpretation {where} GROUP BY 1 ORDER BY 1"))
    interpreted = "WHERE outcome='interpreted'"
    reasons = Counter()
    for (encoded,) in ledger.execute("SELECT reasons_json FROM interpretation"):
        reasons.update(json.loads(encoded))
    outcomes = {key: 0 for key in ("interpreted", "unsupported", "unresolved", "sentinel_candidate")}
    outcomes.update(grouped("outcome"))
    return {"outcomes": outcomes, "categories": grouped("category"),
            "interpreted_by_direction": grouped("direction", interpreted),
            "interpreted_by_sender_resolution": grouped("sender_resolution", interpreted),
            "interpreted_by_peer_alias_state": grouped("peer_alias_state", interpreted),
            "interpreted_by_evidence_basis": grouped("evidence_basis", interpreted),
            "reason_counts": dict(sorted(reasons.items())),
            "interpreted_with_sender_identity": ledger.execute(
                f"SELECT COUNT(*) FROM interpretation {interpreted} AND sender_identity_id IS NOT NULL").fetchone()[0]}


def interpret_archive(bundle: Path, work: Path, profile: Profile, observations: Path | None = None, *,
                      timeout_seconds: float = 60, max_input_bytes: int = 4 * 1024 ** 3,
                      max_archive_bytes: int = 8 * 1024 ** 3) -> tuple[Path, dict]:
    if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
        raise MigrationError("Interpretation limits must be finite and positive.")
    limits = {"timeout_seconds": timeout_seconds, "max_input_bytes": max_input_bytes}
    archived = verify_archive(bundle, max_archive_bytes=max_archive_bytes, **limits)
    source = bundle / "source.sqlite"
    status, observed, evidence_hash, derivation = "not_provided", set(), None, "none"
    if observations is not None:
        evidence_hash = sha256_file(observations)
        replay = audit_semantics(source, observations, **limits)["human_observations"]
        status, derivation = replay["status"], replay["derivation"]
        evidence = _load_evidence(observations)
        if sha256_file(observations) != evidence_hash:
            raise MigrationError("Observation file changed during interpretation; nothing was published.")
        observed = {o["source_row_id"] for o in evidence["observations"] if o["observed_kind"] == "plain_text"}
    corroborated = status == "corroborated_on_this_snapshot"
    source_hash = archived["files"]["source.sqlite"]["sha256"]
    run = new_run(work, "interpretation")
    try:
        ledger_path = run / "interpretation.sqlite"

        def build(db, inspection):
            fingerprint = inspection["schema"]["fingerprint_sha256"]
            if fingerprint not in profile.schema_fingerprints:
                raise MigrationError("No reviewed interpretation profile matches this source schema; nothing was published.")
            rows = lambda: derive(db, inspection, profile, source_hash, corroborated=corroborated, observed=observed)
            fd = os.open(ledger_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)
            out = sqlite3.connect(ledger_path)
            try:
                out.executescript(SCHEMA)
                out.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
                out.execute(f"PRAGMA application_id={APPLICATION_ID}")
                metadata = {"interpretation_schema_version": str(SCHEMA_VERSION), "profile_id": profile.profile_id,
                            "profile_version": str(profile.version), "archive_dataset_id": archived["dataset_id"],
                            "source_sha256": source_hash, "source_schema_fingerprint": fingerprint,
                            "archive_sha256": archived["files"]["archive.sqlite"]["sha256"],
                            "observations_sha256": evidence_hash or "none", "observation_status": status,
                            "observation_derivation": derivation,
                            "writer_version": __version__}
                out.executemany("INSERT INTO metadata VALUES (?,?)", sorted(metadata.items()))
                out.executemany(f"INSERT INTO interpretation VALUES ({','.join('?' * len(COLUMNS))})", rows())
                out.commit()
            finally:
                out.close()
            os.chmod(ledger_path, 0o400)
            # Independent read-back: the stored ledger must equal a fresh derivation.
            check = sqlite3.connect(ledger_path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
            try:
                if check.execute("PRAGMA integrity_check").fetchmany(2) != [("ok",)]:
                    raise MigrationError("Interpretation ledger failed its integrity check.")
                stored = check.execute(f"SELECT {','.join(COLUMNS)} FROM interpretation ORDER BY source_row_id")
                if any(a != b for a, b in zip_longest(stored, rows())):
                    raise MigrationError("Interpretation ledger does not match a fresh derivation.")
                aggregate = _aggregate(check)
            finally:
                check.close()
            raw = inspection["messages"]["rows"]
            if sum(aggregate["outcomes"].values()) != raw:
                raise MigrationError("Interpretation did not account for every source row; nothing was published.")
            return {"raw_message_rows": raw, "accounted_message_rows": raw, "counts_reconciled": True, **aggregate}

        inspected = inspect_database(source, _analyze=build, **limits)
        if verify_archive(bundle, max_archive_bytes=max_archive_bytes, **limits) != archived:
            raise MigrationError("The archive changed during interpretation; nothing was published.")
        report = {"tool": "wamigrate", "version": __version__, "report_schema": 1, "stage": "interpretation",
                  "interpretation_schema_version": SCHEMA_VERSION,
                  "profile": {"id": profile.profile_id, "version": profile.version, "validated_on": profile.validated_on},
                  "archive_dataset_id": archived["dataset_id"], "source_sha256": source_hash,
                  "source_schema_fingerprint_sha256": inspected["schema"]["fingerprint_sha256"],
                  "human_observations": status, "human_observation_derivation": derivation, **inspected["analysis"],
                  "archive_v1_dispositions": archived["dispositions"],
                  "archive_verified_before_and_after": True, "archive_modified": False,
                  "outgoing_sender_representation": "account_owner_role",
                  "self_identity_verified": False, "group_semantics_verified": False,
                  "numeric_meanings_globally_verified": False,
                  "chat_content_included": False, "row_identities_included": False,
                  "source_modified": False, "phone_data_modified": False,
                  "ready_for_conversion": False, "ready_for_restore": False}
        write_report(run / "migration-report.json", report)
        return run, report
    except BaseException as error:
        shutil.rmtree(run)
        if isinstance(error, (MigrationError, KeyboardInterrupt)):
            raise
        raise MigrationError("Interpretation failed; private staging was removed and the archive was unchanged.") from None
