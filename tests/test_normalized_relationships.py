"""Synthetic source-only normalization cases; no native chat fixtures."""
import json
import os
from pathlib import Path
import sqlite3

import pytest

from test_quote_star import source, edit, BODY, KEY, IDENTITY
from test_relationships import readonly, rewrite
from wamigrate.cli import main
from wamigrate.database.relationships import create_relationships, verify_relationships
from wamigrate.database.normalized_relationships import (
    INPUT, create_normalized_relationships, verify_normalized_relationships)
from wamigrate.local import MigrationError, sha256_file


def create(source,tmp_path,**kwargs):
    ledger,_ = create_relationships(source,tmp_path/'ledgers')
    bundle,report = create_normalized_relationships(ledger,tmp_path/'work',**kwargs)
    return ledger,bundle,report


def hashes(root):
    return {str(p.relative_to(root)):sha256_file(p) for p in root.rglob('*') if p.is_file()}


def tamper(bundle,sql):
    path = bundle/'normalized.sqlite'
    path.chmod(0o600)
    edit(path,sql)
    path.chmod(0o400)
    report = json.loads((bundle/'migration-report.json').read_text())
    report['files']['normalized.sqlite'] = {'sha256':sha256_file(path),'bytes':path.stat().st_size}
    (bundle/'migration-report.json').write_text(json.dumps(report))


def test_complete_private_adapter_and_independent_replay(source,tmp_path):
    original = source.read_bytes(),source.stat().st_mtime_ns
    ledger,bundle,r = create(source,tmp_path)
    before = hashes(ledger)
    assert r==verify_normalized_relationships(bundle)
    assert hashes(ledger)==before==hashes(bundle/INPUT)
    assert original==(source.read_bytes(),source.stat().st_mtime_ns)
    assert r['messages']==2 and r['quote_observations']==r['candidate_references']==1
    assert r['dispositions']=={'supported':0,'unsupported':0,'unresolved':2,'sentinel_candidate':0}
    assert r['reply_evidence_states']=={'structural_only':1}
    assert r['message_states']=={'raw_one':1,'raw_zero':1}
    assert r['source_relationship_adapter_complete'] is True
    for flag in ('semantic_normalization_complete','candidate_targets_approved','self_identity_verified',
                 'normalization_rules_changed','source_modified','phone_data_modified','ready_for_conversion','ready_for_restore'):
        assert r[flag] is False
    assert {p.name for p in bundle.iterdir()}=={INPUT,'normalized.sqlite','migration-report.json'}
    for p in [bundle,*bundle.rglob('*')]:
        assert p.stat().st_mode&0o077==0
        if p.is_file():assert p.stat().st_nlink==1
    with readonly(ledger/'relationships.sqlite') as upstream,readonly(bundle/'normalized.sqlite') as db:
        assert db.execute('PRAGMA foreign_key_check').fetchone() is None
        assert db.execute('SELECT source_row_id,message_id,star_state,star_payload FROM source_message ORDER BY source_row_id').fetchall()==upstream.execute('SELECT * FROM message_state ORDER BY source_row_id').fetchall()
        assert db.execute('SELECT * FROM reply_evidence').fetchall()==upstream.execute('SELECT * FROM quote_observation').fetchall()
        assert db.execute('SELECT * FROM reply_candidate').fetchall()==upstream.execute('SELECT * FROM quote_candidate').fetchall()
        assert 'approved_target' not in ' '.join(row[1] for row in db.execute('PRAGMA table_info(reply_evidence)'))
    for private in (BODY,KEY,IDENTITY):assert private not in json.dumps(r)


@pytest.mark.parametrize('sql,outcome',[
    ('DELETE FROM message WHERE _id=1','missing_target'),
    ('UPDATE message_quoted SET message_row_id=999','missing_reply'),
    ('UPDATE message_quoted SET sender_jid_row_id=8','field_mismatch'),
    ("UPDATE jid SET server='g.us' WHERE _id=1",'outside_observed_shape'),
    ('UPDATE message_quoted SET parent_message_chat_row_id=2','outside_same_chat_scope'),
    ('UPDATE message_quoted SET message_row_id=NULL','invalid_reference_shape'),
    ("UPDATE message_quoted SET key_id='SYNTHETIC_PRIVATE_TARGET_KEY_REPLY'",'self_reference'),
    ('INSERT INTO message_quoted SELECT * FROM message_quoted','conflicting_quote_rows'),
    ('INSERT INTO message SELECT 3,chat_row_id,from_me,sender_jid_row_id,timestamp,message_type,text_data,key_id,starred,status FROM message WHERE _id=1','ambiguous_target'),
])
def test_unresolved_relationships_not_promoted(source,tmp_path,sql,outcome):
    edit(source,sql)
    _,bundle,r = create(source,tmp_path)
    assert r==verify_normalized_relationships(bundle)
    with readonly(bundle/'normalized.sqlite') as db:
        assert set(db.execute('SELECT outcome,evidence_state FROM reply_evidence'))=={(outcome,'unresolved')}
        assert db.execute("SELECT COUNT(*) FROM source_message WHERE disposition='supported'").fetchone()[0]==0


