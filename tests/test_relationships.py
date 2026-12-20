"""Private ledger fixtures are generated; native artifacts are never imported."""
import json
import os
from pathlib import Path
import sqlite3

import pytest

from test_quote_star import source, edit, BODY, KEY, IDENTITY
from wamigrate.cli import main
from wamigrate.database.archive import create_archive
from wamigrate.database.relationships import create_relationships,verify_relationships
from wamigrate.local import MigrationError,sha256_file


def readonly(path):
    return sqlite3.connect(path.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)


def create(source,tmp_path):
    return create_relationships(source,tmp_path/'work')


def rewrite(bundle,sql,params=()):
    path=bundle/'relationships.sqlite';path.chmod(0o600)
    edit(path,sql,params);path.chmod(0o400)
    report_path=bundle/'migration-report.json';report=json.loads(report_path.read_text())
    report['files']['relationships.sqlite']={'sha256':sha256_file(path),'bytes':path.stat().st_size}
    report_path.write_text(json.dumps(report))


def test_private_complete_ledger_and_independent_replay(source,tmp_path):
    before=source.read_bytes(),source.stat().st_mtime_ns
    bundle,r=create(source,tmp_path)
    assert r==verify_relationships(bundle)
    assert r['messages']==2 and r['quote_observations']==r['candidate_references']==1
    assert r['message_states']=={'raw_one':1,'raw_zero':1}
    assert r['semantic_normalization_complete'] is r['ready_for_conversion'] is False
    assert r['bundle_contains_sensitive_plaintext'] is True
    assert r['chat_content_included'] is r['row_identities_included'] is False
    assert source.read_bytes()==(bundle/'source.sqlite').read_bytes()
    assert before==(source.read_bytes(),source.stat().st_mtime_ns)
    assert bundle.stat().st_mode&0o077==0
    assert {p.name for p in bundle.iterdir()}=={'source.sqlite','relationships.sqlite','migration-report.json'}
    for p in bundle.iterdir():assert p.stat().st_mode&0o077==0 and p.stat().st_nlink==1
    with readonly(bundle/'relationships.sqlite') as db:
        assert db.execute('PRAGMA foreign_key_check').fetchone() is None
        assert db.execute('SELECT evidence_state FROM quote_observation').fetchall()==[('structural_only',)]
        assert db.execute('SELECT source_row_id FROM quote_candidate').fetchall()==[(1,)]
        payload=db.execute('SELECT references_payload FROM quote_observation').fetchone()[0]
        assert KEY in json.dumps(json.loads(payload)) or 'utf8_base64' in payload
    for value in (BODY,KEY,IDENTITY):assert value not in json.dumps(r)


def test_ids_match_unchanged_archive_v1_and_source_scoping(source,tmp_path):
    archive,ar=create_archive(source,tmp_path/'archives')
    before={p.name:sha256_file(p) for p in archive.iterdir()}
    first,_=create(source,tmp_path)
    second,_=create(source,tmp_path)
    with readonly(archive/'archive.sqlite') as a,readonly(first/'relationships.sqlite') as b,readonly(second/'relationships.sqlite') as c:
        assert a.execute('SELECT source_row_id,id FROM message ORDER BY source_row_id').fetchall()==b.execute('SELECT source_row_id,message_id FROM message_state ORDER BY source_row_id').fetchall()
        assert b.execute('SELECT * FROM message_state').fetchall()==c.execute('SELECT * FROM message_state').fetchall()
        original_ids=b.execute('SELECT message_id FROM message_state').fetchall()
    edit(source,'UPDATE message SET status=99 WHERE _id=2')
    changed,_=create(source,tmp_path)
    with readonly(changed/'relationships.sqlite') as db:
        assert original_ids!=db.execute('SELECT message_id FROM message_state').fetchall()
    assert before=={p.name:sha256_file(p) for p in archive.iterdir()}


