"""Generated iOS backup directories in the observed MobileBackup2 layout. No real device data."""
from __future__ import annotations

from datetime import datetime
import hashlib
import os
from pathlib import Path
import plistlib
import sqlite3
import stat

GROUP = "AppDomainGroup-group.net.whatsapp.WhatsApp.shared"
APP = "AppDomain-net.whatsapp.WhatsApp"
PREFERENCES = "Library/Preferences/group.net.whatsapp.WhatsApp.shared.plist"
SECRET = "SYNTHETIC_BACKUP_PRIVATE"
ACCOUNT = "SYNTHETICACCOUNT-0001"


def file_id(domain: str, path: str) -> str:
    return hashlib.sha1(f"{domain}-{path}".encode()).hexdigest()


def mbfile(path: str, size: int, mode: int, protection: int = 3, encryption_key: bytes | None = None) -> bytes:
    objects = ["$null", {"$class": plistlib.UID(3), "RelativePath": plistlib.UID(2), "Size": size, "Mode": mode,
                         "ProtectionClass": protection, "Flags": 0, "UserID": 501, "GroupID": 501, "InodeNumber": 1,
                         "LastModified": 1700000000, "LastStatusChange": 1700000000, "Birth": 1700000000},
               path, {"$classname": "MBFile", "$classes": ["MBFile", "NSObject"]}]
    if encryption_key is not None:
        objects[1]["EncryptionKey"] = plistlib.UID(4)
        objects += [{"$class": plistlib.UID(5), "NS.data": encryption_key},
                    {"$classname": "NSMutableData", "$classes": ["NSMutableData", "NSData", "NSObject"]}]
    return plistlib.dumps({"$version": 100000, "$archiver": "NSKeyedArchiver",
                           "$top": {"root": plistlib.UID(1)}, "$objects": objects}, fmt=plistlib.FMT_BINARY)


def sqlite_bytes(tmp: Path, name: str) -> bytes:
    path = tmp / f".{name}.build.sqlite"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE Z_METADATA (Z_VERSION INTEGER PRIMARY KEY, Z_UUID VARCHAR, Z_PLIST BLOB)")
        db.execute("CREATE TABLE ZWAMESSAGE (Z_PK INTEGER PRIMARY KEY, ZTEXT VARCHAR)")
        db.execute("INSERT INTO ZWAMESSAGE VALUES (1, ?)", (SECRET,))
    data = path.read_bytes()
    path.unlink()
    return data


