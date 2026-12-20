"""Read-only iOS backup inspection on generated backups; nothing private or identifying leaves the reader."""
import hashlib
import json
import os
from pathlib import Path
import plistlib
import sqlite3

import pytest

from backup_fixture import ACCOUNT, GROUP, PREFERENCES, SECRET, Backup, file_id, mbfile, standard
from wamigrate.backup import reader as module
from wamigrate.backup.reader import decode_mbfile, inspect_backup
from wamigrate.cli import main
from wamigrate.local import MigrationError


def snapshot(root: Path) -> dict:
    return {str(p.relative_to(root)): (hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mtime_ns)
            for p in sorted(root.rglob("*")) if p.is_file()}


def private_free(report) -> bool:
    text = json.dumps(report)
    return SECRET not in text and ACCOUNT not in text


def test_root_store_backup_is_consistent_and_unchanged(tmp_path):
    root = standard(tmp_path / "backup").write()
    before = snapshot(root)
    report = inspect_backup(root)
    assert report["status"] == "consistent" and report["blockers"] == []
    assert report["device"] == {"product_type": "iPhone17,1", "ios_version": "26.0.1", "ios_build": "23A355"}
    assert report["backup"]["encrypted"] is False and report["backup"]["snapshot_state"] == "finished"
    assert report["whatsapp_app"] == {"in_manifest_applications": True, "bundle_version": "2.26.40.77"}
    manifest = report["manifest"]
    assert manifest["integrity_check"] == "ok" and manifest["problems"] == {}
    assert manifest["by_kind"]["file"] == 7 and manifest["orphan_payload_files"] == 0
    assert manifest["files_missing_parent_directory_record"] == 0
    whatsapp = report["whatsapp"]
    assert set(whatsapp["domains"]) == {"group", "app"}
    assert whatsapp["active_account_state"] == "root_store_only_unconfirmed"
    assert whatsapp["preferences"] == {"found": True, "active_account_present": False, "active_account_valid": None}
    (store,) = whatsapp["stores"]
    assert store["location"] == "root" and store["selected"] and store["sqlite_header"] is True
    assert store["companion_sqlite_files"] == ["ContactsV2.sqlite"] and store["wal_bytes"] is None
    assert report["ready_for_conversion"] is report["ready_for_restore"] is report["backup_modified"] is False
    assert private_free(report)
    assert snapshot(root) == before


def test_active_account_preference_selects_store_without_leaking_its_id(tmp_path):
    report = inspect_backup(standard(tmp_path / "backup", account=ACCOUNT).write())
    whatsapp = report["whatsapp"]
    assert report["status"] == "consistent"
    assert whatsapp["active_account_state"] == "preference_selects_account_store"
    assert whatsapp["preferences"]["active_account_valid"] is True
    (store,) = whatsapp["stores"]
    assert store["location"] == "account_subdirectory" and store["selected"]
    assert private_free(report)


def test_root_and_account_stores_without_preference_are_ambiguous(tmp_path):
    backup = standard(tmp_path / "backup", account=ACCOUNT, preference=False)
    backup.file(GROUP, "ChatStorage.sqlite", backup.entries[(GROUP, f"data/{ACCOUNT}/ChatStorage.sqlite")][1])
    report = inspect_backup(backup.write())
    assert report["status"] == "blocked" and "active_account_ambiguous" in report["blockers"]
    assert not any(s["selected"] for s in report["whatsapp"]["stores"])


@pytest.mark.parametrize("value,blocker", [("OTHERACCOUNT-0002", "active_account_store_missing"),
                                           ("../escape", "active_account_preference_invalid"),
                                           (42, "active_account_preference_invalid")])
def test_bad_active_account_preference_blocks_selection(tmp_path, value, blocker):
    backup = standard(tmp_path / "backup", account=ACCOUNT)
    backup.file(GROUP, PREFERENCES, plistlib.dumps({"active-account": value}, fmt=plistlib.FMT_BINARY))
    report = inspect_backup(backup.write())
    assert report["blockers"] == [blocker] and not any(s["selected"] for s in report["whatsapp"]["stores"])
    assert "escape" not in json.dumps(report) and "OTHERACCOUNT" not in json.dumps(report)


