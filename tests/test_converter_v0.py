"""Converter v0 on generated Android and iOS stores: prepend-only, everything else byte-identical."""
import json
import os
import shutil
import sqlite3

import pytest

from ios_store_fixture import LATE, OWN_METADATA, build
from test_interpretation import MATCHING, PRIVATE, observe, profile_for, source  # noqa: F401
from wamigrate.cli import main
from wamigrate.conversion import text_v0 as module
from wamigrate.conversion.text_v0 import convert, verify_candidate
from wamigrate.database.archive import create_archive
from wamigrate.database import interpretation
from wamigrate.local import MigrationError, sha256_file


@pytest.fixture
def android(source, tmp_path):
    # Distinct peers per chat so exact-JID matching is meaningful.
    with sqlite3.connect(source) as db:
        db.execute("UPDATE jid SET user='peer'||_id, raw_string=NULL")
    bundle, _ = create_archive(source, tmp_path / "archives")
    return bundle, observe(source, tmp_path, MATCHING), profile_for(source)


def target(tmp_path, sessions=None, **kwargs):
    sessions = sessions if sessions is not None else {10: "peer1@s.whatsapp.net", 20: "peer2@lid", 30: "someone@lid"}
    return build(tmp_path / "ChatStorage.sqlite", sessions, **kwargs)


def rows(path, sql, *params):
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    try:
        return db.execute(sql, params).fetchall()
    finally:
        db.close()


def private_map(tmp_path, mapping):
    path = tmp_path / "map.json"
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w") as file:
        json.dump(mapping, file)
    return path


def test_prepends_interpreted_texts_and_changes_nothing_else(android, tmp_path):
    archive, evidence, profile = android
    store = target(tmp_path)
    before = sha256_file(store)
    run, report = convert(archive, evidence, profile, store, tmp_path / "work")
    candidate = run / "ChatStorage.candidate.sqlite"
    assert report["interpreted_rows"] == 4
    assert report["dispositions"] == {"inserted": 3, "target_session_absent": 1}
    assert report["inserted_by_direction"] == {"incoming": 2, "outgoing": 1}
    assert report["target_sessions_touched"] == 2 and report["preexisting_messages_unchanged"] == 6
    assert report["outgoing_metadata_policy"] == "target_account_constant"
    assert report["session_fields_changed"] is False and report["ready_for_restore"] is False
    assert sha256_file(store) == before
    # Placed strictly below native history, in date order, with native-shaped fields.
    new = rows(candidate, "SELECT ZCHATSESSION, ZSORT, ZISFROMME, ZFROMJID, ZTOJID, ZPUSHNAME, ZMESSAGEDATE, ZMESSAGESTATUS FROM ZWAMESSAGE WHERE Z_PK>6 ORDER BY ZCHATSESSION, ZSORT")
    assert [(r[0], r[1], r[2]) for r in new] == [(10, -1, 0), (10, 0, 1), (20, 0, 0)]
    assert new[0][3:5] == ("peer1@s.whatsapp.net", None) and new[1][3:5] == (None, "peer1@s.whatsapp.net")
    assert new[0][5] == "IAA=" and new[1][5] == OWN_METADATA
    assert all(r[6] < LATE for r in new) and {r[7] for r in new} == {8}
    assert rows(candidate, "SELECT Z_MAX FROM Z_PRIMARYKEY WHERE Z_NAME='WAMessage'") == [(14,)]  # counter was 11, above the native rows
    assert rows(candidate, "SELECT * FROM ZWACHATSESSION ORDER BY Z_PK") == rows(store, "SELECT * FROM ZWACHATSESSION ORDER BY Z_PK")
    # Native WAL journal mode kept; single file; private permissions; nothing private in the report.
    assert candidate.read_bytes()[18:20] == b"\x02\x02"
    assert not any(candidate.with_name(candidate.name + s).exists() for s in ("-wal", "-shm"))
    assert candidate.stat().st_mode & 0o777 == 0o400 and (run / "ledger.private.json").stat().st_mode & 0o777 == 0o600
    assert PRIVATE not in json.dumps(report) and "peer" not in json.dumps(report)


def test_explicit_private_session_map_covers_unmatched_chat(android, tmp_path):
    archive, evidence, profile = android
    store = target(tmp_path)
    _, report = convert(archive, evidence, profile, store, tmp_path / "work", session_map=private_map(tmp_path, {"3": 30}))
    assert report["dispositions"] == {"inserted": 4}
    assert report["explicit_session_map_entries"] == 1


