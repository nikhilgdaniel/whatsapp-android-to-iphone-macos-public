"""Generated schemas/values; never import native rows or identities."""
import json
import sqlite3
from pathlib import Path

import pytest

from wamigrate.cli import main
from wamigrate.database.inspect import inspect_database
from wamigrate.database.quote_star import observe_quote_star
from wamigrate.database.semantics import audit_semantics
from wamigrate.local import MigrationError, sha256_file

BODY = 'SYNTHETIC_PRIVATE_QUOTE_BODY'
KEY = 'SYNTHETIC_PRIVATE_TARGET_KEY'
IDENTITY = 'SYNTHETIC_PRIVATE_IDENTITY'


@pytest.fixture
def source(tmp_path):
    path = tmp_path / 'source.sqlite'
    with sqlite3.connect(path) as db:
        db.executescript('''
            CREATE TABLE jid (_id INTEGER PRIMARY KEY, server TEXT, user TEXT, raw_string TEXT);
            CREATE TABLE chat (_id INTEGER PRIMARY KEY, jid_row_id INTEGER);
            CREATE TABLE message (_id INTEGER PRIMARY KEY, chat_row_id INTEGER,
                from_me INTEGER, sender_jid_row_id INTEGER, timestamp INTEGER,
                message_type INTEGER, text_data TEXT COLLATE NOCASE, key_id TEXT COLLATE NOCASE,
                starred, status INTEGER);
            CREATE TABLE message_quoted (message_row_id INTEGER, chat_row_id INTEGER,
                parent_message_chat_row_id INTEGER, from_me INTEGER, sender_jid_row_id INTEGER,
                timestamp INTEGER, message_type INTEGER, text_data TEXT COLLATE NOCASE,
                key_id TEXT COLLATE NOCASE);
            INSERT INTO chat VALUES (1, 1), (2, 2);
        ''')
        db.executemany('INSERT INTO jid VALUES (?,?,?,?)', [(1, 'lid', IDENTITY, IDENTITY), (2, 's.whatsapp.net', IDENTITY, IDENTITY)])
        db.executemany('INSERT INTO message VALUES (?,?,?,?,?,?,?,?,?,?)', [
            (1,1,1,0,1700000000000,0,BODY,KEY,1,0),
            (2,1,1,0,1700000001000,0,BODY+'_REPLY',KEY+'_REPLY',0,0)])
        db.execute('INSERT INTO message_quoted VALUES (?,?,?,?,?,?,?,?,?)',
                   (2,1,1,1,0,1700000000000,0,BODY,KEY))
    return path


def edit(source, sql, params=()):
    with sqlite3.connect(source) as db:
        db.execute(sql, params)


def observe(source, **kwargs):
    return inspect_database(source, _analyze=lambda db, report: observe_quote_star(db, report, **kwargs))['analysis']


def outcome(source, name, count=1):
    result = observe(source)
    quotes = result['quotes']
    assert quotes['counts_reconciled']
    assert quotes['outcomes'][name] == count
    assert sum(quotes['outcomes'].values()) == count
    return result


def test_unique_target_and_star_without_source_changes(source):
    before = source.read_bytes(), source.stat().st_mtime_ns
    r = audit_semantics(source)
    q = r['quote_star']
    assert r['report_schema'] == 2
    assert q['observer'] == 'android-quote-star-observer-v1'
    assert q['quotes']['outcomes']['consistent_observed_shape'] == 1
    assert q['star_state'] == {'available': True, 'message_rows': 2, 'raw_zero_rows': 1,
                              'raw_one_rows': 1, 'null_rows': 0, 'unexpected_rows': 0}
    assert r['ready_for_conversion'] is q['ready_for_restore'] is q['normalization_rules_changed'] is False
    assert r['human_observations']['status'] == 'not_provided'
    assert before == (source.read_bytes(), source.stat().st_mtime_ns)
    for secret in (BODY, KEY, IDENTITY):
        assert secret not in json.dumps(r)
    assert not any(Path(str(source)+suffix).exists() for suffix in ('-wal','-shm','-journal'))


