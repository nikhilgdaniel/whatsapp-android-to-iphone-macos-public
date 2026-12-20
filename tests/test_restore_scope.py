"""Generated restore-preflight failures; every transport is a recording fake."""
from datetime import timedelta, timezone
import os
import plistlib
import sqlite3
import stat

import pytest

from backup_fixture import GROUP, SECRET, file_id, mbfile
from test_guarded_restore import setup, DEVICE, NOW, Transport, run, phrase, edit_status
from test_converter_v0 import android
from test_interpretation import source
from wamigrate.local import MigrationError
from wamigrate.restore.guarded import plan_restore


def backup(setup):
    return setup[0]/'backup'/SECRET


def add_record(root, domain, path, data=b'generated fixture only', *, directory=False):
    with sqlite3.connect(root/'Manifest.db') as db:
        for i in range(len(path.split('/'))):
            parent='/'.join(path.split('/')[:i])
            db.execute('INSERT OR IGNORE INTO Files VALUES (?,?,?,?,?)',
                       (file_id(domain,parent),domain,parent,2,mbfile(parent,0,stat.S_IFDIR|0o755)))
        ident=file_id(domain,path)
        flags,mode=(2,stat.S_IFDIR|0o755) if directory else (1,stat.S_IFREG|0o644)
        db.execute('INSERT INTO Files VALUES (?,?,?,?,?)',(ident,domain,path,flags,mbfile(path,0 if directory else len(data),mode)))
    if not directory:
        (root/ident[:2]).mkdir(exist_ok=True)
        (root/ident[:2]/ident).write_bytes(data)


@pytest.mark.parametrize('domain,path,directory',[
    ('HomeDomain','Library/Preferences/synthetic.plist',False),
    (GROUP,'Message/Media/synthetic.jpg',False),
    (GROUP,'UnrelatedDirectory',True),
])
def test_added_records_refused_even_though_chat_store_hash_is_unchanged(setup,tmp_path,domain,path,directory):
    add_record(backup(setup),domain,path,directory=directory)
    transport=Transport()
    with pytest.raises(MigrationError,match='scope'):
        run(setup,tmp_path,transport=transport,execute=True,reader=lambda _: 'unused')
    assert not transport.calls


@pytest.mark.parametrize('location',['root','shard'])
def test_unlisted_physical_files_refused(setup,tmp_path,location):
    root=backup(setup)
    parent=root if location=='root' else root/file_id(GROUP,'ChatStorage.sqlite')[:2]
    (parent/'unlisted').write_bytes(b'generated only')
    transport=Transport()
    with pytest.raises(MigrationError,match='unexpected files'):
        run(setup,tmp_path,transport=transport)
    assert not transport.calls


def test_nonempty_sidecar_refused(setup,tmp_path):
    root=backup(setup);path='ChatStorage.sqlite-wal';ident=file_id(GROUP,path)
    (root/ident[:2]/ident).write_bytes(b'x')
    with sqlite3.connect(root/'Manifest.db') as db:
        db.execute('UPDATE Files SET file=? WHERE fileID=?',(mbfile(path,1,stat.S_IFREG|0o644),ident))
    transport=Transport()
    with pytest.raises(MigrationError):run(setup,tmp_path,transport=transport)
    assert not transport.calls


def test_incomplete_empty_sidecar_pair_refused(setup,tmp_path):
    root=backup(setup);ident=file_id(GROUP,'ChatStorage.sqlite-shm')
    with sqlite3.connect(root/'Manifest.db') as db:db.execute('DELETE FROM Files WHERE fileID=?',(ident,))
    (root/ident[:2]/ident).rename(tmp_path/'retained-sidecar')
    transport=Transport()
    with pytest.raises(MigrationError,match='both empty sidecars'):
        run(setup,tmp_path,transport=transport)
    assert not transport.calls


def test_payload_hardlink_refused(setup,tmp_path):
    root=backup(setup);ident=file_id(GROUP,'ChatStorage.sqlite')
    os.link(root/ident[:2]/ident,tmp_path/'retained-link')
    transport=Transport()
    with pytest.raises(MigrationError):run(setup,tmp_path,transport=transport)
    assert not transport.calls


def test_candidate_without_sidecars_remains_valid(android,tmp_path):
    from test_backup_builder import pipeline,phone_backup
    root=phone_backup(tmp_path,name=SECRET)
    *_,(candidate,_) = pipeline(android,tmp_path,root,empty_sidecars=False)
    (tmp_path/'safety').mkdir()
    safety=phone_backup(tmp_path/'safety',name=SECRET)
    plan=plan_restore(candidate,safety,device=DEVICE,now=NOW,min_safety_files=1)
    assert len(plan['candidate_binding'])==5


@pytest.mark.parametrize('kind',['info','manifest_db','future_safety','candidate_report','safety_new_date'])
def test_changes_while_person_confirms_send_nothing(setup,tmp_path,kind):
    transport=Transport();answer=phrase(setup)
    def mutate(_):
        root=backup(setup)
        if kind=='info':
            path=root/'Info.plist';data=plistlib.loads(path.read_bytes())
            data['SyntheticReviewMarker']='changed'
            path.write_bytes(plistlib.dumps(data,fmt=plistlib.FMT_BINARY))
        elif kind=='manifest_db':
            with sqlite3.connect(root/'Manifest.db') as db:
                db.execute("INSERT INTO Properties VALUES ('synthetic-review','changed')")
        elif kind=='candidate_report':
            import json
            path=setup[0]/'migration-report.json';data=json.loads(path.read_text())
            data['converted_messages_added']=999
            path.write_text(json.dumps(data))
        elif kind=='safety_new_date':edit_status(setup[1],Date=NOW-timedelta(hours=1))
        else:edit_status(setup[1],Date=NOW+timedelta(hours=1))
        return answer
    with pytest.raises(MigrationError):run(setup,tmp_path,transport=transport,execute=True,reader=mutate)
    assert not transport.calls


def test_future_safety_backup_refused_without_transport(setup,tmp_path):
    edit_status(setup[1],Date=NOW+timedelta(hours=2))
    transport=Transport()
    with pytest.raises(MigrationError,match='future-dated'):
        run(setup,tmp_path,transport=transport)
    assert not transport.calls


def test_aware_now_is_compared_in_utc(setup):
    edit_status(setup[1],Date=NOW)
    india=timezone(timedelta(hours=5,minutes=30))
    now=NOW.replace(tzinfo=timezone.utc).astimezone(india)
    plan=plan_restore(*setup,device=DEVICE,now=now,min_safety_files=1)
    assert all(c['passed'] for c in plan['checks'])