@pytest.mark.parametrize('sql,outcome,candidates',[
 ('DELETE FROM message WHERE _id=1','missing_target',0),
 ('UPDATE message_quoted SET message_row_id=999','missing_reply',0),
 ('UPDATE message_quoted SET sender_jid_row_id=8','field_mismatch',1),
 ("UPDATE jid SET server='g.us' WHERE _id=1",'outside_observed_shape',1),
 ('UPDATE message_quoted SET parent_message_chat_row_id=2','outside_same_chat_scope',0),
 ('UPDATE message_quoted SET message_row_id=NULL','invalid_reference_shape',0),
 ("UPDATE message_quoted SET key_id='SYNTHETIC_PRIVATE_TARGET_KEY_REPLY'",'self_reference',1),
])
def test_unresolved_records_and_candidates_are_preserved(source,tmp_path,sql,outcome,candidates):
    edit(source,sql)
    bundle,r=create(source,tmp_path)
    assert r==verify_relationships(bundle)
    with readonly(bundle/'relationships.sqlite') as db:
        assert db.execute('SELECT outcome,evidence_state FROM quote_observation').fetchall()==[(outcome,'unresolved')]
        assert db.execute('SELECT COUNT(*) FROM quote_candidate').fetchone()[0]==candidates
        if outcome=='missing_reply':assert db.execute('SELECT reply_message_id FROM quote_observation').fetchone()[0] is None
    assert r['candidate_references']==candidates


def test_ambiguous_lookup_preserves_two_candidates_without_choosing(source,tmp_path):
    edit(source,'INSERT INTO message SELECT 3,chat_row_id,from_me,sender_jid_row_id,timestamp,message_type,?,key_id,starred,status FROM message WHERE _id=1',(BODY+'_OTHER',))
    edit(source,'INSERT INTO message SELECT 4,chat_row_id,from_me,sender_jid_row_id,timestamp,message_type,text_data,key_id,starred,status FROM message WHERE _id=1')
    bundle,r=create(source,tmp_path)
    assert r['candidate_references']==2 and r['messages']==4
    with readonly(bundle/'relationships.sqlite') as db:
        assert db.execute('SELECT outcome,evidence_state FROM quote_observation').fetchall()==[('ambiguous_target','unresolved')]
        assert db.execute('SELECT source_row_id FROM quote_candidate ORDER BY position').fetchall()==[(1,),(3,)]
    assert verify_relationships(bundle)==r


def test_duplicate_quotes_preserved_and_order_stable(source,tmp_path):
    edit(source,'INSERT INTO message_quoted SELECT * FROM message_quoted')
    bundle,r=create(source,tmp_path)
    assert r['quote_observations']==2 and r['candidate_references']==0
    with readonly(bundle/'relationships.sqlite') as db:
        assert db.execute('SELECT ordinal,outcome FROM quote_observation ORDER BY ordinal').fetchall()==[(1,'conflicting_quote_rows'),(2,'conflicting_quote_rows')]
    assert verify_relationships(bundle)==r


def test_quotes_sorted_by_projection_with_declared_reverse_index(source,tmp_path):
    edit(source,'INSERT INTO message_quoted SELECT * FROM message_quoted')
    edit(source,'UPDATE message_quoted SET timestamp=timestamp+7 WHERE rowid=1')
    edit(source,'CREATE INDEX reversed_quote ON message_quoted(message_row_id DESC,timestamp DESC)')
    bundle,r=create(source,tmp_path)
    assert verify_relationships(bundle)==r
    with readonly(bundle/'relationships.sqlite') as db:
        values=[json.loads(x[0])['timestamp']['decimal'] for x in db.execute('SELECT references_payload FROM quote_observation ORDER BY ordinal')]
        assert list(map(int,values))==sorted(map(int,values))