def test_unknown_rows_and_missing_features_preserved(source,tmp_path):
    edit(source,'DROP TABLE message_quoted')
    edit(source,'ALTER TABLE message DROP COLUMN starred')
    edit(source,"INSERT INTO message VALUES (0,-1,NULL,NULL,NULL,NULL,NULL,NULL,NULL)")
    edit(source,'CREATE TABLE unknown_future (opaque BLOB)')
    edit(source,"INSERT INTO unknown_future VALUES (x'ff0001')")
    _,bundle,r = create(source,tmp_path)
    assert r==verify_normalized_relationships(bundle)
    assert r['messages']==3 and r['quote_observations']==0
    assert r['dispositions']['sentinel_candidate']==1
    assert r['message_states']=={'unavailable':3}
    assert (bundle/INPUT/'source.sqlite').read_bytes()==source.read_bytes()


@pytest.mark.parametrize('value',["NULL","x'ff00'","CAST(x'ff' AS TEXT)","7"])
def test_raw_star_storage_not_coerced(source,tmp_path,value):
    edit(source,f'UPDATE message SET starred={value} WHERE _id=1')
    ledger,bundle,r = create(source,tmp_path)
    assert r==verify_normalized_relationships(bundle)
    with readonly(ledger/'relationships.sqlite') as old,readonly(bundle/'normalized.sqlite') as new:
        assert old.execute('SELECT star_state,star_payload FROM message_state ORDER BY source_row_id').fetchall()==new.execute('SELECT star_state,star_payload FROM source_message ORDER BY source_row_id').fetchall()


@pytest.mark.parametrize('sql',[
    "UPDATE source_message SET disposition='unsupported' WHERE source_row_id=1",
    "UPDATE source_message SET reasons_json='[]' WHERE source_row_id=1",
    "UPDATE source_message SET star_state='raw_zero' WHERE source_row_id=1",
    "UPDATE source_message SET star_payload='{}' WHERE source_row_id=1",
    "UPDATE source_message SET message_id='wrong' WHERE source_row_id=2",
    "UPDATE reply_evidence SET evidence_state='unresolved'",
    "UPDATE reply_evidence SET references_payload='{}'",
    "UPDATE reply_evidence SET field_mismatches_json='[] ',outcome='field_mismatch'",
    'UPDATE reply_candidate SET source_row_id=2,message_id=(SELECT message_id FROM source_message WHERE source_row_id=2)',
    'DELETE FROM reply_candidate',
    "UPDATE metadata SET value='true' WHERE key='semantics_verified'",
    'CREATE TABLE sneaky (value TEXT)',
    'PRAGMA user_version=99',
])
def test_independent_replay_rejects_refreshed_checksum_tampering(source,tmp_path,sql):
    _,bundle,_ = create(source,tmp_path)
    tamper(bundle,sql)
    before = hashes(bundle)
    with pytest.raises(MigrationError):verify_normalized_relationships(bundle)
    assert hashes(bundle)==before


@pytest.mark.parametrize('flag',['candidate_targets_approved','semantic_normalization_complete','ready_for_conversion','ready_for_restore'])
def test_report_cannot_promote_scope(source,tmp_path,flag):
    _,bundle,_ = create(source,tmp_path)
    path = bundle/'migration-report.json'
    report = json.loads(path.read_text());report[flag] = True
    path.write_text(json.dumps(report))
    with pytest.raises(MigrationError):verify_normalized_relationships(bundle)


def test_input_replayed_before_consumption_not_just_checksummed(source,tmp_path):
    ledger,_ = create_relationships(source,tmp_path/'ledgers')
    rewrite(ledger,'UPDATE message_state SET star_state=\'raw_zero\' WHERE source_row_id=1')
    before = hashes(ledger)
    with pytest.raises(MigrationError):create_normalized_relationships(ledger,tmp_path/'work')
    assert hashes(ledger)==before
    runs = list((tmp_path/'work').iterdir())
    assert len(runs)==1 and (runs[0]/'failure.private.json').exists()
    assert not (runs[0]/'migration-report.json').exists()


