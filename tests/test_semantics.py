"""Only synthetic text is displayed by the simulated local human reviewer."""
import json
from pathlib import Path
import sqlite3

import pytest

from wamigrate.cli import main
from wamigrate.database.semantics import audit_semantics, interactive_text_review, _terminal_body
from wamigrate.local import MigrationError, sha256_file

PRIVATE = "SYNTHETIC_SEMANTICS_PRIVATE"
RECEIVED = PRIVATE + "_RECEIVED"
SENT = PRIVATE + "_SENT"


@pytest.fixture
def source(tmp_path):
    path=tmp_path/"fixture.sqlite"
    with sqlite3.connect(path) as db:
        db.executescript('''
            CREATE TABLE jid (_id INTEGER PRIMARY KEY, server TEXT, user TEXT, raw_string TEXT);
            CREATE TABLE chat (_id INTEGER PRIMARY KEY, jid_row_id INTEGER);
            CREATE TABLE message (_id INTEGER PRIMARY KEY, chat_row_id INTEGER, sender_jid_row_id INTEGER,
                from_me INTEGER, key_id TEXT, timestamp INTEGER, message_type INTEGER, text_data TEXT);
            CREATE TABLE message_system (message_row_id INTEGER, action_type INTEGER);
            CREATE TABLE message_media (message_row_id INTEGER, file_path TEXT);
            CREATE TABLE message_template (message_row_id INTEGER, content_text_data TEXT);
            CREATE TABLE message_call_log (message_row_id INTEGER, call_log_row_id INTEGER);
            INSERT INTO jid (_id,server) VALUES (1,'s.whatsapp.net'),(2,'lid'),(3,'g.us');
            INSERT INTO chat VALUES (1,1),(2,3);
            INSERT INTO message_system VALUES (3,7);
            INSERT INTO message_call_log VALUES (4,99);
        ''')
        for ident,chat,sender,direction,code,body in [
            (1,1,0,0,0,RECEIVED),(2,1,0,1,0,SENT),(3,1,0,1,7,PRIVATE),
            (4,1,1,0,90,PRIVATE),(5,1,0,0,27,PRIVATE),(6,1,1,0,62,PRIVATE),
            (7,-9,None,0,None,None),(8,2,2,0,0,PRIVATE+"_GROUP")]:
            db.execute("INSERT INTO message VALUES (?,?,?,?,?,?,?,?)",(ident,chat,sender,direction,PRIVATE+str(ident),
                       None if ident==7 else 1700000000000+ident*60000,code,body))
        db.execute("INSERT INTO message_media VALUES (6,?)",(PRIVATE,))
        db.execute("INSERT INTO message_template VALUES (5,?)",(PRIVATE,))
        db.execute("UPDATE jid SET user=?,raw_string=?",(PRIVATE,PRIVATE))
    return path


def review(source,work,monkeypatch,mode="match",reader=None):
    import wamigrate.database.semantics as module
    monkeypatch.setattr(module,"_interactive_terminal",lambda:True)
    displayed=[]
    def answer(prompt):
        text=next(line for line in reversed(displayed) if line.startswith("TEXT: "))
        if mode=="skip":return "k"
        if mode=="not_text":return "n"
        expected="r" if RECEIVED in text else "s"
        return expected if mode=="match" else ("s" if expected=="r" else "r")
    result=interactive_text_review(source,work,reader=reader or answer,writer=displayed.append)
    return *result,displayed


def test_audit_correlation_not_universal_outgoing_interpretation(source):
    before=sha256_file(source)
    report=audit_semantics(source)
    assert report["raw_message_rows"]==8
    assert report["outgoing_flag_rows_with_system_companion"]==1
    assert report["explicit_incoming_direct_sender_relations"]=={"exact_source_peer":2}
    assert report["plain_text_zero_sender_review_candidates"]=={"from_me_0":1,"from_me_1":1}
    code7=next(x for x in report["type_code_shapes"] if x["code"]==7)
    assert code7["rows"]==code7["companion_rows"]["message_system"]==1
    assert report["numeric_meanings_globally_verified"] is report["ready_for_conversion"] is False
    assert report["human_observations"]["status"]=="not_provided"
    assert PRIVATE not in json.dumps(report) and sha256_file(source)==before


