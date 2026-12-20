"""Independent AES-GCM encrypted ZIP fixtures; never native chats or keys."""
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import struct
import zipfile

import pytest

from test_crypt15 import encrypted_fixture,SYNTHETIC_KEY,PRIVATE_BODY
from wamigrate.crypto.incremental import inspect_incremental
from wamigrate.crypto import incremental as module
from wamigrate.local import MigrationError


def archive_bytes(names=('changes.bin',),data=PRIVATE_BODY.encode(),compression=zipfile.ZIP_DEFLATED):
    output=io.BytesIO()
    with zipfile.ZipFile(output,'w',compression=compression) as archive:
        for name in names:archive.writestr(name,data)
    return output.getvalue()


def encrypted(tmp_path,plain=None,**kwargs):
    path=tmp_path/'input.crypt15';path.write_bytes(encrypted_fixture(archive_bytes() if plain is None else plain,**kwargs));path.chmod(0o400)
    return path


@pytest.mark.parametrize('compressed,checksum',[(True,True),(True,False),(False,True),(False,False)])
def test_two_pass_archive_roundtrip_preserves_source_and_never_claims_apply(tmp_path,compressed,checksum):
    content=archive_bytes(('changes.bin','schema.bin'))
    source=encrypted(tmp_path,content,compress=compressed,checksum=checksum);before=source.read_bytes();info=source.stat()
    run,r=inspect_incremental(source,SYNTHETIC_KEY,tmp_path/'work')
    assert (run/'archive.zip').read_bytes()==content and source.read_bytes()==before
    assert source.stat().st_mtime_ns==info.st_mtime_ns
    assert r['counts']['files']==2 and r['counts']['expanded_bytes']==2*len(PRIVATE_BODY.encode())
    assert r['authentication_verified_before_disk_plaintext'] and r['authentication_verified_twice']
    for k in ('incremental_apply_supported','new_test_messages_verified','members_extracted','is_full_database',
              'sqlite_integrity_verified','source_modified','phone_data_modified','ready_for_conversion','ready_for_restore'):
        assert r[k] is False
    assert PRIVATE_BODY not in json.dumps(r) and SYNTHETIC_KEY not in json.dumps(r) and 'changes.bin' not in json.dumps(r)
    assert (run/'archive.zip').stat().st_mode&0o777==0o400
    assert (run/'inventory.private.json').stat().st_mode&0o777==0o600
    assert not (run/'changes.bin').exists()


def test_wrong_key_stops_before_allocating_plaintext_run(tmp_path,monkeypatch):
    source=encrypted(tmp_path)
    monkeypatch.setattr(module,'new_run',lambda *_:pytest.fail('Run allocated before authentication'))
    with pytest.raises(MigrationError,match='authentication failed'):
        inspect_incremental(source,'f'*64,tmp_path/'work')
    assert not (tmp_path/'work').exists()


def test_bad_tag_with_recomputed_md5_still_fails_before_plaintext(tmp_path):
    source=encrypted(tmp_path);source.chmod(0o600);data=bytearray(source.read_bytes());data[-40]^=64;data[-16:]=hashlib.md5(data[:-16]).digest();source.write_bytes(data)
    with pytest.raises(MigrationError,match='authentication failed'):
        inspect_incremental(source,SYNTHETIC_KEY,tmp_path/'work')
    assert not (tmp_path/'work').exists()


@pytest.mark.parametrize('member',['../escape','/absolute','a/../b','a\\b','C:/x','a//b','./x'])
def test_unsafe_paths_never_extract_or_publish(tmp_path,member):
    source=encrypted(tmp_path,archive_bytes((member,)))
    with pytest.raises(MigrationError,match='member metadata'):
        inspect_incremental(source,SYNTHETIC_KEY,tmp_path/'work')
    runs=list((tmp_path/'work').iterdir());assert len(runs)==1
    assert (runs[0]/'.archive.part').exists() and (runs[0]/'failure.private.json').exists()
    assert not (runs[0]/'migration-report.json').exists()
    assert not (tmp_path/'escape').exists()


