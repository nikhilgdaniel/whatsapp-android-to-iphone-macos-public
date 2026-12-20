"""Synthetic saved catalogs only; source freshness must never be inferred."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3

import pytest

from wamigrate.backup.catalog import create_catalog
from wamigrate.backup.compare import compare_catalogs
from wamigrate.backup import compare as module
from wamigrate.local import MigrationError

SECRET = 'SYNTHETIC-PRIVATE-PATH'


@pytest.fixture
def pair(tmp_path):
    left = tmp_path/'left';(left/SECRET).mkdir(parents=True)
    (left/SECRET/'payload').write_bytes(b'EXACT BYTES')
    (left/'empty').write_bytes(b'')
    right=tmp_path/'right';shutil.copytree(left,right)
    a,_=create_catalog(left,tmp_path/'catalogs')
    b,_=create_catalog(right,tmp_path/'catalogs')
    return left,right,a,b


def compare(pair,tmp_path):
    return compare_catalogs(pair[2],pair[3],tmp_path/'results')


def rewrite(run,sql,parameters=()):
    with sqlite3.connect(run/'catalog.sqlite') as db:db.execute(sql,parameters)
    p=run/'binding.private.json';b=json.loads(p.read_text())
    b['catalog_sha256']=hashlib.sha256((run/'catalog.sqlite').read_bytes()).hexdigest()
    p.write_text(json.dumps(b))


def test_matching_copies_compare_contents_and_keep_every_authority_false(pair,tmp_path):
    left,right,a,b=pair
    originals={p:p.read_bytes() for run in (a,b) for p in (run/'catalog.sqlite',run/'binding.private.json')}
    run,r=compare(pair,tmp_path)
    assert r['status']=='saved_catalog_contents_match' and r['contents_match']
    assert r['matched_files']==2 and r['matched_directories']==2
    assert r['file_metadata_differences']>=1 and r['directory_metadata_differences']>=1
    for key in ('source_bytes_revalidated','copy_protection_verified','independent_failure_domain_verified',
                'full_backup_verified','recovery_verified','ready_for_restore','source_modified'):
        assert r[key] is False
    assert SECRET not in json.dumps(r)
    assert (run/'comparison-report.json').stat().st_mode & 0o777==0o600
    assert (run/'provenance.private.json').stat().st_mode & 0o777==0o600
    assert all(p.read_bytes()==before for p,before in originals.items())
    assert (left/SECRET/'payload').read_bytes()==(right/SECRET/'payload').read_bytes()==b'EXACT BYTES'


def test_protection_mode_change_is_separate_from_content_comparison(pair,tmp_path):
    pair[1].joinpath(SECRET,'payload').chmod(0o400)
    new,_=create_catalog(pair[1],tmp_path/'recatalog')
    _,r=compare_catalogs(pair[2],new,tmp_path/'results')
    assert r['contents_match'] and r['file_metadata_differences']>=1
    assert r['copy_protection_verified'] is False


@pytest.mark.parametrize('change',['same_size','missing','extra','kind'])
def test_changed_content_and_path_sets_publish_aggregate_difference(pair,tmp_path,change):
    target=pair[1]/SECRET/'payload'
    if change=='same_size':target.write_bytes(b'CHANGEDDATA')
    elif change=='missing':target.rename(tmp_path/'retained-generated-payload')
    elif change=='extra':(pair[1]/'extra').write_bytes(b'x')
    else:
        target.rename(tmp_path/'retained-generated-payload');target.mkdir()
    new,_=create_catalog(pair[1],tmp_path/'recatalog')
    run,r=compare_catalogs(pair[2],new,tmp_path/'results')
    assert not r['contents_match'] and r['status']=='saved_catalog_contents_differ'
    key={'same_size':'changed_files','missing':'left_only_paths','extra':'right_only_paths','kind':'kind_mismatches'}[change]
    assert r[key]==1 and (run/'comparison-report.json').is_file()
    assert SECRET not in json.dumps(r)


def test_stale_sources_are_not_read_or_promoted_by_saved_catalog_match(pair,tmp_path):
    pair[0].rename(tmp_path/'retained-left')
    (pair[1]/SECRET/'payload').write_bytes(b'CHANGED AFTER CATALOG')
    _,r=compare(pair,tmp_path)
    assert r['contents_match'] and r['source_bytes_revalidated'] is False
    assert (pair[1]/SECRET/'payload').read_bytes()==b'CHANGED AFTER CATALOG'


def test_same_catalog_or_same_bound_source_is_not_copy_evidence(pair,tmp_path):
    with pytest.raises(MigrationError,match='different source'):compare_catalogs(pair[2],pair[2],tmp_path/'results')
    second,_=create_catalog(pair[0],tmp_path/'recatalog')
    with pytest.raises(MigrationError,match='different source'):compare_catalogs(pair[2],second,tmp_path/'results')


def test_run_symlink_and_hardlinked_catalog_are_refused(pair,tmp_path):
    link=tmp_path/'alias';link.symlink_to(pair[2],target_is_directory=True)
    with pytest.raises(MigrationError):compare_catalogs(link,pair[3],tmp_path/'results')
    os.link(pair[2]/'catalog.sqlite',tmp_path/'hardlink')
    with pytest.raises(MigrationError,match='single-link'):compare(pair,tmp_path)


@pytest.mark.parametrize('location',['source','catalog'])
def test_report_cannot_be_created_inside_either_input_tree(pair,tmp_path,location):
    work=(pair[1] if location=='source' else pair[2])/'results'
    with pytest.raises(MigrationError,match='outside'):compare_catalogs(pair[2],pair[3],work)
    assert not work.exists()


def test_unbound_catalog_tampering_is_refused_before_sql(pair,tmp_path):
    with (pair[2]/'catalog.sqlite').open('r+b') as f:f.write(b'CHANGED')
    with pytest.raises(MigrationError,match='changed after creation'):compare(pair,tmp_path)
    assert not (tmp_path/'results').exists()


@pytest.mark.parametrize('mutation',['counts','root','version','invalid_json'])
def test_invalid_or_inconsistent_binding_never_publishes_report(pair,tmp_path,mutation):
    p=pair[2]/'binding.private.json';b=json.loads(p.read_text())
    if mutation=='counts':b['counts']['bytes_hashed']+=1
    elif mutation=='root':b['root_identity'][1]+=9999
    elif mutation=='version':b['schema']=True
    p.write_text(SECRET if mutation=='invalid_json' else json.dumps(b))
    with pytest.raises(MigrationError):compare(pair,tmp_path)
    assert not (tmp_path/'results').exists()


@pytest.mark.parametrize('path',[b'../escape',b'/absolute',b'bad//path',b'bad\x00path'])
def test_bad_saved_paths_are_refused_without_echoing_them(pair,tmp_path,path):
    rewrite(pair[2],"UPDATE entries SET path=? WHERE kind='file' AND path!=?",(path,b'empty'))
    with pytest.raises(MigrationError,match='relative path|parent directory'):compare(pair,tmp_path)
    assert not (tmp_path/'results').exists()


@pytest.mark.parametrize('column,value',[
    ('signature','not-json'),('signature',json.dumps([0]*7)),('signature',json.dumps([True]*8)),
    ('signature',json.dumps([2**100]*8)),('sha256',b'x'),('sha1',None)])
def test_malformed_saved_metadata_and_digests_refused(pair,tmp_path,column,value):
    rewrite(pair[2],f"UPDATE entries SET {column}=? WHERE path=?",(value,b'empty'))
    with pytest.raises(MigrationError):compare(pair,tmp_path)
    assert not (tmp_path/'results').exists()


def test_view_cannot_replace_catalog_entries(pair,tmp_path):
    rewrite(pair[2],'ALTER TABLE entries RENAME TO saved_entries')
    rewrite(pair[2],'CREATE VIEW entries AS SELECT * FROM saved_entries')
    with pytest.raises(MigrationError,match='ordinary-table'):compare(pair,tmp_path)


def test_metadata_or_binding_mutation_during_comparison_is_detected(pair,tmp_path,monkeypatch):
    entries=module._entries;changed=False
    def mutate(*args):
        nonlocal changed
        for row in entries(*args):
            if not changed:
                changed=True;p=pair[2]/'binding.private.json';p.write_text(p.read_text()+' ')
            yield row
    monkeypatch.setattr(module,'_entries',mutate)
    with pytest.raises(MigrationError,match='changed during comparison'):compare(pair,tmp_path)
    assert not (tmp_path/'results').exists()


@pytest.mark.parametrize('timeout',[0,-1,float('nan'),float('inf')])
def test_invalid_time_limits_refused(pair,tmp_path,timeout):
    with pytest.raises(MigrationError,match='finite and positive'):compare_catalogs(pair[2],pair[3],tmp_path/'results',timeout_seconds=timeout)


def test_entry_and_private_file_limits_refuse_without_report(pair,tmp_path,monkeypatch):
    monkeypatch.setattr(module,'MAX_ENTRIES',1)
    with pytest.raises(MigrationError):compare(pair,tmp_path)
    monkeypatch.setattr(module,'MAX_ENTRIES',2_000_000);monkeypatch.setattr(module,'MAX_CATALOG_BYTES',1)
    with pytest.raises(MigrationError,match='size limit'):compare(pair,tmp_path)
    assert not (tmp_path/'results').exists()


def test_empty_trees_have_matching_directory_structure_but_no_safety_claim(tmp_path):
    a=tmp_path/'a';b=tmp_path/'b';a.mkdir();b.mkdir()
    x,_=create_catalog(a,tmp_path/'work');y,_=create_catalog(b,tmp_path/'work')
    _,r=compare_catalogs(x,y,tmp_path/'results')
    assert r['contents_match'] and r['matched_files']==0 and r['matched_directories']==1
    assert r['full_backup_verified'] is False


def test_cli_match_difference_and_invalid_input_privacy(pair,tmp_path,capsys):
    from wamigrate.cli import main
    argv=['backup','catalog','compare',str(pair[2]),str(pair[3]),'--work-dir',str(tmp_path/'results'),'--json']
    assert main(argv)==0
    r=json.loads(capsys.readouterr().out)['report']
    assert r['contents_match'] and SECRET not in json.dumps(r)
    (pair[1]/'extra').write_bytes(b'x');new,_=create_catalog(pair[1],tmp_path/'recatalog');argv[4]=str(new)
    assert main(argv)==1 and not json.loads(capsys.readouterr().out)['report']['contents_match']
    argv[4]=argv[3]
    assert main(argv)==1
    output=capsys.readouterr();assert not output.out and SECRET not in output.err
