"""Generated research-only SQLite examples, never a production iOS schema generator."""
import json
from pathlib import Path
import plistlib
import sqlite3

import pytest

from wamigrate.cli import main
from wamigrate.database.ios_research import inspect_ios_store
from wamigrate.local import MigrationError

SECRET='SYNTHETIC_PRIVATE_TEXT_OR_ID'


@pytest.fixture
def reference(tmp_path):
    path=tmp_path/'reference.sqlite'
    with sqlite3.connect(path) as db:
        db.executescript('''
          CREATE TABLE Z_METADATA(Z_PLIST BLOB);
          CREATE TABLE Z_PRIMARYKEY(Z_ENT INTEGER, Z_NAME TEXT, Z_SUPER INTEGER, Z_MAX INTEGER);
          CREATE TABLE ZWACHATSESSION(Z_PK INTEGER PRIMARY KEY,Z_ENT INTEGER,ZLASTMESSAGE INTEGER,ZGROUPINFO INTEGER,ZCONTACTJID TEXT);
          CREATE TABLE ZWAMESSAGE(Z_PK INTEGER PRIMARY KEY,Z_ENT INTEGER,ZCHATSESSION INTEGER,ZGROUPMEMBER INTEGER,
            ZMEDIAITEM INTEGER,ZMESSAGETYPE INTEGER,ZISFROMME INTEGER,ZFROMJID TEXT,ZTOJID TEXT,ZTEXT TEXT);
          CREATE TABLE ZWAMEDIAITEM(Z_PK INTEGER PRIMARY KEY,Z_ENT INTEGER,ZMESSAGE INTEGER);
          CREATE TABLE ZWAGROUPMEMBER(Z_PK INTEGER PRIMARY KEY,Z_ENT INTEGER,ZCHATSESSION INTEGER,ZMEMBERJID TEXT);
          INSERT INTO Z_PRIMARYKEY VALUES(1,'WAMessage',0,99),(2,'WAChatSession',0,99),(3,'WAMediaItem',0,99),(4,'WAGroupMember',0,99);
          INSERT INTO ZWACHATSESSION VALUES(1,2,1,NULL,'synthetic@lid'),(2,2,3,NULL,'synthetic@g.us');
          INSERT INTO ZWAMEDIAITEM VALUES(1,3,2);
          INSERT INTO ZWAGROUPMEMBER VALUES(1,4,2,'synthetic@s.whatsapp.net');
        ''')
        db.execute('INSERT INTO Z_METADATA VALUES(?)',(plistlib.dumps({'NSStoreUUID':SECRET,
                     'NSStoreModelVersionHashes':{'WAMessage':b'a'*32,'WAChatSession':b'b'*32}}),))
        db.executemany('INSERT INTO ZWAMESSAGE VALUES(?,?,?,?,?,?,?,?,?,?)',[
            (1,1,1,None,1,0,1,SECRET,'synthetic@lid',SECRET),
            (2,1,1,0,None,1,0,'synthetic@s.whatsapp.net',SECRET,SECRET),
            (3,1,2,1,None,0,0,'synthetic@lid',None,SECRET)])
        db.execute('CREATE TABLE "'+SECRET+'"(value TEXT)')
        db.execute('INSERT INTO "'+SECRET+'" VALUES(?)',(SECRET,))
    return path


def inspect(path, **kwargs):
    return inspect_ios_store(path,device_role='companion',**kwargs)


def link(report, column, source='ZWAMESSAGE'):
    return next(r for r in report['candidate_relationships'] if r['source']==source and r['column']==column)


def test_reference_only_role_and_aggregate_privacy_leave_source_unchanged(reference):
    before=reference.read_bytes(),reference.stat().st_mtime_ns
    report=inspect(reference)
    assert report['status']=='reference_only' and report['device_role']=='companion'
    assert report['metadata']['entity_hash_entries']==2
    assert report['known_tables']['ZWAMESSAGE']['rows']==3
    assert report['unknown_ordinary_tables']==1
    assert report['known_tables']['ZWAGROUPINFO']=={'present':False}
    assert report['namespace_shapes']['ZWACHATSESSION.ZCONTACTJID']=={'g.us':1,'lid':1}
    assert SECRET not in json.dumps(report)
    for key in ('active_account_verified','same_account_as_android_verified','primary_mode_baseline_verified',
                'ready_for_conversion','ready_for_restore','source_modified'):
        assert report[key] is False
    assert (reference.read_bytes(),reference.stat().st_mtime_ns)==before


