"""Read-only inspection of a local iOS backup directory. Nothing in the backup is ever written."""
from __future__ import annotations

from collections import Counter
from contextlib import contextmanager
from datetime import datetime
import hashlib
import math
import os
from pathlib import Path
import plistlib
import re
import stat
import tempfile
import time

from .. import __version__
from ..database.inspect import inspect_database
from ..local import MigrationError, open_regular
from . import encrypted as codec

REQUIRED_FILES = ("Info.plist", "Manifest.plist", "Status.plist", "Manifest.db")
BUNDLE = "net.whatsapp.WhatsApp"
GROUP_DOMAIN = "AppDomainGroup-group.net.whatsapp.WhatsApp.shared"
APP_DOMAIN = "AppDomain-net.whatsapp.WhatsApp"
BUSINESS_GROUP_DOMAIN = "AppDomainGroup-group.net.whatsapp.WhatsAppSMB.shared"
BUSINESS_APP_DOMAIN = "AppDomain-net.whatsapp.WhatsAppSMB"
# One observed profile (reviewed wamove PR 1), not an established rule for every build.
PREFERENCES = "Library/Preferences/group.net.whatsapp.WhatsApp.shared.plist"
ACCOUNT = re.compile(r"[A-Za-z0-9-]{1,128}")
STORE = re.compile(r"(?:data/([^/]+)/)?ChatStorage\.sqlite")
FILE_ID = re.compile(r"[0-9a-f]{40}")
KINDS = {1: "file", 2: "directory", 4: "symlink"}
MODE_FLAGS = {stat.S_IFREG: 1, stat.S_IFDIR: 2, stat.S_IFLNK: 4}
SQLITE_MAGIC = b"SQLite format 3\x00"
PLIST_LIMIT = 64 * 1024 ** 2
MBFILE_LIMIT = 1024 ** 2
MAX_FILES_ROWS = 10_000_000
MAX_STATE_ENTRIES = MAX_FILES_ROWS + 1024
COMPANION_NAMES = frozenset({"Contacts.sqlite", "ContactsV2.sqlite", "LID.sqlite"})


def _domain_kind(domain: str) -> str:
    return {GROUP_DOMAIN: "group", APP_DOMAIN: "app", BUSINESS_GROUP_DOMAIN: "business_group",
            BUSINESS_APP_DOMAIN: "business_app"}.get(domain, "other_whatsapp")


def _plist(path: Path, limit: int = PLIST_LIMIT):
    try:
        with open_regular(path) as file:
            data = file.read(limit + 1)
    except OSError:
        raise MigrationError("A backup metadata file is unreadable; grant this Terminal Full Disk Access if the backup is in MobileSync.") from None
    if len(data) > limit:
        raise MigrationError("A backup metadata file exceeds its size limit.")
    try:
        return plistlib.loads(data)
    except Exception:
        raise MigrationError("A backup metadata file is not a valid property list; no report was published.") from None


def decode_mbfile(blob) -> dict:
    """Decode an MBFile keyed archive by following $top and UID references, never fixed indexes."""
    if not isinstance(blob, bytes) or len(blob) > MBFILE_LIMIT:
        raise ValueError("MBFile blob")
    archive = plistlib.loads(blob)
    if not isinstance(archive, dict) or archive.get("$archiver") != "NSKeyedArchiver":
        raise ValueError("archiver")
    objects, top = archive.get("$objects"), archive.get("$top")
    if not isinstance(objects, list) or not 1 < len(objects) <= 4096 or not isinstance(top, dict):
        raise ValueError("objects")

    def resolve(value):
        if isinstance(value, plistlib.UID):
            if not 0 < value.data < len(objects):
                raise ValueError("UID")
            return objects[value.data]
        return value

    root = resolve(top.get("root"))
    if not isinstance(root, dict) or not isinstance(root.get("$class"), plistlib.UID):
        raise ValueError("root")
    cls = resolve(root["$class"])
    if not isinstance(cls, dict) or cls.get("$classname") != "MBFile":
        raise ValueError("class")
    path, size, mode = resolve(root.get("RelativePath")), root.get("Size"), root.get("Mode")
    protection = root.get("ProtectionClass")
    if not isinstance(path, str) or type(size) is not int or size < 0 or type(mode) is not int:
        raise ValueError("fields")
    key = resolve(root.get("EncryptionKey")) if "EncryptionKey" in root else None
    if isinstance(key, dict):
        key = key.get("NS.data")
    return {"relative_path": path, "size": size, "mode": mode,
            "protection_class": protection if type(protection) is int else None,
            "encryption_key": key if isinstance(key, bytes) else None}


