"""Guarded restore of a WhatsApp-only candidate backup onto the bound iPhone.

Dry run by default. A real restore needs every check below to pass, an explicit `--execute`, and the
person at the keyboard typing a confirmation phrase that names the exact candidate. There is no
`--yes`. The transport is `idevicebackup2 restore --skip-apps` with no system/settings/remove flags.
It runs once; it is never retried automatically. Nothing here creates, edits or deletes backups.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import sqlite3
import stat
import sys
import tempfile
import time

from .. import __version__
from ..doctor import execute, write_report
from ..local import MigrationError, new_run, open_regular, sha256_file, signature
from ..database.archive import copy_private
from ..backup.builder import TOLERATED_SOURCE_BLOCKERS, _read_private_json
from ..backup.reader import REQUIRED_FILES, decode_mbfile, inspect_backup

RESTORE_FLAGS = ("--skip-apps",)          # data only; never --system, --settings or --remove
FORBIDDEN_FLAGS = {"--system", "--settings", "--remove", "--copy"}
UDID = re.compile(r"[A-Fa-f0-9-]{8,80}")
TRANSPORT_TIMEOUT = 45 * 60


def _candidate_binding(candidate: Path, selected: dict) -> dict:
    """Validate actual restore scope and bind every byte sent, not a report label.

    The backup builder emits exactly the selected store, optional empty sidecar
    pair and parent directories in one domain. No other record or disk entry is
    accepted. SQL only reads an owned frozen manifest copy.
    """
    domain, path = selected['domain'], selected['path']
    expected_id = hashlib.sha1(f'{domain}-{path}'.encode()).hexdigest()
    if selected['file_id']!=expected_id:
        raise MigrationError('The candidate store identifier is inconsistent.')
    ancestors = {''} | {'/'.join(path.split('/')[:i]) for i in range(1,len(path.split('/')))}
    allowed = {path,path+'-wal',path+'-shm'}
    payloads = {}
    with tempfile.TemporaryDirectory(prefix='wamigrate-restore-scope-') as private:
        manifest = Path(private)/'Manifest.db'
        manifest_hash,_ = copy_private(candidate/'Manifest.db',manifest,64*1024**2)
        db = sqlite3.connect(manifest.as_uri()+'?mode=ro&immutable=1',uri=True)
        try:
            db.execute('PRAGMA trusted_schema=OFF')
            rows = db.execute('SELECT fileID,domain,relativePath,flags,file FROM Files LIMIT 65').fetchall()
        finally:
            db.close()
    if not rows or len(rows)>64:
        raise MigrationError('The candidate has an unsupported number of manifest records.')
    seen = set()
    for ident,d,p,flags,blob in rows:
        if d!=domain or (d,p) in seen or ident!=hashlib.sha1(f'{d}-{p}'.encode()).hexdigest():
            raise MigrationError('The candidate contains records outside the selected WhatsApp store scope.')
        seen.add((d,p))
        record = decode_mbfile(blob)
        if record['relative_path']!=p:
            raise MigrationError('The candidate manifest path is inconsistent.')
        if flags==2 and p in ancestors and stat.S_ISDIR(record['mode']):
            continue
        if flags!=1 or p not in allowed or not stat.S_ISREG(record['mode']):
            raise MigrationError('The candidate contains records outside the selected WhatsApp store scope.')
        if p!=path and record['size']!=0:
            raise MigrationError('Candidate sidecars must be an empty pair.')
        payloads[p] = (ident,record['size'])
    if set(payloads) not in ({path},allowed):
        raise MigrationError('The candidate must contain the store and optionally both empty sidecars.')
    expected = set(REQUIRED_FILES) | {f'{ident[:2]}/{ident}' for ident,_ in payloads.values()}
    directories = {str(Path(name).parent) for name in expected if '/' in name}
    root_info = candidate.lstat()
    if not stat.S_ISDIR(root_info.st_mode) or root_info.st_uid!=os.getuid():
        raise MigrationError('Use an owned candidate directory without links.')
    for parent,children in [('',set(REQUIRED_FILES)|directories),
                            *((d,{Path(n).name for n in expected if str(Path(n).parent)==d}) for d in sorted(directories))]:
        directory = candidate/parent
        if not stat.S_ISDIR(directory.lstat().st_mode) or {p.name for p in directory.iterdir()}!=children:
            raise MigrationError('The candidate contains unexpected files or linked directories.')
    sizes = {f'{ident[:2]}/{ident}':size for ident,size in payloads.values()}
    bindings,stamps = {},{}
    for name in sorted(expected):
        with open_regular(candidate/name) as file:
            info = os.fstat(file.fileno())
            before = signature(file)
            cap = 8*1024**3 if name in sizes else 64*1024**2
            if info.st_uid!=os.getuid() or info.st_nlink!=1 or info.st_size>cap:
                raise MigrationError('Candidate files must be owned bounded regular files without hard links.')
            digest,count = hashlib.sha256(),0
            for block in iter(lambda:file.read(1024**2),b''):
                count += len(block)
                if count>cap:
                    raise MigrationError('Candidate file exceeds the scope verification limit.')
                digest.update(block)
            if signature(file)!=before or (name in sizes and info.st_size!=sizes[name]):
                raise MigrationError('Candidate file changed or has an inconsistent size.')
            stamps[name] = before
            bindings[name] = {'sha256':digest.hexdigest(),'bytes':info.st_size}
    for name,before in stamps.items():
        with open_regular(candidate/name) as file:
            if signature(file)!=before:
                raise MigrationError('The candidate changed during scope verification.')
    if bindings['Manifest.db']['sha256']!=manifest_hash:
        raise MigrationError('The candidate manifest changed during scope verification.')
    return bindings


def _utc(value: datetime) -> datetime:
    # Apple binary-plist naive dates represent UTC; injected naive test times do too.
    return value.astimezone(timezone.utc).replace(tzinfo=None) if value.tzinfo else value


def _plist(path: Path) -> dict:
    with open_regular(path) as file:
        data = file.read(64 * 1024 ** 2 + 1)
    value = plistlib.loads(data)
    if not isinstance(value, dict):
        raise MigrationError("Unexpected backup metadata structure.")
    return value


def _build(value) -> str | None:
    if value is None:
        return None
    text = str(value)
    return text[:-2] if text.endswith(".0") else text


def connected_device(runner=execute) -> dict:
    """Exactly one trusted iPhone, probed without pairing; never prints identifiers."""
    listing = runner(["idevice_id", "-l"], timeout=12)
    ids = [line.strip() for line in listing.stdout.splitlines() if UDID.fullmatch(line.strip())] if listing.code == 0 else []
    if len(ids) != 1:
        raise MigrationError("Connect exactly one iPhone over USB (found %d)." % len(ids))
    probe = runner([sys.executable, "-m", "wamigrate.iphone.probe", ids[0]], timeout=30)
    try:
        info = json.loads(probe.stdout) if probe.code == 0 else {}
    except ValueError:
        info = {}
    if not isinstance(info, dict) or info.get("pairing") != "validated":
        raise MigrationError("The iPhone's existing trust could not be validated; unlock it and tap Trust, then retry.")
    return {"udid": ids[0], **info}


def plan_restore(candidate_run: Path, safety: Path, *, device: dict, now: datetime | None = None,
                 max_safety_age_hours: float = 24, timeout_seconds: float = 900, min_safety_files: int = 1000) -> dict:
    """Every precondition, checked read-only. Returns the concrete plan; raises on any failed check."""
    now = _utc(now) if now is not None else datetime.now(timezone.utc).replace(tzinfo=None)
    report = _read_private_json(candidate_run / "migration-report.json")
    if report.get("stage") != "backup_candidate" or report.get("scope") != "whatsapp_store_only":
        raise MigrationError("This is not a WhatsApp-only candidate from backup build-candidate.")
    backups = [p for p in (candidate_run / "backup").iterdir() if p.is_dir()] if (candidate_run / "backup").is_dir() else []
    if len(backups) != 1:
        raise MigrationError("The candidate run must contain exactly one backup folder.")
    candidate = backups[0]
    checks = []

    def check(name, ok, message):
        checks.append({"check": name, "passed": bool(ok)})
        if not ok:
            raise MigrationError(message)

    selection: list = []
    inspected = inspect_backup(candidate, timeout_seconds=timeout_seconds, _selection=selection)
    check("candidate_consistent", inspected["status"] == "consistent" and selection and selection[0],
          "The candidate backup no longer passes inspection.")
    candidate_binding = _candidate_binding(candidate,selection[0])
    store_id = selection[0]['file_id']
    store_hash = candidate_binding[f'{store_id[:2]}/{store_id}']['sha256']
    check("candidate_store_unchanged", store_hash == report.get("store_sha256"), "The candidate's store no longer matches its build report.")
    check("candidate_whatsapp_scope", True, "The candidate is not restricted to the selected WhatsApp store.")
    manifest = _plist(candidate / "Manifest.plist")
    lockdown = manifest.get("Lockdown") if isinstance(manifest.get("Lockdown"), dict) else {}
    app = (manifest.get("Applications") or {}).get("net.whatsapp.WhatsApp") or {}
    check("device_matches_candidate", lockdown.get("UniqueDeviceID") == device.get("udid") == candidate.name,
          "The connected iPhone is not the device this candidate was built for.")
    check("ios_build_unchanged", (lockdown.get("ProductVersion"), lockdown.get("BuildVersion")) == (device.get("ios_version"), device.get("ios_build")),
          "The iPhone's iOS version changed since the candidate's backup; take a new backup and rebuild.")
    check("whatsapp_build_unchanged", _build(app.get("CFBundleVersion")) is not None and _build(app.get("CFBundleVersion")) == _build(device.get("whatsapp_build")),
          "WhatsApp on the iPhone is a different build than in the candidate's backup; rebuild from a new backup.")
    check("find_my_off", device.get("find_my") is False, "Find My must be turned off on the iPhone first (Settings → your name → Find My).")
    check("device_backup_encryption_off", device.get("backup_encrypted") is False,
          "The iPhone must positively report backup encryption off; unknown or enabled is unsupported.")
    # Safety backup: complete, same device, taken after the candidate's source, and recent.
    safety = safety.resolve()
    check("safety_is_separate", safety != candidate.resolve() and not safety.is_relative_to(candidate_run.resolve()),
          "The safety backup must be a separate full backup, not the candidate.")
    safety_manifest, safety_status = _plist(safety / "Manifest.plist"), _plist(safety / "Status.plist")
    safety_lockdown = safety_manifest.get("Lockdown") if isinstance(safety_manifest.get("Lockdown"), dict) else {}
    check("safety_same_device", safety_lockdown.get("UniqueDeviceID") == device.get("udid"), "The safety backup is of a different device.")
    check("safety_finished", safety_status.get("SnapshotState") == "finished", "The safety backup did not finish.")
    source_date = _plist(candidate / "Status.plist").get("Date")
    safety_date = safety_status.get("Date")
    source_date = _utc(source_date) if isinstance(source_date,datetime) else source_date
    safety_date = _utc(safety_date) if isinstance(safety_date,datetime) else safety_date
    check("safety_after_source", isinstance(safety_date, datetime) and isinstance(source_date, datetime) and safety_date >= source_date,
          "The safety backup must be taken after the backup the candidate was built from.")
    check("safety_recent", isinstance(safety_date, datetime) and timedelta(0) <= now - safety_date <= timedelta(hours=max_safety_age_hours),
          f"The safety backup is future-dated or older than {max_safety_age_hours:g} hours; take a fresh one.")
    safety_report = inspect_backup(safety, timeout_seconds=timeout_seconds)
    blocking = [b for b in safety_report["blockers"] if b not in TOLERATED_SOURCE_BLOCKERS]
    check("safety_readable", not blocking and safety_report["manifest"] and safety_report["manifest"]["by_kind"].get("file", 0) >= min_safety_files,
          "The safety backup does not look like a complete readable backup.")
    flags = list(RESTORE_FLAGS)
    assert not FORBIDDEN_FLAGS & set(flags)
    return {"candidate": candidate, "candidate_binding": candidate_binding,
            "store_sha256": store_hash, "phrase": f"RESTORE {store_hash[:8]}",
            "argv": ["idevicebackup2", "-u", device["udid"], "-s", candidate.name, "restore", *flags, str(candidate.parent)],
            "summary": {"device_model": device.get("model"), "ios_version": device.get("ios_version"),
                        "whatsapp_build": _build(device.get("whatsapp_build")), "candidate_files": report.get("files"),
                        "candidate_bytes": report.get("candidate_backup_bytes"), "messages_added": report.get("converted_messages_added"),
                        "restore_flags": flags, "device_reboots_after": True,
                        "safety_backup_date": safety_date.isoformat(), "safety_backup_files": safety_report["manifest"]["by_kind"].get("file")},
            "checks": checks}


def restore_candidate(candidate_run: Path, safety: Path, work: Path, *, execute_restore: bool = False,
                      reader=input, writer=print, runner=execute, device: dict | None = None,
                      now: datetime | None = None, timeout_seconds: float = 900, min_safety_files: int = 1000) -> tuple[Path | None, dict]:
    injected = device is not None
    device = device or connected_device(runner)
    plan = plan_restore(candidate_run, safety, device=device, now=now, timeout_seconds=timeout_seconds, min_safety_files=min_safety_files)
    writer("Restore plan (WhatsApp data only):")
    for key, value in plan["summary"].items():
        writer(f"  {key}: {value}")
    writer(f"  all {len(plan['checks'])} checks passed")
    if not execute_restore:
        writer("Dry run only. Nothing was sent to the iPhone. Re-run with --execute to restore.")
        return None, {"stage": "restore_plan", "executed": False, **plan["summary"], "checks": plan["checks"]}
    if not (sys.stdin.isatty() and sys.stdout.isatty()) and reader is input:
        raise MigrationError("A restore must be confirmed by a person in an interactive Terminal.")
    writer("The iPhone will receive this backup and then REBOOT. Keep it plugged in and unlocked.")
    writer(f"Type exactly '{plan['phrase']}' to restore, anything else to cancel:")
    if reader("> ").strip() != plan["phrase"]:
        raise MigrationError("Confirmation did not match; nothing was sent to the iPhone.")
    # Re-check right before acting: nothing may have changed while waiting for the person.
    again = plan_restore(candidate_run, safety, device=device if injected else connected_device(runner),
                         now=now, timeout_seconds=timeout_seconds, min_safety_files=min_safety_files)
    if (again["argv"] != plan["argv"] or again["store_sha256"] != plan["store_sha256"] or
            again['candidate_binding'] != plan['candidate_binding'] or again['summary'] != plan['summary']):
        raise MigrationError("Something changed after confirmation; nothing was sent to the iPhone.")
    run = new_run(work, "restore")
    started = time.monotonic()
    result = runner(plan["argv"], timeout=TRANSPORT_TIMEOUT)
    log = run / "transport.private.log"
    fd = os.open(log, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w") as file:
        file.write(result.stdout or "")
        file.write(result.stderr or "")
    report = {"tool": "wamigrate", "version": __version__, "report_schema": 1, "stage": "restore",
              "executed": True, "transport_exit_code": result.code, "transport_timed_out": result.timed_out,
              "seconds": round(time.monotonic() - started, 1), **plan["summary"], "checks": plan["checks"],
              "store_sha256": plan["store_sha256"], "retried": False,
              "app_visibility_verified": False, "rollback": "restore the safety backup if WhatsApp misbehaves"}
    write_report(run / "migration-report.json", report)
    if result.code != 0:
        writer("The restore tool reported an error. It will NOT be retried automatically. Keep the iPhone connected.")
    else:
        writer("Restore transport finished. The iPhone should reboot; then open WhatsApp and check the self-chat.")
    return run, report
