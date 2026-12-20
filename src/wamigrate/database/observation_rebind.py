"""Re-bind human observations to a later source snapshot only when the observed rows are provably unchanged."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil

from .. import __version__
from ..doctor import write_report
from ..local import MigrationError, new_run, publish_without_overwrite, sha256_file
from .archive import payload
from .inspect import inspect_database, quote
from .semantics import REBOUND_METHOD, _check_evidence_format, _load_evidence, audit_semantics


def _digest(row: dict) -> str:
    return hashlib.sha256(payload(row).encode()).hexdigest()


def _neighbourhood(db, inspection, ids) -> dict:
    """Lossless digests of each observed row and everything that gives it meaning; values never leave this function."""
    tables = {t["name"]: [c["name"] for c in t["columns"] if c["hidden"] == 0] for t in inspection["schema"]["tables"]}
    for name in ("message", "chat", "jid"):
        if name not in tables:
            raise MigrationError("The source lacks a table needed to compare observed rows.")
    companions = sorted(name for name, columns in tables.items() if "message_row_id" in columns)
    previous = db.text_factory
    db.text_factory = lambda value: value.decode("utf-8", "surrogateescape")

    def rows(table, where, params):
        columns = tables[table]
        select = f"SELECT {','.join(map(quote, columns))} FROM {quote(table)} WHERE {where} ORDER BY {','.join(map(quote, columns))}"
        return [_digest(dict(zip(columns, row))) for row in db.execute(select, params)]

    try:
        result = {}
        for ident in ids:
            message = rows("message", "_id=?", (ident,))
            if len(message) != 1:
                raise MigrationError("An observed row is missing or not unique; nothing was rebound.")
            chat_ref, sender_ref = db.execute("SELECT chat_row_id, sender_jid_row_id FROM message WHERE _id=?", (ident,)).fetchone()
            chat = rows("chat", "_id=?", (chat_ref,))
            session = db.execute("SELECT jid_row_id FROM chat WHERE _id=?", (chat_ref,)).fetchone()
            result[ident] = {
                "message": message, "chat": chat,
                "session_identity": rows("jid", "_id=?", (session[0],)) if session else [],
                "sender_identity": rows("jid", "_id=?", (sender_ref,)) if sender_ref not in (None, 0) else [],
                "companions": {name: rows(name, "message_row_id=?", (ident,)) for name in companions},
            }
        return result
    finally:
        db.text_factory = previous


def rebind_observations(prior: Path, observations: Path, target: Path, work: Path, *,
                        timeout_seconds: float = 60, max_input_bytes: int = 4 * 1024 ** 3) -> tuple[Path, dict]:
    limits = {"timeout_seconds": timeout_seconds, "max_input_bytes": max_input_bytes}
    evidence = _load_evidence(observations)
    if evidence["evidence_schema"] != 1:
        raise MigrationError("Rebind from the original human observation file, not from an already rebound one.")
    evidence_hash = sha256_file(observations)
    # The original attestation must still replay on its own snapshot first.
    status = audit_semantics(prior, observations, **limits)["human_observations"]["status"]
    ids = [item["source_row_id"] for item in evidence["observations"]]
    collect = lambda db, inspection: _neighbourhood(db, inspection, ids)
    before = inspect_database(prior, _analyze=collect, **limits)
    after = inspect_database(target, _analyze=collect, **limits)
    if before["input_sha256"] != evidence["input_sha256"]:
        raise MigrationError("The prior source is not the snapshot these observations were made on.")
    if after["input_sha256"] == before["input_sha256"]:
        raise MigrationError("The target is the same snapshot; the original observations already apply.")
    fingerprint = before["schema"]["fingerprint_sha256"]
    if after["schema"]["fingerprint_sha256"] != fingerprint:
        raise MigrationError("The snapshots have different schemas; observations cannot be rebound.")
    if after["analysis"] != before["analysis"]:
        raise MigrationError("An observed row or its chat, identity or companion records changed; nothing was rebound.")
    if sha256_file(observations) != evidence_hash:
        raise MigrationError("The observation file changed during rebinding; nothing was rebound.")
    rebound = {"tool": "wamigrate", "evidence_schema": 2, "method": REBOUND_METHOD,
               "input_sha256": after["input_sha256"], "schema_fingerprint_sha256": fingerprint,
               "observations": evidence["observations"],
               "derived_from": {"input_sha256": before["input_sha256"], "schema_fingerprint_sha256": fingerprint,
                                "observations_sha256": evidence_hash, "method": evidence["method"],
                                "rows_rechecked": len(ids)}}
    _check_evidence_format(rebound)
    run = new_run(work, "observation-rebind")
    try:
        temporary = run / ".observations.part"
        fd = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "w") as file:
            json.dump(rebound, file, indent=2)
            file.flush()
            os.fsync(file.fileno())
        publish_without_overwrite(temporary, run / "observations.json")
        # Independent replay on the target, through the normal reader and eligibility rules.
        replay = audit_semantics(target, run / "observations.json", **limits)["human_observations"]
        if replay["status"] != status or replay["derivation"] != "rebound_unchanged_rows":
            raise MigrationError("Rebound observations did not replay with the same result on the target.")
        companion_tables = sorted({name for item in before["analysis"].values() for name, rows in item["companions"].items() if rows})
        report = {"tool": "wamigrate", "version": __version__, "report_schema": 1, "stage": "observation_rebind",
                  "prior_input_sha256": before["input_sha256"], "target_input_sha256": after["input_sha256"],
                  "schema_fingerprint_sha256": fingerprint, "observations_sha256": evidence_hash,
                  "rows_rechecked": len(ids), "rows_unchanged": len(ids),
                  "compared": ["message_row", "chat_row", "session_identity_row", "sender_identity_row", "companion_rows"],
                  "companion_tables_with_rows": companion_tables,
                  "status_on_prior": status, "status_on_target": replay["status"],
                  "human_review_repeated": False, "new_rows_reviewed": 0,
                  "chat_content_included": False, "row_identities_included": False,
                  "source_modified": False, "phone_data_modified": False,
                  "ready_for_conversion": False, "ready_for_restore": False}
        write_report(run / "migration-report.json", report)
        return run, report
    except BaseException as error:
        shutil.rmtree(run)
        if isinstance(error, (MigrationError, KeyboardInterrupt)):
            raise
        raise MigrationError("Observation rebinding failed; nothing was published.") from None
