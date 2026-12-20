"""Encrypted iOS backups: real generated keybags, wrapped keys and AES payloads; read-only, nothing leaks."""
import hashlib
import json
import os
from pathlib import Path
import plistlib

import pytest

from backup_fixture import ACCOUNT, GROUP, PREFERENCES, SECRET, file_id, standard
from ios_crypto_fixture import Keys, cbc_encrypt, rfc3394_wrap, tlv
from wamigrate.backup import encrypted as codec
from wamigrate.backup.reader import inspect_backup
from wamigrate.cli import main
from wamigrate.local import MigrationError

PASSWORD = b"synthetic-backup-password"


def snapshot(root: Path) -> dict:
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob("*")) if p.is_file()}


def encrypted(tmp_path, name="backup", **kwargs):
    return standard(tmp_path / name, **kwargs).write(encrypted=True, password=PASSWORD)


def leak_free(text: str) -> bool:
    return SECRET not in text and ACCOUNT not in text and PASSWORD.decode() not in text


def test_encrypted_backup_decrypts_and_matches_the_unencrypted_result(tmp_path):
    root = encrypted(tmp_path, account=ACCOUNT)
    before = snapshot(root)
    report = inspect_backup(root, password=PASSWORD)
    plain = inspect_backup(standard(tmp_path / "plain", account=ACCOUNT).write())
    assert report["status"] == "consistent" and report["blockers"] == []
    assert report["encryption"] == {"keybag_version": 4, "keybag_type": 1, "class_keys": 11, "class_keys_unlocked": 11,
                                    "manifest_protection_class": 4,
                                    "password_derivation": "pbkdf2_sha256_then_pbkdf2_sha1",
                                    "derivation_iterations": {"sha256": 10, "sha1": 10}}
    # Same WhatsApp discovery as the plaintext twin: active account via decrypted preferences, SQLite header via first block.
    assert report["whatsapp"] == plain["whatsapp"]
    assert report["whatsapp"]["active_account_state"] == "preference_selects_account_store"
    assert report["whatsapp"]["stores"][0]["sqlite_header"] is True
    for key in ("files_rows", "by_kind", "problems", "orphan_payload_files", "files_missing_parent_directory_record"):
        assert report["manifest"][key] == plain["manifest"][key]
    assert report["password_or_keys_included"] is False and leak_free(json.dumps(report))
    assert snapshot(root) == before  # read-only: no plaintext or temp files left in the backup


def test_wrong_password_fails_closed_without_any_report(tmp_path):
    root = encrypted(tmp_path)
    before = snapshot(root)
    with pytest.raises(MigrationError, match="password is wrong") as error:
        inspect_backup(root, password=b"not-the-password")
    assert leak_free(str(error.value)) and snapshot(root) == before


def test_without_password_reports_metadata_only(tmp_path):
    report = inspect_backup(encrypted(tmp_path))
    assert report["blockers"] == ["encrypted_backup_password_not_provided"]
    assert report["manifest"] is report["whatsapp"] is report["encryption"] is None


def tamper_file(root: Path, domain: str, path: str, change):
    ident = file_id(domain, path)
    payload = root / ident[:2] / ident
    data = bytearray(payload.read_bytes())
    change(data)
    payload.write_bytes(bytes(data))


def test_payload_length_is_checked_against_the_padded_size(tmp_path):
    root = encrypted(tmp_path)
    tamper_file(root, GROUP, "ContactsV2.sqlite", lambda d: d.extend(b"\0" * 16))
    report = inspect_backup(root, password=PASSWORD)
    assert "payload_size_mismatch" in report["blockers"]


def test_corrupted_store_header_is_detected_after_decryption(tmp_path):
    root = encrypted(tmp_path)

    def flip(data):
        data[0] ^= 0xFF
    tamper_file(root, GROUP, "ChatStorage.sqlite", flip)
    report = inspect_backup(root, password=PASSWORD)
    assert report["whatsapp"]["stores"][0]["sqlite_header"] is False
    assert "selected_store_not_readable_sqlite" in report["blockers"]