def test_wal_sidecar_is_reported_not_ignored(tmp_path):
    report = inspect_backup(standard(tmp_path / "backup", wal=True).write())
    assert report["whatsapp"]["selected_store_has_wal"] is True
    assert report["whatsapp"]["stores"][0]["wal_bytes"] == 32


def test_encrypted_backup_reports_metadata_and_stops_before_manifest(tmp_path):
    root = standard(tmp_path / "backup").write(encrypted=True)
    report = inspect_backup(root)
    assert report["blockers"] == ["encrypted_backup_password_not_provided"]
    assert report["manifest"] is report["whatsapp"] is None
    assert report["device"]["ios_version"] == "26.0.1" and private_free(report)


def test_unfinished_snapshot_blocks(tmp_path):
    report = inspect_backup(standard(tmp_path / "backup").write(snapshot="uploading"))
    assert report["blockers"] == ["snapshot_not_finished"]


def mutate(root: Path, sql: str, *params):
    with sqlite3.connect(root / "Manifest.db") as db:
        db.execute(sql, params)


def store_id():
    return file_id(GROUP, "ChatStorage.sqlite")


@pytest.mark.parametrize("case,blocker", [
    ("missing", "payload_missing"), ("size", "payload_size_mismatch"), ("symlink", "payload_not_regular"),
    ("file_id", "file_id_mismatch"), ("mbfile", "mbfile_decode_failure"), ("path", "relative_path_mismatch"),
    ("mode", "mode_flag_mismatch"), ("flags", "unknown_file_flags")])
def test_manifest_and_payload_inconsistencies_block(tmp_path, case, blocker):
    root = standard(tmp_path / "backup").write()
    ident = store_id()
    payload = root / ident[:2] / ident
    if case == "missing":
        payload.unlink()
    elif case == "size":
        payload.write_bytes(payload.read_bytes() + b"x")
    elif case == "symlink":
        target = tmp_path / "elsewhere"
        target.write_bytes(payload.read_bytes())
        payload.unlink()
        payload.symlink_to(target)
    elif case == "file_id":
        mutate(root, "UPDATE Files SET relativePath='ChatStorage2.sqlite', file=? WHERE fileID=?",
               mbfile("ChatStorage2.sqlite", payload.stat().st_size, 0o100644), ident)
    elif case == "mbfile":
        mutate(root, "UPDATE Files SET file=? WHERE fileID=?", b"not a plist", ident)
    elif case == "path":
        mutate(root, "UPDATE Files SET file=? WHERE fileID=?", mbfile("Other.sqlite", payload.stat().st_size, 0o100644), ident)
    elif case == "mode":
        mutate(root, "UPDATE Files SET file=? WHERE fileID=?", mbfile("ChatStorage.sqlite", payload.stat().st_size, 0o040755), ident)
    else:
        mutate(root, "UPDATE Files SET flags=8 WHERE fileID=?", ident)
    report = inspect_backup(root)
    assert report["status"] == "blocked" and blocker in report["blockers"]
    assert private_free(report)


def test_orphans_and_missing_directory_records_are_diagnostics(tmp_path):
    root = standard(tmp_path / "backup").write()
    (root / "ab").mkdir(exist_ok=True)
    (root / "ab" / ("ab" + "0" * 38)).write_bytes(b"orphan")
    mutate(root, "DELETE FROM Files WHERE flags=2")
    report = inspect_backup(root)
    assert report["status"] == "consistent"
    assert report["manifest"]["orphan_payload_files"] == 1
    assert report["manifest"]["files_missing_parent_directory_record"] == 7


def test_backup_without_whatsapp_blocks(tmp_path):
    backup = Backup(tmp_path / "backup")
    backup.file("HomeDomain", "Library/x.plist", b"x")
    report = inspect_backup(backup.write())
    assert report["blockers"] == ["whatsapp_not_in_backup"] and report["whatsapp"] is None


