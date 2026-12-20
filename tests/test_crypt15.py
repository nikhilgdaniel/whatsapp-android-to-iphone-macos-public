"""Independent synthetic AES-GCM fixtures; no real chats, keys or devices."""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import sqlite3
import zlib
from pathlib import Path

import pytest

pytest.importorskip("wa_crypt_tools")
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from wa_crypt_tools.proto import backup_prefix_pb2

from wamigrate.cli import main
from wamigrate.crypto.crypt15 import decrypt_backup, normalize_key, read_key, silence_crypto_logs
from wamigrate.local import MigrationError

SYNTHETIC_KEY = "0123456789abcdef" * 4
PRIVATE_BODY = "SYNTHETIC_MESSAGE_MUST_NOT_APPEAR_IN_REPORTS"


def sqlite_fixture(path: Path) -> bytes:
    with sqlite3.connect(path) as db:
        db.executescript('''
            CREATE TABLE jid (_id INTEGER PRIMARY KEY, raw_string TEXT);
            CREATE TABLE chat (_id INTEGER PRIMARY KEY, jid_row_id INTEGER);
            CREATE TABLE message (_id INTEGER PRIMARY KEY, chat_row_id INTEGER, timestamp INTEGER, text_data TEXT);
            INSERT INTO jid VALUES (1, 'synthetic@lid');
            INSERT INTO chat VALUES (1, 1);
        ''')
        db.execute("INSERT INTO message VALUES (1,1,1700000000000,?)", (PRIVATE_BODY,))
        db.execute("INSERT INTO message VALUES (2,1,1700000001000,?)", (PRIVATE_BODY,))
    return path.read_bytes()


def encrypted_fixture(plain: bytes, *, compress: bool = True, checksum: bool = True) -> bytes:
    # Independent stdlib derivation and cryptography AESGCM; engine uses wa-crypt-tools + Cryptodome.
    root = bytes.fromhex(SYNTHETIC_KEY)
    prk = hmac.new(b"\0" * 32, root, hashlib.sha256).digest()
    derived = hmac.new(prk, b"backup encryption\x01", hashlib.sha256).digest()
    iv = bytes(range(16))
    prefix = backup_prefix_pb2.BackupPrefix()
    prefix.c15_iv.IV = iv
    prefix.info.app_version = "2.26.40.76"
    prefix.info.jidSuffix = "00"
    header = prefix.SerializeToString()
    body = AESGCM(derived).encrypt(iv, zlib.compress(plain) if compress else plain, None)
    output = bytes([len(header)]) + b"\x01" + header + body
    return output + hashlib.md5(output).digest() if checksum else output


@pytest.fixture
def encrypted(tmp_path):
    plain = sqlite_fixture(tmp_path / "fixture.sqlite")
    source = tmp_path / "input.crypt15"
    source.write_bytes(encrypted_fixture(plain))
    return plain, source, tmp_path / "result.sqlite"


@pytest.mark.parametrize("compress,checksum", [(True, True), (True, False), (False, True), (False, False)])
def test_authenticated_roundtrip_and_content_free_report(tmp_path, compress, checksum):
    plain = sqlite_fixture(tmp_path / "fixture.sqlite")
    source = tmp_path / "input.crypt15"
    source.write_bytes(encrypted_fixture(plain, compress=compress, checksum=checksum))
    output = tmp_path / "result.sqlite"
    report = decrypt_backup(source, SYNTHETIC_KEY, output)
    assert output.read_bytes() == plain
    assert output.stat().st_mode & 0o777 == 0o600
    assert report["android_messages"] == 2 and report["android_chats"] == 1
    assert report["earliest_message_ms"] == 1700000000000
    assert report["latest_message_ms"] == 1700000001000
    assert report["integrity_check"] == "ok" and report["ready_for_restore"] is False
    assert PRIVATE_BODY not in json.dumps(report) and SYNTHETIC_KEY not in json.dumps(report)


def test_wrong_key_never_writes_plaintext(encrypted, monkeypatch):
    _, source, destination = encrypted
    import wamigrate.crypto.crypt15 as adapter
    monkeypatch.setattr(adapter.tempfile, "mkstemp", lambda **kwargs: pytest.fail("Plaintext staging began before authentication"))
    with pytest.raises(MigrationError, match="authentication failed"):
        decrypt_backup(source, "f" * 64, destination)
    assert not destination.exists()