def test_corrupted_preferences_padding_is_reported_not_trusted(tmp_path):
    root = encrypted(tmp_path, account=ACCOUNT)

    def flip_last(data):
        data[-1] ^= 0x01
    tamper_file(root, GROUP, PREFERENCES, flip_last)
    report = inspect_backup(root, password=PASSWORD)
    assert "whatsapp_preferences_unreadable" in report["blockers"]
    assert not any(store["selected"] for store in report["whatsapp"]["stores"])


def test_manifest_key_and_keybag_tampering_fail_closed(tmp_path):
    root = encrypted(tmp_path)
    manifest = plistlib.loads((root / "Manifest.plist").read_bytes())
    for change in ("manifest_key_class", "manifest_key_bytes", "keybag_truncated", "keybag_no_dpic"):
        edited = dict(manifest)
        if change == "manifest_key_class":
            edited["ManifestKey"] = (99).to_bytes(4, "little") + manifest["ManifestKey"][4:]
        elif change == "manifest_key_bytes":
            key = bytearray(manifest["ManifestKey"]); key[10] ^= 1; edited["ManifestKey"] = bytes(key)
        elif change == "keybag_truncated":
            edited["BackupKeyBag"] = manifest["BackupKeyBag"][:-5]
        else:
            bag = manifest["BackupKeyBag"]
            edited["BackupKeyBag"] = bag.replace(b"DPIC", b"XPIC", 1)
        (root / "Manifest.plist").write_bytes(plistlib.dumps(edited, fmt=plistlib.FMT_BINARY))
        with pytest.raises(MigrationError):
            inspect_backup(root, password=PASSWORD)
    (root / "Manifest.plist").write_bytes(plistlib.dumps(manifest, fmt=plistlib.FMT_BINARY))
    assert inspect_backup(root, password=PASSWORD)["status"] == "consistent"


def test_manifest_db_ciphertext_corruption_fails_closed(tmp_path):
    root = encrypted(tmp_path)
    data = bytearray((root / "Manifest.db").read_bytes())
    data[0] ^= 0xFF
    (root / "Manifest.db").write_bytes(bytes(data))
    with pytest.raises(MigrationError, match="did not decrypt to SQLite"):
        inspect_backup(root, password=PASSWORD)


def test_file_key_class_must_agree_with_protection_class(tmp_path):
    keys = Keys(PASSWORD)
    original = keys.wrapped

    def lying(protection, key):
        # Prefix claims class 1 while the record says class 3.
        return (1).to_bytes(4, "little") + original(protection, key)[4:]
    keys.wrapped = lambda protection, key: lying(protection, key) if protection == 3 else original(protection, key)
    root = standard(tmp_path / "backup").write(encrypted=True, password=PASSWORD, keys=keys)
    report = inspect_backup(root, password=PASSWORD)
    assert "encryption_key_class_mismatch" in report["blockers"]


def test_keybag_parser_bounds_and_structure():
    keys = Keys(PASSWORD)
    bag = codec.parse_keybag(keys.keybag())
    assert sorted(bag.classes) == list(range(1, 12)) and bag.attrs[b"DPIC"] == 10
    assert codec.unlock(bag, PASSWORD) == keys.class_keys
    for bad in (b"", b"ABCD" + (100).to_bytes(4, "big") + b"short", tlv(b"VERS", 4),
                tlv(b"UUID", b"x" * 16) + tlv(b"UUID", b"y" * 16) + tlv(b"CLAS", 1) + tlv(b"UUID", b"z" * 16) + tlv(b"CLAS", 1),
                os.urandom(2 * 1024 ** 2)):
        with pytest.raises(MigrationError):
            codec.parse_keybag(bad)