@pytest.mark.parametrize("case", ["symlink_dir", "missing_status", "status_symlink", "not_plist", "files_layout"])
def test_unsafe_or_unsupported_backups_refused(tmp_path, case):
    root = standard(tmp_path / "backup").write()
    target = root
    if case == "symlink_dir":
        target = tmp_path / "link"
        target.symlink_to(root)
    elif case == "missing_status":
        (root / "Status.plist").unlink()
    elif case == "status_symlink":
        (root / "Status.plist").rename(tmp_path / "Status.plist")
        (root / "Status.plist").symlink_to(tmp_path / "Status.plist")
    elif case == "not_plist":
        (root / "Manifest.plist").write_bytes(b"\x00" * 64)
    else:
        mutate(root, "ALTER TABLE Files RENAME COLUMN file TO blob")
    with pytest.raises(MigrationError) as error:
        inspect_backup(target)
    assert SECRET not in str(error.value)


def test_backup_changing_during_inspection_is_refused(tmp_path, monkeypatch):
    root = standard(tmp_path / "backup").write()
    original = module._Scan.orphans

    def touch(self):
        os.utime(root / "Status.plist", ns=(1, 1))
        return original(self)
    monkeypatch.setattr(module._Scan, "orphans", touch)
    with pytest.raises(MigrationError, match="changed during inspection"):
        inspect_backup(root)


def archive(objects, top=None):
    return plistlib.dumps({"$archiver": "NSKeyedArchiver", "$top": top or {"root": plistlib.UID(1)}, "$objects": objects},
                          fmt=plistlib.FMT_BINARY)


def test_mbfile_decoder_follows_uids_and_rejects_bad_graphs():
    good = decode_mbfile(mbfile("a/b.txt", 5, 0o100644, protection=4))
    assert good == {"relative_path": "a/b.txt", "size": 5, "mode": 0o100644, "protection_class": 4, "encryption_key": None}
    cls = {"$classname": "MBFile", "$classes": ["MBFile", "NSObject"]}
    # Objects in a different order still decode because references are resolved, not indexed.
    reordered = archive(["$null", cls, "x.txt", {"$class": plistlib.UID(1), "RelativePath": plistlib.UID(2), "Size": 1, "Mode": 0o100644}],
                        {"root": plistlib.UID(3)})
    assert decode_mbfile(reordered)["relative_path"] == "x.txt"
    for bad in [archive(["$null", {"$class": plistlib.UID(9), "RelativePath": plistlib.UID(2), "Size": 1, "Mode": 1}, "p"]),
                archive(["$null", {"$class": plistlib.UID(2), "RelativePath": plistlib.UID(2), "Size": 1, "Mode": 1},
                         {"$classname": "NSData"}]),
                archive(["$null", {"$class": plistlib.UID(3), "RelativePath": plistlib.UID(2), "Size": -1, "Mode": 1}, "p", cls]),
                archive(["$null", {"$class": plistlib.UID(3), "RelativePath": plistlib.UID(0), "Size": 1, "Mode": 1}, "p", cls]),
                plistlib.dumps({"$archiver": "Other"}, fmt=plistlib.FMT_BINARY)]:
        with pytest.raises(Exception):
            decode_mbfile(bad)


