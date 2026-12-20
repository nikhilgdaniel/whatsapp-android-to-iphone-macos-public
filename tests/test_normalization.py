"""Generated planning/group corpus; no real participants, content or keys."""
import json
import sqlite3
from pathlib import Path

import pytest

from wamigrate.cli import main
from wamigrate.database.inspect import Inspector
from wamigrate.database.normalization import _plan, plan_normalization
from wamigrate.local import MigrationError, sha256_file

PRIVATE = "SYNTHETIC_PRIVATE_NORMALIZATION_VALUE"


@pytest.fixture
def corpus(tmp_path):
    path = tmp_path / "synthetic.sqlite"
    with sqlite3.connect(path) as db:
        db.executescript('''
            CREATE TABLE jid (_id INTEGER PRIMARY KEY, server TEXT, user TEXT, raw_string TEXT);
            CREATE TABLE chat (_id INTEGER PRIMARY KEY, jid_row_id INTEGER);
            CREATE TABLE jid_map (lid_row_id INTEGER, jid_row_id INTEGER);
            CREATE TABLE message (_id INTEGER PRIMARY KEY, chat_row_id INTEGER, sender_jid_row_id INTEGER,
                from_me INTEGER, key_id TEXT, timestamp INTEGER, message_type INTEGER, text_data TEXT);
            CREATE TABLE group_participant_user (_id INTEGER PRIMARY KEY, group_jid_row_id INTEGER, user_jid_row_id INTEGER);
            CREATE TABLE group_past_participant_user (_id INTEGER PRIMARY KEY, group_jid_row_id INTEGER, user_jid_row_id INTEGER);
            INSERT INTO jid (_id,server) VALUES (1,'s.whatsapp.net'),(2,'lid'),(3,'g.us'),(4,'s.whatsapp.net'),(5,'lid'),(6,'s.whatsapp.net');
            INSERT INTO chat VALUES (1,1),(2,3),(3,5),(4,2);
            INSERT INTO jid_map VALUES (2,1);
            INSERT INTO group_participant_user VALUES (1,3,2);
            INSERT INTO group_past_participant_user VALUES (1,3,4);
        ''')
        for ident, chat, sender, direction in [
            (1,1,1,0), (2,1,0,1), (3,1,0,0), (4,2,4,0), (5,2,0,0),
            (6,3,1,0), (7,2,2,0), (8,-9,None,1), (9,999,999,0), (10,4,2,0), (11,2,5,0)]:
            db.execute("INSERT INTO message VALUES (?,?,?,?,?,?,?,?)",
                       (ident, chat, sender, direction, PRIVATE+str(ident),
                        None if ident == 8 else 1700000000000+ident, None if ident == 8 else 0, PRIVATE))
        db.execute("UPDATE jid SET user=?,raw_string=?", (PRIVATE, PRIVATE))
    return path


def reasons(report):
    return report["overlapping_reason_counts_non_sentinel"]


def test_all_rows_accounted_with_no_supported_semantic_claim(corpus):
    before = sha256_file(corpus)
    report = plan_normalization(corpus)
    assert report["raw_message_rows"] == report["accounted_message_rows"] == 11
    assert report["counts_reconciled"] is True
    assert report["dispositions"] == {"supported":0,"unsupported":4,"unresolved":6,"sentinel_candidate":1}
    assert report["canonical_archive_created"] is report["self_identity_verified"] is False
    assert report["ready_for_archive"] is report["ready_for_restore"] is False
    assert sha256_file(corpus) == before == report["input_sha256"]


def test_historical_group_sender_does_not_need_current_membership(corpus):
    before = plan_normalization(corpus)
    assert before["group_incoming_sender_absent_current_roster_rows"] == 2
    assert reasons(before)["group_sender_rule_unresolved"] == 1
    with sqlite3.connect(corpus) as db:
        db.execute("INSERT INTO group_participant_user VALUES (2,3,4)")
    after = plan_normalization(corpus)
    assert after["group_incoming_sender_absent_current_roster_rows"] == 1
    assert after["dispositions"] == before["dispositions"]


def test_group_zero_sender_not_invented_from_chat_identity(corpus):
    report = plan_normalization(corpus)
    assert reasons(report)["group_sender_rule_unresolved"] == 1
    assert reasons(report)["peer_sender_rule_unverified"] == 1
    assert reasons(report)["self_identity_unverified"] == 1  # Sentinel is excluded from reason counts.


def test_unmapped_chat_and_sender_aliases_remain_separate(corpus):
    report = plan_normalization(corpus)
    assert reasons(report)["session_lid_alias_unresolved"] == 1
    assert reasons(report)["sender_lid_alias_unresolved"] == 1
    assert PRIVATE not in json.dumps(report)


@pytest.mark.parametrize("mapping", [(2,6),(2,1),(5,1)])
def test_conflicting_duplicate_or_reverse_shared_alias_blocks_candidate(corpus, mapping):
    with sqlite3.connect(corpus) as db:
        db.execute("INSERT INTO jid_map VALUES (?,?)",mapping)
    report = plan_normalization(corpus)
    assert reasons(report)["sender_lid_alias_unresolved"] >= 2
    assert report["dispositions"]["supported"] == 0