def test_iteration_count_is_bounded_before_any_derivation():
    keys = Keys(PASSWORD)
    bag = codec.parse_keybag(keys.keybag())
    bag.attrs[b"DPIC"] = codec.MAX_ITERATIONS + 1
    with pytest.raises(MigrationError, match="Unsupported backup keybag"):
        codec.unlock(bag, PASSWORD)


def test_payload_codec_round_trip_and_padding_rules(tmp_path):
    key = os.urandom(32)
    for size in (0, 1, 15, 16, 17, 4096):
        data = os.urandom(size)
        path = tmp_path / f"p{size}"
        path.write_bytes(cbc_encrypt(key, data, pad=True))
        assert path.stat().st_size == codec.padded_length(size)
        with open(path, "rb") as file:
            assert codec.read_payload(file, key, size, 1 << 20) == data
        with open(path, "rb") as file:
            with pytest.raises(MigrationError):
                codec.read_payload(file, key, size + 1, 1 << 20)
    with pytest.raises(MigrationError, match="read limit"):
        codec.read_payload(open(path, "rb"), key, 4096, 100)


def test_class_prefixed_unwrap_rejects_bad_inputs():
    keys = Keys(PASSWORD)
    wrapped = keys.wrapped(3, os.urandom(32))
    assert codec.unwrap_with_class(keys.class_keys, wrapped, 3)[0] == 3
    with pytest.raises(MigrationError, match="disagrees"):
        codec.unwrap_with_class(keys.class_keys, wrapped, 4)
    with pytest.raises(MigrationError, match="unavailable"):
        codec.unwrap_with_class({1: keys.class_keys[1]}, wrapped)
    with pytest.raises(MigrationError, match="unexpected length"):
        codec.unwrap_with_class(keys.class_keys, wrapped[:-1])
    with pytest.raises(MigrationError, match="integrity"):
        codec.unwrap_with_class(keys.class_keys, wrapped[:20] + bytes([wrapped[20] ^ 1]) + wrapped[21:])
    # The independent RFC 3394 encoder and the product decoder agree on the RFC test vector.
    kek, plain = bytes.fromhex("000102030405060708090A0B0C0D0E0F"), bytes.fromhex("00112233445566778899AABBCCDDEEFF")
    assert rfc3394_wrap(kek, plain).hex().upper() == "1FA68B0A8112B447AEF34BD8FB5A7B829D3E862371D2CFE5"


def test_password_file_must_be_private_and_prompt_requires_a_terminal(tmp_path, monkeypatch):
    path = tmp_path / "password"
    path.write_bytes(PASSWORD + b"\n")
    os.chmod(path, 0o644)
    with pytest.raises(MigrationError, match="private"):
        codec.read_password(path)
    os.chmod(path, 0o600)
    assert codec.read_password(path) == PASSWORD
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    with pytest.raises(MigrationError, match="interactively"):
        codec.read_password(None)


def test_cli_with_password_file_reports_without_leaking(tmp_path, capsys):
    root = encrypted(tmp_path, account=ACCOUNT)
    secret = tmp_path / "password"
    fd = os.open(secret, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "wb") as file:
        file.write(PASSWORD)
    work = tmp_path / "work"
    assert main(["backup", "inspect", str(root), "--work-dir", str(work), "--password-file", str(secret)]) == 0
    captured = capsys.readouterr()
    assert "Status: consistent" in captured.out and leak_free(captured.out + captured.err)
    (run,) = work.glob("backup-inspect-*")
    assert leak_free((run / "migration-report.json").read_text())
    assert main(["backup", "inspect", str(root), "--work-dir", str(work)]) == 1
    assert "encrypted_backup_password_not_provided" in capsys.readouterr().out
    wrong = tmp_path / "wrong"
    fd = os.open(wrong, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "wb") as file:
        file.write(b"nope")
    assert main(["backup", "inspect", str(root), "--work-dir", str(work), "--password-file", str(wrong)]) == 1
    assert leak_free(capsys.readouterr().err)