def test_missing_optional_states_explicit(source,tmp_path):
    edit(source,'DROP TABLE message_quoted')
    edit(source,'ALTER TABLE message DROP COLUMN starred')
    bundle,r=create(source,tmp_path)
    assert r['quote_observations']==0 and not r['observer_result']['quotes']['available']
    assert r['message_states']=={'unavailable':2}
    assert verify_relationships(bundle)==r


def test_star_payload_keeps_unknown_storage_types(source,tmp_path):
    edit(source,'UPDATE message SET starred=? WHERE _id=1',(b'unknown\0star',))
    edit(source,'UPDATE message SET starred=NULL WHERE _id=2')
    bundle,r=create(source,tmp_path)
    assert r['message_states']=={'unexpected':1,'null':1}
    with readonly(bundle/'relationships.sqlite') as db:
        raw=json.loads(db.execute('SELECT star_payload FROM message_state WHERE source_row_id=1').fetchone()[0])
        assert raw['starred']['type']=='blob'
    assert verify_relationships(bundle)==r


@pytest.mark.parametrize('sql',[
 "UPDATE quote_observation SET evidence_state='unresolved'",
 "UPDATE quote_observation SET outcome='missing_target'",
 'DELETE FROM quote_candidate',
 'DELETE FROM quote_observation',
 "UPDATE message_state SET star_state='raw_zero' WHERE source_row_id=1",
 "UPDATE message_state SET star_payload='{}' WHERE source_row_id=1",
 "UPDATE metadata SET value='invented' WHERE key='observer'",
 'ALTER TABLE message_state ADD COLUMN invented TEXT',
])
def test_recomputed_checksums_do_not_hide_changed_records(source,tmp_path,sql):
    bundle,_=create(source,tmp_path)
    rewrite(bundle,sql)
    before={p.name:sha256_file(p) for p in bundle.iterdir()}
    with pytest.raises(MigrationError):verify_relationships(bundle)
    assert before=={p.name:sha256_file(p) for p in bundle.iterdir()}


def test_foreign_key_valid_wrong_candidate_rejected(source,tmp_path):
    bundle,_=create(source,tmp_path)
    with readonly(bundle/'relationships.sqlite') as db:
        other=db.execute('SELECT message_id FROM message_state WHERE source_row_id=2').fetchone()[0]
    rewrite(bundle,'UPDATE quote_candidate SET source_row_id=2,message_id=?',(other,))
    with pytest.raises(MigrationError,match='candidate'):verify_relationships(bundle)


@pytest.mark.parametrize('kind',['extra','missing','permissions','hardlink','symlink','report_too_big','report_wrong_type','promoted_flag'])
def test_directory_and_manifest_rejections_preserve_inputs(source,tmp_path,kind):
    bundle,_=create(source,tmp_path)
    report=bundle/'migration-report.json'
    if kind=='extra':(bundle/'extra.txt').write_text(BODY)
    if kind=='missing':report.rename(bundle/'retained-report.json')
    if kind=='permissions':(bundle/'relationships.sqlite').chmod(0o644)
    if kind=='hardlink':os.link(bundle/'relationships.sqlite',tmp_path/'retained-hardlink')
    if kind=='symlink':
        old=bundle/'relationships.sqlite';old.rename(tmp_path/'retained-ledger');old.symlink_to(tmp_path/'retained-ledger')
    if kind=='report_too_big':report.write_text('x'*65537)
    if kind=='report_wrong_type':report.write_text('[]')
    if kind=='promoted_flag':
        data=json.loads(report.read_text());data['ready_for_conversion']=True;report.write_text(json.dumps(data))
    with pytest.raises(MigrationError):verify_relationships(bundle)
    assert bundle.exists() and source.exists()


def test_changed_source_even_with_refreshed_manifest_fails_replay(source,tmp_path):
    bundle,_=create(source,tmp_path)
    path=bundle/'source.sqlite';path.chmod(0o600)
    edit(path,'UPDATE message SET status=99 WHERE _id=2');path.chmod(0o400)
    p=bundle/'migration-report.json';r=json.loads(p.read_text());r['files']['source.sqlite']['sha256']=sha256_file(path);p.write_text(json.dumps(r))
    with pytest.raises(MigrationError):verify_relationships(bundle)


