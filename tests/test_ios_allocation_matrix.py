"""Generated negative cases for observations, never production allocation rules."""
import json
import sqlite3

import pytest

from test_ios_research import reference, SECRET
from wamigrate.database import ios_coredata, ios_matrix
from wamigrate.database.inspect import Inspector
from wamigrate.database.ios_research import inspect_ios_store
from wamigrate.local import MigrationError


def inspect(path):
    return inspect_ios_store(path,device_role='companion')


def allocation(path):
    return inspect(path)['coredata_allocation_research']


def matrix(path):
    return inspect(path)['message_context_matrix']


def test_consistent_metadata_observations_never_allocate_or_promote_readiness(reference):
    before=reference.read_bytes(),reference.stat().st_mtime_ns
    r=inspect(reference);a=r['coredata_allocation_research']
    assert a['unique_valid_entity_ids']==a['root_entities']==4
    assert a['root_counters_below_observed_keys']==0
    assert a['allocation_rules_verified'] is a['safe_next_key_available'] is r['ready_for_conversion'] is False
    assert SECRET not in json.dumps(a)
    assert (reference.read_bytes(),reference.stat().st_mtime_ns)==before


def test_low_root_counter_is_detected_without_exposing_keys(reference):
    with sqlite3.connect(reference) as db:db.execute('UPDATE Z_PRIMARYKEY SET Z_MAX=1 WHERE Z_ENT=1')
    assert allocation(reference)['root_counters_below_observed_keys']==1


def test_child_counter_is_not_treated_as_an_independent_allocator(reference):
    with sqlite3.connect(reference) as db:
        db.execute("INSERT INTO Z_PRIMARYKEY VALUES(5,'SyntheticChild',1,0)")
        db.execute('INSERT INTO ZWAMESSAGE(Z_PK,Z_ENT) VALUES(50,5)')
    a=allocation(reference)
    assert a['nonroot_entities']==1 and a['maximum_observed_hierarchy_depth']==1
    assert a['root_counters_below_observed_keys']==0
    assert a['safe_next_key_available'] is False


def test_cycle_and_descendants_remain_unresolved(reference):
    with sqlite3.connect(reference) as db:
        db.execute('UPDATE Z_PRIMARYKEY SET Z_SUPER=5 WHERE Z_ENT=1')
        db.execute("INSERT INTO Z_PRIMARYKEY VALUES(5,'SyntheticCycle',1,0),(6,'SyntheticTail',5,0)")
    a=allocation(reference)
    assert a['cycle_entities']==2 and a['entities_without_resolved_root']==3
    assert a['rows_without_resolved_root']==3


def test_missing_parent_and_duplicate_metadata_never_choose_largest_counter(reference):
    with sqlite3.connect(reference) as db:db.execute('UPDATE Z_PRIMARYKEY SET Z_SUPER=999 WHERE Z_ENT=1')
    assert allocation(reference)['entities_without_resolved_root']==1
    with sqlite3.connect(reference) as db:db.execute("INSERT INTO Z_PRIMARYKEY VALUES(1,'DifferentName',0,999999)")
    a=allocation(reference)
    assert a['duplicate_entity_id_groups']==1 and a['rows_with_unknown_or_ambiguous_entity']==3
    assert a['root_counters_compared']==3


@pytest.mark.parametrize('column,value,key',[
    ('Z_ENT',-1,'invalid_entity_id_rows'),('Z_ENT',9876543210,'invalid_entity_id_rows'),
    ('Z_NAME',None,'invalid_name_rows'),('Z_SUPER',-1,'invalid_parent_rows'),
    ('Z_SUPER',SECRET,'invalid_parent_rows'),('Z_MAX',-1,'invalid_counter_rows'),
    ('Z_MAX',SECRET,'invalid_counter_rows')])
def test_unsupported_metadata_is_counted_not_normalized_or_leaked(reference,column,value,key):
    with sqlite3.connect(reference) as db:db.execute(f'UPDATE Z_PRIMARYKEY SET {column}=? WHERE Z_ENT=1',(value,))
    a=allocation(reference)
    assert a[key]==1 and a['safe_next_key_available'] is False
    assert SECRET not in json.dumps(a) and '9876543210' not in json.dumps(a)


def test_unknown_entity_tables_are_included_in_counter_observations_without_names(reference):
    with sqlite3.connect(reference) as db:
        db.execute(f'CREATE TABLE "{SECRET}_entity"(Z_PK INTEGER,Z_ENT INTEGER)')
        db.execute(f'INSERT INTO "{SECRET}_entity" VALUES(1000,1)')
    a=allocation(reference)
    assert a['entities_observed_in_multiple_tables']==1 and a['root_counters_below_observed_keys']==1
    assert SECRET not in json.dumps(a)


def test_unknown_and_invalid_record_entity_ids_remain_separate(reference):
    with sqlite3.connect(reference) as db:
        db.execute('UPDATE ZWAMESSAGE SET Z_ENT=999 WHERE Z_PK=1')
        db.execute('UPDATE ZWAMESSAGE SET Z_ENT=-1 WHERE Z_PK=2')
    a=allocation(reference)
    assert a['rows_with_unknown_or_ambiguous_entity']==1 and a['invalid_record_key_or_entity_rows']==1


