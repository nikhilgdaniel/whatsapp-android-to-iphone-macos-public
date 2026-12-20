"""Interpretation profile v1 on generated sources: category before direction, no invented identities."""
import json
import os
from pathlib import Path
import sqlite3

import pytest

from wamigrate.cli import main
from wamigrate.database import interpretation as module
from wamigrate.database.archive import create_archive, verify_archive
from wamigrate.database.inspect import inspect_database
from wamigrate.database.interpretation import Profile, interpret_archive
from wamigrate.database.semantics import FIELDS, _fingerprint
from wamigrate.local import MigrationError, sha256_file

PRIVATE = "SYNTHETIC_INTERPRETATION_PRIVATE"
METADATA = frozenset({"message_details", "receipt_user"})

# id: chat, sender, from_me, type, text, companions, expected (category, outcome, direction, sender_resolution, reasons)
ROWS = {
    1: (1, 0, 0, 0, True, (), ("text", "interpreted", "incoming", "direct_peer_fallback", [])),
    2: (1, 0, 1, 0, True, ("message_details", "receipt_user"), ("text", "interpreted", "outgoing", "account_owner_role", [])),
    3: (2, 0, 0, 0, True, (), ("text", "interpreted", "incoming", "direct_peer_fallback", [])),
    4: (3, 0, 0, 0, True, (), ("text", "interpreted", "incoming", "direct_peer_fallback", [])),
    5: (1, 0, 1, 7, True, ("message_system",), ("system", "unsupported", "not_interpreted", "not_interpreted", ["system_record_not_in_profile"])),
    6: (1, 1, 0, 90, False, ("message_call_log",), ("call_log", "unsupported", "not_interpreted", "not_interpreted", ["call_log_not_in_profile"])),
    7: (1, 0, 0, 0, True, ("message_quoted",), ("structured_or_unreviewed", "unsupported", "not_interpreted", "not_interpreted", ["companion:message_quoted"])),
    8: (1, 1, 0, 0, True, (), ("text", "unresolved", "incoming", "explicit_peer", ["sender_shape_outside_corroborated_scope"])),
    9: (1, 7, 0, 0, True, (), ("text", "unresolved", "incoming", "not_interpreted", ["sender_differs_from_direct_peer"])),
    10: (4, 7, 0, 0, True, (), ("text", "unsupported", "not_interpreted", "not_interpreted", ["group_semantics_unverified"])),
    11: (5, 0, 0, 0, True, (), ("text", "unsupported", "not_interpreted", "not_interpreted", ["session_namespace_not_in_profile"])),
    12: (-9, None, 0, None, False, (), ("sentinel_candidate", "sentinel_candidate", "not_interpreted", "not_interpreted", ["sentinel_shape_candidate"])),
    13: (99, 0, 0, 0, True, (), ("unclassified", "unresolved", "not_interpreted", "not_interpreted", ["chat_reference_not_unique_or_missing", "session_identity_not_unique_or_missing"])),
    14: (1, 0, 0, 55, False, (), ("unknown", "unsupported", "not_interpreted", "not_interpreted", ["type_code_not_in_profile"])),
    15: (1, 0, 0, 0, False, (), ("unknown", "unsupported", "not_interpreted", "not_interpreted", ["type_0_without_text"])),
    16: (1, None, 0, 0, True, (), ("text", "unresolved", "incoming", "direct_peer_fallback", ["sender_shape_outside_corroborated_scope"])),
    17: (1, 0, 1, 0, True, ("message_system",), ("system", "unsupported", "not_interpreted", "not_interpreted", ["system_record_not_in_profile"])),
    18: (1, 5, 1, 0, True, (), ("text", "unresolved", "outgoing", "not_interpreted", ["outgoing_with_explicit_sender"])),
    19: (1, 0, 1, 0, True, ("message_system", "message_call_log"), ("unclassified", "unresolved", "not_interpreted", "not_interpreted", ["conflicting_category_companions"])),
}