def test_cross_source_bundle_splice_fails_after_refreshing_outer_hashes(source,tmp_path):
    _,bundle,_ = create(source,tmp_path)
    edit(source,'UPDATE message SET status=99 WHERE _id=1')
    other,_ = create_relationships(source,tmp_path/'other')
    for p in (bundle/INPUT).iterdir():
        p.chmod(0o600);p.write_bytes((other/p.name).read_bytes());p.chmod(0o400)
    path = bundle/'migration-report.json';report = json.loads(path.read_text())
    report['files'][INPUT] = {p.name:{'sha256':sha256_file(p),'bytes':p.stat().st_size} for p in (bundle/INPUT).iterdir()}
    path.write_text(json.dumps(report))
    with pytest.raises(MigrationError):verify_normalized_relationships(bundle)


@pytest.mark.parametrize('kind',['extra','missing','sidecar','symlink','hardlink','directory_link','public','oversized_report'])
def test_unsafe_or_incomplete_bundle_rejected(source,tmp_path,kind):
    _,bundle,_ = create(source,tmp_path)
    if kind=='extra':(bundle/'unexpected').write_text('')
    elif kind=='missing':(bundle/'migration-report.json').rename(bundle/'retained-report.json')
    elif kind=='sidecar':(bundle/INPUT/'source.sqlite-wal').write_bytes(b'')
    elif kind=='symlink':
        p=bundle/'normalized.sqlite';p.rename(tmp_path/'retained.sqlite');p.symlink_to(tmp_path/'retained.sqlite')
    elif kind=='hardlink':os.link(bundle/'normalized.sqlite',tmp_path/'retained.sqlite')
    elif kind=='directory_link':
        (bundle/INPUT).rename(tmp_path/'retained-input');(bundle/INPUT).symlink_to(tmp_path/'retained-input',target_is_directory=True)
    elif kind=='public':(bundle/INPUT).chmod(0o755)
    else:(bundle/'migration-report.json').write_bytes(b' '*65537)
    with pytest.raises(MigrationError):verify_normalized_relationships(bundle)


@pytest.mark.parametrize('limits',[{'timeout_seconds':float('nan')},{'timeout_seconds':True},
    {'max_input_bytes':0},{'max_output_bytes':65536},{'max_output_bytes':17*1024**3}])
def test_bad_limits_do_not_allocate_runs(tmp_path,limits):
    with pytest.raises(MigrationError):create_normalized_relationships(tmp_path/'absent',tmp_path/'work',**limits)
    with pytest.raises(MigrationError):verify_normalized_relationships(tmp_path/'absent',**limits)
    assert not (tmp_path/'work').exists()


def test_output_quota_retains_partial_input(source,tmp_path):
    ledger,_ = create_relationships(source,tmp_path/'ledgers')
    limit = sum(p.stat().st_size for p in ledger.iterdir())+65536+4096
    with pytest.raises(MigrationError):create_normalized_relationships(ledger,tmp_path/'work',max_output_bytes=limit)
    run = next((tmp_path/'work').iterdir())
    assert (run/INPUT/'source.sqlite').exists() and (run/'failure.private.json').exists()
    assert not (run/'migration-report.json').exists()
    assert verify_relationships(ledger)['messages']==2


def test_cancellation_preserves_new_run_and_previous_inputs(source,tmp_path,monkeypatch):
    import wamigrate.database.normalized_relationships as module
    ledger,_ = create_relationships(source,tmp_path/'ledgers')
    before = hashes(ledger)
    def cancel(*args,**kwargs):raise KeyboardInterrupt()
    monkeypatch.setattr(module,'_rows',cancel)
    with pytest.raises(KeyboardInterrupt):create_normalized_relationships(ledger,tmp_path/'work')
    run = next((tmp_path/'work').iterdir())
    assert (run/INPUT/'source.sqlite').exists() and (run/'.normalized.part').exists()
    assert (run/'failure.private.json').exists() and not (run/'migration-report.json').exists()
    assert hashes(ledger)==before