def test_symlink_member_is_refused_without_extraction(tmp_path):
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as z:
        info=zipfile.ZipInfo('link');info.create_system=3;info.external_attr=(stat.S_IFLNK|0o777)<<16;z.writestr(info,'target')
    with pytest.raises(MigrationError,match='member metadata'):
        inspect_incremental(encrypted(tmp_path,out.getvalue()),SYNTHETIC_KEY,tmp_path/'work')


def test_duplicate_members_are_not_silently_overwritten(tmp_path):
    with pytest.warns(UserWarning):content=archive_bytes(('same','same'))
    with pytest.raises(MigrationError,match='member metadata'):
        inspect_incremental(encrypted(tmp_path,content),SYNTHETIC_KEY,tmp_path/'work')


@pytest.mark.parametrize('limits',[{'max_input_bytes':32},{'max_archive_bytes':30},{'max_expanded_bytes':2},{'max_entries':1}])
def test_limits_fail_without_success_receipt(tmp_path,limits):
    source=encrypted(tmp_path,archive_bytes(('a','b')))
    with pytest.raises(MigrationError,match='limit'):
        inspect_incremental(source,SYNTHETIC_KEY,tmp_path/'work',**limits)
    assert not list((tmp_path/'work').glob('*/migration-report.json'))


@pytest.mark.parametrize('limits',[{'timeout_seconds':float('nan')},{'max_entries':0},{'max_input_bytes':True}])
def test_invalid_limits_before_input_access(tmp_path,limits):
    with pytest.raises(MigrationError,match='limits'):
        inspect_incremental(tmp_path/'absent',SYNTHETIC_KEY,tmp_path/'work',**limits)


def test_authenticated_corrupt_zip_crc_is_not_an_integrity_pass(tmp_path):
    raw=bytearray(archive_bytes(compression=zipfile.ZIP_STORED));pos=raw.index(PRIVATE_BODY.encode());raw[pos]^=1
    source=encrypted(tmp_path,bytes(raw))
    with pytest.raises(MigrationError,match='ZIP validation'):
        inspect_incremental(source,SYNTHETIC_KEY,tmp_path/'work')
    assert not list((tmp_path/'work').glob('*/migration-report.json'))


def test_central_directory_count_is_checked_before_and_after_parsing(tmp_path):
    data=bytearray(archive_bytes());pos=data.rfind(b'PK\x05\x06');data[pos+8:pos+12]=struct.pack('<HH',2,2)
    with pytest.raises(MigrationError,match='entry limit'):
        inspect_incremental(encrypted(tmp_path,bytes(data)),SYNTHETIC_KEY,tmp_path/'work')


def test_sqlite_header_only_counts_as_candidate(tmp_path):
    source=encrypted(tmp_path,archive_bytes(data=b'SQLite format 3\0'+b'not a real sqlite database'))
    _,r=inspect_incremental(source,SYNTHETIC_KEY,tmp_path/'work')
    assert r['counts']['sqlite_header_candidates']==1 and not r['sqlite_integrity_verified']


def test_source_mutation_and_upstream_permissive_decrypt_not_used(tmp_path,monkeypatch):
    from wa_crypt_tools.lib.db.db15 import Database15
    monkeypatch.setattr(Database15,'decrypt',lambda *_:pytest.fail('Permissive decrypt called'))
    source=encrypted(tmp_path);original=module._inventory
    def changed(*args,**kwargs):
        result=original(*args,**kwargs);source.chmod(0o600);source.write_bytes(source.read_bytes()+b'x');return result
    monkeypatch.setattr(module,'_inventory',changed)
    with pytest.raises(MigrationError,match='input changed'):
        inspect_incremental(source,SYNTHETIC_KEY,tmp_path/'work')


