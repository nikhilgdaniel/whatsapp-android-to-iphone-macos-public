"""Private archive fixtures are generated locally; no real chats or credentials."""
import base64
import json
from pathlib import Path
import sqlite3

import pytest

from wamigrate.cli import main
from wamigrate.database.archive import REPORT_LIMIT, create_archive, payload, verify_archive
from wamigrate.local import MigrationError, sha256_file

PRIVATE = "SYNTHETIC_ARCHIVE_PRIVATE_VALUE"


@pytest.fixture
def source(tmp_path):
    path = tmp_path / "source.sqlite"
    with sqlite3.connect(path) as db:
        db.executescript('''
            CREATE TABLE jid (_id INTEGER PRIMARY KEY, user TEXT, server TEXT, device INTEGER, agent INTEGER, raw_string TEXT);
            CREATE TABLE chat (_id INTEGER PRIMARY KEY, jid_row_id INTEGER, subject TEXT);
            CREATE TABLE message (_id INTEGER PRIMARY KEY, chat_row_id INTEGER, sender_jid_row_id INTEGER,
                from_me INTEGER, key_id TEXT, timestamp INTEGER, message_type INTEGER, text_data TEXT,
                future_blob BLOB, future_real REAL, future_integer INTEGER);
            CREATE TABLE jid_map (lid_row_id INTEGER, jid_row_id INTEGER, sort_id INTEGER);
            CREATE TABLE message_media (message_row_id INTEGER, chat_row_id INTEGER, media_caption TEXT, file_path TEXT);
            CREATE TABLE group_participant_user (_id INTEGER PRIMARY KEY, group_jid_row_id INTEGER, user_jid_row_id INTEGER, rank INTEGER);
            CREATE TABLE group_past_participant_user (_id INTEGER PRIMARY KEY, group_jid_row_id INTEGER, user_jid_row_id INTEGER, is_leave INTEGER);
            CREATE TABLE unknown_future_table (opaque BLOB);
            INSERT INTO jid (_id,server,device,agent) VALUES
                (1,'s.whatsapp.net',0,0),(2,'lid',0,0),(3,'g.us',0,0),(4,'s.whatsapp.net',0,0),
                (5,'lid',0,0),(6,'s.whatsapp.net',2,0),(7,'lid',2,1);
            INSERT INTO chat (_id,jid_row_id) VALUES (1,1),(2,3),(3,5),(4,2);
            INSERT INTO jid_map VALUES (2,1,9);
            INSERT INTO group_participant_user VALUES (1,3,2,1);
            INSERT INTO group_past_participant_user VALUES (1,3,4,1);
        ''')
        db.execute("UPDATE jid SET user=?, raw_string=?", (PRIVATE, PRIVATE))
        db.execute("UPDATE chat SET subject=?", (PRIVATE,))
        for ident, chat, sender, direction in [(1,1,0,0),(2,1,0,1),(3,2,4,0),(4,-9,None,0),(5,4,2,0)]:
            db.execute("INSERT INTO message VALUES (?,?,?,?,?,?,?,?,?,?,?)", (
                ident, chat, sender, direction, PRIVATE+str(ident), None if ident==4 else 1700000000000+ident,
                None if ident==4 else 0, PRIVATE+" 😀", b"\0\xff", 1.125, 9223372036854775807))
        db.executemany("INSERT INTO message_media VALUES (?,?,?,?)",[(3,2,PRIVATE,PRIVATE),(3,2,None,"")])
        db.execute("INSERT INTO unknown_future_table VALUES (?)",(PRIVATE.encode(),))
    return path


def open_archive(bundle):
    return sqlite3.connect((bundle/"archive.sqlite").resolve().as_uri()+"?mode=ro&immutable=1",uri=True)


def rewrite_report_hashes(bundle):
    report_path=bundle/"migration-report.json"
    r=json.loads(report_path.read_text())
    for name in r["files"]:
        r["files"][name]={"sha256":sha256_file(bundle/name),"bytes":(bundle/name).stat().st_size}
    report_path.write_text(json.dumps(r))


