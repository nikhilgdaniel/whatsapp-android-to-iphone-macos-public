"""Extract → convert → WhatsApp-only candidate backup, on generated backups; the source is never changed."""
import hashlib
import json
import os
import plistlib
import sqlite3

import pytest

from backup_fixture import APP, GROUP, SECRET, Backup, file_id
from ios_store_fixture import build
from test_converter_v0 import android  # noqa: F401  (fixture)
from test_interpretation import PRIVATE, source  # noqa: F401  (fixture)
from wamigrate.backup.builder import build_candidate, extract_store
from wamigrate.backup.reader import decode_mbfile, inspect_backup
from wamigrate.cli import main
from wamigrate.conversion.text_v0 import convert
from wamigrate.local import MigrationError


def snapshot(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob("*")) if p.is_file()}


def phone_backup(tmp_path, name="backup", *, wal=False, encrypted=False):
    store = build(tmp_path / f"{name}-store.sqlite", {10: "peer1@s.whatsapp.net", 20: "peer2@lid", 30: "someone@lid"})
    backup = Backup(tmp_path / name)
    backup.file("HomeDomain", "Library/Preferences/com.apple.example.plist", plistlib.dumps({"k": SECRET}))
    backup.file("CameraRollDomain", "Media/DCIM/100APPLE/IMG_0001.JPG", b"\xff\xd8" + SECRET.encode())
    backup.file(GROUP, "ChatStorage.sqlite", store.read_bytes())
    if wal:
        backup.file(GROUP, "ChatStorage.sqlite-wal", b"")
    backup.file(GROUP, "Message/Media/a.jpg", SECRET.encode())
    backup.file(APP, "Library/Preferences/net.whatsapp.WhatsApp.plist", plistlib.dumps({"k": SECRET}))
    return backup.write(encrypted=encrypted, password=b"pw" if encrypted else None)


def pipeline(android, tmp_path, root, **kwargs):
    archive, evidence, profile = android
    work = tmp_path / "work"
    extraction, _ = extract_store(root, work)
    conversion, converted = convert(archive, evidence, profile, extraction / "ChatStorage.sqlite", work)
    return extraction, conversion, converted, build_candidate(root, extraction, conversion, work, **kwargs)


def test_end_to_end_candidate_carries_only_the_converted_store(android, tmp_path):
    root = phone_backup(tmp_path)
    before = snapshot(root)
    extraction, conversion, converted, (run, report) = pipeline(android, tmp_path, root)
    out = run / "backup" / root.name
    assert converted["messages_added"] == 3
    assert report["files"] == 3 and report["empty_sidecars_included"] is True
    assert report["candidate_inspection_status"] == "consistent" and report["ready_for_restore"] is False
    assert snapshot(root) == before                                   # source backup only read
    for name in ("Info.plist", "Manifest.plist", "Status.plist"):
        assert (out / name).read_bytes() == (root / name).read_bytes()
    db = sqlite3.connect((out / "Manifest.db").resolve().as_uri() + "?mode=ro", uri=True)
    rows = {(d, p): (f, i, blob) for i, d, p, f, blob in db.execute("SELECT fileID, domain, relativePath, flags, file FROM Files")}
    db.close()
    assert {k for k, v in rows.items() if v[0] == 1} == {(GROUP, "ChatStorage.sqlite"), (GROUP, "ChatStorage.sqlite-wal"), (GROUP, "ChatStorage.sqlite-shm")}
    assert all(d == GROUP for d, _ in rows)                           # nothing from other domains
    store_id = file_id(GROUP, "ChatStorage.sqlite")
    payload = (out / store_id[:2] / store_id).read_bytes()
    assert hashlib.sha256(payload).hexdigest() == converted["candidate_sha256"]
    assert decode_mbfile(rows[(GROUP, "ChatStorage.sqlite")][2])["size"] == len(payload)
    for suffix in ("-wal", "-shm"):
        side = file_id(GROUP, "ChatStorage.sqlite" + suffix)
        assert (out / side[:2] / side).read_bytes() == b""
        assert decode_mbfile(rows[(GROUP, "ChatStorage.sqlite" + suffix)][2]) ["relative_path"] == "ChatStorage.sqlite" + suffix
    selection = []
    inspect_backup(out, _selection=selection)
    assert selection[0]["file_id"] == store_id
    assert PRIVATE not in json.dumps(report) and SECRET not in json.dumps(report)


def test_without_sidecars_only_the_store_is_included(android, tmp_path):
    root = phone_backup(tmp_path)
    *_, (run, report) = pipeline(android, tmp_path, root, empty_sidecars=False)
    assert report["files"] == 1


def test_conversion_from_another_store_is_refused(android, tmp_path):
    archive, evidence, profile = android
    root = phone_backup(tmp_path)
    work = tmp_path / "work"
    extraction, _ = extract_store(root, work)
    other = build(tmp_path / "other.sqlite", {10: "peer1@s.whatsapp.net"})
    conversion, _ = convert(archive, evidence, profile, other, work)
    with pytest.raises(MigrationError, match="not made from this extracted store"):
        build_candidate(root, extraction, conversion, work)
    assert not list(work.glob("backup-candidate-*"))


