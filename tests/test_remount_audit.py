"""Generated remount signatures; never edits a real historical catalog."""
import hashlib
import json
from pathlib import Path
import sqlite3

import pytest

from test_backup_catalog import tree, state, SECRET
from wamigrate.backup.catalog import create_catalog, verify_catalog
from wamigrate.backup.remount import audit_remount
from wamigrate.backup import remount as module
from wamigrate.local import MigrationError


@pytest.fixture
def remounted(tmp_path):
    source=tree(tmp_path);run,_=create_catalog(source,tmp_path/'catalogs')
    # Simulate the historical OS number in generated evidence, not the current OS.
    with sqlite3.connect(run/'catalog.sqlite') as db:
        for path,encoded in db.execute('SELECT path,signature FROM entries').fetchall():
            info=json.loads(encoded);info[0]+=999
            db.execute('UPDATE entries SET signature=? WHERE path=?',(json.dumps(info),path))
    p=run/'binding.private.json';b=json.loads(p.read_text());b['root_identity'][0]+=999
    b['catalog_sha256']=hashlib.sha256((run/'catalog.sqlite').read_bytes()).hexdigest();p.write_text(json.dumps(b))
    return source,run


def audit(pair,tmp_path):return audit_remount(*pair,tmp_path/'reports')


def test_explicit_audit_reads_current_bytes_preserves_old_binding_and_strict_verifier(remounted,tmp_path):
    source,old=remounted;before=state(source)
    evidence={p:p.read_bytes() for p in (old/'catalog.sqlite',old/'binding.private.json')}
    run,r=audit(remounted,tmp_path)
    assert r['status']=='remount_content_audit_match' and r['files_hashed']==2
    assert r['current_source_bytes_match_saved_catalog'] is True
    assert r['metadata_excluding_os_device_number_match'] is True
    for key in ('historical_binding_modified','stable_volume_identity_verified','strict_catalog_verification_passed',
                'full_backup_verified','copy_protection_verified','recovery_verified','ready_for_restore','source_modified'):
        assert r[key] is False
    assert SECRET not in json.dumps(r) and state(source)==before
    assert all(p.read_bytes()==value for p,value in evidence.items())
    assert (run/'audit-report.json').stat().st_mode&0o777==0o600
    with pytest.raises(MigrationError,match='different source'):verify_catalog(source,old)


@pytest.mark.parametrize('change',['content','mode','extra','missing'])
def test_any_non_device_change_is_refused(remounted,tmp_path,change):
    source,_=remounted;path=source/SECRET/'data'
    if change=='content':path.write_bytes(b'CHANGEDDATA')
    elif change=='mode':path.chmod(0o400)
    elif change=='extra':(source/'extra').write_bytes(b'x')
    else:path.rename(tmp_path/'retained-generated-payload')
    with pytest.raises(MigrationError):audit(remounted,tmp_path)
    assert not (tmp_path/'reports').exists()


def test_changed_root_inode_and_alias_path_refused(remounted,tmp_path):
    source,old=remounted;p=old/'binding.private.json';b=json.loads(p.read_text());b['root_identity'][1]+=1;p.write_text(json.dumps(b))
    with pytest.raises(MigrationError,match='inode'):audit(remounted,tmp_path)
    alias=tmp_path/'alias';alias.symlink_to(source,target_is_directory=True)
    with pytest.raises(MigrationError,match='original recorded'):audit_remount(alias,old,tmp_path/'reports')


def test_unchanged_device_number_requires_strict_verifier(tmp_path):
    source=tree(tmp_path);run,_=create_catalog(source,tmp_path/'work')
    with pytest.raises(MigrationError,match='use strict'):audit_remount(source,run,tmp_path/'reports')


@pytest.mark.parametrize('target',['source','catalog'])
def test_output_never_nested_in_inputs(remounted,tmp_path,target):
    work=(remounted[0] if target=='source' else remounted[1])/'report'
    with pytest.raises(MigrationError,match='outside'):audit_remount(*remounted,work)
    assert not work.exists()


def test_saved_catalog_hash_mismatch_refused_before_source_payload_read(remounted,tmp_path,monkeypatch):
    (remounted[1]/'catalog.sqlite').write_bytes(b'not the saved catalog')
    def forbidden(*_):raise AssertionError('source walk must not start')
    monkeypatch.setattr(module._TreeRead,'walk',forbidden)
    with pytest.raises(MigrationError,match='changed after'):audit(remounted,tmp_path)


def test_malformed_saved_entries_rejected_before_source_walk(remounted,tmp_path,monkeypatch):
    _,run=remounted
    with sqlite3.connect(run/'catalog.sqlite') as db:db.execute("UPDATE entries SET signature='malformed' WHERE kind='file'")
    p=run/'binding.private.json';b=json.loads(p.read_text());b['catalog_sha256']=hashlib.sha256((run/'catalog.sqlite').read_bytes()).hexdigest();p.write_text(json.dumps(b))
    def forbidden(*_):raise AssertionError('source walk must not start')
    monkeypatch.setattr(module._TreeRead,'walk',forbidden)
    with pytest.raises(MigrationError,match='metadata'):audit(remounted,tmp_path)


def test_binding_changed_during_source_walk_is_retained_but_no_receipt(remounted,tmp_path,monkeypatch):
    original=module._TreeRead._file;changed=False
    def mutate(*args):
        nonlocal changed
        row=original(*args)
        if not changed:
            changed=True;p=remounted[1]/'binding.private.json';p.write_text(p.read_text()+' ')
        return row
    monkeypatch.setattr(module._TreeRead,'_file',mutate)
    with pytest.raises(MigrationError,match='changed during comparison'):audit(remounted,tmp_path)
    assert not (tmp_path/'reports').exists()


@pytest.mark.parametrize('limit',[0,-1,float('nan'),float('inf')])
def test_invalid_time_limits_refused(remounted,tmp_path,limit):
    with pytest.raises(MigrationError,match='finite and positive'):audit_remount(*remounted,tmp_path/'reports',timeout_seconds=limit)


def test_cli_returns_aggregate_current_audit_without_identifiers(remounted,tmp_path,capsys):
    from wamigrate.cli import main
    assert main(['backup','catalog','audit-remount',str(remounted[0]),str(remounted[1]),'--work-dir',str(tmp_path/'reports'),'--json'])==0
    r=json.loads(capsys.readouterr().out)['report']
    assert SECRET not in json.dumps(r) and r['current_source_bytes_match_saved_catalog']
    assert r['ready_for_restore'] is False
