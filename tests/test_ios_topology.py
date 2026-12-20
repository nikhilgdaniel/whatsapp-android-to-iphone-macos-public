"""Generated typed graph cases, never a production WhatsApp schema."""
import json
import sqlite3

import pytest

from test_ios_research import reference, SECRET
from wamigrate import __version__
from wamigrate.database import ios_topology
from wamigrate.database.inspect import Inspector
from wamigrate.database.ios_research import inspect_ios_store
from wamigrate.local import MigrationError


@pytest.fixture
def parented(reference):
    with sqlite3.connect(reference) as db:
        db.execute('ALTER TABLE ZWAMESSAGE ADD COLUMN ZPARENTMESSAGE INTEGER')
        db.execute('UPDATE ZWAMESSAGE SET ZPARENTMESSAGE=1 WHERE Z_PK=2')
        db.execute('UPDATE ZWAMESSAGE SET ZPARENTMESSAGE=2 WHERE Z_PK=3')
    return reference


def inspect(path,role='companion'):
    return inspect_ios_store(path,device_role=role)


def topology(path):
    return inspect(path)['relationship_topology']


def test_parent_scope_preserves_raw_context_counts_and_source(parented):
    before=parented.read_bytes(),parented.stat().st_mtime_ns
    r=inspect(parented);t=r['relationship_topology']
    assert r['version']==__version__ and r['report_schema']==5
    assert t['parent']['states']=={'null':1,'same_session_candidate':1,'different_session_candidate':1}
    assert t['parent']['graph']['resolvable_edges']==2
    assert t['parent']['graph']['cycle_member_nodes']==0
    assert sum(c['rows'] for c in t['context_cells'])==3
    for c in t['context_cells']:
        assert sum(c['parent_states'].values())==sum(c['media_states'].values())==c['rows']
    assert SECRET not in json.dumps(t)
    assert r['ready_for_conversion'] is t['reply_and_attachment_meanings_verified'] is False
    assert (parented.read_bytes(),parented.stat().st_mtime_ns)==before


def test_parent_cycle_members_and_tails_stay_distinct(parented):
    with sqlite3.connect(parented) as db:db.execute('UPDATE ZWAMESSAGE SET ZPARENTMESSAGE=2 WHERE Z_PK=1')
    g=topology(parented)['parent']['graph']
    assert g['cycle_components']==1 and g['cycle_member_nodes']==2
    assert g['self_cycle_components']==0 and g['nodes_leading_to_cycles']==1


def test_self_reference_is_not_a_reply_or_a_media_key_collision(parented):
    with sqlite3.connect(parented) as db:db.execute('UPDATE ZWAMESSAGE SET ZPARENTMESSAGE=1 WHERE Z_PK=1')
    t=topology(parented)
    assert t['parent']['states']['self_reference']==1
    assert t['parent']['graph']['self_cycle_components']==1
    assert t['parent']['graph']['nodes_leading_to_cycles']==2
    assert t['media']['different_table_keys_are_distinct_nodes'] is True


@pytest.mark.parametrize('value,state',[(None,'null'),(0,'zero'),(-1,'negative'),(SECRET,'noninteger'),(9876543210,'unresolved_target')])
def test_parent_sentinels_and_private_unresolved_ids_are_not_coerced(parented,value,state):
    with sqlite3.connect(parented) as db:db.execute('UPDATE ZWAMESSAGE SET ZPARENTMESSAGE=? WHERE Z_PK=2',(value,))
    t=topology(parented)
    assert t['parent']['states'][state]>=1
    assert str(9876543210) not in json.dumps(t) and SECRET not in json.dumps(t)


def test_duplicate_source_and_target_keys_do_not_choose_arbitrary_parent(parented):
    with sqlite3.connect(parented) as db:
        db.execute('CREATE TABLE messages_copy AS SELECT * FROM ZWAMESSAGE')
        db.execute('INSERT INTO messages_copy SELECT * FROM ZWAMESSAGE WHERE Z_PK=1')
        db.execute('DROP TABLE ZWAMESSAGE');db.execute('ALTER TABLE messages_copy RENAME TO ZWAMESSAGE')
    t=topology(parented)
    assert t['parent']['states']['ambiguous_source_key']==2
    assert t['parent']['states']['multiple_targets']==1
    assert t['parent']['graph']['unique_nodes']==2
    assert sum(t['parent']['states'].values())==4


