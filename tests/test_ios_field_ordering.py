"""Generated structural observations, not a production schema or semantic oracle."""
import json
import sqlite3

import pytest

from test_ios_research import reference, SECRET
from wamigrate import __version__
from wamigrate.database import ios_fields, ios_ordering
from wamigrate.database.inspect import Inspector
from wamigrate.database.ios_research import inspect_ios_store
from wamigrate.local import MigrationError


@pytest.fixture
def dated(reference):
    with sqlite3.connect(reference) as db:
        for name, kind in (('ZMESSAGEDATE', 'REAL'), ('ZSENTDATE', 'REAL'), ('ZSORT', 'INTEGER'),
                           ('ZSTANZAID', 'TEXT'), ('ZSTARRED', 'INTEGER'), ('ZFLAGS', 'INTEGER'), ('Z_OPT', 'INTEGER')):
            db.execute(f'ALTER TABLE ZWAMESSAGE ADD COLUMN {name} {kind}')
        db.execute('ALTER TABLE ZWACHATSESSION ADD COLUMN ZLASTMESSAGEDATE REAL')
        db.execute('ALTER TABLE ZWACHATSESSION ADD COLUMN ZUNREADCOUNT INTEGER NOT NULL DEFAULT 0')
        db.executemany('UPDATE ZWAMESSAGE SET ZMESSAGEDATE=?,ZSENTDATE=?,ZSORT=?,ZSTANZAID=?,ZSTARRED=0,ZFLAGS=0,Z_OPT=1 WHERE Z_PK=?',[
            (800000000.25,800000000.25,1,SECRET,1), (800000001,800000002,2,'',2),
            (800000003,0,3,SECRET,3)])
        db.execute('UPDATE ZWACHATSESSION SET ZLASTMESSAGE=2,ZLASTMESSAGEDATE=800000001 WHERE Z_PK=1')
        db.execute('UPDATE ZWACHATSESSION SET ZLASTMESSAGEDATE=800000004 WHERE Z_PK=2')
    return reference


def inspect(path, role='companion'):
    return inspect_ios_store(path, device_role=role)


def timestamp(report):
    return report['timestamp_patterns']['fields']['ZWAMESSAGE.ZMESSAGEDATE']


def test_dated_reference_profile_is_hash_bound_private_and_never_eligible(dated):
    before=dated.read_bytes(),dated.stat().st_mtime_ns
    r=inspect(dated);p=r['structural_evidence_profile']
    assert r['version']==__version__ and r['report_schema']==5
    assert p['profile_id']=='ios-native-structure-v1' and p['profile_version']==1
    assert p['binding']['input_sha256']==r['input_sha256']
    assert p['binding']['schema_fingerprint_sha256']==r['schema_fingerprint_sha256']
    assert p['role_verified'] is p['exact_installed_build_verified'] is p['eligible_for_conversion'] is p['eligible_for_restore'] is False
    assert SECRET not in json.dumps(r) and '800000000' not in json.dumps(r)
    assert (dated.read_bytes(),dated.stat().st_mtime_ns)==before


def test_hypotheses_count_numeric_windows_without_choosing_units(dated):
    t=timestamp(inspect(dated))
    assert t['finite_numeric_rows']==3 and t['fractional_rows']==1
    assert t['candidate_window_rows']=={'unix_seconds':0,'unix_milliseconds':0,'reference_2001_seconds':3}
    assert t['epoch_and_unit_verified'] is False


def test_overlapping_windows_remain_multiple_candidates(dated):
    with sqlite3.connect(dated) as db:db.execute('UPDATE ZWAMESSAGE SET ZMESSAGEDATE=1500000000')
    t=timestamp(inspect(dated))
    assert t['candidate_window_rows']['unix_seconds']==t['candidate_window_rows']['reference_2001_seconds']==3
    assert t['epoch_and_unit_verified'] is False


@pytest.mark.parametrize('value,expected',[(1230768000,1),(4102444800,0),(1230767999,0)])
def test_window_boundaries_are_inclusive_lower_exclusive_upper(dated,value,expected):
    with sqlite3.connect(dated) as db:db.execute('UPDATE ZWAMESSAGE SET ZMESSAGEDATE=? WHERE Z_PK=1',(value,))
    assert timestamp(inspect(dated))['candidate_window_rows']['unix_seconds']==expected