def test_cli_private_report_and_exit_codes(tmp_path, capsys):
    good = standard(tmp_path / "good").write()
    work = tmp_path / "work"
    assert main(["backup", "inspect", str(good), "--work-dir", str(work)]) == 0
    out = capsys.readouterr().out
    assert "Status: consistent" in out and SECRET not in out
    (run,) = work.glob("backup-inspect-*")
    assert run.stat().st_mode & 0o777 == 0o700
    assert (run / "migration-report.json").stat().st_mode & 0o777 == 0o600
    assert private_free(json.loads((run / "migration-report.json").read_text()))
    blocked = standard(tmp_path / "blocked").write(encrypted=True)
    assert main(["backup", "inspect", str(blocked), "--work-dir", str(work), "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["report"]["blockers"] == ["encrypted_backup_password_not_provided"]
    assert main(["backup", "inspect", str(tmp_path / "absent"), "--work-dir", str(work)]) == 1
    assert len(list(work.glob("backup-inspect-*"))) == 2


@pytest.mark.parametrize("account", [None, ACCOUNT])
def test_unexpected_companion_names_and_domains_are_counts_not_reported(tmp_path, account):
    fixture = standard(tmp_path / "backup", account=account)
    prefix = f"data/{account}/" if account else ""
    fixture.file(GROUP, prefix + SECRET + ".sqlite", b"opaque")
    fixture.file(GROUP, prefix + "LID.sqlite", b"opaque")
    fixture.file("AppDomain-whatsapp-" + SECRET, "Library/" + SECRET, b"opaque")
    root = fixture.write()
    before = snapshot(root)
    report = inspect_backup(root)
    assert private_free(report)
    assert set(report["whatsapp"]["domains"]) == {"group", "app", "other_whatsapp"}
    (store,) = report["whatsapp"]["stores"]
    assert store["companion_sqlite_files"] == ["ContactsV2.sqlite", "LID.sqlite"]
    assert store["unrecognized_companion_sqlite_files"] == 1
    assert snapshot(root) == before


@pytest.mark.parametrize("change", ["same_size", "restored_mtime", "replace", "delete", "add", "mode", "info"])
def test_payload_and_info_changes_during_inspection_fail_without_report(tmp_path, monkeypatch, capsys, change):
    root = standard(tmp_path / "backup").write()
    ident = file_id("CameraRollDomain", "Media/DCIM/100APPLE/IMG_0001.JPG")
    target = root / ident[:2] / ident
    if change == "info":
        target = root / "Info.plist"
    old = target.read_bytes()
    original_stat = target.stat()
    original_orphans = module._Scan.orphans

    def change_file(scan):
        if change == "delete":
            target.unlink()
        elif change == "add":
            (target.parent / ("a" * 40)).write_bytes(b"added")
        elif change == "mode":
            target.chmod(0o600)
        else:
            replacement = bytes([old[0] ^ 1]) + old[1:]
            if change == "replace":
                temporary = target.parent / "replacement"
                temporary.write_bytes(replacement)
                temporary.replace(target)
            else:
                target.write_bytes(replacement)
            if change == "restored_mtime":
                os.utime(target, ns=(original_stat.st_atime_ns, original_stat.st_mtime_ns))
        return original_orphans(scan)

    monkeypatch.setattr(module._Scan, "orphans", change_file)
    work = tmp_path / "work"
    assert main(["backup", "inspect", str(root), "--work-dir", str(work), "--json"]) == 1
    output = capsys.readouterr()
    assert not output.out and SECRET not in output.err
    assert not work.exists()


def test_cli_does_not_publish_unexpected_companion_names(tmp_path, capsys):
    fixture = standard(tmp_path / "backup")
    fixture.file(GROUP, SECRET + ".sqlite", b"opaque")
    root = fixture.write()
    assert main(["backup", "inspect", str(root), "--work-dir", str(tmp_path / "work"), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert private_free(result)
    assert private_free(json.loads(Path(result["report_path"]).read_text()))


@pytest.mark.parametrize("where", ["backup", "child", "alias"])
def test_reports_cannot_be_written_into_inspected_backup(tmp_path, capsys, where):
    root = standard(tmp_path / "backup").write()
    before = snapshot(root)
    work = root if where == "backup" else root / "reports"
    if where == "alias":
        alias = tmp_path / "alias"
        alias.symlink_to(root, target_is_directory=True)
        work = alias / "reports"
    assert main(["backup", "inspect", str(root), "--work-dir", str(work)]) == 1
    output = capsys.readouterr()
    assert not output.out and SECRET not in output.err
    assert snapshot(root) == before
    assert not (root / "reports").exists()


def test_shard_symlinks_are_rejected_before_following_payloads(tmp_path):
    root = standard(tmp_path / "backup").write()
    ident = store_id()
    shard = root / ident[:2]
    outside = tmp_path / "outside"
    shard.rename(outside)
    shard.symlink_to(outside, target_is_directory=True)
    with pytest.raises(MigrationError, match="payload shards"):
        inspect_backup(root)
    # The payload read helper independently refuses the linked parent, even without a catalog.
    with pytest.raises(OSError):
        module._read_payload(root, ident, 1024)


@pytest.mark.parametrize("limit", [float("nan"), float("inf"), 0, -1])
def test_backup_invalid_time_limits_refused_before_input_access(tmp_path, limit):
    with pytest.raises(MigrationError, match="finite and positive"):
        inspect_backup(tmp_path / "absent", timeout_seconds=limit)


def test_backup_catalog_entry_and_time_limits(tmp_path, monkeypatch):
    root = standard(tmp_path / "backup").write()
    with monkeypatch.context() as patch:
        patch.setattr(module, "MAX_STATE_ENTRIES", 2)
        with pytest.raises(MigrationError, match="entry or time limit"):
            inspect_backup(root)
    with monkeypatch.context() as patch:
        clock = iter([0, 10])
        patch.setattr(module.time, "monotonic", lambda: next(clock))
        with pytest.raises(MigrationError, match="entry or time limit"):
            inspect_backup(root, timeout_seconds=1)


def test_report_describes_metadata_guard_without_claiming_payload_hash_verification(tmp_path):
    report = inspect_backup(standard(tmp_path / "backup").write())
    assert report["report_schema"] == 4
    assert report["read_consistency_guard"] == "filesystem_metadata_before_and_after"
    assert report["payload_content_digests_verified"] is False


@pytest.mark.parametrize("nested", [False, True])
def test_business_store_does_not_compete_with_regular_store(tmp_path, nested):
    backup = standard(tmp_path / "backup", account=ACCOUNT if nested else None)
    source = f"data/{ACCOUNT}/ChatStorage.sqlite" if nested else "ChatStorage.sqlite"
    backup.file(module.BUSINESS_GROUP_DOMAIN, "ChatStorage.sqlite", backup.entries[(GROUP, source)][1])
    root = backup.write()
    before = snapshot(root)
    report = inspect_backup(root)
    wa = report["whatsapp"]
    assert report["status"] == "consistent" and wa["scope"] == "regular_whatsapp"
    assert wa["excluded_chatstorage_candidates"] == {"business": 1, "unclassified": 0}
    assert len(wa["stores"]) == 1 and wa["stores"][0]["selected"]
    assert wa["active_account_state"] == ("preference_selects_account_store" if nested else "root_store_only_unconfirmed")
    assert "business_group" in wa["domains"] and private_free(report)
    assert snapshot(root) == before


def test_business_only_backup_is_never_a_regular_store_fallback(tmp_path):
    backup = standard(tmp_path / "backup")
    data = backup.entries.pop((GROUP, "ChatStorage.sqlite"))[1]
    backup.file(module.BUSINESS_GROUP_DOMAIN, "ChatStorage.sqlite", data)
    report = inspect_backup(backup.write())
    assert "no_chatstorage_candidate" in report["blockers"]
    assert report["whatsapp"]["stores"] == []
    assert report["whatsapp"]["excluded_chatstorage_candidates"]["business"] == 1


def test_unknown_store_scope_blocks_regular_selection_without_leaking_domain(tmp_path):
    backup = standard(tmp_path / "backup")
    backup.file("AppDomain-whatsapp-" + SECRET, "ChatStorage.sqlite", backup.entries[(GROUP, "ChatStorage.sqlite")][1])
    report = inspect_backup(backup.write())
    assert "unclassified_whatsapp_store_scope" in report["blockers"]
    assert report["whatsapp"]["excluded_chatstorage_candidates"]["unclassified"] == 1
    assert not any(store["selected"] for store in report["whatsapp"]["stores"])
    assert private_free(report) and report["ready_for_conversion"] is False


def test_excluded_business_store_still_undergoes_payload_checks(tmp_path):
    backup = standard(tmp_path / "backup")
    backup.file(module.BUSINESS_GROUP_DOMAIN, "ChatStorage.sqlite", backup.entries[(GROUP, "ChatStorage.sqlite")][1])
    root = backup.write()
    ident = file_id(module.BUSINESS_GROUP_DOMAIN, "ChatStorage.sqlite")
    (root / ident[:2] / ident).write_bytes(b"truncated synthetic file")
    report = inspect_backup(root)
    assert "payload_size_mismatch" in report["blockers"]
    assert report["whatsapp"]["excluded_chatstorage_candidates"]["business"] == 1