class Backup:
    """Builder: add entries, then write(). Parent directory records are added automatically."""

    def __init__(self, root: Path):
        self.root = root
        self.entries: dict[tuple[str, str], tuple[int, bytes | None]] = {}

    def directory(self, domain: str, path: str):
        self.entries[(domain, path)] = (2, None)
        if path:
            self.directory(domain, path.rpartition("/")[0])

    def file(self, domain: str, path: str, data: bytes):
        self.entries[(domain, path)] = (1, data)
        self.directory(domain, path.rpartition("/")[0])

    def write(self, *, encrypted=False, snapshot="finished", whatsapp_version="2.26.40.77",
              password: bytes | None = None, keys=None, protection: int = 3) -> Path:
        """With encrypted=True and a password, writes a real encrypted backup (see ios_crypto_fixture)."""
        if encrypted and password is not None:
            from ios_crypto_fixture import Keys
            keys = keys or Keys(password)
        self.root.mkdir(parents=True)
        lockdown = {"ProductType": "iPhone17,1", "ProductVersion": "26.0.1", "BuildVersion": "23A355",
                    "UniqueDeviceID": SECRET, "DeviceName": SECRET, "SerialNumber": SECRET}
        manifest = {"IsEncrypted": encrypted, "Version": "10.0", "Lockdown": lockdown, "WasPasscodeSet": True,
                    "Date": datetime(2026, 10, 17),
                    "Applications": {"net.whatsapp.WhatsApp": {"CFBundleIdentifier": "net.whatsapp.WhatsApp",
                                                               "CFBundleVersion": whatsapp_version, "Path": SECRET}}}
        manifest_key = os.urandom(32)
        if keys is not None:
            manifest["BackupKeyBag"] = keys.keybag()
            manifest["ManifestKey"] = keys.wrapped(4, manifest_key)
        elif encrypted:
            manifest["BackupKeyBag"] = os.urandom(64)
        (self.root / "Manifest.plist").write_bytes(plistlib.dumps(manifest, fmt=plistlib.FMT_BINARY))
        (self.root / "Status.plist").write_bytes(plistlib.dumps(
            {"IsFullBackup": False, "Version": "3.3", "BackupState": "new", "SnapshotState": snapshot,
             "UUID": SECRET, "Date": datetime(2026, 10, 17)}, fmt=plistlib.FMT_BINARY))
        (self.root / "Info.plist").write_bytes(plistlib.dumps(
            {"Device Name": SECRET, "Phone Number": SECRET, "Serial Number": SECRET, "Unique Identifier": SECRET,
             "Product Version": "26.0.1"}))
        if encrypted and keys is None:
            (self.root / "Manifest.db").write_bytes(os.urandom(8192))
            return self.root
        from ios_crypto_fixture import cbc_encrypt
        plain_manifest = self.root.parent / f".{self.root.name}.Manifest.plain.db"
        with sqlite3.connect(plain_manifest if keys else self.root / "Manifest.db") as db:
            db.executescript("""
                CREATE TABLE Files (fileID TEXT PRIMARY KEY, domain TEXT, relativePath TEXT, flags INTEGER, file BLOB);
                CREATE INDEX FilesDomainIdx ON Files(domain);
                CREATE INDEX FilesRelativePathIdx ON Files(relativePath);
                CREATE INDEX FilesFlagsIdx ON Files(flags);
                CREATE TABLE Properties (key TEXT PRIMARY KEY, value BLOB);""")
            for (domain, path), (flags, data) in sorted(self.entries.items()):
                ident = file_id(domain, path)
                mode = (stat.S_IFREG | 0o644) if flags == 1 else (stat.S_IFDIR | 0o755)
                file_key = os.urandom(32) if keys and data is not None else None
                wrapped = keys.wrapped(protection, file_key) if file_key else None
                db.execute("INSERT INTO Files VALUES (?,?,?,?,?)",
                           (ident, domain, path, flags, mbfile(path, len(data) if data is not None else 0, mode,
                                                               protection, wrapped)))
                if data is not None:
                    shard = self.root / ident[:2]
                    shard.mkdir(exist_ok=True)
                    (shard / ident).write_bytes(cbc_encrypt(file_key, data, pad=True) if file_key else data)
        if keys:
            (self.root / "Manifest.db").write_bytes(cbc_encrypt(manifest_key, plain_manifest.read_bytes(), pad=False))
            plain_manifest.unlink()
        return self.root


def standard(root: Path, *, account: str | None = None, preference: bool = True, wal: bool = False) -> Backup:
    """A small phone backup: unrelated domains plus WhatsApp app/group containers."""
    backup = Backup(root)
    backup.file("HomeDomain", "Library/Preferences/com.apple.example.plist", plistlib.dumps({"k": SECRET}))
    backup.file("CameraRollDomain", "Media/DCIM/100APPLE/IMG_0001.JPG", b"\xff\xd8" + SECRET.encode())
    prefix = f"data/{account}/" if account else ""
    store = sqlite_bytes(root.parent, "store-" + root.name)
    backup.file(GROUP, prefix + "ChatStorage.sqlite", store)
    backup.file(GROUP, prefix + "ContactsV2.sqlite", store)
    if wal:
        backup.file(GROUP, prefix + "ChatStorage.sqlite-wal", b"\0" * 32)
    if preference:
        values = {"other": SECRET} | ({"active-account": account} if account else {})
        backup.file(GROUP, PREFERENCES, plistlib.dumps(values, fmt=plistlib.FMT_BINARY))
    backup.file(GROUP, "Message/Media/" + SECRET + ".jpg", SECRET.encode())
    backup.file(APP, "Library/Preferences/net.whatsapp.WhatsApp.plist", plistlib.dumps({"k": SECRET}))
    return backup