def test_public_source_and_symlink_are_refused(tmp_path):
    source=encrypted(tmp_path);source.chmod(0o644)
    with pytest.raises(MigrationError,match='private'):
        inspect_incremental(source,SYNTHETIC_KEY,tmp_path/'work')
    alias=tmp_path/'link';alias.symlink_to(source)
    with pytest.raises(MigrationError):inspect_incremental(alias,SYNTHETIC_KEY,tmp_path/'work')


def test_batch_cli_prompts_once_and_never_prints_inventory_or_key(tmp_path,monkeypatch,capsys):
    from wamigrate.cli import main
    source=encrypted(tmp_path);second=tmp_path/'second.crypt15';second.write_bytes(source.read_bytes());second.chmod(0o400);calls=[]
    monkeypatch.setattr('wamigrate.crypto.crypt15.read_key',lambda *_:calls.append(1) or SYNTHETIC_KEY)
    assert main(['inspect-incremental',str(source),str(second),'--work-dir',str(tmp_path/'work'),'--json'])==0
    out=capsys.readouterr().out;r=json.loads(out)
    assert len(r['results'])==2 and calls==[1]
    assert SYNTHETIC_KEY not in out and PRIVATE_BODY not in out and 'changes.bin' not in out


def test_decompressed_archive_must_start_with_zip_header(tmp_path):
    raw=bytearray(archive_bytes());raw[:4]=b'NOPE'
    with pytest.raises(MigrationError,match='standalone ZIP'):
        inspect_incremental(encrypted(tmp_path,bytes(raw)),SYNTHETIC_KEY,tmp_path/'work')


def test_compressed_trailing_stream_is_refused(tmp_path):
    import zlib
    data=zlib.compress(archive_bytes())+zlib.compress(b'extra')
    with pytest.raises(MigrationError,match='trailing data'):
        inspect_incremental(encrypted(tmp_path,data,compress=False),SYNTHETIC_KEY,tmp_path/'work')


def test_compression_bomb_and_wall_time_are_bounded(tmp_path):
    source=encrypted(tmp_path,archive_bytes(data=b'Z'*200000))
    with pytest.raises(MigrationError,match='size limit'):
        inspect_incremental(source,SYNTHETIC_KEY,tmp_path/'work',max_expanded_bytes=4096)
    with pytest.raises(MigrationError,match='time limit'):
        inspect_incremental(source,SYNTHETIC_KEY,tmp_path/'timed',timeout_seconds=1e-12)


def test_encrypted_zip_members_are_not_decrypted_with_the_backup_key(tmp_path):
    raw=bytearray(archive_bytes());local=raw.index(b'PK\x03\x04');central=raw.index(b'PK\x01\x02')
    for offset in (local+6,central+8):raw[offset:offset+2]=struct.pack('<H',struct.unpack('<H',raw[offset:offset+2])[0]|1)
    with pytest.raises(MigrationError,match='member metadata'):
        inspect_incremental(encrypted(tmp_path,bytes(raw)),SYNTHETIC_KEY,tmp_path/'work')


def test_byte_identical_batch_inputs_do_not_overwrite_prior_results(tmp_path,monkeypatch,capsys):
    from wamigrate.cli import main
    source=encrypted(tmp_path);bad=tmp_path/'bad.crypt15';bad.write_bytes(b'not a crypt15');bad.chmod(0o400)
    monkeypatch.setattr('wamigrate.crypto.crypt15.read_key',lambda *_:SYNTHETIC_KEY)
    assert main(['inspect-incremental',str(source),str(bad),'--work-dir',str(tmp_path/'work')])==1
    assert len(list((tmp_path/'work').glob('*/migration-report.json')))==1
    assert SYNTHETIC_KEY not in capsys.readouterr().err


def test_repeated_same_input_is_rejected_before_prompt(tmp_path,monkeypatch):
    from wamigrate.cli import main
    source=encrypted(tmp_path)
    monkeypatch.setattr('wamigrate.crypto.crypt15.read_key',lambda *_:pytest.fail('Prompted for duplicate inputs'))
    assert main(['inspect-incremental',str(source),str(source)])==1