def test_timestamp_storage_types_nonfinite_zero_negative_and_extremes_are_not_coerced(dated):
    with sqlite3.connect(dated) as db:
        db.execute('UPDATE ZWAMESSAGE SET ZMESSAGEDATE=? WHERE Z_PK=1',(float('inf'),))
        db.execute('UPDATE ZWAMESSAGE SET ZMESSAGEDATE=? WHERE Z_PK=2',(SECRET,))
        db.execute('UPDATE ZWAMESSAGE SET ZMESSAGEDATE=? WHERE Z_PK=3',(b'private',))
    t=timestamp(inspect(dated))
    assert t['nonfinite_numeric_rows']==1 and t['finite_numeric_rows']==0
    assert t['storage_classes']=={'null':0,'integer':0,'real':1,'text':1,'blob':1}
    with sqlite3.connect(dated) as db:
        db.execute('UPDATE ZWAMESSAGE SET ZMESSAGEDATE=-9223372036854775808 WHERE Z_PK=1')
        db.execute('UPDATE ZWAMESSAGE SET ZMESSAGEDATE=0 WHERE Z_PK=2')
        db.execute('UPDATE ZWAMESSAGE SET ZMESSAGEDATE=NULL WHERE Z_PK=3')
    t=timestamp(inspect(dated))
    assert t['negative_rows']==1 and t['zero_rows']==1 and t['storage_classes']['null']==1


def test_pair_dates_comparison_keeps_noncomparable_separate(dated):
    r=inspect(dated)['timestamp_patterns']['message_sent_pair']
    assert (r['sent_equals_message'],r['sent_below_message'],r['sent_above_message'],r['noncomparable_rows'])==(1,1,1,0)
    with sqlite3.connect(dated) as db:db.execute('UPDATE ZWAMESSAGE SET ZSENTDATE=? WHERE Z_PK=1',(SECRET,))
    assert inspect(dated)['timestamp_patterns']['message_sent_pair']['noncomparable_rows']==1


def test_absent_date_and_context_columns_are_unavailable(reference):
    r=inspect(reference)
    assert timestamp(r)=={'state':'unavailable'}
    assert r['ordering_patterns']['pointer_numeric_date_checks']['state']=='unavailable'
    with sqlite3.connect(reference) as db:db.execute('ALTER TABLE ZWAMESSAGE DROP COLUMN ZISFROMME')
    assert inspect(reference)['field_patterns']['message_cells']=={'state':'context_unavailable'}


def test_field_cells_reconcile_storage_and_never_infer_requiredness(dated):
    p=inspect(dated)['field_patterns'];cells=p['message_cells']['cells']
    assert sum(c['rows'] for c in cells)==3
    assert sum(c['fields']['ZSTANZAID']['empty_text_rows'] for c in cells)==1
    assert p['session_fields']['ZUNREADCOUNT']['declared_not_null'] is True
    assert p['session_fields']['ZUNREADCOUNT']['storage_classes']['integer']==2
    assert p['message_fields']['ZSTANZAID']['declared_not_null'] is False
    assert p['required_attribute_rules_verified'] is False and p['message_text_read'] is False
    for c in cells:
        for field in c['fields'].values():assert sum(field['storage_classes'].values())==c['rows']


def test_field_storage_distinguishes_null_empty_text_and_empty_blob(dated):
    with sqlite3.connect(dated) as db:
        db.execute('UPDATE ZWAMESSAGE SET ZSTANZAID=NULL WHERE Z_PK=1')
        db.execute('UPDATE ZWAMESSAGE SET ZSTANZAID=? WHERE Z_PK=3',(b'',))
    cells=inspect(dated)['field_patterns']['message_cells']['cells']
    assert sum(c['fields']['ZSTANZAID']['empty_text_rows'] for c in cells)==1
    assert sum(c['fields']['ZSTANZAID']['empty_blob_rows'] for c in cells)==1
    assert sum(c['fields']['ZSTANZAID']['storage_classes']['null'] for c in cells)==1


