"""Synthetic backup discrepancies: diagnostics must never become a Size waiver."""
import hashlib
import json
import os
import plistlib
import sqlite3

import pytest

from backup_fixture import standard, GROUP, SECRET
from test_backup_catalog import state
from wamigrate.backup.catalog import create_catalog
from wamigrate.backup.sqlite_sizes import audit_sqlite_sizes, sqlite_header, _mb_digest, _sqlite_failure
from wamigrate.backup import sqlite_sizes as module
from wamigrate.local import MigrationError


def mismatch(backup, *, digest='match', delta=4096):
    with sqlite3.connect(backup/'Manifest.db') as db:
        ident, blob = db.execute('SELECT fileID,file FROM Files WHERE domain=? AND relativePath=?',
                                (GROUP, 'ChatStorage.sqlite')).fetchone()
        archive = plistlib.loads(blob)
        root = archive['$objects'][archive['$top']['root'].data]
        root['Size'] += delta
        payload = backup/ident[:2]/ident
        if digest != 'absent':
            value = hashlib.sha1(payload.read_bytes()).digest() if digest == 'match' else b'0'*20
            # Exercise a reordered UID-wrapped NSData encoding.
            root['Digest'] = plistlib.UID(len(archive['$objects']))
            archive['$objects'].append({'NS.data': value})
        db.execute('UPDATE Files SET file=? WHERE fileID=?',
                   (plistlib.dumps(archive, fmt=plistlib.FMT_BINARY), ident))
    return payload


def prepared(tmp_path, **kwargs):
    capture = tmp_path/'capture'
    capture.mkdir()
    backup = standard(capture/'data').write()
    payload = mismatch(backup, **kwargs)
    run, _ = create_catalog(capture, tmp_path/'catalogs')
    return backup, payload, run


def test_native_shaped_discrepancy_passes_checks_but_stays_blocked(tmp_path):
    backup, payload, catalog = prepared(tmp_path)
    before = state(backup)
    evidence = {p:p.read_bytes() for p in (catalog/'binding.private.json', catalog/'catalog.sqlite')}
    out, report = audit_sqlite_sizes(backup, catalog, tmp_path/'reports')
    counts = report['counts']
    assert counts['size_mismatches'] == counts['integrity_ok'] == counts['header_length_matches_payload'] == 1
    assert counts['mbfile_digest_match'] == counts['payload_smaller'] == 1
    assert counts['foreign_keys_no_declared_violations'] == 1
    assert report['returned_is_full_backup'] is False
    for key in ('size_mismatches_waived', 'backup_modified', 'phone_data_modified', 'full_backup_verified',
                'copy_protection_verified', 'recovery_verified', 'ready_for_conversion', 'ready_for_restore'):
        assert report[key] is False
    assert SECRET not in json.dumps(report) and str(backup) not in json.dumps(report)
    assert state(backup) == before and all(p.read_bytes() == b for p,b in evidence.items())
    assert (out/'audit-report.json').stat().st_mode & 0o777 == 0o600
    assert not list(payload.parent.glob(payload.name+'-*'))


@pytest.mark.parametrize('digest,key', [('absent','mbfile_digest_absent'),('wrong','mbfile_digest_mismatch')])
def test_absent_or_wrong_digest_is_recorded_not_waived(tmp_path,digest,key):
    backup,_,catalog = prepared(tmp_path,digest=digest,delta=-4096)
    _,r = audit_sqlite_sizes(backup,catalog,tmp_path/'reports')
    assert r['counts'][key] == r['counts']['payload_larger'] == 1
    assert not r['ready_for_restore']


def test_changed_payload_bytes_are_refused_without_success_receipt(tmp_path):
    backup,payload,catalog = prepared(tmp_path)
    value=bytearray(payload.read_bytes());value[-1]^=1;payload.write_bytes(value)
    with pytest.raises(MigrationError,match='metadata differs'):
        audit_sqlite_sizes(backup,catalog,tmp_path/'reports')
    assert not (tmp_path/'reports').exists()


def test_content_digest_guard_independent_of_metadata_guard(tmp_path,monkeypatch):
    backup,payload,catalog = prepared(tmp_path)
    original=module._snapshot_check
    def mismatched(file,expected,*args):
        return original(file,(b'0'*32,expected[1]),*args)
    monkeypatch.setattr(module,'_snapshot_check',mismatched)
    with pytest.raises(MigrationError,match='differs from the saved catalog'):
        audit_sqlite_sizes(backup,catalog,tmp_path/'reports')
    assert not (tmp_path/'reports').exists()


def test_corrupt_sqlite_is_reported_as_unverified(tmp_path):
    backup,payload,catalog = prepared(tmp_path)
    # Change a generated input, then create new evidence for those corrupt bytes.
    data=bytearray(payload.read_bytes());data[100:108]=b'\xff'*8;payload.write_bytes(data)
    catalog,_=create_catalog(backup.parent,tmp_path/'corrupt-catalog')
    _,r=audit_sqlite_sizes(backup,catalog,tmp_path/'reports')
    assert r['counts'].get('integrity_ok',0) == 0
    assert r['counts'].get('integrity_unavailable',0)+r['counts'].get('integrity_not_ok',0) == 1
    assert not r['ready_for_restore']


@pytest.mark.parametrize('limit,value',[('timeout_seconds',0),('timeout_seconds',float('nan')),
                                      ('max_payload_bytes',0),('max_total_bytes',True)])
