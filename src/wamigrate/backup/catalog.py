"""Private whole-tree byte catalog and independent re-read. Never writes to source.

Matching two reads establishes preservation of these bytes, not device recovery,
source completeness, manifest Size semantics or WhatsApp active-account identity.
"""
from __future__ import annotations

from contextlib import suppress
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import stat
import time
import uuid

from ..database.inspect import inspect_database
from ..local import MigrationError, new_run, open_regular, sha256_file

MAX_ENTRIES = 2_000_000


def _signature(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _json(path, value):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as file:
        json.dump(value, file, indent=2)
        file.flush()
        os.fsync(file.fileno())


class _TreeRead:
    def __init__(self, source, timeout_seconds, progress):
        if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
            raise MigrationError("Catalog time limit must be finite and positive.")
        self.source = Path(source).absolute()
        self.initial = self.source.lstat()
        if (not stat.S_ISDIR(self.initial.st_mode) or self.initial.st_uid != os.getuid()
                or self.source.is_symlink()):
            raise MigrationError("Catalog source must be an owned real directory.")
        self.deadline = time.monotonic() + timeout_seconds
        self.files = self.directories = self.bytes = self.entries = 0
        self.progress = progress
        self.last_event = time.monotonic()

    def check(self):
        if time.monotonic() > self.deadline or self.entries > MAX_ENTRIES:
            raise MigrationError("Catalog read exceeded its entry or time limit.")
        if self.progress is not None and time.monotonic() - self.last_event >= 30:
            self.progress(self.counts())
            self.last_event = time.monotonic()

    def counts(self):
        return {"files_hashed": self.files, "directories": self.directories, "bytes_hashed": self.bytes}

    def walk(self):
        root_fd = os.open(self.source, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            if _signature(os.fstat(root_fd)) != _signature(self.initial):
                raise MigrationError("Catalog source changed before inspection.")
            yield from self._directory(root_fd, b"")
            if _signature(self.source.lstat()) != _signature(self.initial):
                raise MigrationError("Catalog source directory changed during inspection.")
        finally:
            os.close(root_fd)

    def _directory(self, fd, relative):
        self.entries += 1
        self.check()
        before = os.fstat(fd)
        self._safe(before, directory=True)
        with os.scandir(fd) as listing:
            names = []
            for entry in listing:
                self.check()
                if self.entries + len(names) >= MAX_ENTRIES:
                    raise MigrationError("Catalog read exceeded its entry limit.")
                names.append(entry.name)
        for name in sorted(names):
            self.check()
            path = relative + (b"/" if relative else b"") + os.fsencode(name)
            info = os.stat(name, dir_fd=fd, follow_symlinks=False)
            if stat.S_ISDIR(info.st_mode):
                child = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                try:
                    if _signature(info) != _signature(os.fstat(child)):
                        raise MigrationError("Catalog directory changed during inspection.")
                    yield from self._directory(child, path)
                finally:
                    os.close(child)
                if _signature(os.stat(name, dir_fd=fd, follow_symlinks=False)) != _signature(info):
                    raise MigrationError("Catalog directory changed during inspection.")
            else:
                yield self._file(fd, name, path, info)
        if _signature(os.fstat(fd)) != _signature(before):
            raise MigrationError("Catalog directory changed during inspection.")
        self.directories += 1
        yield relative, "directory", json.dumps(_signature(before)), None, None

    def _safe(self, info, *, directory=False):
        expected = stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)
        if (not expected or info.st_dev != self.initial.st_dev or info.st_uid != os.getuid()
                or (not directory and info.st_nlink != 1)):
            raise MigrationError("Catalog refuses links, special, unowned or cross-filesystem objects.")

    def _file(self, parent, name, relative, before):
        self.entries += 1
        self._safe(before)
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        try:
            if _signature(os.fstat(fd)) != _signature(before):
                raise MigrationError("Catalog file changed before hashing.")
            sha256, sha1 = hashlib.sha256(), hashlib.sha1()
            copied = 0
            while block := os.read(fd, 4 * 1024 * 1024):
                self.check()
                copied += len(block)
                if copied > before.st_size:
                    raise MigrationError("Catalog file grew while hashing.")
                sha256.update(block)
                sha1.update(block)
                self.bytes += len(block)
            if (copied != before.st_size or _signature(os.fstat(fd)) != _signature(before)
                    or _signature(os.stat(name, dir_fd=parent, follow_symlinks=False)) != _signature(before)):
                raise MigrationError("Catalog file changed during hashing.")
            self.files += 1
            return relative, "file", json.dumps(_signature(before)), sha256.digest(), sha1.digest()
        finally:
            os.close(fd)


def _outside(source, output):
    if Path(output).resolve().is_relative_to(Path(source).resolve()):
        raise MigrationError("Catalog/report output must be outside the source tree.")


def create_catalog(source: Path, work: Path, *, timeout_seconds=7200, progress=None):
    _outside(source, work)
    reader = _TreeRead(source, timeout_seconds, progress)
    run = new_run(work, "backup-catalog")
    catalog = run / "catalog.sqlite"
    fd = os.open(catalog, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    os.close(fd)
    connection = sqlite3.connect(catalog)
    try:
        connection.execute("PRAGMA synchronous=FULL")
        connection.execute("CREATE TABLE entries(path BLOB PRIMARY KEY, kind TEXT, signature TEXT, sha256 BLOB, sha1 BLOB)")
        for entry in reader.walk():
            connection.execute("INSERT INTO entries VALUES (?,?,?,?,?)", entry)
            if reader.entries % 256 == 0:
                connection.commit()
        connection.commit()
    except BaseException:
        with suppress(Exception):
            connection.commit()  # Keep a partial catalog, never promote it as complete.
        raise
    finally:
        connection.close()
    _json(run / "binding.private.json", {
        "schema": 1, "status": "created", "source": str(reader.source),
        "root_identity": [reader.initial.st_dev, reader.initial.st_ino],
        "catalog_sha256": sha256_file(catalog), "counts": reader.counts(),
    })
    report = {"stage": "backup_catalog_create", "status": "created_requires_independent_reread",
              **reader.counts(), "source_modified": False, "identifiers_included": False,
              "full_backup_verified": False, "ready_for_restore": False}
    _json(run / "create-report.json", report)
    return run, report


def verify_catalog(source: Path, run: Path, *, timeout_seconds=7200, progress=None):
    _outside(source, run)
    with open_regular(run / "binding.private.json") as file:
        encoded = file.read(64 * 1024 + 1)
    if len(encoded) > 64 * 1024:
        raise MigrationError("Catalog binding exceeds its limit.")
    try:
        binding = json.loads(encoded)
    except Exception:
        raise MigrationError("Catalog binding is invalid.") from None
    if (not isinstance(binding, dict) or binding.get("schema") != 1 or binding.get("status") != "created"
            or not isinstance(binding.get("catalog_sha256"), str)
            or not re.fullmatch(r"[0-9a-f]{64}", binding["catalog_sha256"])):
        raise MigrationError("Catalog is incomplete or unsupported.")
    reader = _TreeRead(source, timeout_seconds, progress)
    if binding.get("root_identity") != [reader.initial.st_dev, reader.initial.st_ino]:
        raise MigrationError("Catalog is bound to a different source directory.")
    catalog = run / "catalog.sqlite"
    if sha256_file(catalog) != binding["catalog_sha256"]:
        raise MigrationError("Catalog changed after creation.")

    def analyze(db, inspection):
        checked = 0
        for entry in reader.walk():
            saved = db.execute("SELECT path,kind,signature,sha256,sha1 FROM entries WHERE path=?", (entry[0],)).fetchone()
            if saved != entry:
                raise MigrationError("Source bytes or metadata do not match the private catalog.")
            checked += 1
        if checked != db.execute("SELECT COUNT(*) FROM entries").fetchone()[0]:
            raise MigrationError("Source entries were removed after catalog creation.")

    inspect_database(catalog, timeout_seconds=timeout_seconds, _analyze=analyze)
    if sha256_file(catalog) != binding["catalog_sha256"] or binding.get("counts") != reader.counts():
        raise MigrationError("Catalog changed or entry totals do not reconcile.")
    report = {"stage": "backup_catalog_verify", "status": "source_bytes_and_metadata_match",
              **reader.counts(), "source_modified": False, "identifiers_included": False,
              "full_backup_verified": False, "recovery_verified": False, "ready_for_restore": False}
    _json(run / ("verify-report-" + uuid.uuid4().hex + ".json"), report)
    return report