def test_matching_observations_private_and_source_scoped(source,tmp_path,monkeypatch):
    run,report,display=review(source,tmp_path/"work",monkeypatch)
    result=report["human_observations"]
    assert result["status"]=="corroborated_on_this_snapshot"
    assert result["incoming_zero_sender_matches"]==result["outgoing_zero_sender_matches"]==1
    assert result["type_0_plain_direct_text_corroborated"] is True
    assert report["normalization_rules_changed"] is report["self_identity_verified"] is False
    evidence=run/"observations.json"
    assert evidence.stat().st_mode&0o777==0o600 and run.stat().st_mode&0o777==0o700
    assert PRIVATE not in evidence.read_text() and PRIVATE not in json.dumps(report)
    assert any(RECEIVED in s for s in display) and any(SENT in s for s in display)
    assert not any(PRIVATE+"_GROUP" in s for s in display)
    assert audit_semantics(source,evidence)==report


@pytest.mark.parametrize("mode,status",[("opposite","contradicted"),("not_text","contradicted"),("skip","partial")])
def test_contradictory_or_missing_observation_never_promotes_rule(source,tmp_path,monkeypatch,mode,status):
    _,report,_=review(source,tmp_path/"work",monkeypatch,mode)
    assert report["human_observations"]["status"]==status
    assert report["human_observations"]["type_0_plain_direct_text_corroborated"] is False
    assert report["ready_for_conversion"] is report["ready_for_restore"] is False


def test_observations_cannot_replay_on_changed_snapshot(source,tmp_path,monkeypatch):
    run,_,_=review(source,tmp_path/"work",monkeypatch)
    with sqlite3.connect(source) as db:
        db.execute("CREATE TABLE new_source_version (value INTEGER)")
    with pytest.raises(MigrationError,match="different source"):
        audit_semantics(source,run/"observations.json")


def test_changed_reviewed_row_rejected_without_content_in_error(source,tmp_path,monkeypatch):
    run,_,_=review(source,tmp_path/"work",monkeypatch)
    with sqlite3.connect(source) as db:
        db.execute("UPDATE message SET text_data=? WHERE _id=1",(PRIVATE+"_CHANGED",))
    with pytest.raises(MigrationError) as error:
        audit_semantics(source,run/"observations.json")
    assert PRIVATE not in str(error.value)


@pytest.mark.parametrize("case",["extra","duplicate","code","direction","fingerprint","oversize","permissions"])
def test_untrusted_evidence_rejected_not_echoed(source,tmp_path,monkeypatch,capsys,case):
    run,_,_=review(source,tmp_path/"work",monkeypatch)
    file=run/"observations.json"
    evidence=json.loads(file.read_text())
    if case=="extra":evidence["debug"]=PRIVATE
    elif case=="duplicate":evidence["observations"][1]=evidence["observations"][0]
    elif case=="code":evidence["observations"][0]["raw_type_code"]=7
    elif case=="direction":evidence["observations"][0]["observed_direction"]=PRIVATE
    elif case=="fingerprint":evidence["observations"][0]["row_sha256"]="0"*64
    file.write_text(json.dumps(evidence))
    if case=="oversize":file.write_text(PRIVATE*4000)
    if case=="permissions":file.chmod(0o644)
    assert main(["semantics",str(source),"--observations",str(file),"--work-dir",str(tmp_path/"out"),"--json"])==1
    captured=capsys.readouterr()
    assert PRIVATE not in captured.out+captured.err
    assert not (tmp_path/"out").exists()