def test_invalid_limits_are_refused(tmp_path,limit,value):
    with pytest.raises(MigrationError,match='limits'):
        audit_sqlite_sizes(tmp_path,tmp_path,tmp_path/'reports',**{limit:value})


@pytest.mark.parametrize('limit',['max_total_bytes','max_payload_bytes'])
def test_byte_budgets_prevent_completion(tmp_path,limit):
    backup,_,catalog=prepared(tmp_path)
    with pytest.raises(MigrationError,match='byte limit'):
        audit_sqlite_sizes(backup,catalog,tmp_path/'reports',**{limit:1})
    assert not (tmp_path/'reports').exists()


def test_symlink_input_and_nested_output_are_refused(tmp_path):
    backup,_,catalog=prepared(tmp_path)
    alias=backup.parent/'alias';alias.symlink_to(backup,target_is_directory=True)
    with pytest.raises(MigrationError,match='real directories'):
        audit_sqlite_sizes(alias,catalog,tmp_path/'reports')
    with pytest.raises(MigrationError,match='outside'):
        audit_sqlite_sizes(backup,catalog,backup/'reports')


def test_historical_device_number_can_change_without_editing_catalog(tmp_path):
    backup,_,catalog=prepared(tmp_path)
    with sqlite3.connect(catalog/'catalog.sqlite') as db:
        for path,encoded in db.execute('SELECT path,signature FROM entries').fetchall():
            sig=json.loads(encoded);sig[0]+=99
            db.execute('UPDATE entries SET signature=? WHERE path=?',(json.dumps(sig),path))
    p=catalog/'binding.private.json';b=json.loads(p.read_text());b['root_identity'][0]+=99
    b['catalog_sha256']=hashlib.sha256((catalog/'catalog.sqlite').read_bytes()).hexdigest();p.write_text(json.dumps(b))
    before=p.read_bytes()
    _,r=audit_sqlite_sizes(backup,catalog,tmp_path/'reports')
    assert r['counts']['integrity_ok']==1 and before==p.read_bytes()


def test_changes_during_payload_validation_prevent_publication(tmp_path,monkeypatch):
    backup,_,catalog=prepared(tmp_path)
    original=module._snapshot_check
    def changing(*args):
        r=original(*args)
        p=backup/'Status.plist';p.write_bytes(p.read_bytes()+b' ')
        return r
    monkeypatch.setattr(module,'_snapshot_check',changing)
    with pytest.raises(MigrationError,match='metadata changed'):
        audit_sqlite_sizes(backup,catalog,tmp_path/'reports')
    assert not (tmp_path/'reports').exists()


def test_header_validity_and_65536_sentinel():
    h=bytearray(100);h[:16]=b'SQLite format 3\x00';h[16:18]=b'\x00\x01';h[28:32]=(3).to_bytes(4,'big')
    assert sqlite_header(h,3*65536)['header_length_matches_payload']
    h[92:96]=(1).to_bytes(4,'big')
    assert not sqlite_header(h,3*65536)['page_count_valid']
    h[16:18]=(123).to_bytes(2,'big')
    assert not sqlite_header(h,100)['page_size_valid']
    assert sqlite_header(b'x',1)=={'sqlite_header':False}


def test_digest_bad_uid_is_refused():
    from backup_fixture import mbfile
    a=plistlib.loads(mbfile('x',1,0o100600));a['$objects'][1]['Digest']=plistlib.UID(999)
    with pytest.raises(MigrationError,match='digest reference'):
        _mb_digest(plistlib.dumps(a,fmt=plistlib.FMT_BINARY))


@pytest.mark.parametrize('text,label',[
    ('no such collation sequence: '+SECRET,'missing_collation'),
    ('unknown tokenizer: '+SECRET,'missing_module_or_tokenizer'),
    ('no such module: '+SECRET,'missing_module_or_tokenizer'),
    (SECRET,'other_sqlite_error')])
def test_sqlite_error_labels_never_contain_private_text(text,label):
    assert _sqlite_failure(sqlite3.OperationalError(text))==label


def test_declared_fk_violations_are_kept_distinct_from_integrity(tmp_path):
    backup,payload,_=prepared(tmp_path)
    with sqlite3.connect(payload) as db:
        db.executescript('CREATE TABLE p(id INTEGER PRIMARY KEY); CREATE TABLE c(pid INTEGER REFERENCES p(id)); INSERT INTO c VALUES (42);')
    catalog,_=create_catalog(backup.parent,tmp_path/'fk-catalog')
    _,r=audit_sqlite_sizes(backup,catalog,tmp_path/'reports')
    assert r['counts']['integrity_ok']==r['counts']['foreign_keys_violations']==1
    assert not r['ready_for_restore']


def test_missing_custom_collation_is_not_declared_corruption(tmp_path):
    backup,payload,_=prepared(tmp_path)
    with sqlite3.connect(payload) as db:
        db.create_collation('private_custom',lambda a,b:(a>b)-(a<b))
        db.executescript("CREATE TABLE custom(t TEXT); INSERT INTO custom VALUES ('x'); CREATE INDEX custom_idx ON custom(t COLLATE private_custom);")
    catalog,_=create_catalog(backup.parent,tmp_path/'collation-catalog')
    out,r=audit_sqlite_sizes(backup,catalog,tmp_path/'reports')
    assert r['counts']['sqlite_failure_missing_collation']==r['counts']['integrity_unavailable']==1
    assert not r['ready_for_restore']
    assert (out/'payload-observations.private.json').stat().st_mode & 0o777 == 0o600