@pytest.fixture
def source(tmp_path):
    path = tmp_path / "fixture.sqlite"
    with sqlite3.connect(path) as db:
        db.executescript('''
            CREATE TABLE jid (_id INTEGER PRIMARY KEY, server TEXT, user TEXT, raw_string TEXT);
            CREATE TABLE chat (_id INTEGER PRIMARY KEY, jid_row_id INTEGER);
            CREATE TABLE message (_id INTEGER PRIMARY KEY, chat_row_id INTEGER, sender_jid_row_id INTEGER,
                from_me INTEGER, key_id TEXT, timestamp INTEGER, message_type INTEGER, text_data TEXT);
            CREATE TABLE jid_map (lid_row_id INTEGER, jid_row_id INTEGER);
            CREATE TABLE message_system (message_row_id INTEGER, action_type INTEGER);
            CREATE TABLE message_call_log (message_row_id INTEGER, call_log_row_id INTEGER);
            CREATE TABLE message_quoted (message_row_id INTEGER, key_id TEXT);
            CREATE TABLE message_details (message_row_id INTEGER, author_device_jid INTEGER);
            CREATE TABLE receipt_user (message_row_id INTEGER, receipt_user_jid_row_id INTEGER);
            CREATE TABLE message_media (message_row_id INTEGER, file_path TEXT);
            INSERT INTO jid (_id,server) VALUES (1,'s.whatsapp.net'),(2,'lid'),(3,'lid'),(4,'g.us'),
                (5,'s.whatsapp.net'),(6,'broadcast'),(7,'s.whatsapp.net');
            INSERT INTO jid_map VALUES (2,5);
            INSERT INTO chat VALUES (1,1),(2,2),(3,3),(4,4),(5,6);
        ''')
        for ident, (chat, sender, direction, code, text, companions, _) in ROWS.items():
            stamp = None if ident == 12 else 1700000000000 + ident * 60000
            db.execute("INSERT INTO message VALUES (?,?,?,?,?,?,?,?)", (ident, chat, sender, direction, PRIVATE + str(ident),
                       stamp, code, PRIVATE + f"_{ident}" if text else None))
            for table in companions:
                db.execute(f"INSERT INTO {table} VALUES (?,?)", (ident, 1))
        db.execute("UPDATE jid SET user=?,raw_string=?", (PRIVATE, PRIVATE))
    return path


@pytest.fixture
def archive(source, tmp_path):
    bundle, _ = create_archive(source, tmp_path / "work")
    return bundle


def profile_for(source, metadata=METADATA):
    fingerprint = inspect_database(source)["schema"]["fingerprint_sha256"]
    return Profile("synthetic-test-v1", 1, frozenset({fingerprint}), "generated fixture", metadata)


def observe(source, tmp_path, responses, name="observations.json"):
    """Write a source-bound observation file exactly as review-text would, without displaying text."""
    inspected = inspect_database(source)
    observations = []
    with sqlite3.connect(source) as db:
        for ident, (kind, direction) in responses.items():
            row = db.execute(f"SELECT {','.join(FIELDS)} FROM message WHERE _id=?", (ident,)).fetchone()
            observations.append({"source_row_id": ident, "row_sha256": _fingerprint(row), "raw_type_code": row[5],
                                 "raw_from_me_code": row[3], "observed_kind": kind, "observed_direction": direction})
    path = tmp_path / name
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w") as file:
        json.dump({"tool": "wamigrate", "evidence_schema": 1, "method": "human_offline_ui_match",
                   "input_sha256": inspected["input_sha256"], "schema_fingerprint_sha256": inspected["schema"]["fingerprint_sha256"],
                   "observations": observations}, file)
    return path


MATCHING = {1: ("plain_text", "incoming"), 2: ("plain_text", "outgoing")}