def test_full_source_preservation_counts_and_relationships(source,tmp_path):
    before=source.read_bytes()
    bundle,report=create_archive(source,tmp_path/"work")
    assert source.read_bytes()==before==(bundle/"source.sqlite").read_bytes()
    assert report["counts"]=={"metadata":6,"identity":7,"chat":4,"message":5,"alias":1,"media":2,"membership":2,"source_table":8}
    assert sum(report["dispositions"].values())==5 and report["dispositions"]["sentinel_candidate"]==1
    assert report["ready_for_conversion"] is report["ready_for_restore"] is False
    assert report["bundle_contains_plaintext_chats"] is True
    with open_archive(bundle) as db:
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        assert db.execute("SELECT COUNT(*) FROM chat WHERE group_candidate=1").fetchone()[0]==1
        # Empty chat and all device-specific identity rows remain separate.
        assert db.execute("SELECT identity_id FROM chat WHERE source_row_id=3").fetchone()[0]
        assert db.execute("SELECT COUNT(DISTINCT id) FROM identity").fetchone()[0]==7
        historical=db.execute("SELECT sender_identity_id FROM message WHERE source_row_id=3").fetchone()[0]
        assert historical==db.execute("SELECT id FROM identity WHERE source_row_id=4").fetchone()[0]
        candidate=db.execute("SELECT chat_id,disposition,payload_json FROM message WHERE source_row_id=4").fetchone()
        assert candidate[0] is None and candidate[1]=="sentinel_candidate"
        assert json.loads(candidate[2])["chat_row_id"]=={"type":"integer","decimal":"-9"}
        assert db.execute("SELECT projection_name FROM source_table WHERE name='unknown_future_table'").fetchone()==(None,)
    assert verify_archive(bundle)==report


def test_lossless_payload_types_unicode_and_future_columns(source,tmp_path):
    bundle,_=create_archive(source,tmp_path/"work")
    with open_archive(bundle) as db:
        p=json.loads(db.execute("SELECT payload_json FROM message WHERE source_row_id=1").fetchone()[0])
    assert base64.b64decode(p["text_data"]["utf8_base64"]).decode()==PRIVATE+" 😀"
    assert p["future_blob"]=={"type":"blob","base64":"AP8="}
    assert p["future_integer"]=={"type":"integer","decimal":"9223372036854775807"}
    assert float.fromhex(p["future_real"]["hex"])==1.125
    assert json.loads(payload({"n":None,"b":b"","t":""}))=={
        "n":{"type":"null"},"b":{"type":"blob","base64":""},"t":{"type":"text","utf8_base64":""}}


def test_invalid_utf8_text_is_preserved_as_exact_bytes(source,tmp_path):
    with sqlite3.connect(source) as db:
        db.execute("UPDATE message SET text_data=CAST(X'ff61' AS TEXT) WHERE _id=1")
    bundle,report=create_archive(source,tmp_path/"work")
    with open_archive(bundle) as db:
        value=json.loads(db.execute("SELECT payload_json FROM message WHERE source_row_id=1").fetchone()[0])["text_data"]
    assert value["type"]=="text" and base64.b64decode(value["utf8_base64"])==b"\xffa"
    assert verify_archive(bundle)==report


def test_deterministic_identifiers_and_no_overwrite_on_retry(source,tmp_path):
    first,r1=create_archive(source,tmp_path/"work")
    before=sha256_file(first/"archive.sqlite")
    second,r2=create_archive(source,tmp_path/"work")
    assert first!=second and r1==r2
    with open_archive(first) as a,open_archive(second) as b:
        for table in ("identity","chat","message","alias","media","membership"):
            assert a.execute(f'SELECT * FROM "{table}" ORDER BY id').fetchall()==b.execute(f'SELECT * FROM "{table}" ORDER BY id').fetchall()
    assert sha256_file(first/"archive.sqlite")==before