def test_missing_counter_shape_does_not_default_to_zero(reference):
    with sqlite3.connect(reference) as db:db.execute('ALTER TABLE Z_PRIMARYKEY DROP COLUMN Z_MAX')
    assert allocation(reference)=={'state':'metadata_shape_unavailable','allocation_rules_verified':False}


@pytest.mark.parametrize('bound',['entities','tables','cells'])
def test_resource_bounds_refuse_incomplete_results(reference,monkeypatch,bound):
    if bound=='entities':monkeypatch.setattr(ios_coredata,'MAX_ENTITIES',1)
    elif bound=='tables':monkeypatch.setattr(ios_coredata,'MAX_ENTITY_TABLES',1)
    else:monkeypatch.setattr(ios_matrix,'MAX_MATRIX_CELLS',1)
    with pytest.raises(MigrationError,match='limit'):inspect(reference)


def test_joint_matrix_reconciles_all_rows_without_meaning_labels(reference):
    m=matrix(reference)
    assert m['message_rows']==3 and sum(c['rows'] for c in m['cells'])==3
    assert {c['context'] for c in m['cells']}=={'peer_namespace','group_namespace'}
    assert m['type_and_sender_meanings_verified'] is False and SECRET not in json.dumps(m)


def test_joint_counts_prevent_inferring_types_from_direction_marginals(reference):
    with sqlite3.connect(reference) as db:
        db.executemany('INSERT INTO ZWAMESSAGE(Z_PK,ZCHATSESSION,ZMESSAGETYPE,ZISFROMME) VALUES(?,2,?,?)',[(4,6,0),(5,10,0),(6,0,1)])
    m=matrix(reference)
    selected=[c for c in m['cells'] if c['context']=='group_namespace' and c['member_state']=='null' and c['direction_code']==0]
    assert {(c['type_code'],c['rows']) for c in selected}=={(6,1),(10,1)}
    assert sum(c['rows'] for c in m['cells'])==6


def test_null_invalid_and_out_of_range_codes_never_escape_as_raw_values(reference):
    with sqlite3.connect(reference) as db:
        db.execute('UPDATE ZWAMESSAGE SET ZMESSAGETYPE=?,ZISFROMME=NULL WHERE Z_PK=1',(SECRET,))
        db.execute('UPDATE ZWAMESSAGE SET ZMESSAGETYPE=9876543210,ZISFROMME=-5 WHERE Z_PK=2')
        db.execute('UPDATE ZWAMESSAGE SET ZMESSAGETYPE=NULL,ZISFROMME=? WHERE Z_PK=3',(SECRET,))
    m=matrix(reference)
    assert {(c['type_code'],c['direction_code']) for c in m['cells']}=={('noninteger','null'),('outside_range','outside_range'),('null','noninteger')}
    assert SECRET not in json.dumps(m) and '9876543210' not in json.dumps(m)


def test_duplicate_or_missing_session_keys_never_multiply_messages(reference):
    with sqlite3.connect(reference) as db:
        db.execute('UPDATE ZWAMESSAGE SET ZCHATSESSION=999 WHERE Z_PK=1')
        db.execute('CREATE TABLE sessions_copy AS SELECT * FROM ZWACHATSESSION')
        db.execute('DROP TABLE ZWACHATSESSION');db.execute('ALTER TABLE sessions_copy RENAME TO ZWACHATSESSION')
        db.execute("INSERT INTO ZWACHATSESSION(Z_PK,ZCONTACTJID) VALUES(2,'different@g.us')")
    m=matrix(reference)
    assert m['message_rows']==3 and {c['context'] for c in m['cells']}=={'missing_session','ambiguous_session','peer_namespace'}


def test_multiple_and_wrong_session_member_targets_stay_distinct(reference):
    with sqlite3.connect(reference) as db:db.execute('UPDATE ZWAGROUPMEMBER SET ZCHATSESSION=1')
    assert any(c['member_state']=='different_session_candidate' for c in matrix(reference)['cells'])
    with sqlite3.connect(reference) as db:
        db.execute('CREATE TABLE members_copy AS SELECT * FROM ZWAGROUPMEMBER')
        db.execute('DROP TABLE ZWAGROUPMEMBER');db.execute('ALTER TABLE members_copy RENAME TO ZWAGROUPMEMBER')
        db.execute("INSERT INTO ZWAGROUPMEMBER VALUES(1,4,2,'different@lid')")
    m=matrix(reference)
    assert m['message_rows']==3 and any(c['member_state']=='multiple_targets' for c in m['cells'])


def test_missing_context_columns_are_unavailable(reference):
    with sqlite3.connect(reference) as db:db.execute('ALTER TABLE ZWAMESSAGE DROP COLUMN ZISFROMME')
    assert matrix(reference)=={'state':'shape_unavailable','type_and_sender_meanings_verified':False}


def test_new_audits_do_not_read_message_text(reference):
    with sqlite3.connect(reference) as db:
        inspector=Inspector(db);inspector.schema()
        def authorizer(action,table,column,*_):
            return sqlite3.SQLITE_DENY if action==sqlite3.SQLITE_READ and table=='ZWAMESSAGE' and column=='ZTEXT' else sqlite3.SQLITE_OK
        db.set_authorizer(authorizer)
        assert ios_coredata.coredata_inventory(inspector)['state']=='candidate_metadata_observed'
        assert ios_matrix.message_context_matrix(inspector)['message_rows']==3
