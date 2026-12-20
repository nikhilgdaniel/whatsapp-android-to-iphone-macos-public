"""Generated identity/context evidence, never a production migration schema or identity oracle."""
import json
from pathlib import Path
import sqlite3

import pytest

from test_ios_research import reference, SECRET
from wamigrate.cli import main
from wamigrate.database import ios_identities as identities, ios_research as research
from wamigrate.database.ios_identities import read_lid_reference
from wamigrate.local import MigrationError


@pytest.fixture
def lid_reference(tmp_path):
    path=tmp_path/'identity.sqlite'
    with sqlite3.connect(path) as db:
        db.execute(f'CREATE TABLE "{SECRET}" (Z_PK INTEGER PRIMARY KEY,Z_ENT INTEGER,ZIDENTIFIER TEXT,ZPHONENUMBER TEXT)')
        db.executemany(f'INSERT INTO "{SECRET}" VALUES(?,1,?,?)',[(n,lid,phone) for n,(lid,phone) in enumerate([
            ('101@lid','201'),('102@lid',None),('103@lid','203'),('104@lid','204'),('105@lid','204')],start=1)])
    return path


def add_pair(path,lid,phone):
    with sqlite3.connect(path) as db:db.execute(f'INSERT INTO "{SECRET}"(Z_ENT,ZIDENTIFIER,ZPHONENUMBER) VALUES(1,?,?)',(lid,phone))


def observe(reference,lid_reference):
    return research.inspect_ios_store(reference,device_role='companion',lid_database=lid_reference)


def test_pair_observations_preserve_ambiguity_and_keep_values_private(lid_reference):
    before=lid_reference.read_bytes(),lid_reference.stat().st_mtime_ns
    evidence=read_lid_reference(lid_reference);r=evidence.report
    assert r['rows']==5 and r['pair_rows']==4 and r['phone_null_rows']==1
    assert r['distinct_pair_candidates']==4 and r['one_to_one_pair_candidates']==2
    assert r['phone_candidates_with_multiple_lids']==1
    assert r['identity_equivalence_verified'] is r['ready_for_conversion'] is False
    encoded=json.dumps(r)
    assert SECRET not in encoded and '101@lid' not in encoded and '"201"' not in encoded
    assert (lid_reference.read_bytes(),lid_reference.stat().st_mtime_ns)==before


def test_duplicate_rows_do_not_create_new_pairs_and_leading_zeros_are_preserved(lid_reference):
    add_pair(lid_reference,'101@lid','201');add_pair(lid_reference,'106@lid','00201')
    r=read_lid_reference(lid_reference).report
    assert r['pair_rows']==6 and r['distinct_pair_candidates']==5 and r['duplicate_pair_rows']==1
    assert r['phone_candidates_with_multiple_lids']==1 and r['one_to_one_pair_candidates']==3


def test_combined_coverage_distinguishes_unseen_missing_and_conflicting_candidates(reference,lid_reference):
    with sqlite3.connect(reference) as db:
        db.execute("UPDATE ZWACHATSESSION SET ZCONTACTJID='101@lid' WHERE Z_PK=1")
        db.execute("UPDATE ZWAGROUPMEMBER SET ZMEMBERJID='104@lid'")
        db.executemany('INSERT INTO ZWACHATSESSION(Z_PK,ZCONTACTJID) VALUES(?,?)',[(3,'102@lid'),(4,'999@lid'),(5,'201@s.whatsapp.net')])
    r=observe(reference,lid_reference)
    coverage=r['identity_reference_coverage']
    assert coverage['ZWACHATSESSION.ZCONTACTJID']['by_candidate_state']=={
        'lid_single_pair_candidate':1,'lid_known_without_phone':1,'lid_not_found':1,
        'phone_single_pair_candidate':1,'other_or_missing':1}
    assert coverage['ZWAGROUPMEMBER.ZMEMBERJID']['by_candidate_state']=={'lid_conflicting_pair_candidates':1}
    assert r['active_account_verified'] is r['same_account_as_android_verified'] is r['ready_for_conversion'] is False
    assert SECRET not in json.dumps(r) and '101@lid' not in json.dumps(r)


def test_one_lid_with_multiple_phones_is_not_resolved_by_first_match(reference,lid_reference):
    add_pair(lid_reference,'101@lid','202')
    with sqlite3.connect(reference) as db:db.execute("UPDATE ZWACHATSESSION SET ZCONTACTJID='101@lid' WHERE Z_PK=1")
    r=observe(reference,lid_reference)
    assert r['lid_reference']['lid_candidates_with_multiple_phones']==1
    assert r['identity_reference_coverage']['ZWACHATSESSION.ZCONTACTJID']['by_candidate_state']['lid_conflicting_pair_candidates']==1


@pytest.mark.parametrize('identifier,phone,bucket',[
    (SECRET,'201','unrecognized_lid_shape_rows'),('notnumeric@lid','201','unrecognized_lid_shape_rows'),
    ('106@lid','+201','unrecognized_phone_shape_rows'),('106@lid','201@s.whatsapp.net','unrecognized_phone_shape_rows'),
    ('106@lid','٢٠١','unrecognized_phone_shape_rows')])
def test_unrecognized_field_shapes_are_not_coerced(lid_reference,identifier,phone,bucket):
    add_pair(lid_reference,identifier,phone)
    r=read_lid_reference(lid_reference).report
    assert r[bucket]==1 and r['pair_rows']==4
    assert SECRET not in json.dumps(r) and '+201' not in json.dumps(r)


