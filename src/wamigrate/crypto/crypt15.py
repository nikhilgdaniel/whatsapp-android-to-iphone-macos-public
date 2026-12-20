"""Authenticated crypt15 adapter. Never calls upstream's permissive decrypt method."""
from __future__ import annotations

import contextlib
import getpass
import hashlib
import importlib.metadata
import logging
import os
import re
import sqlite3
import shutil
import sys
import tempfile
import time
import zlib
from pathlib import Path

from ..local import MigrationError, open_regular, publish_without_overwrite, sha256_file, signature

CHUNK = 1024 * 1024
SQLITE_HEADER = b"SQLite format 3\x00"


@contextlib.contextmanager
def silence_crypto_logs():
    # The adapter is synchronous. Its CLI invocation is the isolation boundary.
    previous = logging.root.manager.disable
    logging.disable(logging.CRITICAL)
    try:
        yield
    finally:
        logging.disable(previous)


def normalize_key(value: str) -> str:
    cleaned = re.sub(r"[\s-]", "", value)
    if not re.fullmatch(r"[0-9a-fA-F]{64}", cleaned):
        raise MigrationError("Enter the matching exported 64-character hexadecimal backup key, not a password or passkey.")
    return cleaned.lower()


def read_key(path: Path | None = None) -> str:
    if path is not None:
        with open_regular(path) as file:
            info = os.fstat(file.fileno())
            if info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_nlink != 1:
                raise MigrationError("The key file must be owned by you, private (0600/0400), and not hard-linked.")
            raw = file.read(257)
        if len(raw) > 256:
            raise MigrationError("The protected key file is too large.")
        try:
            return normalize_key(raw.decode("ascii"))
        except UnicodeError:
            raise MigrationError("The key file must contain the exported hexadecimal key as text.") from None
    if not sys.stdin.isatty():
        raise MigrationError("Run decrypt interactively for hidden key entry, or use --key-file with a private local file.")
    # Never allow getpass to fall back to an echoed prompt.
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        try:
            value = getpass.getpass("WhatsApp exported backup key (hidden, never saved): ")
        except (EOFError, getpass.GetPassWarning):
            raise MigrationError("A hidden interactive key prompt is unavailable; use a private local key file.") from None
    return normalize_key(value)


def _header_and_key(source, key: str) -> tuple[int, bytes, bytes]:
    try:
        with silence_crypto_logs():
            from wa_crypt_tools.lib.db.db15 import Database15
            from wa_crypt_tools.lib.db.dbfactory import DatabaseFactory
            from wa_crypt_tools.lib.key.keyfactory import KeyFactory
            source.seek(0)
            database = DatabaseFactory.from_file(source)
            if not isinstance(database, Database15):
                raise MigrationError("Input is not a supported crypt15 backup.")
            offset = source.tell()
            iv = database.get_iv()
            aes_key = KeyFactory.from_hex(key).get()
            if not 1 <= offset <= 4096 or not isinstance(iv, bytes) or len(iv) != 16 or len(aes_key) != 32:
                raise MigrationError("Unsupported crypt15 header or key derivation.")
            return offset, iv, aes_key
    except ImportError:
        raise MigrationError("Install the pinned wa-crypt-tools research dependency before decrypting.") from None
    except MigrationError:
        raise
    except Exception:
        raise MigrationError("The crypt15 header is unsupported or damaged; no plaintext output was promoted.") from None


def _layout(source, total: int, offset: int) -> tuple[int, bytes, str, str]:
    if total - offset < 16:
        raise MigrationError("The encrypted backup is truncated.")
    source.seek(0)
    md5 = hashlib.md5()
    sha = hashlib.sha256()
    remaining = total - 16
    while remaining:
        block = source.read(min(CHUNK, remaining))
        if not block:
            raise MigrationError("The encrypted backup changed or was truncated.")
        sha.update(block)
        md5.update(block)
        remaining -= len(block)
    tail = source.read(16)
    sha.update(tail)
    has_md5 = len(tail) == 16 and total - offset >= 32 and md5.digest() == tail
    trailer = 32 if has_md5 else 16
    source.seek(total - trailer)
    tag = source.read(16)
    return total - offset - trailer, tag, "gcm-with-md5-trailer" if has_md5 else "gcm-tag-only", sha.hexdigest()


def _authenticated_pass(source, offset: int, length: int, tag: bytes, iv: bytes, aes_key: bytes, consume=None):
    from Cryptodome.Cipher import AES
    cipher = AES.new(aes_key, AES.MODE_GCM, nonce=iv)
    source.seek(offset)
    remaining = length
    while remaining:
        block = source.read(min(CHUNK, remaining))
        if not block:
            raise MigrationError("The encrypted input changed or was truncated.")
        remaining -= len(block)
        plain = cipher.decrypt(block)
        if consume is not None:
            consume(plain)
    try:
        cipher.verify(tag)
    except ValueError:
        raise MigrationError("Backup authentication failed: wrong key, corrupted data or unsupported format. No output was promoted.") from None