def ledger(run):
    db = sqlite3.connect(Path(run, "interpretation.sqlite").resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        return {r["source_row_id"]: dict(r) for r in db.execute("SELECT * FROM interpretation")}
    finally:
        db.close()


def test_category_before_direction_and_exact_accounting(source, archive, tmp_path):
    before = {name: sha256_file(archive / name) for name in ("source.sqlite", "archive.sqlite", "migration-report.json")}
    run, report = interpret_archive(archive, tmp_path / "work", profile_for(source), observe(source, tmp_path, MATCHING))
    rows = ledger(run)
    assert sorted(rows) == sorted(ROWS)
    for ident, (*_, (category, outcome, direction, resolution, reasons)) in ROWS.items():
        got = rows[ident]
        assert (got["category"], got["outcome"], got["direction"], got["sender_resolution"], json.loads(got["reasons_json"])) == \
            (category, outcome, direction, resolution, reasons), ident
    # A system row with from_me=1 is never reported as a user-sent text (I02).
    assert rows[5]["raw_from_me"] == rows[17]["raw_from_me"] == 1 and rows[17]["direction"] == "not_interpreted"
    assert report["raw_message_rows"] == report["accounted_message_rows"] == len(ROWS) == sum(report["outcomes"].values())
    assert report["outcomes"] == {"interpreted": 4, "unsupported": 8, "unresolved": 6, "sentinel_candidate": 1}
    assert report["interpreted_by_evidence_basis"] == {"corroborated_shape_rule": 2, "human_observed_sample": 2}
    assert report["human_observations"] == "corroborated_on_this_snapshot"
    # The archive is reverified and byte-identical afterwards (I08).
    assert {name: sha256_file(archive / name) for name in before} == before
    assert verify_archive(archive)["dispositions"] == report["archive_v1_dispositions"]


def test_outgoing_uses_owner_role_without_inventing_self_identity(source, archive, tmp_path):
    run, report = interpret_archive(archive, tmp_path / "work", profile_for(source), observe(source, tmp_path, MATCHING))
    rows = ledger(run)
    outgoing = [r for r in rows.values() if r["direction"] == "outgoing"]
    assert outgoing and all(r["sender_identity_id"] is None for r in outgoing)
    assert report["outgoing_sender_representation"] == "account_owner_role"
    assert report["self_identity_verified"] is report["ready_for_conversion"] is report["ready_for_restore"] is False
    # Incoming direct senders are the session peer's archive identity, never a different contact.
    assert rows[1]["sender_identity_id"] == rows[8]["sender_identity_id"] is not None
    assert report["interpreted_with_sender_identity"] == 3


def test_lid_peers_stay_lid_identities_with_explicit_alias_state(source, archive, tmp_path):
    run, report = interpret_archive(archive, tmp_path / "work", profile_for(source), observe(source, tmp_path, MATCHING))
    rows = ledger(run)
    assert rows[3]["peer_alias_state"] == "lid_with_unique_phone_alias"
    assert rows[4]["peer_alias_state"] == "lid_without_unique_phone_alias"
    assert rows[1]["peer_alias_state"] == "phone"
    # The LID chat's sender is the LID identity row itself, not the mapped phone identity.
    assert rows[3]["sender_identity_id"] != rows[1]["sender_identity_id"]
    archive_db = sqlite3.connect((archive / "archive.sqlite").resolve().as_uri() + "?mode=ro", uri=True)
    try:
        lid_identity = archive_db.execute("SELECT id FROM identity WHERE source_row_id=2").fetchone()[0]
    finally:
        archive_db.close()
    assert rows[3]["sender_identity_id"] == lid_identity
    assert report["interpreted_by_peer_alias_state"] == {"lid_with_unique_phone_alias": 1, "lid_without_unique_phone_alias": 1, "phone": 2}


def test_conflicting_alias_edges_are_not_treated_as_unique(source, tmp_path):
    with sqlite3.connect(source) as db:
        db.execute("INSERT INTO jid_map VALUES (3,5)")  # Phone 5 now claimed by two LIDs.
    bundle, _ = create_archive(source, tmp_path / "work")
    run, _ = interpret_archive(bundle, tmp_path / "work", profile_for(source), observe(source, tmp_path, MATCHING))
    rows = ledger(run)
    assert rows[3]["peer_alias_state"] == rows[4]["peer_alias_state"] == "lid_without_unique_phone_alias"


def test_without_observations_no_row_is_interpreted(source, archive, tmp_path):
    run, report = interpret_archive(archive, tmp_path / "work", profile_for(source))
    assert report["outcomes"]["interpreted"] == 0 and report["human_observations"] == "not_provided"
    assert report["reason_counts"]["text_shape_not_corroborated_for_snapshot"] == 4
    assert all(r["evidence_basis"] == "none" for r in ledger(run).values())


@pytest.mark.parametrize("responses,status", [
    ({1: ("plain_text", "outgoing"), 2: ("plain_text", "outgoing")}, "contradicted"),
    ({1: ("not_plain_text", "unknown"), 2: ("plain_text", "outgoing")}, "contradicted"),
    ({1: ("not_found", "unknown"), 2: ("plain_text", "outgoing")}, "partial"),
])
def test_contradicted_or_partial_review_never_promotes(source, archive, tmp_path, responses, status):
    _, report = interpret_archive(archive, tmp_path / "work", profile_for(source), observe(source, tmp_path, responses))
    assert report["human_observations"] == status and report["outcomes"]["interpreted"] == 0


def test_observations_from_another_snapshot_rejected_without_run(source, archive, tmp_path):
    other = tmp_path / "other.sqlite"
    other.write_bytes(source.read_bytes())
    with sqlite3.connect(other) as db:
        db.execute("UPDATE message SET key_id='changed' WHERE _id=14")
    evidence = observe(other, tmp_path, MATCHING)
    with pytest.raises(MigrationError):
        interpret_archive(archive, tmp_path / "work", profile_for(source), evidence)
    assert not list((tmp_path / "work").glob("interpretation-*"))


def test_real_identity_with_id_zero_blocks_zero_sender_fallback(source, tmp_path):
    with sqlite3.connect(source) as db:
        db.execute("INSERT INTO jid (_id,server,user,raw_string) VALUES (0,'s.whatsapp.net',?,?)", (PRIVATE, PRIVATE))
    bundle, _ = create_archive(source, tmp_path / "work")
    _, report = interpret_archive(bundle, tmp_path / "work", profile_for(source))
    assert report["reason_counts"]["zero_sender_matches_real_identity"] == 3
    assert report["outcomes"]["interpreted"] == 0


def test_unreviewed_companion_on_text_blocks_interpretation(source, tmp_path):
    with sqlite3.connect(source) as db:
        db.execute("INSERT INTO message_media VALUES (1,?)", (PRIVATE,))
    bundle, _ = create_archive(source, tmp_path / "work")
    run, _ = interpret_archive(bundle, tmp_path / "work", profile_for(source))
    row = ledger(run)[1]
    assert row["outcome"] == "unsupported" and json.loads(row["reasons_json"]) == ["companion:message_media"]
    # A metadata companion outside the profile's reviewed list is not silently accepted either.
    run, _ = interpret_archive(bundle, tmp_path / "work", profile_for(source, frozenset()))
    assert json.loads(ledger(run)[2]["reasons_json"]) == ["companion:message_details", "companion:receipt_user"]


def test_unknown_schema_never_selects_a_profile(source, archive, tmp_path, capsys):
    other = Profile("other", 1, frozenset({"0" * 64}), "elsewhere", METADATA)
    with pytest.raises(MigrationError, match="No reviewed interpretation profile"):
        interpret_archive(archive, tmp_path / "work", other)
    # The built-in native profile is pinned to the native schema fingerprint, not this fixture.
    assert main(["interpret", str(archive), "--profile", "android-direct-text-v1", "--work-dir", str(tmp_path / "work")]) == 1
    assert not list((tmp_path / "work").glob("interpretation-*"))
    with pytest.raises(SystemExit):
        main(["interpret", str(archive), "--work-dir", str(tmp_path / "work")])  # --profile is mandatory
    assert PRIVATE not in capsys.readouterr().err


def test_tampered_archive_refused_before_interpretation(source, archive, tmp_path):
    path = archive / "archive.sqlite"
    os.chmod(path, 0o600)
    with sqlite3.connect(path) as db:
        db.execute("UPDATE message SET disposition='supported' WHERE source_row_id=1")
    os.chmod(path, 0o400)
    with pytest.raises(MigrationError):
        interpret_archive(archive, tmp_path / "work", profile_for(source), observe(source, tmp_path, MATCHING))
    assert not list((tmp_path / "work").glob("interpretation-*"))


def test_private_outputs_deterministic_and_content_free(source, archive, tmp_path, capsys, monkeypatch):
    monkeypatch.setitem(module.PROFILES, "android-direct-text-v1", profile_for(source))
    evidence = observe(source, tmp_path, MATCHING)
    args = ["interpret", str(archive), "--profile", "android-direct-text-v1", "--observations", str(evidence),
            "--work-dir", str(tmp_path / "work"), "--json"]
    assert main(args) == 0
    first = json.loads(capsys.readouterr().out)
    assert main(args) == 0
    second = json.loads(capsys.readouterr().out)
    assert first["run"] != second["run"] and first["report"] == second["report"]
    assert ledger(first["run"]) == ledger(second["run"])
    run = Path(first["run"])
    assert run.stat().st_mode & 0o777 == 0o700
    assert (run / "interpretation.sqlite").stat().st_mode & 0o777 == 0o400
    assert (run / "migration-report.json").stat().st_mode & 0o777 == 0o600
    assert PRIVATE not in json.dumps(first) and PRIVATE.encode() not in (run / "interpretation.sqlite").read_bytes()


def test_failure_after_staging_leaves_no_run(source, archive, tmp_path, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError(PRIVATE)
    monkeypatch.setattr(module, "_aggregate", broken)
    with pytest.raises(MigrationError) as error:
        interpret_archive(archive, tmp_path / "work", profile_for(source), observe(source, tmp_path, MATCHING))
    assert PRIVATE not in str(error.value)
    assert not list((tmp_path / "work").glob("interpretation-*"))