def _owned_directory(path: Path) -> None:
    try:
        info = path.lstat()
    except OSError:
        raise MigrationError("Backup directory is missing or unreadable; grant this Terminal Full Disk Access if it is in MobileSync.") from None
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
        raise MigrationError("Use an owned backup directory, not a symlink or another user's folder.")
    for name in REQUIRED_FILES:
        try:
            item = (path / name).lstat()
        except OSError:
            raise MigrationError("Backup is incomplete: a required metadata file is missing.") from None
        if not stat.S_ISREG(item.st_mode):
            raise MigrationError("Backup metadata files must be regular files, not symlinks or special files.")


def _signature(info) -> tuple:
    return (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _state(path: Path, *, deadline: float) -> bytes:
    """Private bounded stat catalog, not a payload checksum or an atomic snapshot."""
    digest = hashlib.sha256()
    entries = 0

    def check():
        if time.monotonic() > deadline or entries >= MAX_STATE_ENTRIES:
            raise MigrationError("Backup filesystem inspection exceeded its entry or time limit.")

    def record(relative, info):
        nonlocal entries
        check()
        entries += 1
        name = os.fsencode(relative)
        digest.update(len(name).to_bytes(8, "big"))
        digest.update(name)
        digest.update(repr(_signature(info)).encode("ascii") + b"\n")

    def children(directory):
        names = []
        with os.scandir(directory) as listing:
            for item in listing:
                check()
                if entries + len(names) >= MAX_STATE_ENTRIES:
                    raise MigrationError("Backup filesystem inspection exceeded its entry or time limit.")
                names.append(item.name)
        return sorted(names)

    try:
        root_fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            root = os.fstat(root_fd)
            if root.st_uid != os.getuid():
                raise MigrationError("Use an owned backup directory.")
            record("", root)
            for name in children(root_fd):
                info = os.stat(name, dir_fd=root_fd, follow_symlinks=False)
                record(name, info)
                if not re.fullmatch("[0-9a-f]{2}", name):
                    continue
                if not stat.S_ISDIR(info.st_mode):
                    raise MigrationError("Backup payload shards must be directories, not links or special files.")
                shard_fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=root_fd)
                try:
                    if _signature(os.fstat(shard_fd)) != _signature(info):
                        raise MigrationError("The backup changed during inspection; no report was published.")
                    for child in children(shard_fd):
                        child_info = os.stat(child, dir_fd=shard_fd, follow_symlinks=False)
                        if stat.S_ISDIR(child_info.st_mode):
                            raise MigrationError("Nested payload directories are outside the supported backup layout.")
                        record(name + "/" + child, child_info)
                    if (_signature(os.fstat(shard_fd)) != _signature(info)
                            or _signature(os.stat(name, dir_fd=root_fd, follow_symlinks=False)) != _signature(info)):
                        raise MigrationError("The backup changed during inspection; no report was published.")
                finally:
                    os.close(shard_fd)
            if _signature(os.fstat(root_fd)) != _signature(root) or _signature(path.lstat()) != _signature(root):
                raise MigrationError("The backup changed during inspection; no report was published.")
            check()
            return digest.digest()
        finally:
            os.close(root_fd)
    except OSError:
        raise MigrationError("The backup changed during inspection or became unreadable; no report was published.") from None