def test_nonpositive_source_and_invalid_session_reference_are_distinct(parented):
    with sqlite3.connect(parented) as db:
        db.execute('UPDATE ZWAMESSAGE SET Z_PK=-3 WHERE Z_PK=3')
        db.execute('UPDATE ZWAMESSAGE SET ZCHATSESSION=NULL WHERE Z_PK=1')
    p=topology(parented)['parent']
    assert p['states']['invalid_source_key']==1 and p['states']['invalid_session_reference']==1


def test_parent_absence_does_not_hide_media_diagnostics(reference):
    t=topology(reference)
    assert t['parent']=={'state':'shape_unavailable'}
    assert t['media']['state']=='candidate_bipartite_topology'
    assert all(c['parent_states']=={'unavailable':c['rows']} for c in t['context_cells'])


def test_optional_context_absence_keeps_relationship_accounting(parented):
    with sqlite3.connect(parented) as db:db.execute('ALTER TABLE ZWAMESSAGE DROP COLUMN ZFROMJID')
    t=topology(parented)
    assert t['context_available'] is False and len(t['context_cells'])==1
    assert t['context_cells'][0]['context']=='context_unavailable'
    assert t['message_rows']==3


def test_media_reverse_same_session_mismatch_is_not_reciprocity(parented):
    m=topology(parented)['media']
    assert m['message_to_media_states']=={'null':2,'reverse_other_message_same_session_candidate':1}
    assert m['media_to_message_states']=={'forward_null':1}
    assert m['attachment_files_or_media_meanings_verified'] is False


def test_shared_media_target_and_reciprocal_edge_are_separate(parented):
    with sqlite3.connect(parented) as db:db.execute('UPDATE ZWAMESSAGE SET ZMEDIAITEM=1 WHERE Z_PK=2')
    m=topology(parented)['media']
    assert m['media_targets_shared_by_unique_messages']==1 and m['message_edges_to_shared_media_targets']==2
    assert m['message_to_media_states']['reciprocal_candidate']==1
    assert m['media_to_message_states']=={'reciprocal_candidate':1}


def test_media_reverse_other_session_stays_explicit(parented):
    with sqlite3.connect(parented) as db:db.execute('UPDATE ZWAMEDIAITEM SET ZMESSAGE=3')
    assert topology(parented)['media']['message_to_media_states']['reverse_other_message_different_session_candidate']==1
    with sqlite3.connect(parented) as db:db.execute('UPDATE ZWAMESSAGE SET ZCHATSESSION=NULL WHERE Z_PK=3')
    assert topology(parented)['media']['message_to_media_states']['reverse_other_message_invalid_session']==1


@pytest.mark.parametrize('value,state',[(None,'reverse_null'),(0,'reverse_zero'),(-1,'reverse_negative'),(SECRET,'reverse_noninteger'),(9876543210,'reverse_unresolved_target')])
def test_media_reverse_missing_and_sentinel_targets_are_not_repaired(parented,value,state):
    with sqlite3.connect(parented) as db:db.execute('UPDATE ZWAMEDIAITEM SET ZMESSAGE=?',(value,))
    m=topology(parented)['media']
    assert m['message_to_media_states'][state]==1
    assert SECRET not in json.dumps(m) and str(9876543210) not in json.dumps(m)


def test_duplicate_media_keys_do_not_multiply_message_counts(parented):
    with sqlite3.connect(parented) as db:
        db.execute('CREATE TABLE media_copy AS SELECT * FROM ZWAMEDIAITEM')
        db.execute('INSERT INTO media_copy SELECT * FROM ZWAMEDIAITEM')
        db.execute('DROP TABLE ZWAMEDIAITEM');db.execute('ALTER TABLE media_copy RENAME TO ZWAMEDIAITEM')
    m=topology(parented)['media']
    assert m['message_to_media_states']['multiple_targets']==1
    assert m['media_to_message_states']=={'ambiguous_source_key':2}
    assert sum(m['message_to_media_states'].values())==3