def test_only_history_older_than_native_is_prepended(android, tmp_path):
    archive, evidence, profile = android
    store = target(tmp_path, extra_sql=("UPDATE ZWAMESSAGE SET ZMESSAGEDATE=1.0 WHERE Z_PK=1",))
    _, report = convert(archive, evidence, profile, store, tmp_path / "work")
    assert report["dispositions"]["not_older_than_existing_history"] == 2
    assert report["dispositions"]["inserted"] == 1


def test_existing_stanza_is_not_duplicated(android, tmp_path):
    archive, evidence, profile = android
    store = target(tmp_path, extra_sql=(f"UPDATE ZWAMESSAGE SET ZSTANZAID='{PRIVATE}1' WHERE Z_PK=1",))
    _, report = convert(archive, evidence, profile, store, tmp_path / "work")
    assert report["dispositions"]["already_present_in_target"] == 1


def test_ambiguous_target_jid_is_not_guessed(android, tmp_path):
    archive, evidence, profile = android
    store = target(tmp_path, sessions={10: "peer1@s.whatsapp.net", 11: "peer1@s.whatsapp.net", 20: "peer2@lid"})
    _, report = convert(archive, evidence, profile, store, tmp_path / "work")
    assert report["dispositions"]["target_session_ambiguous"] == 2


@pytest.mark.parametrize("sql,match", [
    ("ALTER TABLE ZWAMESSAGE ADD COLUMN ZNEWFIELD INTEGER", "layout differs"),
    ("CREATE TRIGGER t AFTER INSERT ON ZWAMESSAGE BEGIN SELECT 1; END", "triggers"),
    ("UPDATE Z_PRIMARYKEY SET Z_SUPER=4 WHERE Z_NAME='WAMessage'", "inherits"),
])
def test_unreviewed_target_layouts_are_refused(android, tmp_path, sql, match):
    archive, evidence, profile = android
    store = target(tmp_path, extra_sql=(sql,))
    with pytest.raises(MigrationError, match=match):
        convert(archive, evidence, profile, store, tmp_path / "work")
    assert not list((tmp_path / "work").glob("convert-*"))


def test_two_chats_into_one_session_and_bad_maps_are_refused(android, tmp_path):
    archive, evidence, profile = android
    store = target(tmp_path)
    with pytest.raises(MigrationError, match="same target session"):
        convert(archive, evidence, profile, store, tmp_path / "work", session_map=private_map(tmp_path, {"3": 10}))
    loose = tmp_path / "loose.json"
    loose.write_text('{"3": 30}')
    os.chmod(loose, 0o644)
    with pytest.raises(MigrationError, match="private"):
        convert(archive, evidence, profile, store, tmp_path / "work", session_map=loose)


def test_without_corroborated_observations_nothing_is_written(android, tmp_path):
    archive, _, profile = android
    store = target(tmp_path)
    contradicted = observe(archive / "source.sqlite", tmp_path, {1: ("plain_text", "outgoing"), 2: ("plain_text", "outgoing")}, "bad.json")
    run, report = convert(archive, contradicted, profile, store, tmp_path / "work")
    assert report["interpreted_rows"] == 0 and report["messages_added"] == 0
    assert rows(run / "ChatStorage.candidate.sqlite", "SELECT COUNT(*) FROM ZWAMESSAGE") == [(6,)]


def test_outgoing_metadata_falls_back_when_account_constant_is_absent(android, tmp_path):
    archive, evidence, profile = android
    store = target(tmp_path, own_metadata=None)
    _, report = convert(archive, evidence, profile, store, tmp_path / "work")
    assert report["outgoing_metadata_policy"] == "fallback_minimal_unverified"


def test_target_with_sidecars_is_refused(android, tmp_path):
    archive, evidence, profile = android
    store = target(tmp_path)
    store.with_name(store.name + "-wal").write_bytes(b"x")
    with pytest.raises(MigrationError, match="sidecars"):
        convert(archive, evidence, profile, store, tmp_path / "work")