def test_corrupted_ciphertext_rejected_even_with_recomputed_md5(encrypted):
    _, source, destination = encrypted
    data = bytearray(source.read_bytes())
    data[-50] ^= 0x40
    data[-16:] = hashlib.md5(data[:-16]).digest()
    source.write_bytes(data)
    with pytest.raises(MigrationError, match="authentication failed"):
        decrypt_backup(source, SYNTHETIC_KEY, destination)
    assert not destination.exists()


@pytest.mark.parametrize("keep", [0, 8, 40, -7])
def test_truncated_inputs_leave_no_promoted_file(encrypted, keep):
    _, source, destination = encrypted
    source.write_bytes(source.read_bytes()[:keep])
    with pytest.raises(MigrationError):
        decrypt_backup(source, SYNTHETIC_KEY, destination)
    assert not destination.exists() and not list(destination.parent.glob(".decrypted-*"))


def test_never_calls_upstream_permissive_decrypt(encrypted, monkeypatch):
    _, source, destination = encrypted
    from wa_crypt_tools.lib.db.db15 import Database15
    monkeypatch.setattr(Database15, "decrypt", lambda *args: pytest.fail("Permissive upstream decrypt was called"))
    assert decrypt_backup(source, SYNTHETIC_KEY, destination)["integrity_check"] == "ok"


def test_installed_010_authentication_failure_is_reproduced(encrypted):
    import importlib.metadata
    if importlib.metadata.version("wa-crypt-tools") != "0.1.0":
        pytest.skip("This regression documents the audited 0.1.0 release")
    from wa_crypt_tools.lib.db.dbfactory import DatabaseFactory
    from wa_crypt_tools.lib.key.keyfactory import KeyFactory
    _, source, _ = encrypted
    with silence_crypto_logs(), source.open("rb") as file:
        db = DatabaseFactory.from_file(file)
        # Bad authentication logs an error but returns bytes in this upstream version.
        result = db.decrypt(KeyFactory.from_hex("f" * 64), file.read())
    assert isinstance(result, bytes) and result


def test_size_limits_and_compression_bomb_fail_closed(encrypted):
    plain, source, destination = encrypted
    with pytest.raises(MigrationError, match="input|Input"):
        decrypt_backup(source, SYNTHETIC_KEY, destination, max_input_bytes=32)
    with pytest.raises(MigrationError, match="size limit"):
        decrypt_backup(source, SYNTHETIC_KEY, destination, max_output_bytes=len(plain) - 1)
    source.write_bytes(encrypted_fixture(b"SQLite format 3\0" + b"\0" * 8_000_000))
    with pytest.raises(MigrationError, match="size limit"):
        decrypt_backup(source, SYNTHETIC_KEY, destination, max_output_bytes=4096)
    assert not destination.exists() and not list(destination.parent.glob(".decrypted-*"))


@pytest.mark.parametrize("payload", [b"not SQLite", b"PK\x03\x04not a supported multi-file archive"])
def test_authenticated_non_database_rejected(tmp_path, payload):
    source = tmp_path / "input.crypt15"
    source.write_bytes(encrypted_fixture(payload))
    destination = tmp_path / "output.sqlite"
    with pytest.raises(MigrationError):
        decrypt_backup(source, SYNTHETIC_KEY, destination)
    assert not destination.exists()


def test_existing_output_and_symlink_input_are_preserved(encrypted):
    _, source, destination = encrypted
    destination.write_bytes(b"keep original")
    with pytest.raises(MigrationError, match="overwrite"):
        decrypt_backup(source, SYNTHETIC_KEY, destination)
    assert destination.read_bytes() == b"keep original"
    destination.unlink()
    link = source.parent / "link.crypt15"
    link.symlink_to(source)
    with pytest.raises(MigrationError):
        decrypt_backup(link, SYNTHETIC_KEY, destination)
    assert not destination.exists()


def test_private_key_input_and_secret_free_errors(tmp_path, monkeypatch):
    key = tmp_path / "synthetic-key.txt"
    key.write_text(SYNTHETIC_KEY)
    key.chmod(0o644)
    with pytest.raises(MigrationError, match="private"):
        read_key(key)
    key.chmod(0o600)
    assert read_key(key) == SYNTHETIC_KEY
    link = tmp_path / "link.txt"
    link.symlink_to(key)
    with pytest.raises(OSError):
        read_key(link)
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    with pytest.raises(MigrationError, match="interactively"):
        read_key()
    with pytest.raises(MigrationError) as error:
        normalize_key("DO_NOT_ECHO_MY_PASSWORD")
    assert "DO_NOT_ECHO_MY_PASSWORD" not in str(error.value)