@pytest.mark.parametrize('limits',[{'timeout_seconds':0},{'timeout_seconds':float('inf')},{'max_input_bytes':0},
                                  {'max_output_bytes':65536},{'max_output_bytes':17*1024**3}])
def test_bad_limits_do_not_allocate_output(source,tmp_path,limits):
    with pytest.raises(MigrationError):create_relationships(source,tmp_path/'work',**limits)
    assert not (tmp_path/'work').exists()


def test_failure_retains_partial_run_without_completion_report(source,tmp_path):
    before=sha256_file(source)
    with pytest.raises(MigrationError):create_relationships(source,tmp_path/'work',max_output_bytes=70000)
    runs=list((tmp_path/'work').iterdir());assert len(runs)==1
    assert (runs[0]/'failure.private.json').exists()
    assert not (runs[0]/'migration-report.json').exists()
    assert sha256_file(source)==before


def test_unavailable_quote_layout_does_not_drop_rows(source,tmp_path):
    edit(source,'ALTER TABLE message_quoted DROP COLUMN parent_message_chat_row_id')
    with pytest.raises(MigrationError,match='quote layout'):create(source,tmp_path)
    run=next((tmp_path/'work').iterdir())
    assert (run/'source.sqlite').exists() and (run/'failure.private.json').exists()
    assert not (run/'migration-report.json').exists()


def test_cli_safe_create_verify_and_error(source,tmp_path,capsys):
    work=tmp_path/'work'
    assert main(['relationships','create',str(source),'--work-dir',str(work)])==0
    bundle=next(work.iterdir())
    assert main(['relationships','verify',str(bundle)])==0
    output=capsys.readouterr()
    for secret in (BODY,KEY,IDENTITY):assert secret not in output.out+output.err
    assert 'candidate references: 1' in output.out
    rewrite(bundle,"UPDATE metadata SET value=? WHERE key='observer'",(BODY,))
    assert main(['relationships','verify',str(bundle)])==1
    output=capsys.readouterr();assert BODY not in output.out+output.err


def test_invalid_key_keeps_child_reference_and_full_unprojected_value(source,tmp_path):
    oversized=KEY+'x'*4096
    edit(source,'UPDATE message_quoted SET key_id=?',(oversized,))
    bundle,r=create(source,tmp_path)
    with readonly(bundle/'relationships.sqlite') as db:
        child=db.execute('SELECT message_id FROM message_state WHERE source_row_id=2').fetchone()[0]
        stored=db.execute('SELECT reply_message_id,references_payload FROM quote_observation').fetchone()
        assert stored[0]==child
        assert json.loads(stored[1])['key_projection']['type']=='null'
    with readonly(bundle/'source.sqlite') as db:
        assert db.execute('SELECT key_id FROM message_quoted').fetchone()[0]==oversized
    assert verify_relationships(bundle)==r


def test_raw_malformed_text_star_is_preserved(source,tmp_path):
    edit(source,"UPDATE message SET starred=CAST(x'fffe' AS TEXT) WHERE _id=1")
    bundle,r=create(source,tmp_path)
    with readonly(bundle/'relationships.sqlite') as db:
        row=json.loads(db.execute('SELECT star_payload FROM message_state WHERE source_row_id=1').fetchone()[0])
        assert row['starred']=={'type':'text','utf8_base64':'//4='}
    assert r['message_states']['unexpected']==1
    assert verify_relationships(bundle)==r