def test_reverse_shared_message_targets_and_other_media_are_counted(parented):
    with sqlite3.connect(parented) as db:
        db.execute('INSERT INTO ZWAMEDIAITEM VALUES(2,3,2)')
        db.execute('UPDATE ZWAMESSAGE SET ZMEDIAITEM=1 WHERE Z_PK=2')
    m=topology(parented)['media']
    assert m['message_targets_shared_by_unique_media']==1 and m['media_edges_to_shared_message_targets']==2
    assert m['media_to_message_states']=={'forward_other_media_candidate':1,'reciprocal_candidate':1}


def test_text_key_affinity_is_never_coerced_into_typed_media_target(parented):
    with sqlite3.connect(parented) as db:
        db.execute('ALTER TABLE ZWAMEDIAITEM RENAME TO old_media')
        db.execute('CREATE TABLE ZWAMEDIAITEM(Z_PK TEXT,Z_ENT INTEGER,ZMESSAGE INTEGER)')
        db.execute('INSERT INTO ZWAMEDIAITEM SELECT * FROM old_media');db.execute('DROP TABLE old_media')
    m=topology(parented)['media']
    assert m['message_to_media_states']['unresolved_target']==1
    assert m['media_to_message_states']=={'invalid_source_key':1}


def test_missing_media_table_and_missing_core_shape_are_unavailable(parented):
    with sqlite3.connect(parented) as db:db.execute('DROP TABLE ZWAMEDIAITEM')
    assert topology(parented)['media']=={'state':'shape_unavailable'}
    with sqlite3.connect(parented) as db:db.execute('ALTER TABLE ZWAMESSAGE DROP COLUMN ZCHATSESSION')
    assert topology(parented)['state']=='core_shape_unavailable'


@pytest.mark.parametrize('bound',['rows','cells'])
def test_resource_limits_fail_instead_of_partial_topology(parented,monkeypatch,bound):
    monkeypatch.setattr(ios_topology,'MAX_TOPOLOGY_ROWS' if bound=='rows' else 'MAX_TOPOLOGY_CELLS',1)
    with pytest.raises(MigrationError,match='limit'):topology(parented)


def test_graph_handles_long_chains_iteratively_and_multiple_cycle_components():
    nodes=range(20000);edges={n:n-1 for n in range(1,20000)}
    g,members=ios_topology._cycles(nodes,edges)
    assert g['unique_nodes']==20000 and g['cycle_components']==0 and not members
    edges.update({0:1,19999:19999})
    g,members=ios_topology._cycles(nodes,edges)
    assert g['cycle_components']==2 and g['cycle_member_nodes']==3 and g['self_cycle_components']==1
    assert g['nodes_leading_to_cycles']==19997


def test_topology_never_queries_message_text_or_unknown_media_paths(parented):
    with sqlite3.connect(parented) as db:
        db.execute('ALTER TABLE ZWAMEDIAITEM ADD COLUMN PRIVATE_PATH TEXT')
        inspector=Inspector(db);inspector.schema()
        def authorizer(action,table,column,*_):
            return sqlite3.SQLITE_DENY if action==sqlite3.SQLITE_READ and column in ('ZTEXT','PRIVATE_PATH') else sqlite3.SQLITE_OK
        db.set_authorizer(authorizer)
        assert ios_topology.relationship_topology(inspector)['message_rows']==3


def test_empty_tables_reconcile_without_promoting_declared_primary(parented):
    with sqlite3.connect(parented) as db:
        db.execute('DELETE FROM ZWAMESSAGE');db.execute('DELETE FROM ZWAMEDIAITEM')
    r=inspect(parented,'primary');t=r['relationship_topology']
    assert t['context_cells']==[] and t['parent']['graph']['unique_nodes']==0
    assert t['media']['message_to_media_states']=={}
    assert r['primary_mode_baseline_verified'] is r['ready_for_restore'] is False


@pytest.mark.parametrize('table',['ZWAMESSAGE','ZWAMEDIAITEM'])
def test_expected_source_counts_are_independently_reconciled(parented,table):
    with sqlite3.connect(parented) as db:
        inspector=Inspector(db);inspector.schema();inspector.rows[table]+=1
        with pytest.raises(MigrationError,match='row count'):ios_topology.relationship_topology(inspector)