class BoundedPlaintext:
    def __init__(self, output, maximum: int):
        self.output, self.maximum, self.written = output, maximum, 0
        self.decompressor = None
        self.mode = None
        self.prefix = bytearray()

    def _write(self, value: bytes):
        if self.written + len(value) > self.maximum:
            raise MigrationError("Decrypted output exceeds the configured size limit.")
        self.output.write(value)
        self.written += len(value)

    def consume(self, value: bytes):
        if self.mode is None:
            self.prefix.extend(value)
            if len(self.prefix) < len(SQLITE_HEADER):
                return
            value = bytes(self.prefix)
            self.prefix.clear()
            if value.startswith(SQLITE_HEADER):
                self.mode = "sqlite"
            else:
                self.mode = "zlib"
                self.decompressor = zlib.decompressobj()
        if self.mode == "sqlite":
            self._write(value)
            return
        try:
            while value:
                block = self.decompressor.decompress(value, min(CHUNK, self.maximum - self.written + 1))
                self._write(block)
                value = self.decompressor.unconsumed_tail
            if self.decompressor.unused_data:
                raise MigrationError("Unexpected trailing compressed data; this format is unsupported.")
        except zlib.error:
            raise MigrationError("Authenticated data is not a supported zlib-compressed SQLite database.") from None

    def finish(self):
        if self.mode is None or (self.mode == "zlib" and not self.decompressor.eof):
            raise MigrationError("Authenticated plaintext is empty or its compressed stream is incomplete.")
        if self.written < 16:
            raise MigrationError("Authenticated plaintext is not a complete SQLite database.")


def sqlite_summary(path: Path) -> dict:
    with open_regular(path) as file:
        if file.read(16) != SQLITE_HEADER:
            raise MigrationError("Authenticated plaintext is not SQLite.")
    connection = sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    try:
        connection.execute("PRAGMA trusted_schema=OFF")
        connection.execute("PRAGMA query_only=ON")
        deadline = time.monotonic() + 60
        connection.set_progress_handler(lambda: int(time.monotonic() > deadline), 10000)
        if connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise MigrationError("The decrypted SQLite database failed integrity checking.")
        foreign_keys = len(connection.execute("PRAGMA foreign_key_check").fetchall())
        if foreign_keys:
            raise MigrationError("The decrypted database has foreign-key violations; output was not promoted.")
        # Query known base tables only. No arbitrary views, bodies or identifiers are read.
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
        summary = {"integrity_check": "ok", "foreign_key_violations": foreign_keys, "table_count": len(tables)}
        for table, label in [("message", "android_messages"), ("chat", "android_chats"), ("message_media", "media_rows")]:
            if table in tables:
                summary[label] = connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
        if "message" not in tables or "chat" not in tables or "jid" not in tables:
            raise MigrationError("This SQLite file lacks the current Android WhatsApp base tables; its schema is unsupported.")
        columns = {row[1] for row in connection.execute('PRAGMA table_info("message")')}
        if "timestamp" in columns:
            earliest, latest = connection.execute(
                'SELECT MIN(timestamp), MAX(timestamp) FROM "message" WHERE typeof(timestamp)=\'integer\'').fetchone()
            summary["earliest_message_ms"], summary["latest_message_ms"] = earliest, latest
        return summary
    except sqlite3.Error:
        raise MigrationError("SQLite validation failed or exceeded its time budget; output was not promoted.") from None
    finally:
        connection.close()


def decrypt_backup(source_path: Path, key: str, destination: Path, *, max_input_bytes: int = 4 * 1024 ** 3,
                   max_output_bytes: int = 2 * 1024 ** 3) -> dict:
    key = normalize_key(key)
    if max_input_bytes <= 0 or max_output_bytes <= 0:
        raise MigrationError("Input and output limits must be positive.")
    if destination.exists() or destination.is_symlink():
        raise MigrationError("Refusing to overwrite an existing output.")
    if not destination.parent.is_dir() or destination.parent.is_symlink():
        raise MigrationError("Output must be inside an existing non-symlink directory.")
    temporary = None
    try:
        with open_regular(source_path) as source:
            before = signature(source)
            total = before[2]
            if not 32 <= total <= max_input_bytes:
                raise MigrationError("Encrypted input is truncated or exceeds its size limit.")
            offset, iv, aes_key = _header_and_key(source, key)
            length, tag, layout, source_hash = _layout(source, total, offset)
            # Pass one verifies the full tag while discarding plaintext. No disk plaintext yet.
            _authenticated_pass(source, offset, length, tag, iv, aes_key)
            if signature(source) != before:
                raise MigrationError("The encrypted input changed during authentication.")
            if shutil.disk_usage(destination.parent).free < max_output_bytes + 64 * 1024 ** 2:
                raise MigrationError("Insufficient free space for the configured output limit and headroom; select a smaller output limit or another volume.")
            fd, name = tempfile.mkstemp(prefix=".decrypted-", suffix=".part", dir=destination.parent)
            temporary = Path(name)
            with os.fdopen(fd, "wb") as output:
                os.fchmod(output.fileno(), 0o600)
                bounded = BoundedPlaintext(output, max_output_bytes)
                _authenticated_pass(source, offset, length, tag, iv, aes_key, bounded.consume)
                bounded.finish()
                output.flush()
                os.fsync(output.fileno())
            if signature(source) != before:
                raise MigrationError("The encrypted input changed during decryption.")
            summary = sqlite_summary(temporary)
            if signature(source) != before:
                raise MigrationError("The encrypted input changed during SQLite validation.")
            result = {"tool": "wamigrate", "report_schema": 1, "phase": 1, "stage": "decrypt",
                      "crypto_library": "wa-crypt-tools", "crypto_library_version": importlib.metadata.version("wa-crypt-tools"),
                      "authentication": "AES-GCM verified before disk plaintext and again before promotion",
                      "format_layout": layout, "encrypted_sha256": source_hash, "encrypted_bytes": total,
                      "decrypted_sha256": sha256_file(temporary), "decrypted_bytes": temporary.stat().st_size,
                      **summary, "chat_content_included": False, "phone_data_modified": False,
                      "migration_compatibility": "source-only; iOS unvalidated", "ready_for_restore": False}
            publish_without_overwrite(temporary, destination)
            temporary = None
            return result
    except MigrationError:
        raise
    except Exception:
        # Upstream key objects/exceptions can include key data. Never propagate them.
        raise MigrationError("Local decryption failed; no output was promoted. Check protected paths, dependencies and disk space.") from None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