def test_missing_mapping_or_roster_never_filled_with_guesses(corpus):
    with sqlite3.connect(corpus) as db:
        db.executescript("DROP TABLE jid_map; DROP TABLE group_participant_user;")
    report = plan_normalization(corpus)
    assert report["alias_evidence_available"] is False
    assert reasons(report)["session_lid_alias_unresolved"] == 2
    assert report["current_roster_evidence_available"] is False
    assert report["group_incoming_sender_absent_current_roster_rows"] is None


def test_duplicate_message_keys_account_for_both_rows(corpus):
    with sqlite3.connect(corpus) as db:
        db.execute("INSERT INTO message SELECT 12,chat_row_id,sender_jid_row_id,from_me,key_id,timestamp,message_type,text_data FROM message WHERE _id=1")
    report = plan_normalization(corpus)
    assert reasons(report)["candidate_message_key_collision"] == 2
    assert report["accounted_message_rows"] == report["raw_message_rows"] == 12


def test_negative_chat_with_ordinary_fields_is_not_confirmed_sentinel(corpus):
    with sqlite3.connect(corpus) as db:
        db.execute("UPDATE message SET timestamp=1700000000000,message_type=0 WHERE _id=8")
    report = plan_normalization(corpus)
    assert report["dispositions"]["sentinel_candidate"] == 0
    assert report["dispositions"]["unresolved"] == 7


def test_unexpected_type_values_do_not_escape(corpus):
    with sqlite3.connect(corpus) as db:
        db.execute("UPDATE message SET message_type=?,key_id=NULL,from_me=7,timestamp=? WHERE _id=1",(PRIVATE,PRIVATE))
    report = plan_normalization(corpus)
    assert PRIVATE not in json.dumps(report)
    assert reasons(report)["message_type_not_integer"] == 1
    assert reasons(report)["timestamp_not_integer"] == 1
    assert reasons(report)["direction_code_invalid"] == 1
    assert reasons(report)["key_missing_empty_or_not_text"] == 1


def test_unknown_namespace_does_not_become_a_phone_identity(corpus):
    with sqlite3.connect(corpus) as db:
        db.execute("UPDATE jid SET server=? WHERE _id=1",(PRIVATE,))
    report = plan_normalization(corpus)
    assert reasons(report)["session_namespace_unsupported"] >= 3
    assert PRIVATE not in json.dumps(report)


def test_bodies_and_raw_jids_never_read_during_planning(corpus):
    with sqlite3.connect(corpus.resolve().as_uri()+"?mode=ro&immutable=1",uri=True) as db:
        def authorize(action, table, column, *_):
            if action==sqlite3.SQLITE_READ and (table,column) in {("message","text_data"),("jid","raw_string")}:
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        db.set_authorizer(authorize)
        assert _plan(db,Inspector(db).run())["accounted_message_rows"]==11


def test_unknown_profile_refuses_plan(corpus):
    with sqlite3.connect(corpus) as db:
        db.execute("ALTER TABLE message DROP COLUMN from_me")
    with pytest.raises(MigrationError,match="required"):
        plan_normalization(corpus)


def test_empty_profile_reconciles_zero_without_success_claim(corpus):
    with sqlite3.connect(corpus) as db:
        db.execute("DELETE FROM message")
    report=plan_normalization(corpus)
    assert report["raw_message_rows"]==report["accounted_message_rows"]==0
    assert report["ready_for_archive"] is False


def test_source_change_during_plan_leaves_no_report(corpus,tmp_path,monkeypatch,capsys):
    import wamigrate.database.normalization as module
    original=module._plan
    def mutate(db,inspection):
        report=original(db,inspection)
        with corpus.open("ab") as file:
            file.write(b"changed")
        return report
    monkeypatch.setattr(module,"_plan",mutate)
    work=tmp_path/"work"
    assert main(["normalize",str(corpus),"--dry-run","--work-dir",str(work)])==1
    assert not work.exists()
    assert PRIVATE not in capsys.readouterr().err


def test_cli_requires_dry_run(corpus):
    with pytest.raises(SystemExit) as error:
        main(["normalize",str(corpus)])
    assert error.value.code==2


def test_cli_is_local_only_and_report_is_private(corpus,tmp_path,capsys,monkeypatch):
    import subprocess
    monkeypatch.setattr(subprocess,"run",lambda *a,**k: pytest.fail("No phone/network commands allowed"))
    assert main(["normalize",str(corpus),"--dry-run","--work-dir",str(tmp_path/"work"),"--json"])==0
    result=json.loads(capsys.readouterr().out)
    path=Path(result["report_path"])
    assert path.stat().st_mode & 0o777==0o600
    assert path.parent.stat().st_mode & 0o777==0o700
    assert json.loads(path.read_text())==result["report"]
    assert PRIVATE not in path.read_text()