def test_private_event_sink_does_not_change_observer_summary(source):
    from wamigrate.database.inspect import inspect_database
    from wamigrate.database.quote_star import observe_quote_star
    events=[]
    def check(db,inspection):
        plain=observe_quote_star(db,inspection)
        recorded=observe_quote_star(db,inspection,_record=events.append)
        assert plain==recorded
        return plain
    inspect_database(source,_analyze=check)
    assert len(events)==1 and events[0]['candidate_ids']==[1]
    assert BODY not in json.dumps(events)


def test_source_mutation_retains_partial_and_refuses_completion(source,tmp_path,monkeypatch):
    import wamigrate.database.relationships as module
    original=module._observe
    changed=False
    def mutate(db,inspection,record):
        nonlocal changed
        result=original(db,inspection,record)
        if not changed:
            changed=True;edit(source,'UPDATE message SET status=77 WHERE _id=1')
        return result
    monkeypatch.setattr(module,'_observe',mutate)
    with pytest.raises(MigrationError,match='changed'):create(source,tmp_path)
    run=next((tmp_path/'work').iterdir())
    assert (run/'source.sqlite').exists() and (run/'failure.private.json').exists()
    assert not (run/'migration-report.json').exists()


def test_cancel_retains_new_run_and_prior_completed_run(source,tmp_path,monkeypatch):
    import wamigrate.database.relationships as module
    bundle,_=create(source,tmp_path)
    before={p.name:sha256_file(p) for p in bundle.iterdir()}
    def cancel(*args):raise KeyboardInterrupt()
    monkeypatch.setattr(module,'_observe',cancel)
    with pytest.raises(KeyboardInterrupt):create(source,tmp_path)
    assert before=={p.name:sha256_file(p) for p in bundle.iterdir()}
    failed=[p for p in (tmp_path/'work').iterdir() if p!=bundle]
    assert len(failed)==1 and (failed[0]/'failure.private.json').exists()
    assert not (failed[0]/'migration-report.json').exists()


def test_sidecars_not_removed_or_silently_ignored(source,tmp_path):
    wal=Path(str(source)+'-wal');wal.write_bytes(BODY.encode())
    with pytest.raises(MigrationError):create(source,tmp_path)
    assert wal.read_bytes()==BODY.encode()
    run=next((tmp_path/'work').iterdir())
    assert (run/'failure.private.json').exists() and not (run/'migration-report.json').exists()


def test_work_directory_symlink_cannot_write_elsewhere(source,tmp_path):
    outside=tmp_path/'retained';outside.mkdir();(outside/'keep').write_text(BODY)
    work=tmp_path/'work';work.symlink_to(outside,target_is_directory=True)
    with pytest.raises(MigrationError):create_relationships(source,work)
    assert {p.name for p in outside.iterdir()}=={'keep'}


def test_case_variant_quote_layout_not_treated_as_absent(source,tmp_path):
    edit(source,'ALTER TABLE message_quoted RENAME TO moved_quote')
    edit(source,'ALTER TABLE moved_quote RENAME TO MESSAGE_QUOTED')
    with pytest.raises(MigrationError,match='quote layout'):create(source,tmp_path)


def test_early_projection_limit(source,tmp_path,monkeypatch):
    import wamigrate.database.relationships as module
    monkeypatch.setattr(module,'MAX_MESSAGES',1)
    with pytest.raises(MigrationError,match='row limit'):create(source,tmp_path)
    run=next((tmp_path/'work').iterdir())
    assert {p.name for p in run.iterdir()}=={'failure.private.json'}


def test_observer_timeout_retains_source_copy(source,tmp_path,monkeypatch):
    import wamigrate.database.relationships as module
    original=module._observe
    def expire(db,inspection,record):
        db.deadline=0
        return original(db,inspection,record)
    monkeypatch.setattr(module,'_observe',expire)
    with pytest.raises(MigrationError):create(source,tmp_path)
    run=next((tmp_path/'work').iterdir())
    assert (run/'source.sqlite').exists() and (run/'failure.private.json').exists()
    assert not (run/'migration-report.json').exists()