@pytest.mark.parametrize('variant',['ambiguous','view'])
def test_unknown_or_ambiguous_ordinary_shapes_never_choose_by_row_count(reference,lid_reference,variant):
    with sqlite3.connect(lid_reference) as db:
        if variant=='ambiguous':db.execute('CREATE TABLE other(Z_PK INTEGER,Z_ENT INTEGER,ZIDENTIFIER TEXT,ZPHONENUMBER TEXT)')
        else:
            db.execute(f'DROP TABLE "{SECRET}"')
            db.execute(f'CREATE VIEW "{SECRET}" AS SELECT 1 Z_PK,1 Z_ENT,\'101@lid\' ZIDENTIFIER,\'201\' ZPHONENUMBER')
    r=observe(reference,lid_reference)
    assert r['lid_reference']['state']==('ambiguous_shape_not_selected' if variant=='ambiguous' else 'shape_unavailable')
    assert r['identity_reference_coverage']['ZWACHATSESSION.ZCONTACTJID']=={'state':'identity_shape_unavailable'}


def test_pair_and_coverage_row_limits_are_enforced(reference,lid_reference,monkeypatch):
    monkeypatch.setattr(identities,'MAX_PAIR_ROWS',1)
    with pytest.raises(MigrationError,match='row limit'):read_lid_reference(lid_reference)
    monkeypatch.setattr(identities,'MAX_PAIR_ROWS',100000)
    monkeypatch.setattr(identities,'MAX_REFERENCE_ROWS',1)
    with pytest.raises(MigrationError,match='row limit'):observe(reference,lid_reference)


def test_changed_lid_input_after_read_rejects_combined_cli_report(reference,lid_reference,tmp_path,monkeypatch,capsys):
    original=research.group_context
    def changed(inspector):
        add_pair(lid_reference,'777@lid','888')
        return original(inspector)
    monkeypatch.setattr(research,'group_context',changed)
    work=tmp_path/'work'
    assert main(['ios-inspect',str(reference),'--lid-database',str(lid_reference),'--device-role','companion','--work-dir',str(work),'--json'])==1
    output=capsys.readouterr()
    assert not work.exists() and not output.out and SECRET not in output.err


def test_identical_or_hardlinked_inputs_are_refused(reference,tmp_path):
    with pytest.raises(MigrationError,match='distinct'):observe(reference,reference)
    alias=tmp_path/'alias.sqlite';alias.hardlink_to(reference)
    with pytest.raises(MigrationError,match='distinct'):observe(reference,alias)


def test_group_member_context_partitions_every_null_sentinel_wrong_and_unresolved_case(reference):
    with sqlite3.connect(reference) as db:
        db.execute("INSERT INTO ZWAGROUPMEMBER VALUES(2,4,1,'999@lid')")
        for n,value in enumerate([None,0,-1,SECRET,999,2],start=10):
            db.execute('INSERT INTO ZWAMESSAGE(Z_PK,ZCHATSESSION,ZGROUPMEMBER,ZMESSAGETYPE,ZISFROMME) VALUES(?,2,?,0,0)',(n,value))
    context=research.inspect_ios_store(reference,device_role='companion')['group_context']
    assert context['group_namespace_message_rows']==7
    assert list(context['member_link_partition'].values())==[1]*7
    assert context['sender_identity_verified'] is context['current_membership_verified'] is False
    assert SECRET not in json.dumps(context)


def test_group_sender_fields_can_match_different_context_values(reference):
    with sqlite3.connect(reference) as db:
        db.execute("UPDATE ZWAMESSAGE SET ZFROMJID='synthetic@g.us' WHERE Z_PK=3")
        db.execute("INSERT INTO ZWAMESSAGE(Z_PK,ZCHATSESSION,ZGROUPMEMBER,ZFROMJID,ZMESSAGETYPE,ZISFROMME) VALUES(4,2,1,'synthetic@s.whatsapp.net',0,0)")
    context=research.inspect_ios_store(reference,device_role='companion')['group_context']
    assert context['jid_literal_comparisons']['ZFROMJID.equals_session_contact']==1
    assert context['jid_literal_comparisons']['ZFROMJID.equals_linked_member']==1
    assert context['sender_identity_verified'] is False


def test_duplicate_member_targets_are_counted_without_multiplying_group_messages(reference):
    with sqlite3.connect(reference) as db:
        db.execute('CREATE TABLE members_copy AS SELECT * FROM ZWAGROUPMEMBER')
        db.execute('DROP TABLE ZWAGROUPMEMBER');db.execute('ALTER TABLE members_copy RENAME TO ZWAGROUPMEMBER')
        db.execute("INSERT INTO ZWAGROUPMEMBER VALUES(1,4,1,'999@lid')")
    r=research.inspect_ios_store(reference,device_role='companion')
    assert r['group_context']['group_namespace_message_rows']==1
    assert sum(r['group_context']['member_link_partition'].values())==1
    assert r['group_context']['positive_member_links_with_multiple_target_rows']==1
    assert any(link['join_extra_rows'] for link in r['candidate_relationships'])


def test_missing_group_shape_and_direction_columns_remain_explicit(reference):
    with sqlite3.connect(reference) as db:db.execute('ALTER TABLE ZWAMESSAGE DROP COLUMN ZISFROMME')
    context=research.inspect_ios_store(reference,device_role='companion')['group_context']
    assert context['direction_context_available'] is False and context['direction_null_or_outside_reported_range_rows'] is None
    with sqlite3.connect(reference) as db:db.execute('ALTER TABLE ZWAMESSAGE DROP COLUMN ZGROUPMEMBER')
    assert research.inspect_ios_store(reference,device_role='companion')['group_context']=={'state':'shape_unavailable'}