def test_missing_target_preserved_and_reported(source):
    edit(source, 'DELETE FROM message WHERE _id=1')
    before = sha256_file(source)
    outcome(source, 'missing_target')
    assert sha256_file(source) == before


def test_duplicate_key_does_not_pick_matching_body(source):
    edit(source, "INSERT INTO message SELECT 3,chat_row_id,from_me,sender_jid_row_id,timestamp,message_type,?,key_id,starred,status FROM message WHERE _id=1", (BODY+'_DIFFERENT',))
    outcome(source, 'ambiguous_target')


def test_lookup_scopes_key_by_direction_and_chat(source):
    edit(source, "INSERT INTO message SELECT 3,2,from_me,sender_jid_row_id,timestamp,message_type,text_data,key_id,starred,status FROM message WHERE _id=1")
    edit(source, "INSERT INTO message SELECT 4,chat_row_id,0,sender_jid_row_id,timestamp,message_type,text_data,key_id,starred,status FROM message WHERE _id=1")
    outcome(source, 'consistent_observed_shape')


def test_no_body_only_target_lookup(source):
    edit(source, 'UPDATE message SET key_id=? WHERE _id=1', (KEY+'_OTHER',))
    outcome(source, 'missing_target')


def test_key_lookup_overrides_declared_nocase_collation(source):
    edit(source, 'UPDATE message SET key_id=lower(key_id) WHERE _id=1')
    outcome(source, 'missing_target')


@pytest.mark.parametrize('column,value', [('timestamp',1700000000001), ('sender_jid_row_id',9),
                                         ('message_type',1), ('text_data',BODY.lower()),
                                         ('text_data',None), ('text_data',BODY.encode())])
def test_field_mismatches_are_unresolved_and_counted(source,column,value):
    edit(source, 'UPDATE message_quoted SET '+column+'=?', (value,))
    q = outcome(source, 'field_mismatch')['quotes']
    assert q['field_mismatches'][column] == 1


def test_mismatch_counts_can_overlap_without_duplicating_outcome(source):
    edit(source, 'UPDATE message_quoted SET timestamp=0, sender_jid_row_id=NULL')
    q = outcome(source, 'field_mismatch')['quotes']
    assert q['field_mismatches']['timestamp'] == q['field_mismatches']['sender_jid_row_id'] == 1


def test_conflicting_quotes_are_not_collapsed(source):
    edit(source, 'INSERT INTO message_quoted SELECT * FROM message_quoted')
    outcome(source, 'conflicting_quote_rows', 2)


def test_orphan_quote(source):
    edit(source, 'UPDATE message_quoted SET message_row_id=999')
    outcome(source, 'missing_reply')


def test_self_reference(source):
    edit(source, 'UPDATE message_quoted SET key_id=?', (KEY+'_REPLY',))
    outcome(source, 'self_reference')


@pytest.mark.parametrize('column,value', [('message_row_id',None),('message_row_id',0),
    ('chat_row_id',0),('parent_message_chat_row_id',None),('from_me',2),('from_me',BODY),
    ('key_id',None),('key_id',''),('key_id',BODY.encode()),('key_id','a'*4097),('key_id','x\0y')])
def test_invalid_references_never_guess(source,column,value):
    edit(source, 'UPDATE message_quoted SET '+column+'=?', (value,))
    outcome(source, 'invalid_reference_shape')


@pytest.mark.parametrize('sql', ['UPDATE message_quoted SET parent_message_chat_row_id=2',
                               'UPDATE message SET chat_row_id=2 WHERE _id=2'])
def test_cross_chat_not_promoted(source,sql):
    edit(source,sql)
    outcome(source, 'outside_same_chat_scope')


@pytest.mark.parametrize('sql', ['DELETE FROM chat WHERE _id=1','DELETE FROM jid WHERE _id=1'])
def test_missing_context(source,sql):
    edit(source,sql)
    outcome(source,'unresolved_chat_identity')


@pytest.mark.parametrize('namespace,bucket', [('s.whatsapp.net','s.whatsapp.net'),('g.us','g.us'),(IDENTITY,'other')])
def test_namespace_is_not_stripped_or_alias_collapsed(source,namespace,bucket):
    edit(source, 'UPDATE jid SET server=? WHERE _id=1', (namespace,))
    result = outcome(source, 'outside_observed_shape')
    assert result['quotes']['context_rows'][bucket] == 1
    assert IDENTITY not in json.dumps(result)