def test_changed_input_during_creation_prevents_completion(source,tmp_path,monkeypatch):
    import wamigrate.database.normalized_relationships as module
    ledger,_ = create_relationships(source,tmp_path/'ledgers')
    original = module._validate
    def changed(*args,**kwargs):
        result = original(*args,**kwargs)
        (ledger/'migration-report.json').write_text('{}')
        return result
    monkeypatch.setattr(module,'_validate',changed)
    with pytest.raises(MigrationError):create_normalized_relationships(ledger,tmp_path/'work')
    run = next((tmp_path/'work').iterdir())
    assert not (run/'migration-report.json').exists() and (run/'failure.private.json').exists()


def test_cli_private_counts_only_and_fresh_runs(source,tmp_path,capsys):
    ledger,_ = create_relationships(source,tmp_path/'ledgers')
    args = ['normalize-relationships','create',str(ledger),'--work-dir',str(tmp_path/'work')]
    assert main(args)==0
    run = next((tmp_path/'work').iterdir())
    assert main(['normalize-relationships','verify',str(run)])==0
    assert main(args)==0
    assert len(list((tmp_path/'work').iterdir()))==2
    output = capsys.readouterr().out
    assert 'Messages: 2' in output and 'restore unavailable' in output
    for secret in (BODY,KEY,IDENTITY):assert secret not in output
    assert main(['normalize-relationships','verify',str(tmp_path/'absent')])==1
    assert BODY not in capsys.readouterr().err


def test_verification_detects_change_to_original_after_scratch_copy(source,tmp_path,monkeypatch):
    import wamigrate.database.normalized_relationships as module
    _,bundle,_ = create(source,tmp_path)
    original = module._validate
    def changed(*args,**kwargs):
        result = original(*args,**kwargs)
        (bundle/INPUT/'migration-report.json').chmod(0o600)
        (bundle/INPUT/'migration-report.json').write_text('{}')
        return result
    monkeypatch.setattr(module,'_validate',changed)
    with pytest.raises(MigrationError):verify_normalized_relationships(bundle)


def test_deadline_retains_uncompleted_run(source,tmp_path):
    ledger,_ = create_relationships(source,tmp_path/'ledgers')
    before = hashes(ledger)
    with pytest.raises(MigrationError):create_normalized_relationships(ledger,tmp_path/'work',timeout_seconds=1e-9)
    run = next((tmp_path/'work').iterdir())
    assert (run/'failure.private.json').exists() and not (run/'migration-report.json').exists()
    assert hashes(ledger)==before


def test_work_alias_rejected_before_creation(source,tmp_path):
    ledger,_ = create_relationships(source,tmp_path/'ledgers')
    actual=tmp_path/'actual';actual.mkdir(mode=0o700)
    alias=tmp_path/'alias';alias.symlink_to(actual,target_is_directory=True)
    with pytest.raises(MigrationError):create_normalized_relationships(ledger,alias)
    assert not list(actual.iterdir())


def test_unexpected_failure_is_sanitized_and_partials_retained(source,tmp_path,monkeypatch,capsys):
    import wamigrate.database.normalized_relationships as module
    ledger,_ = create_relationships(source,tmp_path/'ledgers')
    def fail(*args,**kwargs):raise sqlite3.DatabaseError(BODY)
    monkeypatch.setattr(module,'_rows',fail)
    assert main(['normalize-relationships','create',str(ledger),'--work-dir',str(tmp_path/'work')])==1
    output=capsys.readouterr()
    assert BODY not in output.out+output.err
    assert 'no report was published' in output.err
    run=next((tmp_path/'work').iterdir())
    assert (run/'.normalized.part').exists() and (run/'failure.private.json').exists()
    assert not (run/'migration-report.json').exists()


def test_only_owned_scratch_inputs_are_independently_replayed(source,tmp_path,monkeypatch):
    import wamigrate.database.normalized_relationships as module
    ledger,_ = create_relationships(source,tmp_path/'ledgers')
    original = module.verify_relationships
    observed = []
    def check(path,**kwargs):
        assert not path.resolve().is_relative_to(tmp_path.resolve())
        observed.append(True)
        return original(path,**kwargs)
    monkeypatch.setattr(module,'verify_relationships',check)
    bundle,_ = create_normalized_relationships(ledger,tmp_path/'work')
    verify_normalized_relationships(bundle)
    assert len(observed)==2


@pytest.mark.parametrize('child',['','child'])
def test_nested_output_refused_without_input_changes(source,tmp_path,child):
    ledger,_ = create_relationships(source,tmp_path/'ledgers')
    before = hashes(ledger)
    with pytest.raises(MigrationError):create_normalized_relationships(ledger,ledger/child)
    assert hashes(ledger)==before and {p.name for p in ledger.iterdir()}==set(before)