def test_defaults_arbitrary_types_unknown_columns_and_values_are_not_exported(dated):
    with sqlite3.connect(dated) as db:
        db.execute(f'ALTER TABLE ZWAMESSAGE ADD COLUMN "{SECRET}_column" TEXT DEFAULT "{SECRET}"')
        db.execute(f'ALTER TABLE ZWACHATSESSION ADD COLUMN ZARCHIVED {SECRET} DEFAULT "{SECRET}"')
    p=inspect(dated)['field_patterns']
    assert SECRET not in json.dumps(p) and p['session_fields']['ZARCHIVED']['affinity']=='TEXT'


def test_pointer_dates_compare_session_max_and_session_date(dated):
    o=inspect(dated)['ordering_patterns']
    assert o['last_pointer_partition']=={'same_session_candidate':2}
    assert o['pointer_numeric_date_checks']['at_session_numeric_max']==2
    assert o['session_date_vs_pointer_date']=={'equal':1,'below':0,'above':1,'noncomparable':0,'meaning_verified':False}
    with sqlite3.connect(dated) as db:db.execute('UPDATE ZWACHATSESSION SET ZLASTMESSAGE=1 WHERE Z_PK=1')
    assert inspect(dated)['ordering_patterns']['pointer_numeric_date_checks']['below_session_numeric_max']==1


def test_pointer_at_numeric_max_does_not_resolve_a_timestamp_tie(dated):
    with sqlite3.connect(dated) as db:db.execute('UPDATE ZWAMESSAGE SET ZMESSAGEDATE=800000001 WHERE Z_PK=1')
    o=inspect(dated)['ordering_patterns']
    assert o['pointer_numeric_date_checks']['at_tied_numeric_max']==1
    assert o['timestamp_ties']['tied_groups']==1 and o['timestamp_ties']['rows_in_ties']==2
    assert o['timestamp_ties']['tie_break_rule_verified'] is False


@pytest.mark.parametrize('value,state',[(None,'null'),(0,'zero'),(-1,'negative'),(SECRET,'noninteger'),(999,'unresolved'),(3,'different_session_candidate')])
def test_pointer_sentinels_and_unresolved_wrong_session_are_partitioned(dated,value,state):
    with sqlite3.connect(dated) as db:db.execute('UPDATE ZWACHATSESSION SET ZLASTMESSAGE=? WHERE Z_PK=1',(value,))
    p=inspect(dated)['ordering_patterns']['last_pointer_partition']
    assert p[state]==1 and sum(p.values())==2


def test_duplicate_pointer_targets_are_excluded_without_row_multiplication(dated):
    with sqlite3.connect(dated) as db:
        db.execute('CREATE TABLE messages_copy AS SELECT * FROM ZWAMESSAGE')
        db.execute('INSERT INTO messages_copy SELECT * FROM ZWAMESSAGE WHERE Z_PK=2')
        db.execute('DROP TABLE ZWAMESSAGE');db.execute('ALTER TABLE messages_copy RENAME TO ZWAMESSAGE')
    o=inspect(dated)['ordering_patterns']
    assert o['last_pointer_partition']['multiple_targets']==1
    assert o['pointer_numeric_date_checks']['eligible_sessions']==1
    assert sum(o['last_pointer_partition'].values())==2


def test_duplicate_and_invalid_session_owners_are_not_ordering_baselines(dated):
    with sqlite3.connect(dated) as db:
        db.execute('CREATE TABLE sessions_copy AS SELECT * FROM ZWACHATSESSION')
        db.execute('INSERT INTO sessions_copy SELECT * FROM ZWACHATSESSION WHERE Z_PK=1')
        db.execute('DROP TABLE ZWACHATSESSION');db.execute('ALTER TABLE sessions_copy RENAME TO ZWACHATSESSION')
        db.execute('UPDATE ZWACHATSESSION SET Z_PK=-2 WHERE Z_PK=2')
    o=inspect(dated)['ordering_patterns']
    assert o['last_pointer_partition']=={'ambiguous_session_key':2,'invalid_session_key':1}
    assert o['timestamp_ties']['considered_message_rows']==0