@pytest.mark.parametrize('sql', ['UPDATE message SET sender_jid_row_id=NULL WHERE _id=2',
    'UPDATE message SET sender_jid_row_id=1 WHERE _id=2', 'UPDATE message SET from_me=0 WHERE _id=2',
    'UPDATE message SET message_type=1 WHERE _id=2'])
def test_unobserved_sender_direction_type_shapes_stay_unreviewed(source,sql):
    edit(source,sql)
    outcome(source,'outside_observed_shape')


def test_matching_null_sender_is_not_the_observed_zero_shape(source):
    edit(source, 'UPDATE message SET sender_jid_row_id=NULL WHERE _id=1')
    edit(source, 'UPDATE message_quoted SET sender_jid_row_id=NULL')
    outcome(source,'outside_observed_shape')


@pytest.mark.parametrize('value', [None, b'BLOB'])
def test_matching_nontext_quote_bodies_not_promoted(source,value):
    edit(source, 'UPDATE message SET text_data=? WHERE _id=1', (value,))
    edit(source, 'UPDATE message_quoted SET text_data=?', (value,))
    outcome(source,'outside_observed_shape')


def test_star_raw_states_do_not_echo_unknown_values(source):
    for i,value in enumerate((None,2,BODY,1.0),3):
        edit(source,'INSERT INTO message VALUES (?,1,1,0,1700000000000,0,?,?,?,0)',(i,BODY,KEY+str(i),value))
    s = observe(source)['star_state']
    assert s['raw_one_rows']==1 and s['raw_zero_rows']==1 and s['null_rows']==1 and s['unexpected_rows']==3


def test_optional_layouts_unavailable_not_zero(source):
    edit(source,'DROP TABLE message_quoted')
    result = observe(source)
    assert not result['quotes']['available'] and 'rows' not in result['quotes']
    edit(source,'ALTER TABLE message DROP COLUMN starred')
    assert observe(source)['star_state'] == {'available':False}


def test_missing_quote_fields_and_view_are_not_executed(source):
    edit(source,'DROP TABLE message_quoted')
    edit(source,'CREATE VIEW message_quoted AS SELECT forbidden(text_data) FROM message')
    assert observe(source)['quotes']['available'] is False


def test_primary_key_contract_required(source):
    edit(source,'ALTER TABLE message RENAME TO old_message')
    edit(source,'CREATE TABLE message AS SELECT * FROM old_message')
    result=observe(source)['quotes']
    assert result['available'] is False and result['reason']=='unique_integer_primary_keys_required'


@pytest.mark.parametrize('limits', [{'max_quotes':0},{'max_quotes':True},{'max_messages':1},
                                  {'max_messages':2_000_001},{'max_quotes':100_001}])
def test_limits_fail_without_partial_report(source,limits):
    with pytest.raises(MigrationError):observe(source,**limits)


def test_quote_row_bound(source):
    edit(source, 'INSERT INTO message_quoted SELECT * FROM message_quoted')
    with pytest.raises(MigrationError,match='row limit'):observe(source,max_quotes=1)


def test_deadline_and_sidecar_refusal(source):
    with pytest.raises(MigrationError):
        audit_semantics(source,timeout_seconds=1e-12)
    wal=Path(str(source)+'-wal');wal.write_bytes(b'private synthetic sidecar')
    with pytest.raises(MigrationError):audit_semantics(source)
    assert wal.read_bytes()==b'private synthetic sidecar'


def test_source_change_detected_after_observer(source):
    def analyze(db,report):
        result=observe_quote_star(db,report)
        edit(source,'UPDATE message SET status=99 WHERE _id=1')
        return result
    with pytest.raises(MigrationError,match='changed'):
        inspect_database(source,_analyze=analyze)


