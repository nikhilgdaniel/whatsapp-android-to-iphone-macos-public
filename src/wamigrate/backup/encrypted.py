"""Read-only codec for encrypted iOS backups (iOS 10.2+ keybag format). Keys and passwords never leave memory.

Format, as documented by public backup research (iphone-dataprotection, iphone_backup_decrypt):
- Manifest.plist `BackupKeyBag` is a TLV keybag: 4-byte ASCII tag, 4-byte big-endian length, value.
  Attributes come first; each class key starts with a further `UUID` and carries CLAS/WRAP/WPKY/KTYP.
- Password key = PBKDF2-SHA1(PBKDF2-SHA256(password, DPSL, DPIC), SALT, ITER), 32 bytes.
- Class keys whose WRAP has the passcode bit are RFC 3394 AES key-wrapped with that key.
- Manifest.plist `ManifestKey` = 4-byte little-endian protection class + wrapped key; Manifest.db is
  AES-256-CBC with a zero IV.
- Each file's MBFile `EncryptionKey` NS.data = 4-byte class + wrapped key; payloads are AES-256-CBC,
  zero IV, PKCS7-padded to the next 16-byte block.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import getpass
import hashlib
import os
from pathlib import Path
import sys

from ..local import MigrationError, open_regular

WRAP_PASSCODE = 2
CLASS_TAGS = frozenset({b"CLAS", b"WRAP", b"WPKY", b"KTYP", b"PBKY"})
MAX_KEYBAG = 1024 ** 2
MAX_ITERATIONS = 50_000_000
ZERO_IV = bytes(16)


@dataclass
class Keybag:
    attrs: dict = field(default_factory=dict)
    classes: dict = field(default_factory=dict)


def _value(data: bytes):
    return int.from_bytes(data, "big") if len(data) == 4 else data


def parse_keybag(data) -> Keybag:
    if not isinstance(data, bytes) or not 8 <= len(data) <= MAX_KEYBAG:
        raise MigrationError("The backup keybag is missing or outside its size limit.")
    bag, current, offset, uuid_seen = Keybag(), None, 0, False
    while offset < len(data):
        if offset + 8 > len(data):
            raise MigrationError("The backup keybag is truncated.")
        tag, length = data[offset:offset + 4], int.from_bytes(data[offset + 4:offset + 8], "big")
        value = data[offset + 8:offset + 8 + length]
        if len(value) != length or not tag.isalnum():
            raise MigrationError("The backup keybag is malformed.")
        offset += 8 + length
        if tag == b"UUID" and uuid_seen:
            if current is not None:
                _store_class(bag, current)
            current = {b"UUID": value}
        elif tag == b"UUID":
            uuid_seen = True
            bag.attrs[tag] = value
        elif current is not None and tag in CLASS_TAGS:
            current[tag] = _value(value)
        elif current is None:
            if tag in bag.attrs:
                raise MigrationError("The backup keybag repeats an attribute.")
            bag.attrs[tag] = _value(value)
        else:
            raise MigrationError("The backup keybag has an unexpected class-key field.")
    if current is not None:
        _store_class(bag, current)
    if not bag.classes or len(bag.classes) > 64:
        raise MigrationError("The backup keybag has no usable class keys.")
    return bag


def _store_class(bag: Keybag, entry: dict) -> None:
    number = entry.get(b"CLAS")
    if type(number) is not int or number in bag.classes:
        raise MigrationError("The backup keybag has a missing or duplicate protection class.")
    bag.classes[number] = entry


def unlock(bag: Keybag, password: bytes) -> dict[int, bytes]:
    """Derive the password key and unwrap every passcode-wrapped class key; a wrong password fails closed."""
    from cryptography.hazmat.primitives.keywrap import InvalidUnwrap, aes_key_unwrap
    attrs = bag.attrs
    salt, iterations = attrs.get(b"SALT"), attrs.get(b"ITER")
    dp_salt, dp_iterations = attrs.get(b"DPSL"), attrs.get(b"DPIC")
    if not all(isinstance(v, bytes) and 8 <= len(v) <= 64 for v in (salt, dp_salt)) or not all(
            type(v) is int and 1 <= v <= MAX_ITERATIONS for v in (iterations, dp_iterations)):
        raise MigrationError("Unsupported backup keybag: only the iOS 10.2+ double-derivation format is supported.")
    if not isinstance(password, bytes) or not 1 <= len(password) <= 1024:
        raise MigrationError("The backup password is empty or too long.")
    first = hashlib.pbkdf2_hmac("sha256", password, dp_salt, dp_iterations, 32)
    key = hashlib.pbkdf2_hmac("sha1", first, salt, iterations, 32)
    keys = {}
    for number, entry in bag.classes.items():
        wrapped = entry.get(b"WPKY")
        if type(entry.get(b"WRAP")) is not int or not entry[b"WRAP"] & WRAP_PASSCODE or not isinstance(wrapped, bytes):
            continue
        try:
            keys[number] = aes_key_unwrap(key, wrapped)
        except (InvalidUnwrap, ValueError):
            raise MigrationError("The backup password is wrong or the keybag is unsupported; nothing was decrypted.") from None
    if not keys:
        raise MigrationError("The backup keybag has no password-protected class keys.")
    return keys


def unwrap_with_class(class_keys: dict[int, bytes], blob, protection_class=None) -> tuple[int, bytes]:
    """Unwrap a 4-byte-class-prefixed key; the prefix must agree with any separately recorded class."""
    from cryptography.hazmat.primitives.keywrap import InvalidUnwrap, aes_key_unwrap
    if not isinstance(blob, bytes) or len(blob) != 44:
        raise MigrationError("An encrypted backup key record has an unexpected length.")
    number = int.from_bytes(blob[:4], "little")
    if protection_class is not None and number != protection_class:
        raise MigrationError("An encrypted file's key class disagrees with its protection class.")
    if number not in class_keys:
        raise MigrationError("An encrypted file uses a protection class whose key is unavailable.")
    try:
        return number, aes_key_unwrap(class_keys[number], blob[4:])
    except (InvalidUnwrap, ValueError):
        raise MigrationError("An encrypted backup key failed its integrity check.") from None


def _cbc(key: bytes):
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    return Cipher(algorithms.AES(key), modes.CBC(ZERO_IV)).decryptor()


def decrypt_manifest(manifest_key, ciphertext: bytes, class_keys: dict[int, bytes]) -> bytes:
    number, key = unwrap_with_class(class_keys, manifest_key)
    if not ciphertext or len(ciphertext) % 16:
        raise MigrationError("The encrypted Manifest.db has an invalid length.")
    decryptor = _cbc(key)
    plain = decryptor.update(ciphertext) + decryptor.finalize()
    if plain[:16] != b"SQLite format 3\x00":
        raise MigrationError("Manifest.db did not decrypt to SQLite; the backup or its keys are inconsistent.")
    page = int.from_bytes(plain[16:18], "big")
    page = 65536 if page == 1 else page
    pad = plain[-1]
    # Tolerate PKCS7 padding only when it is valid and removing it restores a whole number of pages.
    if page and len(plain) % page and 1 <= pad <= 16 and plain[-pad:] == bytes([pad]) * pad and (len(plain) - pad) % page == 0:
        plain = plain[:-pad]
    return plain


def padded_length(size: int) -> int:
    return size + 16 - size % 16


def read_payload(file, key: bytes, size: int, limit: int) -> bytes:
    """Fully decrypt one bounded payload and verify its PKCS7 padding and recorded size."""
    if size > limit:
        raise MigrationError("An encrypted backup payload exceeds its read limit.")
    data = file.read(padded_length(size) + 1)
    if len(data) != padded_length(size):
        raise MigrationError("An encrypted backup payload length does not match its recorded size.")
    decryptor = _cbc(key)
    plain = decryptor.update(data) + decryptor.finalize()
    pad = plain[-1]
    if not 1 <= pad <= 16 or plain[-pad:] != bytes([pad]) * pad or len(plain) - pad != size:
        raise MigrationError("An encrypted backup payload has invalid padding.")
    return plain[:size]


def read_head(file, key: bytes, length: int = 16) -> bytes:
    """Decrypt only the first block(s); CBC with a zero IV needs nothing earlier."""
    blocks = -(-length // 16) * 16
    data = file.read(blocks)
    if len(data) != blocks:
        return b""
    decryptor = _cbc(key)
    return (decryptor.update(data) + decryptor.finalize())[:length]


def read_password(path: Path | None = None) -> bytes:
    """Hidden prompt or an owned private file; the password is never echoed, logged or stored."""
    if path is not None:
        with open_regular(path) as file:
            info = os.fstat(file.fileno())
            if info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_nlink != 1:
                raise MigrationError("The password file must be owned by you, private (0600/0400), and not hard-linked.")
            raw = file.read(1025)
        if len(raw) > 1024:
            raise MigrationError("The password file is too large.")
        return raw.rstrip(b"\r\n")
    if not sys.stdin.isatty():
        raise MigrationError("Run interactively for a hidden password prompt, or use --password-file with a private local file.")
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        try:
            value = getpass.getpass("iPhone backup encryption password (hidden, never saved): ")
        except (EOFError, getpass.GetPassWarning):
            raise MigrationError("A hidden interactive password prompt is unavailable; use a private password file.") from None
    return value.encode("utf-8")