def test_noncomparable_pointer_dates_are_not_assumed_zero(dated):
    with sqlite3.connect(dated) as db:db.execute('UPDATE ZWAMESSAGE SET ZMESSAGEDATE=NULL WHERE Z_PK=2')
    o=inspect(dated)['ordering_patterns']
    assert o['pointer_numeric_date_checks']['noncomparable']==1
    assert o['session_date_vs_pointer_date']['noncomparable']==1


def test_sort_candidate_detects_reverse_dates_without_calling_them_corruption(dated):
    with sqlite3.connect(dated) as db:db.execute('UPDATE ZWAMESSAGE SET ZSORT=3 WHERE Z_PK=1')
    s=inspect(dated)['ordering_patterns']['sort_date_adjacency']
    assert s['adjacent_date_decreases']==1 and s['comparable_rows']==3 and s['sequence_starts']==2
    assert s['sort_key_and_gap_semantics_verified'] is False


def test_sessions_with_sort_ties_are_excluded_instead_of_arbitrary_lag_order(dated):
    with sqlite3.connect(dated) as db:db.execute('UPDATE ZWAMESSAGE SET ZSORT=1 WHERE Z_PK=2')
    s=inspect(dated)['ordering_patterns']['sort_date_adjacency']
    assert s['excluded_rows_in_sessions_with_sort_ties']==2 and s['comparable_rows']==1
    assert s['adjacent_date_decreases']==s['adjacent_date_increases']==0


def test_invalid_sort_or_date_and_missing_sort_column_remain_accounted(dated):
    with sqlite3.connect(dated) as db:
        db.execute('UPDATE ZWAMESSAGE SET ZSORT=NULL WHERE Z_PK=1')
        db.execute('UPDATE ZWAMESSAGE SET ZMESSAGEDATE=? WHERE Z_PK=2',(SECRET,))
    s=inspect(dated)['ordering_patterns']['sort_date_adjacency']
    assert s['excluded_invalid_sort_or_session_rows']==1 and s['excluded_noncomparable_date_rows']==1
    with sqlite3.connect(dated) as db:db.execute('ALTER TABLE ZWAMESSAGE DROP COLUMN ZSORT')
    assert inspect(dated)['ordering_patterns']['sort_date_adjacency']=={'state':'unavailable'}


@pytest.mark.parametrize('limit',['fields','ordering'])
def test_bounds_refuse_partial_evidence(dated,monkeypatch,limit):
    if limit=='fields':monkeypatch.setattr(ios_fields,'MAX_FIELD_CELLS',1)
    else:monkeypatch.setattr(ios_ordering,'MAX_ORDER_ROWS',1)
    with pytest.raises(MigrationError,match='limit'):inspect(dated)


def test_new_audits_work_when_message_text_reads_are_denied(dated):
    with sqlite3.connect(dated) as db:
        inspector=Inspector(db);inspector.schema()
        def authorizer(action,table,column,*_):
            return sqlite3.SQLITE_DENY if action==sqlite3.SQLITE_READ and table=='ZWAMESSAGE' and column=='ZTEXT' else sqlite3.SQLITE_OK
        db.set_authorizer(authorizer)
        assert ios_fields.field_patterns(inspector)['message_text_read'] is False
        assert timestamp({'timestamp_patterns':ios_fields.timestamp_patterns(inspector)})['finite_numeric_rows']==3
        assert ios_ordering.ordering_patterns(inspector)['session_rows']==2


def test_profile_binding_changes_with_source_and_schema_without_rule_promotion(dated):
    first=inspect(dated)['structural_evidence_profile']
    with sqlite3.connect(dated) as db:db.execute('UPDATE ZWAMESSAGE SET ZSORT=99 WHERE Z_PK=1')
    second=inspect(dated)['structural_evidence_profile']
    assert first['binding']['input_sha256']!=second['binding']['input_sha256']
    assert first['binding']['schema_fingerprint_sha256']==second['binding']['schema_fingerprint_sha256']
    with sqlite3.connect(dated) as db:db.execute('ALTER TABLE ZWAMESSAGE ADD COLUMN extra INTEGER')
    third=inspect(dated,'primary')['structural_evidence_profile']
    assert second['binding']['schema_fingerprint_sha256']!=third['binding']['schema_fingerprint_sha256']
    assert third['role_verified'] is third['automatic_promotion_supported'] is third['eligible_for_conversion'] is False