def test_cli_local_decrypt_and_report(encrypted, tmp_path, capsys):
    _, source, _ = encrypted
    key = tmp_path / "synthetic-key.txt"
    key.write_text(SYNTHETIC_KEY)
    key.chmod(0o600)
    assert main(["decrypt", str(source), "--key-file", str(key), "--work-dir", str(tmp_path / "private-work"), "--json"]) == 0
    output = capsys.readouterr()
    value = json.loads(output.out)
    destination = Path(value["output"])
    assert destination.is_file()
    report = destination.parent / "migration-report.json"
    assert report.stat().st_mode & 0o777 == 0o600
    assert destination.parent.stat().st_mode & 0o777 == 0o700
    assert SYNTHETIC_KEY not in output.out + output.err and PRIVATE_BODY not in output.out + output.err
    assert "synthetic@lid" not in report.read_text()


def test_crypto_logging_is_disabled_then_restored(encrypted, monkeypatch, capsys):
    from wa_crypt_tools.lib.key.keyfactory import KeyFactory
    _, source, destination = encrypted
    original = KeyFactory.from_hex
    def noisy(key):
        logging.getLogger("wa_crypt_tools.test").critical("SHOULD_NOT_BE_LOGGED %s", key)
        return original(key)
    monkeypatch.setattr(KeyFactory, "from_hex", noisy)
    before = logging.root.manager.disable
    decrypt_backup(source, SYNTHETIC_KEY, destination)
    assert logging.root.manager.disable == before
    assert SYNTHETIC_KEY not in capsys.readouterr().err


def test_write_failure_is_sanitized_and_staging_removed(encrypted, monkeypatch):
    import wamigrate.crypto.crypt15 as adapter
    _, source, destination = encrypted
    def fail(*args):
        raise OSError("UNSAFE_RAW_EXCEPTION_CONTENT")
    monkeypatch.setattr(adapter.BoundedPlaintext, "_write", fail)
    with pytest.raises(MigrationError) as error:
        decrypt_backup(source, SYNTHETIC_KEY, destination)
    assert "UNSAFE_RAW_EXCEPTION_CONTENT" not in str(error.value)
    assert not destination.exists() and not list(destination.parent.glob(".decrypted-*"))


def test_authenticated_truncated_compression_rejected(encrypted):
    plain, source, destination = encrypted
    source.write_bytes(encrypted_fixture(zlib.compress(plain)[:-4], compress=False))
    with pytest.raises(MigrationError, match="incomplete"):
        decrypt_backup(source, SYNTHETIC_KEY, destination)
    assert not destination.exists()


def test_source_change_between_passes_is_rejected(encrypted, monkeypatch):
    import wamigrate.crypto.crypt15 as adapter
    _, source, destination = encrypted
    original = adapter._authenticated_pass
    def change_after_verification(*args, **kwargs):
        original(*args, **kwargs)
        source.write_bytes(source.read_bytes() + b"changed")
    monkeypatch.setattr(adapter, "_authenticated_pass", change_after_verification)
    with pytest.raises(MigrationError, match="changed"):
        decrypt_backup(source, SYNTHETIC_KEY, destination)
    assert not destination.exists()


def test_low_disk_space_blocks_plaintext_staging(encrypted, monkeypatch):
    import wamigrate.crypto.crypt15 as adapter
    from collections import namedtuple
    Disk = namedtuple("Disk", "total used free")
    monkeypatch.setattr(adapter.shutil, "disk_usage", lambda path: Disk(100, 99, 1))
    _, source, destination = encrypted
    with pytest.raises(MigrationError, match="free space"):
        decrypt_backup(source, SYNTHETIC_KEY, destination)
    assert not destination.exists() and not list(destination.parent.glob(".decrypted-*"))


def test_cli_failure_preserves_unrelated_racing_output(encrypted, tmp_path, monkeypatch):
    import wamigrate.crypto.crypt15 as adapter
    _, source, _ = encrypted
    key = tmp_path / "synthetic-key.txt"
    key.write_text(SYNTHETIC_KEY)
    key.chmod(0o600)
    seen = []
    def collide(source, key, output, **kwargs):
        output.write_bytes(b"unrelated content")
        seen.append(output)
        raise MigrationError("Refusing to overwrite an existing output.")
    monkeypatch.setattr(adapter, "decrypt_backup", collide)
    assert main(["decrypt", str(source), "--key-file", str(key), "--work-dir", str(tmp_path / "private-work")]) == 1
    assert seen[0].read_bytes() == b"unrelated content"