def test_automated_review_denied_before_reading_any_body(source,tmp_path,monkeypatch,capsys):
    import wamigrate.database.semantics as module
    monkeypatch.setattr(module,"_interactive_terminal",lambda:False)
    monkeypatch.setattr(module,"inspect_database",lambda *a,**k:pytest.fail("Must not read private data for non-TTY review"))
    assert main(["review-text",str(source),"--work-dir",str(tmp_path/"work")])==1
    assert PRIVATE not in capsys.readouterr().err
    assert not (tmp_path/"work").exists()


def test_terminal_controls_are_escaped():
    rendered=_terminal_body("hello\x1b]52;c;bad\x07\n\u202eworld")
    assert "\x1b" not in rendered and "\x07" not in rendered and "\u202e" not in rendered and "\n" not in rendered
    assert "\\u001b" in rendered and "\\u202e" in rendered


def test_review_cancel_and_input_failure_leave_no_evidence(source,tmp_path,monkeypatch):
    with pytest.raises(KeyboardInterrupt):
        review(source,tmp_path/"work",monkeypatch,reader=lambda prompt:"q")
    assert not (tmp_path/"work").exists()
    with pytest.raises(MigrationError,match="response limit"):
        review(source,tmp_path/"work",monkeypatch,reader=lambda prompt:"invalid")
    assert not (tmp_path/"work").exists()


def test_source_change_during_user_pause_rejects_observations(source,tmp_path,monkeypatch):
    def answer(prompt):
        with sqlite3.connect(source) as db:
            db.execute("UPDATE message SET key_id=key_id||'changed' WHERE _id=3")
        return "k"
    with pytest.raises(MigrationError,match="source changed"):
        review(source,tmp_path/"work",monkeypatch,reader=answer)
    assert not (tmp_path/"work").exists()


def test_media_and_ambiguous_text_minute_are_not_plain_review_samples(source):
    with sqlite3.connect(source) as db:
        db.execute("INSERT INTO message SELECT 9,chat_row_id,sender_jid_row_id,from_me,'duplicate',timestamp+1,message_type,text_data FROM message WHERE _id=1")
        db.execute("INSERT INTO message_media (message_row_id) VALUES (2)")
    candidates=audit_semantics(source)["plain_text_zero_sender_review_candidates"]
    assert candidates=={"from_me_0":0,"from_me_1":0}


def test_existing_zero_identity_not_treated_as_missing_sender(source):
    with sqlite3.connect(source) as db:
        db.execute("INSERT INTO jid (_id,server) VALUES (0,'s.whatsapp.net')")
    assert audit_semantics(source)["plain_text_zero_sender_review_candidates"]=={"from_me_0":0,"from_me_1":0}


def test_cli_audit_only_aggregate_json_and_no_phone_calls(source,tmp_path,monkeypatch,capsys):
    import subprocess
    monkeypatch.setattr(subprocess,"run",lambda *a,**k:pytest.fail("No device/network commands"))
    assert main(["semantics",str(source),"--work-dir",str(tmp_path/"work"),"--json"])==0
    result=json.loads(capsys.readouterr().out)
    assert PRIVATE not in json.dumps(result)
    assert Path(result["report_path"]).stat().st_mode&0o777==0o600


@pytest.mark.parametrize("with_alias",[False,True])
def test_peer_alias_evidence_is_reported_without_identity_merging(source,with_alias):
    with sqlite3.connect(source) as db:
        db.execute("UPDATE message SET sender_jid_row_id=2 WHERE _id=4")
        if with_alias:
            db.executescript("CREATE TABLE jid_map (lid_row_id INTEGER,jid_row_id INTEGER); INSERT INTO jid_map VALUES (2,1);")
    report=audit_semantics(source)
    label="direct_alias_evidence" if with_alias else "different_or_unresolved"
    assert report["explicit_incoming_direct_sender_relations"]=={"exact_source_peer":1,label:1}
    assert report["normalization_rules_changed"] is False