def test_empty_message_and_session_tables_reconcile_zero_counts(dated):
    with sqlite3.connect(dated) as db:
        db.execute('DELETE FROM ZWAMESSAGE');db.execute('DELETE FROM ZWACHATSESSION')
    r=inspect(dated)
    assert r['field_patterns']['message_cells']['cells']==[]
    assert timestamp(r)['finite_numeric_rows']==0
    assert r['ordering_patterns']['sort_date_adjacency']['comparable_rows']==0


def test_text_target_key_is_not_a_valid_coredata_pointer_target(dated):
    with sqlite3.connect(dated) as db:
        db.execute('ALTER TABLE ZWAMESSAGE RENAME TO messages_original')
        columns=db.execute('SELECT name,type FROM pragma_table_info(?)',('messages_original',)).fetchall()
        schema=','.join('"'+name+'" '+('TEXT' if name=='Z_PK' else kind) for name,kind in columns)
        db.execute('CREATE TABLE ZWAMESSAGE('+schema+')')
        db.execute('INSERT INTO ZWAMESSAGE SELECT * FROM messages_original')
        db.execute('DROP TABLE messages_original')
    o=inspect(dated)['ordering_patterns']
    assert o['last_pointer_partition']=={'invalid_target_key':2}
    assert o['pointer_numeric_date_checks']['eligible_sessions']==0


def test_text_session_key_does_not_establish_unique_positive_owner(dated):
    with sqlite3.connect(dated) as db:
        db.execute('ALTER TABLE ZWACHATSESSION RENAME TO sessions_original')
        columns=db.execute('SELECT name,type FROM pragma_table_info(?)',('sessions_original',)).fetchall()
        schema=','.join('"'+name+'" '+('TEXT' if name=='Z_PK' else kind) for name,kind in columns)
        db.execute('CREATE TABLE ZWACHATSESSION('+schema+')')
        db.execute('INSERT INTO ZWACHATSESSION SELECT * FROM sessions_original')
        db.execute('DROP TABLE sessions_original')
    o=inspect(dated)['ordering_patterns']
    assert o['last_pointer_partition']=={'invalid_session_key':2}
    assert o['timestamp_ties']['considered_message_rows']==0


def test_frozen_inspector_does_not_create_sidecars_on_a_wal_mode_reference(dated):
    with sqlite3.connect(dated) as db:db.execute('PRAGMA journal_mode=WAL')
    assert all(not dated.with_name(dated.name+suffix).exists() for suffix in ('-wal','-shm','-journal'))
    before=dated.read_bytes(),dated.stat().st_mtime_ns
    inspect(dated)
    assert (dated.read_bytes(),dated.stat().st_mtime_ns)==before
    assert all(not dated.with_name(dated.name+suffix).exists() for suffix in ('-wal','-shm','-journal'))


@pytest.mark.parametrize('payload',[b'',b'synthetic uncheckpointed data'])
def test_existing_sidecars_are_refused_and_preserved_without_a_profile(dated,payload):
    wal=dated.with_name(dated.name+'-wal');wal.write_bytes(payload)
    before=dated.read_bytes(),wal.read_bytes()
    with pytest.raises(MigrationError,match='sidecars'):inspect(dated)
    assert (dated.read_bytes(),wal.read_bytes())==before


@pytest.mark.parametrize('value',[None,SECRET])
def test_invalid_target_session_reference_never_becomes_a_same_session_target(dated,value):
    with sqlite3.connect(dated) as db:db.execute('UPDATE ZWAMESSAGE SET ZCHATSESSION=? WHERE Z_PK=2',(value,))
    o=inspect(dated)['ordering_patterns']
    assert o['last_pointer_partition']['invalid_target_session_reference']==1
    assert o['pointer_numeric_date_checks']['eligible_sessions']==1
