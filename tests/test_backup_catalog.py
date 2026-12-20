"""Generated trees only; catalogs must never modify their source or leak paths."""
import json
import os
from pathlib import Path

import pytest

from wamigrate.backup import catalog as module
from wamigrate.backup.catalog import create_catalog, verify_catalog
from wamigrate.local import MigrationError

SECRET='SYNTHETIC-PRIVATE-IDENTITY'


def tree(tmp_path):
    source=tmp_path/'source';(source/SECRET).mkdir(parents=True)
    (source/SECRET/'data').write_bytes(b'EXACT BYTES')
    (source/'empty').write_bytes(b'')
    return source


def state(source):
    return {str(p.relative_to(source)):(p.read_bytes(),p.stat().st_mode,p.stat().st_mtime_ns)
            for p in source.rglob('*') if p.is_file()}


def test_complete_private_catalog_and_independent_repeat_reads_preserve_every_source_byte(tmp_path):
    source=tree(tmp_path);before=state(source)
    run,created=create_catalog(source,tmp_path/'work')
    checked=verify_catalog(source,run)
    checked_again=verify_catalog(source,run)
    assert checked['status']==checked_again['status']=='source_bytes_and_metadata_match'
    assert created['files_hashed']==checked['files_hashed']==2
    assert checked['bytes_hashed']==len(b'EXACT BYTES')
    assert checked['ready_for_restore'] is checked['full_backup_verified'] is False
    assert SECRET not in json.dumps([created,checked])
    assert (run/'catalog.sqlite').stat().st_mode & 0o777 == 0o600
    assert state(source)==before


@pytest.mark.parametrize('change',['same_size','missing','extra','metadata'])
def test_changed_source_never_publishes_a_verified_report(tmp_path,change):
    source=tree(tmp_path);run,_=create_catalog(source,tmp_path/'work')
    path=source/SECRET/'data'
    if change=='same_size':
        info=path.stat();path.write_bytes(b'CHANGEDDATA');os.utime(path,ns=(info.st_atime_ns,info.st_mtime_ns))
    elif change=='missing':path.unlink()
    elif change=='extra':(source/'extra').write_bytes(b'x')
    else:path.chmod(0o400)
    with pytest.raises(MigrationError):verify_catalog(source,run)
    assert not list(run.glob('verify-report-*.json'))


@pytest.mark.parametrize('kind',['symlink','hardlink','fifo'])
def test_source_links_and_special_files_refused_without_deletion(tmp_path,kind):
    source=tree(tmp_path);outside=tmp_path/'outside';outside.write_bytes(b'KEEP')
    path=source/'unsafe'
    if kind=='symlink':path.symlink_to(outside)
    elif kind=='hardlink':os.link(outside,path)
    else:os.mkfifo(path)
    with pytest.raises(MigrationError):create_catalog(source,tmp_path/'work')
    assert outside.read_bytes()==b'KEEP' and path.exists()
    assert not list((tmp_path/'work').glob('*/binding.private.json'))


def test_catalog_output_inside_source_is_refused_before_any_creation(tmp_path):
    source=tree(tmp_path);before=state(source)
    with pytest.raises(MigrationError,match='outside'):create_catalog(source,source/'work')
    assert not (source/'work').exists() and state(source)==before


def test_catalog_tampering_is_refused_before_sqlite_execution(tmp_path):
    source=tree(tmp_path);run,_=create_catalog(source,tmp_path/'work')
    with (run/'catalog.sqlite').open('r+b') as f:f.write(b'CHANGED')
    with pytest.raises(MigrationError,match='Catalog changed'):verify_catalog(source,run)


def test_source_root_alias_or_another_directory_is_refused(tmp_path):
    source=tree(tmp_path);run,_=create_catalog(source,tmp_path/'work')
    other=tmp_path/'other';other.mkdir()
    with pytest.raises(MigrationError,match='different source'):verify_catalog(other,run)
    linked=tmp_path/'linked';linked.symlink_to(source)
    with pytest.raises(MigrationError):verify_catalog(linked,run)


def test_source_change_while_hashing_keeps_only_an_incomplete_private_catalog(tmp_path,monkeypatch):
    source=tree(tmp_path);read=module.os.read;changed=False
    def mutate(fd,count):
        nonlocal changed
        value=read(fd,count)
        if value and not changed:
            changed=True;(source/SECRET/'data').write_bytes(b'CHANGEDDATA')
        return value
    monkeypatch.setattr(module.os,'read',mutate)
    with pytest.raises(MigrationError):create_catalog(source,tmp_path/'work')
    assert list((tmp_path/'work').glob('*/catalog.sqlite'))
    assert not list((tmp_path/'work').glob('*/binding.private.json'))


def test_limits_refuse_before_promoting_catalog(tmp_path,monkeypatch):
    source=tree(tmp_path);monkeypatch.setattr(module,'MAX_ENTRIES',1)
    with pytest.raises(MigrationError):create_catalog(source,tmp_path/'work')
    assert not list((tmp_path/'work').glob('*/binding.private.json'))



def test_cli_catalog_round_trip_and_changed_source_failure(tmp_path, capsys):
    from wamigrate.cli import main
    source = tree(tmp_path)
    assert main(["backup", "catalog", "create", str(source), "--work-dir", str(tmp_path / "work"), "--json"]) == 0
    created = json.loads(capsys.readouterr().out)
    run = created["run"]
    assert created["report"]["status"] == "created_requires_independent_reread"
    assert SECRET not in json.dumps(created)
    assert main(["backup", "catalog", "verify", str(source), run, "--json"]) == 0
    checked = json.loads(capsys.readouterr().out)
    assert checked["report"]["status"] == "source_bytes_and_metadata_match"
    (source / SECRET / "data").write_bytes(b"changed")
    assert main(["backup", "catalog", "verify", str(source), run, "--json"]) == 1
    output = capsys.readouterr()
    assert not output.out and SECRET not in output.err
    assert len(list(Path(run).glob("verify-report-*.json"))) == 1