@contextmanager
def _shard(backup: Path, ident: str):
    """Anchor payload access to directory descriptors; never follow shard links."""
    if not isinstance(ident, str) or not FILE_ID.fullmatch(ident):
        raise MigrationError("Invalid backup payload identifier.")
    root = os.open(backup, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        shard = os.open(ident[:2], os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=root)
        try:
            yield shard
        finally:
            os.close(shard)
    finally:
        os.close(root)


@contextmanager
def _open_payload(backup: Path, ident: str):
    with _shard(backup, ident) as shard:
        fd = os.open(ident, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=shard)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise MigrationError("Backup payload must be a regular file.")
            file = os.fdopen(fd, "rb")
        except BaseException:
            os.close(fd)
            raise
        with file:
            yield file


def _metadata(manifest: dict, status: dict) -> dict:
    lockdown = manifest.get("Lockdown") if isinstance(manifest.get("Lockdown"), dict) else {}
    apps = manifest.get("Applications") if isinstance(manifest.get("Applications"), dict) else {}
    app = apps.get(BUNDLE) if isinstance(apps.get(BUNDLE), dict) else None

    def text(value):
        return value if isinstance(value, str) and len(value) <= 64 else None
    date = status.get("Date")
    # Allowlisted fields only: Info.plist and Lockdown also hold names, serials and phone numbers.
    return {"device": {"product_type": text(lockdown.get("ProductType")), "ios_version": text(lockdown.get("ProductVersion")),
                       "ios_build": text(lockdown.get("BuildVersion"))},
            "backup": {"manifest_version": text(manifest.get("Version")), "status_version": text(status.get("Version")),
                       "snapshot_state": text(status.get("SnapshotState")), "backup_state": text(status.get("BackupState")),
                       "is_full_backup": status.get("IsFullBackup") if isinstance(status.get("IsFullBackup"), bool) else None,
                       "encrypted": manifest.get("IsEncrypted") if isinstance(manifest.get("IsEncrypted"), bool) else None,
                       "date": date.isoformat() if isinstance(date, datetime) else None},
            "whatsapp_app": {"in_manifest_applications": app is not None,
                             "bundle_version": text(app.get("CFBundleVersion")) if app else None}}


class _Scan:
    """Single streaming pass over Manifest.db Files rows."""

    def __init__(self, backup: Path, deadline: float, class_keys: dict | None = None):
        self.backup = backup
        self.deadline = deadline
        # Encrypted backups only: unlocked class keys, and wrapped file keys for WhatsApp entries.
        self.class_keys = class_keys
        self.file_keys: dict[tuple[str, str], tuple[bytes | None, int | None]] = {}
        self.kinds, self.protection = Counter(), Counter()
        self.problems = Counter()
        self.referenced: set[str] = set()
        self.whatsapp: dict[tuple[str, str], tuple[str, int]] = {}
        self.domains: dict[str, Counter] = {}
        self.missing_parent = 0
        self.rows = 0

    def row(self, ident, domain, path, flags, blob):
        self.rows += 1
        if not (isinstance(ident, str) and FILE_ID.fullmatch(ident) and isinstance(domain, str) and isinstance(path, str)):
            self.problems["file_row_malformed"] += 1
            return
        kind = KINDS.get(flags) if type(flags) is int else None
        self.kinds[kind or "unknown"] += 1
        if kind is None:
            self.problems["unknown_file_flags"] += 1
        if hashlib.sha1(f"{domain}-{path}".encode("utf-8", "surrogateescape")).hexdigest() != ident:
            self.problems["file_id_mismatch"] += 1
        try:
            record = decode_mbfile(blob)
        except Exception:
            self.problems["mbfile_decode_failure"] += 1
            return
        if record["relative_path"] != path:
            self.problems["relative_path_mismatch"] += 1
        if MODE_FLAGS.get(stat.S_IFMT(record["mode"])) != flags:
            self.problems["mode_flag_mismatch"] += 1
        self.protection[str(record["protection_class"])] += 1
        if "whatsapp" in domain.lower():
            self.domains.setdefault(_domain_kind(domain), Counter())[kind or "unknown"] += 1
            self.whatsapp[(domain, path)] = (ident, record["size"]) if kind == "file" else ("", -1)
            if kind == "file" and self.class_keys is not None:
                self.file_keys[(domain, path)] = (record["encryption_key"], record["protection_class"])
        if kind != "file":
            return
        expected = record["size"]
        if self.class_keys is not None:
            blob = record["encryption_key"]
            if blob is None:
                self.problems["encryption_key_missing"] += 1
            elif len(blob) != 44 or int.from_bytes(blob[:4], "little") != record["protection_class"]:
                self.problems["encryption_key_class_mismatch"] += 1
            elif record["protection_class"] not in self.class_keys:
                self.problems["protection_class_key_unavailable"] += 1
            expected = codec.padded_length(record["size"])
        self.referenced.add(ident)
        try:
            with _shard(self.backup, ident) as shard:
                info = os.stat(ident, dir_fd=shard, follow_symlinks=False)
        except FileNotFoundError:
            self.problems["payload_missing"] += 1
            return
        if not stat.S_ISREG(info.st_mode):
            self.problems["payload_not_regular"] += 1
        elif info.st_size != expected:
            self.problems["payload_size_mismatch"] += 1

    def read(self, key: tuple[str, str], limit: int) -> bytes:
        ident, size = self.whatsapp[key]
        with _open_payload(self.backup, ident) as file:
            if self.class_keys is None:
                data = file.read(limit + 1)
                if len(data) > limit:
                    raise MigrationError("A backup payload exceeds its read limit.")
                return data
            blob, protection = self.file_keys[key]
            _, file_key = codec.unwrap_with_class(self.class_keys, blob, protection)
            return codec.read_payload(file, file_key, size, limit)

    def head(self, key: tuple[str, str], length: int) -> bytes:
        ident, _ = self.whatsapp[key]
        with _open_payload(self.backup, ident) as file:
            if self.class_keys is None:
                return file.read(length)
            blob, protection = self.file_keys[key]
            _, file_key = codec.unwrap_with_class(self.class_keys, blob, protection)
            return codec.read_head(file, file_key, length)

    def parents(self, db):
        # Directory records are a diagnostic: their absence is reported, not assumed to be fatal.
        directories, current = set(), None
        for domain, path, flags in db.execute("SELECT domain,relativePath,flags FROM Files ORDER BY domain,relativePath"):
            if domain != current:
                directories, current = set(), domain
            if flags == 2:
                directories.add(path)
            elif flags == 1 and path.rpartition("/")[0] not in directories:
                self.missing_parent += 1

    def orphans(self) -> int:
        count = 0
        for shard in self.backup.iterdir():
            if time.monotonic() > self.deadline:
                raise MigrationError("Backup filesystem inspection exceeded its entry or time limit.")
            if len(shard.name) == 2 and re.fullmatch("[0-9a-f]{2}", shard.name) and shard.is_dir() and not shard.is_symlink():
                for item in shard.iterdir():
                    if time.monotonic() > self.deadline:
                        raise MigrationError("Backup filesystem inspection exceeded its entry or time limit.")
                    count += item.name not in self.referenced
        return count


def _read_payload(backup: Path, ident: str, limit: int) -> bytes:
    with _open_payload(backup, ident) as file:
        data = file.read(limit + 1)
    if len(data) > limit:
        raise MigrationError("A backup payload exceeds its read limit.")
    return data


def _stores(scan: _Scan, backup: Path, blockers: list) -> dict:
    """Locate ChatStorage candidates and apply the observed active-account preference profile."""
    candidates = {}
    excluded = Counter()
    for (domain, path), (ident, size) in scan.whatsapp.items():
        match = STORE.fullmatch(path)
        if match and ident:
            if domain in (GROUP_DOMAIN, APP_DOMAIN):
                candidates[(domain, match.group(1))] = (path, ident, size)
            else:
                excluded["business" if domain in (BUSINESS_GROUP_DOMAIN, BUSINESS_APP_DOMAIN) else "unclassified"] += 1
    if excluded["unclassified"]:
        blockers.append("unclassified_whatsapp_store_scope")
    nested = {account for _, account in candidates if account is not None}
    roots = [key for key in candidates if key[1] is None]
    preference = {"found": False, "active_account_present": False, "active_account_valid": None}
    selected = None
    entry = scan.whatsapp.get((GROUP_DOMAIN, PREFERENCES))
    value = None
    if entry and entry[0]:
        preference["found"] = True
        try:
            values = plistlib.loads(scan.read((GROUP_DOMAIN, PREFERENCES), 16 * 1024 ** 2))
        except Exception:
            values = None
            preference["readable"] = False
            blockers.append("whatsapp_preferences_unreadable")
        if isinstance(values, dict) and "active-account" in values:
            value = values["active-account"]
            preference["active_account_present"] = True
            preference["active_account_valid"] = isinstance(value, str) and bool(ACCOUNT.fullmatch(value))
    if not candidates:
        state = "no_chatstorage_candidate"
        blockers.append(state)
    elif preference.get("readable") is False:
        # Preferences exist but cannot be read: they may name another account, so select nothing.
        state = "preferences_unreadable"
    elif preference["active_account_present"]:
        if not preference["active_account_valid"]:
            state = "preference_invalid"
            blockers.append("active_account_preference_invalid")
        elif (GROUP_DOMAIN, value) in candidates:
            state, selected = "preference_selects_account_store", (GROUP_DOMAIN, value)
        else:
            state = "preference_store_missing"
            blockers.append("active_account_store_missing")
    elif len(candidates) > 1:
        state = "ambiguous_without_preference"
        blockers.append("active_account_ambiguous")
    elif roots:
        state, selected = "root_store_only_unconfirmed", roots[0]
    else:
        state, selected = "single_account_store_unconfirmed", next(iter(candidates))
    stores = []
    for (domain, account), (path, ident, size) in sorted(candidates.items(), key=lambda item: (item[0][0], item[0][1] or "")):
        prefix = path[: -len("ChatStorage.sqlite")]
        try:
            header = scan.head((domain, path), len(SQLITE_MAGIC)) == SQLITE_MAGIC
        except (OSError, MigrationError):
            header = None
        sidecars = {suffix: scan.whatsapp.get((domain, path + suffix), ("", -1))[1] for suffix in ("-wal", "-shm")}
        siblings = sorted(p.rpartition("/")[2] for (d, p), (i, _) in scan.whatsapp.items()
                          if d == domain and i and p.startswith(prefix) and "/" not in p[len(prefix):]
                          and p.endswith(".sqlite") and p != path)
        stores.append({"domain": _domain_kind(domain),
                       "location": "account_subdirectory" if account else "root",
                       "selected": (domain, account) == selected, "bytes": size, "sqlite_header": header,
                       "wal_bytes": sidecars["-wal"] if sidecars["-wal"] >= 0 else None,
                       "shm_bytes": sidecars["-shm"] if sidecars["-shm"] >= 0 else None,
                       # Unknown basenames can identify a person; expose only fixed names and counts.
                       "companion_sqlite_files": [s for s in siblings if s in COMPANION_NAMES],
                       "unrecognized_companion_sqlite_files": sum(s not in COMPANION_NAMES for s in siblings)})
    if excluded["unclassified"]:
        # An unknown domain may be an authoritative store; do not silently select another one.
        for store in stores:
            store["selected"] = False
    chosen = next((s for s in stores if s["selected"]), None)
    if chosen and chosen["sqlite_header"] is not True:
        blockers.append("selected_store_not_readable_sqlite")
    # Private, never reported: lets internal tools act on exactly the store this inspection selected.
    scan.selected = None
    if chosen and selected in candidates:
        path, ident, size = candidates[selected]
        scan.selected = {"domain": selected[0], "path": path, "file_id": ident, "recorded_size": size}
    return {"scope": "regular_whatsapp",
            "excluded_chatstorage_candidates": {name: excluded[name] for name in ("business", "unclassified")},
            "preferences": preference, "active_account_state": state,
            "account_subdirectory_stores": len(nested), "root_stores": len(roots), "stores": stores,
            "selected_store_has_wal": bool(chosen and chosen["wal_bytes"]),
            "active_account_evidence_level": "observed_preference_profile_unverified_for_this_build"}


def inspect_backup(backup: Path, *, timeout_seconds: float = 120, max_manifest_bytes: int = 4 * 1024 ** 3,
                   password: bytes | None = None, _selection: list | None = None) -> dict:
    if not math.isfinite(timeout_seconds) or timeout_seconds <= 0 or max_manifest_bytes <= 0:
        raise MigrationError("Backup inspection limits must be finite and positive.")
    deadline = time.monotonic() + timeout_seconds
    _owned_directory(backup)
    before = _state(backup, deadline=deadline)
    manifest = _plist(backup / "Manifest.plist")
    status = _plist(backup / "Status.plist", 1024 ** 2)
    if not isinstance(manifest, dict) or not isinstance(status, dict):
        raise MigrationError("Backup metadata has an unsupported structure.")
    meta = _metadata(manifest, status)
    blockers: list[str] = []
    if meta["backup"]["snapshot_state"] != "finished":
        blockers.append("snapshot_not_finished")
    result = {"manifest": None, "whatsapp": None, "encryption": None}
    class_keys = None
    if meta["backup"]["encrypted"] is None:
        blockers.append("encryption_state_unknown")
    elif meta["backup"]["encrypted"] and password is None:
        blockers.append("encrypted_backup_password_not_provided")
    elif meta["backup"]["encrypted"]:
        bag = codec.parse_keybag(manifest.get("BackupKeyBag"))
        class_keys = codec.unlock(bag, password)
        password = None
        manifest_key = manifest.get("ManifestKey")
        result["encryption"] = {"keybag_version": bag.attrs.get(b"VERS") if type(bag.attrs.get(b"VERS")) is int else None,
                                "keybag_type": bag.attrs.get(b"TYPE") if type(bag.attrs.get(b"TYPE")) is int else None,
                                "class_keys": len(bag.classes), "class_keys_unlocked": len(class_keys),
                                "manifest_protection_class": int.from_bytes(manifest_key[:4], "little") if isinstance(manifest_key, bytes) and len(manifest_key) == 44 else None,
                                "password_derivation": "pbkdf2_sha256_then_pbkdf2_sha1",
                                "derivation_iterations": {"sha256": bag.attrs[b"DPIC"], "sha1": bag.attrs[b"ITER"]}}
    if meta["backup"]["encrypted"] is False or class_keys is not None:
        scan = _Scan(backup, deadline, class_keys)

        def analyze(db, inspection):
            db.deadline = min(db.deadline, deadline)
            columns = {t["name"]: {c["name"] for c in t["columns"]} for t in inspection["schema"]["tables"]}
            if not {"fileID", "domain", "relativePath", "flags", "file"} <= columns.get("Files", set()):
                raise MigrationError("Manifest.db lacks the observed Files layout; no report was published.")
            db.text_factory = lambda value: value.decode("utf-8", "surrogateescape")
            for row in db.execute("SELECT fileID,domain,relativePath,flags,file FROM Files"):
                if scan.rows >= MAX_FILES_ROWS or time.monotonic() > db.deadline:
                    raise MigrationError("Manifest.db exceeds the inspection row or time limit.")
                scan.row(*row)
            scan.parents(db)
            return inspection["schema"]["fingerprint_sha256"]

        with tempfile.TemporaryDirectory(prefix="wamigrate-manifest-") as private:
            manifest_db = backup / "Manifest.db"
            if class_keys is not None:
                # Plaintext Manifest.db exists only in this private temporary directory.
                with open_regular(manifest_db) as file:
                    ciphertext = file.read(max_manifest_bytes + 1)
                if len(ciphertext) > max_manifest_bytes:
                    raise MigrationError("Manifest.db exceeds the inspection size limit.")
                manifest_db = Path(private) / "Manifest.db"
                fd = os.open(manifest_db, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                with os.fdopen(fd, "wb") as out:
                    out.write(codec.decrypt_manifest(manifest.get("ManifestKey"), ciphertext, class_keys))
                ciphertext = None
            inspected = inspect_database(manifest_db, timeout_seconds=max(0.001, deadline - time.monotonic()),
                                         max_input_bytes=max_manifest_bytes, _analyze=analyze)
        for name in ("file_row_malformed", "unknown_file_flags", "file_id_mismatch", "mbfile_decode_failure",
                     "relative_path_mismatch", "mode_flag_mismatch", "payload_missing", "payload_not_regular",
                     "payload_size_mismatch", "encryption_key_missing", "encryption_key_class_mismatch",
                     "protection_class_key_unavailable"):
            if scan.problems[name]:
                blockers.append(name)
        whatsapp = None
        if scan.domains:
            whatsapp = {"domains": {name: dict(sorted(c.items())) for name, c in sorted(scan.domains.items())},
                        **_stores(scan, backup, blockers)}
        else:
            blockers.append("whatsapp_not_in_backup")
        result = {**result, "manifest": {"integrity_check": inspected["integrity_check"],
                               "schema_fingerprint_sha256": inspected["analysis"], "files_rows": scan.rows,
                               "by_kind": dict(sorted(scan.kinds.items())), "problems": dict(sorted(scan.problems.items())),
                               "protection_classes": dict(sorted(scan.protection.items())),
                               "orphan_payload_files": scan.orphans(),
                               "files_missing_parent_directory_record": scan.missing_parent},
                  "whatsapp": whatsapp}
    if _state(backup, deadline=deadline) != before:
        raise MigrationError("The backup changed during inspection; wait for any backup to finish and retry.")
    if _selection is not None and class_keys is None and result["whatsapp"] is not None:
        _selection.append(getattr(scan, "selected", None))
    return {"tool": "wamigrate", "version": __version__, "report_schema": 4, "stage": "backup_inspection",
            "status": "blocked" if blockers else "consistent", "blockers": blockers, **meta, **result,
            "device_identifiers_included": False, "file_paths_included": False, "chat_content_included": False,
            "password_or_keys_included": False,
            "backup_modified": False, "phone_data_modified": False,
            "read_consistency_guard": "filesystem_metadata_before_and_after",
            "payload_content_digests_verified": False,
            "ready_for_conversion": False, "ready_for_restore": False}