@pytest.mark.parametrize("sql", [
    "UPDATE ZWAMESSAGE SET ZTEXT='changed' WHERE Z_PK=1",
    "UPDATE ZWACHATSESSION SET ZUNREADCOUNT=5 WHERE Z_PK=10",
    "UPDATE ZWAMEDIAITEM SET ZMEDIALOCALPATH='x' WHERE Z_PK=1",
    "UPDATE ZWAMESSAGE SET ZSORT=1 WHERE Z_PK=12",
    "UPDATE Z_PRIMARYKEY SET Z_MAX=1 WHERE Z_NAME='WAMessage'",
    "UPDATE ZWAMESSAGE SET ZFROMJID='other@lid' WHERE Z_PK=12",
])
def test_verifier_catches_any_unplanned_change(android, tmp_path, monkeypatch, sql):
    archive, evidence, profile = android
    store = target(tmp_path)
    captured = {}
    real = module.verify_candidate

    def spy(baseline, candidate, inserts, z_max):
        captured.update(baseline=baseline, inserts=inserts, z_max=z_max)
        result = real(baseline, candidate, inserts, z_max)
        shutil.copyfile(baseline, tmp_path / "baseline-copy.sqlite")
        return result
    monkeypatch.setattr(module, "verify_candidate", spy)
    run, _ = convert(archive, evidence, profile, store, tmp_path / "work")
    tampered = tmp_path / "tampered.sqlite"
    shutil.copyfile(run / "ChatStorage.candidate.sqlite", tampered)
    os.chmod(tampered, 0o600)
    db = sqlite3.connect(tampered)
    db.execute(sql)
    db.commit()
    db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    db.close()
    with pytest.raises(MigrationError):
        verify_candidate(tmp_path / "baseline-copy.sqlite", tampered, captured["inserts"], captured["z_max"])


def test_failure_leaves_no_run_and_is_sanitized(android, tmp_path, monkeypatch):
    archive, evidence, profile = android
    store = target(tmp_path)

    def broken(*args):
        raise RuntimeError(PRIVATE)
    monkeypatch.setattr(module, "verify_candidate", broken)
    with pytest.raises(MigrationError) as error:
        convert(archive, evidence, profile, store, tmp_path / "work")
    assert PRIVATE not in str(error.value) and not list((tmp_path / "work").glob("convert-*"))


def test_cli_reports_counts_only(android, tmp_path, capsys, monkeypatch):
    archive, evidence, profile = android
    monkeypatch.setitem(interpretation.PROFILES, "android-direct-text-v1", profile)
    store = target(tmp_path)
    args = ["convert-text", str(archive), str(store), "--observations", str(evidence), "--profile", "android-direct-text-v1",
            "--work-dir", str(tmp_path / "work")]
    assert main(args) == 0
    out = capsys.readouterr().out
    assert "3 added" in out and PRIVATE not in out and "peer" not in out
    assert main(args[:2] + [str(tmp_path / "missing.sqlite")] + args[3:]) == 1


def test_young_account_uses_its_own_field3_in_the_minimal_shape(android, tmp_path):
    import base64
    archive, evidence, profile = android
    # One native sent text with a richer record: {1: big, 3: account bytes, 4: 1, 47: 1}; no minimal record yet.
    rich = base64.b64encode(b"\x08\x96\x01" + b"\x1a\x03\x32\x01\x41" + b"\x20\x01" + b"\xf8\x02\x01").decode()
    store = target(tmp_path, own_metadata=rich)
    run, report = convert(archive, evidence, profile, store, tmp_path / "work")
    assert report["outgoing_metadata_policy"] == "target_account_field3_minimal"
    value = rows(run / "ChatStorage.candidate.sqlite", "SELECT ZPUSHNAME FROM ZWAMESSAGE WHERE Z_PK>6 AND ZISFROMME=1")[0][0]
    assert base64.b64decode(value) == b"\x1a\x03\x32\x01\x41\x20\x00"


def test_conflicting_account_fields_fall_back(android, tmp_path):
    import base64
    archive, evidence, profile = android
    first = base64.b64encode(b"\x1a\x01\x41\x20\x01").decode()
    store = target(tmp_path, own_metadata=first,
                   extra_sql=("UPDATE ZWAMESSAGE SET ZPUSHNAME='" + base64.b64encode(b"\x1a\x01\x42\x20\x01").decode() + "' WHERE Z_PK=4",))
    _, report = convert(archive, evidence, profile, store, tmp_path / "work")
    assert report["outgoing_metadata_policy"] == "fallback_minimal_unverified"