def test_changed_backup_or_tampered_candidate_is_refused(android, tmp_path):
    archive, evidence, profile = android
    root = phone_backup(tmp_path)
    work = tmp_path / "work"
    extraction, _ = extract_store(root, work)
    conversion, _ = convert(archive, evidence, profile, extraction / "ChatStorage.sqlite", work)
    candidate = conversion / "ChatStorage.candidate.sqlite"
    os.chmod(candidate, 0o600)
    candidate.write_bytes(candidate.read_bytes() + b"\0")
    with pytest.raises(MigrationError, match="no longer matches"):
        build_candidate(root, extraction, conversion, work)
    status = root / "Status.plist"
    status.write_bytes(status.read_bytes() + b" ")
    with pytest.raises(MigrationError, match="changed since"):
        build_candidate(root, extraction, conversion, work)


def test_extraction_from_another_backup_is_refused(android, tmp_path):
    archive, evidence, profile = android
    first, second = phone_backup(tmp_path, "one"), phone_backup(tmp_path, "two")
    work = tmp_path / "work"
    extraction, _ = extract_store(first, work)
    conversion, _ = convert(archive, evidence, profile, extraction / "ChatStorage.sqlite", work)
    with pytest.raises(MigrationError, match="different backup"):
        build_candidate(second, extraction, conversion, work)


def test_encrypted_or_ambiguous_sources_are_refused(tmp_path):
    with pytest.raises(MigrationError, match="unencrypted"):
        extract_store(phone_backup(tmp_path, "enc", encrypted=True), tmp_path / "work")
    backup = Backup(tmp_path / "ambiguous")
    store = build(tmp_path / "s.sqlite", {10: "a@lid"}).read_bytes()
    backup.file(GROUP, "ChatStorage.sqlite", store)
    backup.file(GROUP, "data/ACCT-1/ChatStorage.sqlite", store)
    with pytest.raises(MigrationError, match="active_account_ambiguous"):
        extract_store(backup.write(), tmp_path / "work")
    assert not list((tmp_path / "work").glob("store-extract-*"))


def test_source_with_existing_sidecars_is_not_guessed(android, tmp_path):
    root = phone_backup(tmp_path, wal=True)
    with pytest.raises(MigrationError, match="sidecars"):
        pipeline(android, tmp_path, root)


def test_extracted_store_is_private_and_bound(tmp_path):
    root = phone_backup(tmp_path)
    run, report = extract_store(root, tmp_path / "work")
    assert (run / "ChatStorage.sqlite").stat().st_mode & 0o777 == 0o400
    assert (run / "binding.private.json").stat().st_mode & 0o777 == 0o600
    assert report["integrity_check"] == "ok" and report["recorded_size_matches"] is True
    assert "ChatStorage" not in json.dumps(report) and SECRET not in json.dumps(report)


def test_cli_extract_and_build(android, tmp_path, capsys, monkeypatch):
    from wamigrate.database import interpretation
    archive, evidence, profile = android
    monkeypatch.setitem(interpretation.PROFILES, "android-direct-text-v1", profile)
    root = phone_backup(tmp_path)
    work = tmp_path / "work"
    assert main(["backup", "extract-store", str(root), "--work-dir", str(work), "--json"]) == 0
    extraction = json.loads(capsys.readouterr().out)["run"]
    assert main(["convert-text", str(archive), f"{extraction}/ChatStorage.sqlite", "--observations", str(evidence),
                 "--profile", "android-direct-text-v1", "--work-dir", str(work), "--json"]) == 0
    conversion = json.loads(capsys.readouterr().out)["run"]
    assert main(["backup", "build-candidate", str(root), extraction, conversion, "--work-dir", str(work)]) == 0
    out = capsys.readouterr().out
    assert "Candidate backup built: 3 file(s)" in out and "Nothing was restored" in out
    assert PRIVATE not in out and SECRET not in out


def test_manifest_record_rewrite_changes_only_what_is_asked():
    from backup_fixture import mbfile
    from wamigrate.backup.builder import _mbfile
    original = mbfile("ChatStorage.sqlite", 4096, 0o100644, protection=4)
    rewritten = decode_mbfile(_mbfile(original, size=8192))
    assert rewritten == {**decode_mbfile(original), "size": 8192}
    side = decode_mbfile(_mbfile(original, size=0, relative_path="ChatStorage.sqlite-wal"))
    assert side["relative_path"] == "ChatStorage.sqlite-wal" and side["size"] == 0 and side["protection_class"] == 4
    archive = plistlib.loads(original)
    archive["$objects"][1]["Digest"] = plistlib.UID(len(archive["$objects"]))
    archive["$objects"].append(b"\0" * 20)
    with_digest = plistlib.dumps(archive, fmt=plistlib.FMT_BINARY)
    content = b"new content"
    updated = plistlib.loads(_mbfile(with_digest, size=len(content), content=content))
    root = updated["$objects"][updated["$top"]["root"].data]
    assert updated["$objects"][root["Digest"].data] == hashlib.sha1(content).digest()
    dropped = plistlib.loads(_mbfile(with_digest, size=0, relative_path="x"))
    assert "Digest" not in dropped["$objects"][dropped["$top"]["root"].data]


def test_candidate_that_fails_inspection_is_not_published(android, tmp_path, monkeypatch):
    from wamigrate.backup import builder
    real = builder._mbfile

    def wrong_size(blob, *, size, **kwargs):
        return real(blob, size=size + 1, **kwargs)
    monkeypatch.setattr(builder, "_mbfile", wrong_size)
    root = phone_backup(tmp_path)
    with pytest.raises(MigrationError, match="did not pass inspection"):
        pipeline(android, tmp_path, root)
    assert not list((tmp_path / "work").glob("backup-candidate-*"))