def test_links_preserve_null_zero_unresolved_and_reverse_scope(reference):
    with sqlite3.connect(reference) as db:
        db.execute('UPDATE ZWAMESSAGE SET ZCHATSESSION=999 WHERE Z_PK=2')
        db.execute('UPDATE ZWACHATSESSION SET ZLASTMESSAGE=3 WHERE Z_PK=1')
    report=inspect(reference)
    row=link(report,'ZCHATSESSION')
    assert row['matched_source_rows']==2 and row['unmatched_nonnull_rows']==1
    group=link(report,'ZGROUPMEMBER')
    assert group['null_rows']==1 and group['zero_rows']==1 and group['matched_source_rows']==1
    assert report['candidate_pointer_scope_checks'][0]['positive_resolved_rows_without_matching_reverse']==1
    assert report['candidate_pointer_scope_checks'][1]['positive_resolved_rows_without_matching_reverse']==1
    assert report['relationship_meanings_verified'] is False


def test_codes_and_namespaces_never_export_unexpected_text_or_numbers(reference):
    with sqlite3.connect(reference) as db:
        db.execute('UPDATE ZWAMESSAGE SET ZMESSAGETYPE=?,ZISFROMME=?,ZFROMJID=? WHERE Z_PK=1',(SECRET,9876543210,SECRET+'@'+SECRET))
    report=inspect(reference)
    assert report['message_type_codes']['outside_observed_numeric_range_or_noninteger']==1
    assert report['direction_codes']['outside_observed_numeric_range_or_noninteger']==1
    assert SECRET not in json.dumps(report) and '9876543210' not in json.dumps(report)
    assert report['message_type_codes']['meanings_verified'] is False


@pytest.mark.parametrize('role',['primary','unknown'])
def test_declared_role_never_promotes_primary_or_conversion_readiness(reference,role):
    report=inspect_ios_store(reference,device_role=role)
    assert report['device_role']==role and report['device_role_evidence']=='caller_declared_not_inferred'
    assert report['primary_mode_baseline_verified'] is report['ready_for_conversion'] is False


def test_missing_or_invalid_role_is_refused(reference):
    with pytest.raises(TypeError):inspect_ios_store(reference)
    with pytest.raises(MigrationError):inspect_ios_store(reference,device_role=SECRET)


@pytest.mark.parametrize('mutation',['missing','view'])
def test_missing_or_view_based_core_shape_cannot_be_promoted(reference,mutation):
    with sqlite3.connect(reference) as db:
        db.execute('DROP TABLE Z_PRIMARYKEY')
        if mutation=='view':db.execute('CREATE VIEW Z_PRIMARYKEY AS SELECT 1 AS Z_ENT')
    with pytest.raises(MigrationError,match='ordinary-table'):inspect(reference)


@pytest.mark.parametrize('payload,state',[(b'bad','unreadable_plist'),
    (plistlib.dumps([]),'unsupported_plist_shape'),(plistlib.dumps({}),'model_hashes_unavailable'),
    (b'x'*(1024**2+1),'metadata_exceeds_research_limit')])
def test_unknown_metadata_is_reported_without_guessing_or_leaking(reference,payload,state):
    with sqlite3.connect(reference) as db:db.execute('UPDATE Z_METADATA SET Z_PLIST=?',(payload,))
    assert inspect(reference)['metadata']['state']==state


def test_unregistered_entity_and_invalid_primary_key_are_counted(reference):
    with sqlite3.connect(reference) as db:db.execute('UPDATE ZWAMESSAGE SET Z_ENT=-999,Z_PK=-1 WHERE Z_PK=1')
    row=inspect(reference)['known_tables']['ZWAMESSAGE']
    assert row['unregistered_entity_rows']==1 and row['nonpositive_or_noninteger_primary_keys']==1
    assert row['nonpositive_or_noninteger_entity_ids']==1


def test_cli_private_report_is_reference_only_even_with_primary_role(reference,tmp_path,capsys):
    assert main(['ios-inspect',str(reference),'--device-role','primary','--work-dir',str(tmp_path/'work'),'--json'])==0
    result=json.loads(capsys.readouterr().out)
    report=Path(result['run'])/'migration-report.json'
    assert report.stat().st_mode & 0o777==0o600
    assert result['report']['status']=='reference_only' and SECRET not in json.dumps(result)
    assert result['report']['primary_mode_baseline_verified'] is False