def test_ambiguous_alias_rows_preserved_without_merging(source,tmp_path):
    with sqlite3.connect(source) as db:
        db.executescript("INSERT INTO jid_map VALUES (2,6,10),(5,1,11);")
    bundle,report=create_archive(source,tmp_path/"work")
    assert report["counts"]["alias"]==3 and report["counts"]["identity"]==7
    with open_archive(bundle) as db:
        assert db.execute("SELECT COUNT(*) FROM alias WHERE evidence_state='unverified'").fetchone()[0]==3
        reasons=json.loads(db.execute("SELECT reasons_json FROM message WHERE source_row_id=5").fetchone()[0])
        assert "sender_lid_alias_unresolved" in reasons


def test_virtual_and_shadow_pages_preserved_in_full_snapshot(source,tmp_path):
    with sqlite3.connect(source) as db:
        db.execute("CREATE VIRTUAL TABLE opaque_search USING fts5(text)")
        db.execute("INSERT INTO opaque_search VALUES (?)",(PRIVATE,))
    bundle,report=create_archive(source,tmp_path/"work")
    assert (bundle/"source.sqlite").read_bytes()==source.read_bytes()
    with open_archive(bundle) as db:
        assert db.execute("SELECT ordinary_row_count FROM source_table WHERE name='opaque_search'").fetchone()==(None,)
    assert verify_archive(bundle)==report


def test_private_permissions_and_no_sensitive_output(source,tmp_path,capsys,monkeypatch):
    import subprocess
    monkeypatch.setattr(subprocess,"run",lambda *a,**k:pytest.fail("Archive is local-only"))
    assert main(["archive","create",str(source),"--work-dir",str(tmp_path/"work"),"--json"])==0
    result=json.loads(capsys.readouterr().out)
    bundle=Path(result["archive"])
    assert PRIVATE not in json.dumps(result)
    assert bundle.stat().st_mode&0o777==0o700
    for name,mode in [("source.sqlite",0o400),("archive.sqlite",0o400),("migration-report.json",0o600)]:
        assert (bundle/name).stat().st_mode&0o777==mode
    assert main(["archive","verify",str(bundle),"--json"])==0
    assert PRIVATE not in capsys.readouterr().out


@pytest.mark.parametrize("name",["source.sqlite","archive.sqlite"])
def test_changed_file_detected_without_mutation(source,tmp_path,name):
    bundle,_=create_archive(source,tmp_path/"work")
    file=bundle/name
    file.chmod(0o600)
    with file.open("ab") as out:out.write(b"changed")
    before=file.read_bytes()
    with pytest.raises(MigrationError,match="hashes"):
        verify_archive(bundle)
    assert file.read_bytes()==before


def test_projection_detects_changed_payload_even_if_manifest_hash_is_updated(source,tmp_path):
    bundle,_=create_archive(source,tmp_path/"work")
    file=bundle/"archive.sqlite"
    file.chmod(0o600)
    with sqlite3.connect(file) as db:
        db.execute("UPDATE message SET payload_json=? WHERE source_row_id=1",(PRIVATE,))
    rewrite_report_hashes(bundle)
    with pytest.raises(MigrationError,match="projection") as error:
        verify_archive(bundle)
    assert PRIVATE not in str(error.value)


def test_schema_modification_rejected_before_view_execution(source,tmp_path):
    bundle,_=create_archive(source,tmp_path/"work")
    (bundle/"archive.sqlite").chmod(0o600)
    with sqlite3.connect(bundle/"archive.sqlite") as db:
        db.execute("CREATE VIEW unexpected AS SELECT unknown_function(payload_json) FROM message")
    rewrite_report_hashes(bundle)
    with pytest.raises(MigrationError,match="schema"):
        verify_archive(bundle)


def test_untrusted_report_extras_are_rejected_not_echoed(source,tmp_path,capsys):
    bundle,_=create_archive(source,tmp_path/"work")
    path=bundle/"migration-report.json"
    report=json.loads(path.read_text())
    report["debug_message"]=PRIVATE
    path.write_text(json.dumps(report))
    assert main(["archive","verify",str(bundle),"--json"])==1
    captured=capsys.readouterr()
    assert PRIVATE not in captured.out+captured.err and not captured.out