def test_bodies_never_cross_sql_python_boundary(source):
    class Cursor:
        def __init__(self,inner):self.inner=inner
        def check(self,row):
            if row is not None:
                assert not any((isinstance(v,str) and BODY in v) or
                               (isinstance(v,bytes) and BODY.encode() in v) for v in row)
            return row
        def fetchone(self):return self.check(self.inner.fetchone())
        def fetchall(self):return [self.check(row) for row in self.inner.fetchall()]
        def __iter__(self):return (self.check(row) for row in self.inner)
    class DB:
        def __init__(self,inner):self.inner=inner
        def execute(self,*args):return Cursor(self.inner.execute(*args))
    inspect_database(source,_analyze=lambda db,report:observe_quote_star(DB(db),report))
    edit(source,'UPDATE message SET text_data=? WHERE _id=1',(BODY.encode(),))
    edit(source,'UPDATE message_quoted SET text_data=?',(BODY.encode(),))
    inspect_database(source,_analyze=lambda db,report:observe_quote_star(DB(db),report))


def test_cli_safe_summary_and_no_conversion(source,tmp_path,capsys):
    assert main(['semantics',str(source),'--work-dir',str(tmp_path/'private')])==0
    output=capsys.readouterr()
    assert 'Quote rows: 1; consistent observed shape: 1' in output.out
    assert 'Raw star state 1: 1' in output.out
    for secret in (BODY,KEY,IDENTITY):assert secret not in output.out+output.err
    saved=list((tmp_path/'private').glob('semantic-evidence-*/migration-report.json'))
    assert len(saved)==1
    report=json.loads(saved[0].read_text())
    assert report['ready_for_conversion'] is report['quote_star']['quotes']['semantics_verified'] is False


def test_zero_identity_is_not_assumed_to_be_a_sentinel(source):
    edit(source,'INSERT INTO jid VALUES (0,?,?,?)',('lid',IDENTITY,IDENTITY))
    outcome(source,'outside_observed_shape')


def test_matching_incoming_target_is_outside_observed_shape(source):
    edit(source,'UPDATE message SET from_me=0 WHERE _id=1')
    edit(source,'UPDATE message_quoted SET from_me=0')
    outcome(source,'outside_observed_shape')


@pytest.mark.parametrize('timestamp',[0,-1,1.5])
def test_reply_timestamp_shape_is_not_assumed(source,timestamp):
    edit(source,'UPDATE message SET timestamp=? WHERE _id=2',(timestamp,))
    outcome(source,'outside_observed_shape')


def test_missing_required_quote_field_is_unavailable(source):
    edit(source,'ALTER TABLE message_quoted DROP COLUMN parent_message_chat_row_id')
    assert observe(source)['quotes'] == {'available':False,'reason':'schema_unavailable'}


def test_no_quotes_and_empty_stars_reconcile(source):
    edit(source,'DELETE FROM message_quoted')
    edit(source,'DELETE FROM message')
    result=observe(source)
    assert result['quotes']['available'] and result['quotes']['rows']==0
    assert sum(result['quotes']['outcomes'].values())==0
    assert result['star_state']['message_rows']==0
    assert result['star_state']['unexpected_rows']==0


def test_key_bound_uses_bytes_not_unicode_character_count(source):
    edit(source,'UPDATE message_quoted SET key_id=?',('\u03a9'*2100,))
    outcome(source,'invalid_reference_shape')


def test_uppercase_namespace_is_not_silently_normalized(source):
    edit(source,"UPDATE jid SET server='LID' WHERE _id=1")
    outcome(source,'outside_observed_shape')


def test_terminal_controls_and_nuls_compared_without_display(source):
    body=BODY+'\x1b[31m\0suffix'
    edit(source,'UPDATE message SET text_data=? WHERE _id=1',(body,))
    edit(source,'UPDATE message_quoted SET text_data=?',(body,))
    outcome(source,'consistent_observed_shape')
    edit(source,'UPDATE message_quoted SET text_data=?',(body+'-different',))
    outcome(source,'field_mismatch')


def test_observer_checks_connection_deadline(source):
    def expired(db,report):
        db.deadline=0
        return observe_quote_star(db,report)
    with pytest.raises(MigrationError,match='time limits'):
        inspect_database(source,_analyze=expired)