@pytest.mark.parametrize("case",["incomplete","extra","symlink","hardlink","permissions"])
def test_unsafe_or_incomplete_bundle_refused(source,tmp_path,case):
    bundle,_=create_archive(source,tmp_path/"work")
    if case=="incomplete":(bundle/"migration-report.json").unlink()
    elif case=="extra":(bundle/"unexpected").touch()
    elif case=="symlink":
        (bundle/"source.sqlite").unlink()
        (bundle/"source.sqlite").symlink_to(source)
    elif case=="hardlink":
        import os
        os.link(bundle/"source.sqlite",tmp_path/"other-link")
    else:bundle.chmod(0o755)
    with pytest.raises(MigrationError):verify_archive(bundle)


def test_partial_creation_cleanup_preserves_previous_archive(source,tmp_path,monkeypatch):
    import wamigrate.database.archive as module
    work=tmp_path/"work"
    bundle,_=create_archive(source,work)
    before=sha256_file(bundle/"archive.sqlite")
    def fail(*args):raise OSError(PRIVATE)
    monkeypatch.setattr(module,"publish_without_overwrite",fail)
    with pytest.raises(MigrationError) as error:create_archive(source,work)
    assert PRIVATE not in str(error.value)
    assert list(work.iterdir())==[bundle]
    assert sha256_file(bundle/"archive.sqlite")==before


def test_source_changes_during_archive_creation_leave_no_bundle(source,tmp_path,monkeypatch):
    import wamigrate.database.archive as module
    original=module.validate_projection
    def mutate(*args):
        result=original(*args)
        with source.open("ab") as out:out.write(b"changed")
        return result
    monkeypatch.setattr(module,"validate_projection",mutate)
    with pytest.raises(MigrationError,match="changed"):create_archive(source,tmp_path/"work")
    assert not list((tmp_path/"work").iterdir())


@pytest.mark.parametrize("limit",["input","output","time"])
def test_resource_limits_leave_no_completed_bundle(source,tmp_path,limit):
    options={"input":{"max_input_bytes":100},"output":{"max_archive_bytes":source.stat().st_size+REPORT_LIMIT+4096},
             "time":{"timeout_seconds":1e-20}}[limit]
    before=sha256_file(source)
    with pytest.raises(MigrationError):create_archive(source,tmp_path/"work",**options)
    assert not list((tmp_path/"work").iterdir()) and sha256_file(source)==before


def test_unknown_core_profile_fails_without_losing_original(source,tmp_path):
    with sqlite3.connect(source) as db:
        db.execute("ALTER TABLE message DROP COLUMN from_me")
    before=sha256_file(source)
    with pytest.raises(MigrationError):create_archive(source,tmp_path/"work")
    assert sha256_file(source)==before and not list((tmp_path/"work").iterdir())


def test_source_fk_violations_preserved_without_invalid_canonical_links(source,tmp_path):
    with sqlite3.connect(source) as db:
        db.executescript("CREATE TABLE extra_source_constraint (ref INTEGER REFERENCES jid(_id)); INSERT INTO extra_source_constraint VALUES (999);")
        db.execute("UPDATE message SET sender_jid_row_id=999 WHERE _id=3")
    bundle,report=create_archive(source,tmp_path/"work")
    assert report["source_foreign_key_violations"]==1
    assert report["canonical_foreign_key_violations"]==0
    with open_archive(bundle) as db:
        sender,data=db.execute("SELECT sender_identity_id,payload_json FROM message WHERE source_row_id=3").fetchone()
        assert sender is None and json.loads(data)["sender_jid_row_id"]["decimal"]=="999"
    assert verify_archive(bundle)==report


def test_oversize_canonical_schema_metadata_rejected(source,tmp_path):
    bundle,_=create_archive(source,tmp_path/"work")
    (bundle/"archive.sqlite").chmod(0o600)
    with sqlite3.connect(bundle/"archive.sqlite") as db:
        db.execute("CREATE TABLE oversized (value TEXT DEFAULT '"+"x"*70000+"')")
    rewrite_report_hashes(bundle)
    with pytest.raises(MigrationError,match="metadata exceeds"):
        verify_archive(bundle)
