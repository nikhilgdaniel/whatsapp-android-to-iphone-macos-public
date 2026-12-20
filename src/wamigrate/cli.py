from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .doctor import Doctor, Options, write_report
from .local import MigrationError, new_run


def identifier(value: str) -> str:
    import re
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", value):
        raise argparse.ArgumentTypeError("invalid device identifier")
    return value


def positive_gib(value: str) -> float:
    import math
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("must be a finite positive number")
    return number


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Local WhatsApp migration research; diagnostics, source extraction/decryption and read-only inspection.")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    doctor = sub.add_parser("doctor", help="Inspect software and USB prerequisites without changing phone data")
    doctor.add_argument("--json", action="store_true", help="Print the report as JSON")
    doctor.add_argument("--offline", action="store_true", help="Check host tools only; do not contact phones")
    doctor.add_argument("--report", type=Path, default=Path("migration-report.json"))
    doctor.add_argument("--no-report", action="store_true", help="Do not save a report")
    doctor.add_argument("--workspace", type=Path, default=Path.cwd(), help="Existing volume/directory to check for free space")
    doctor.add_argument("--required-free-gib", type=positive_gib, help="Known storage budget; otherwise only a 5 GiB research floor is checked")
    doctor.add_argument("--android-serial", type=identifier)
    doctor.add_argument("--iphone-udid", type=identifier)
    doctor.add_argument("--include-device-identifiers", action="store_true", help="Include serial/UDID in the local report; private by default")
    pull = sub.add_parser("pull", help="Discover or copy an accessible full crypt15 backup; reads the phone only")
    pull.add_argument("--android-serial", type=identifier)
    pull.add_argument("--list", action="store_true", help="List full encrypted-backup candidates without copying")
    pull.add_argument("--source", help="Explicit accessible full msgstore crypt15 path")
    pull.add_argument("--work-dir", type=Path, default=Path("work"))
    pull.add_argument("--json", action="store_true")
    decrypt = sub.add_parser("decrypt", help="Authenticate/decrypt a local crypt15 backup; no phone connection")
    decrypt.add_argument("encrypted", type=Path)
    decrypt.add_argument("--work-dir", type=Path, default=Path("work"))
    decrypt.add_argument("--key-file", type=Path, help="Optional owned 0600 text key file; otherwise a hidden local prompt")
    decrypt.add_argument("--max-input-gib", type=positive_gib, default=4)
    decrypt.add_argument("--max-output-gib", type=positive_gib, default=2)
    decrypt.add_argument("--json", action="store_true")
    incremental = sub.add_parser("inspect-incremental", help="Authenticate and inventory local crypt15 ZIPs; never apply them")
    incremental.add_argument("encrypted", type=Path, nargs="+")
    incremental.add_argument("--work-dir", type=Path, default=Path("work"))
    incremental.add_argument("--key-file", type=Path, help="Optional private key file; default is one hidden local prompt")
    incremental.add_argument("--json", action="store_true")
    inspect = sub.add_parser("inspect", help="Inspect a frozen local Android SQLite copy; schema and aggregates only")
    inspect.add_argument("database", type=Path)
    inspect.add_argument("--work-dir", type=Path, default=Path("work"))
    inspect.add_argument("--timeout-seconds", type=positive_gib, default=60)
    inspect.add_argument("--max-input-gib", type=positive_gib, default=4)
    inspect.add_argument("--json", action="store_true", help="Print the private structural/aggregate report")
    ios = sub.add_parser("ios-inspect", help="Read-only local Core Data reference research; never a conversion profile")
    ios.add_argument("database", type=Path, help="Separate local reference database copy")
    ios.add_argument("--lid-database", type=Path, help="Optional separate local LID reference; candidate pair research only")
    ios.add_argument("--device-role", required=True, choices=("companion", "primary", "unknown"))
    ios.add_argument("--work-dir", type=Path, default=Path("work"))
    ios.add_argument("--timeout-seconds", type=positive_gib, default=60)
    ios.add_argument("--max-input-gib", type=positive_gib, default=1)
    ios.add_argument("--json", action="store_true")
    normalize = sub.add_parser("normalize", help="Plan source normalization only; --dry-run is mandatory")
    normalize.add_argument("database", type=Path)
    normalize.add_argument("--dry-run", action="store_true", required=True, help="No canonical archive or target writes")
    normalize.add_argument("--work-dir", type=Path, default=Path("work"))
    normalize.add_argument("--timeout-seconds", type=positive_gib, default=60)
    normalize.add_argument("--max-input-gib", type=positive_gib, default=4)
    normalize.add_argument("--json", action="store_true")
    for name in ("semantics", "review-text"):
        semantic = sub.add_parser(name, help="Audit structural type/sender evidence" if name == "semantics" else "Private local Terminal review of two text candidates")
        semantic.add_argument("database", type=Path)
        semantic.add_argument("--work-dir", type=Path, default=Path("work"))
        semantic.add_argument("--timeout-seconds", type=positive_gib, default=60)
        semantic.add_argument("--max-input-gib", type=positive_gib, default=4)
        if name == "semantics":
            semantic.add_argument("--observations", type=Path, help="Optional private source-bound human observation file")
            semantic.add_argument("--json", action="store_true")
    archive = sub.add_parser("archive", help="Create or verify a private source archive; no phone/target writes")
    actions = archive.add_subparsers(dest="archive_action", required=True)
    for action in ("create", "verify"):
        command = actions.add_parser(action)
        command.add_argument("input", type=Path, help="Frozen source DB for create, archive directory for verify")
        command.add_argument("--timeout-seconds", type=positive_gib, default=60)
        command.add_argument("--max-input-gib", type=positive_gib, default=4)
        command.add_argument("--max-archive-gib", type=positive_gib, default=8)
        command.add_argument("--json", action="store_true")
        if action == "create":
            command.add_argument("--work-dir", type=Path, default=Path("work"))
    relationships = sub.add_parser("relationships", help="Private source-bound reply/star records; no migration rules")
    relation_actions = relationships.add_subparsers(dest="relationship_action", required=True)
    for action in ("create", "verify"):
        command = relation_actions.add_parser(action)
        command.add_argument("input", type=Path, help="Frozen source DB or existing relationship directory")
        command.add_argument("--timeout-seconds", type=positive_gib, default=60)
        command.add_argument("--max-input-gib", type=positive_gib, default=4)
        command.add_argument("--max-output-gib", type=positive_gib, default=8)
        command.add_argument("--json", action="store_true")
        if action == "create":
            command.add_argument("--work-dir", type=Path, default=Path("work"))
    from .database.interpretation import PROFILES
    convert = sub.add_parser("convert-text", help="Scratch-only: prepend interpreted Android direct texts into existing iOS chat sessions of a ChatStorage copy")
    convert.add_argument("archive", type=Path, help="Verified archive bundle of the Android source")
    convert.add_argument("target", type=Path, help="Standalone copy of the destination ChatStorage.sqlite (never the backup itself)")
    convert.add_argument("--observations", type=Path, required=True, help="Private human observations (direct or rebound) for the archive's source")
    convert.add_argument("--profile", required=True, choices=sorted(PROFILES))
    convert.add_argument("--session-map", type=Path, help="Optional private JSON mapping source chat IDs to target session IDs")
    convert.add_argument("--work-dir", type=Path, default=Path("work"))
    convert.add_argument("--timeout-seconds", type=positive_gib, default=120)
    convert.add_argument("--json", action="store_true")
    restore = sub.add_parser("restore-candidate", help="Guarded restore of a WhatsApp-only candidate onto the bound iPhone (dry run unless --execute)")
    restore.add_argument("candidate", type=Path, help="Run directory from backup build-candidate")
    restore.add_argument("--safety-backup", type=Path, required=True, help="Fresh full backup of the same iPhone, taken after the candidate's source")
    restore.add_argument("--execute", action="store_true", help="Actually restore after all checks pass and you type the confirmation phrase")
    restore.add_argument("--work-dir", type=Path, default=Path("work"))
    restore.add_argument("--timeout-seconds", type=positive_gib, default=900)
    rebind = sub.add_parser("rebind-observations", help="Re-bind human observations to a later snapshot when the observed rows are provably unchanged")
    rebind.add_argument("prior", type=Path, help="Decrypted source the observations were made on")
    rebind.add_argument("observations", type=Path, help="Original private observations.json")
    rebind.add_argument("target", type=Path, help="Later decrypted source of the same schema")
    rebind.add_argument("--work-dir", type=Path, default=Path("work"))
    rebind.add_argument("--timeout-seconds", type=positive_gib, default=60)
    rebind.add_argument("--max-input-gib", type=positive_gib, default=4)
    rebind.add_argument("--json", action="store_true")
    normalized = sub.add_parser("normalize-relationships", help="Adapt verified source evidence into a separate private format; no semantic approval")
    normalized_actions = normalized.add_subparsers(dest="normalized_action", required=True)
    for action in ("create", "verify"):
        command = normalized_actions.add_parser(action)
        command.add_argument("input", type=Path, help="Verified relationship bundle or existing normalized bundle")
        command.add_argument("--timeout-seconds", type=positive_gib, default=60)
        command.add_argument("--max-input-gib", type=positive_gib, default=4)
        command.add_argument("--max-output-gib", type=positive_gib, default=8)
        command.add_argument("--json", action="store_true")
        if action == "create":
            command.add_argument("--work-dir", type=Path, default=Path("work"))
    preview = sub.add_parser("source-preview", help="Read-only combined counts from exact-source verified archive and relationship adapter")
    preview.add_argument("archive", type=Path)
    preview.add_argument("adapter", type=Path)
    preview.add_argument("--work-dir", type=Path, default=Path("work"))
    preview.add_argument("--timeout-seconds", type=positive_gib, default=60)
    preview.add_argument("--max-input-gib", type=positive_gib, default=4)
    preview.add_argument("--max-bundles-gib", type=positive_gib, default=8)
    preview.add_argument("--json", action="store_true")
    interpret = sub.add_parser("interpret", help="Interpret a verified private archive under an explicit reviewed profile; no archive/phone writes")
    interpret.add_argument("archive", type=Path, help="Archive directory from archive create")
    interpret.add_argument("--profile", required=True, choices=sorted(PROFILES), help="Reviewed profile; never selected automatically")
    interpret.add_argument("--observations", type=Path, help="Optional private source-bound human observation file")
    interpret.add_argument("--work-dir", type=Path, default=Path("work"))
    interpret.add_argument("--timeout-seconds", type=positive_gib, default=60)
    interpret.add_argument("--max-input-gib", type=positive_gib, default=4)
    interpret.add_argument("--max-archive-gib", type=positive_gib, default=8)
    interpret.add_argument("--json", action="store_true")
    backup = sub.add_parser("backup", help="Read-only inspection of a local iOS backup directory; never writes to it")
    backup_actions = backup.add_subparsers(dest="backup_action", required=True)
    backup_inspect = backup_actions.add_parser("inspect")
    backup_inspect.add_argument("backup_dir", type=Path, help="Existing local backup directory (for example under MobileSync/Backup)")
    backup_inspect.add_argument("--work-dir", type=Path, default=Path("work"))
    backup_inspect.add_argument("--timeout-seconds", type=positive_gib, default=120)
    backup_inspect.add_argument("--json", action="store_true")
    extract = backup_actions.add_parser("extract-store", help="Copy the selected WhatsApp store out of a backup into a private, hash-bound file")
    extract.add_argument("backup_dir", type=Path)
    extract.add_argument("--work-dir", type=Path, default=Path("work"))
    extract.add_argument("--timeout-seconds", type=positive_gib, default=600)
    extract.add_argument("--json", action="store_true")
    build = backup_actions.add_parser("build-candidate", help="Build a WhatsApp-only candidate backup carrying a converted store; never restores")
    build.add_argument("backup_dir", type=Path)
    build.add_argument("extraction", type=Path, help="Run directory from backup extract-store")
    build.add_argument("conversion", type=Path, help="Run directory from convert-text")
    build.add_argument("--no-empty-sidecars", action="store_true", help="Do not include empty WAL/SHM files")
    build.add_argument("--work-dir", type=Path, default=Path("work"))
    build.add_argument("--timeout-seconds", type=positive_gib, default=600)
    build.add_argument("--json", action="store_true")
    secret = backup_inspect.add_mutually_exclusive_group()
    secret.add_argument("--password-prompt", action="store_true", help="Encrypted backups: ask for the backup password in a hidden local prompt")
    secret.add_argument("--password-file", type=Path, help="Encrypted backups: owned 0600 file holding the backup password")
    catalog = backup_actions.add_parser("catalog", help="Private whole-tree hashes; source is read only")
    catalog_actions = catalog.add_subparsers(dest="catalog_action", required=True)
    for action in ("create", "verify"):
        command = catalog_actions.add_parser(action)
        command.add_argument("backup_dir", type=Path, help="Whole finalized capture tree, including retention/journal")
        if action == "create":
            command.add_argument("--work-dir", type=Path, default=Path("work"))
        else:
            command.add_argument("catalog_dir", type=Path, help="Private run returned by catalog create")
        command.add_argument("--timeout-seconds", type=positive_gib, default=10800)
        command.add_argument("--json", action="store_true")
    compare = catalog_actions.add_parser("compare", help="Compare saved catalog contents; no current-source or recovery claim")
    compare.add_argument("left_catalog", type=Path)
    compare.add_argument("right_catalog", type=Path)
    compare.add_argument("--work-dir", type=Path, default=Path("work"))
    compare.add_argument("--timeout-seconds", type=positive_gib, default=120)
    compare.add_argument("--json", action="store_true")
    audit = catalog_actions.add_parser("audit-remount", help="Read every current file against a historical catalog after remount; no rebinding")
    audit.add_argument("backup_dir", type=Path)
    audit.add_argument("catalog_dir", type=Path)
    audit.add_argument("--work-dir", type=Path, default=Path("work"))
    audit.add_argument("--timeout-seconds", type=positive_gib, default=10800)
    audit.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if args.command != "doctor":
        return source_command(args)
    try:
        report = Doctor(Options(
            offline=args.offline, workspace=args.workspace,
            required_free_gib=args.required_free_gib, android_serial=args.android_serial,
            iphone_udid=args.iphone_udid, include_identifiers=args.include_device_identifiers,
        )).run()
        if not args.no_report:
            write_report(args.report, report)
    except (OSError, ValueError) as exc:
        # Avoid raw device/subprocess errors, which can contain identifiers or secrets.
        print(f"doctor could not complete ({type(exc).__name__}); check workspace/report permissions and options.", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("wamigrate doctor — Phase 0, read-only phone inspection")
        for check in report["checks"]:
            print(f"[{check['status'].upper():4}] {check['id']}: {check['message']}")
        print("Android extraction prerequisites: " + ("ready" if report["ready_for_android_extraction"] else "incomplete"))
        print("Restore: not implemented. Device/schema compatibility remains unverified.")
        if not args.no_report:
            print("Local report saved (0600)." + (" Contains device identifiers." if args.include_device_identifiers else " Device identifiers redacted."))
    return 1 if any(c["status"] == "fail" and c["required"] for c in report["checks"]) else 0


def source_command(args) -> int:
    try:
        if args.command == "source-preview":
            from .database.source_preview import create_source_preview
            run, report = create_source_preview(args.archive,args.adapter,args.work_dir,
                timeout_seconds=args.timeout_seconds,max_input_bytes=int(args.max_input_gib*1024**3),
                max_bundles_bytes=int(args.max_bundles_gib*1024**3))
            if args.json:
                print(json.dumps({"preview":str(run),"report":report},indent=2))
            else:
                print(f"Private combined source preview: {run}")
                print(f"Messages: {report['counts']['message']}; chats: {report['counts']['chat']}; quote observations: {report['quote_observations']}.")
                print("Both inputs independently verified; exact source/dataset and one-to-one message join checked.")
                print("Candidate links remain structural evidence. Media counts describe metadata, not available files.")
                print("No source/phone changes or semantic promotion; conversion and restore unavailable.")
            return 0
        if args.command == "convert-text":
            from .conversion.text_v0 import convert as convert_text
            from .database.interpretation import PROFILES
            run, report = convert_text(args.archive, args.observations, PROFILES[args.profile], args.target, args.work_dir,
                                       session_map=args.session_map, timeout_seconds=args.timeout_seconds)
            if args.json:
                print(json.dumps({"run": str(run), "report": report}, indent=2))
            else:
                print(f"Candidate written for {report['interpreted_rows']} interpreted rows: {report['messages_added']} added.")
                for name, count in report["dispositions"].items():
                    print(f"{name}: {count}")
                print(f"Every other table and all {report['preexisting_messages_unchanged']} existing messages verified unchanged.")
                print(f"Private candidate: {run / 'ChatStorage.candidate.sqlite'}")
                print("Scratch only: nothing was restored; app visibility is unverified.")
            return 0
        if args.command == "restore-candidate":
            from .restore.guarded import restore_candidate
            run, report = restore_candidate(args.candidate, args.safety_backup, args.work_dir, execute_restore=args.execute,
                                            timeout_seconds=args.timeout_seconds)
            if run is not None:
                print(f"Private restore record: {run}")
            return 0 if not report.get("executed") or report.get("transport_exit_code") == 0 else 1
        if args.command == "rebind-observations":
            from .database.observation_rebind import rebind_observations
            run, report = rebind_observations(args.prior, args.observations, args.target, args.work_dir,
                                              timeout_seconds=args.timeout_seconds,
                                              max_input_bytes=int(args.max_input_gib * 1024 ** 3))
            if args.json:
                print(json.dumps({"run": str(run), "report": report}, indent=2))
            else:
                print(f"Rebound {report['rows_rechecked']} observation(s): every observed row, its chat, identities and companion rows are identical.")
                print(f"Status on prior snapshot: {report['status_on_prior']}; on target: {report['status_on_target']}.")
                print(f"Private rebound observations: {run / 'observations.json'}")
                print("No new human review happened and no new rows were reviewed. No source or phone changes.")
            return 0
        if args.command == "normalize-relationships":
            from .database.normalized_relationships import create_normalized_relationships, verify_normalized_relationships
            limits = {"timeout_seconds": args.timeout_seconds,
                      "max_input_bytes": int(args.max_input_gib * 1024 ** 3),
                      "max_output_bytes": int(args.max_output_gib * 1024 ** 3)}
            if args.normalized_action == "create":
                bundle, report = create_normalized_relationships(args.input, args.work_dir, **limits)
            else:
                bundle, report = args.input, verify_normalized_relationships(args.input, **limits)
            if args.json:
                print(json.dumps({"normalized_relationships": str(bundle), "report": report}, indent=2))
            else:
                status = "created and checked" if args.normalized_action == "create" else "independently verified"
                print(f"Private source relationship adaptation {status}: {bundle}")
                print(f"Messages: {report['messages']}; quote observations: {report['quote_observations']}; candidate references: {report['candidate_references']}.")
                print("Raw star states and reply evidence preserved; candidates remain structural-only or unresolved.")
                print("No semantic rules promoted or source/phone changes; conversion and restore unavailable.")
            return 0
        if args.command == "relationships":
            from .database.relationships import create_relationships, verify_relationships
            limits = {"timeout_seconds": args.timeout_seconds,
                      "max_input_bytes": int(args.max_input_gib * 1024 ** 3),
                      "max_output_bytes": int(args.max_output_gib * 1024 ** 3)}
            if args.relationship_action == "create":
                bundle, report = create_relationships(args.input, args.work_dir, **limits)
            else:
                bundle, report = args.input, verify_relationships(args.input, **limits)
            if args.json:
                print(json.dumps({"relationships": str(bundle), "report": report}, indent=2))
            else:
                status = "created and checked" if args.relationship_action == "create" else "independently verified"
                print(f"Private source relationship records {status}: {bundle}")
                print(f"Message states: {report['messages']}; quote observations: {report['quote_observations']}; candidate references: {report['candidate_references']}.")
                print("Contains private source data. Candidates are structural evidence, not migration-approved links.")
                print("No source/phone changes or rules promoted; conversion and restore unavailable.")
            return 0
        if args.command == "inspect-incremental":
            from .crypto.crypt15 import read_key
            from .crypto.incremental import inspect_incremental
            if len(args.encrypted) > 8 or len({p.resolve() for p in args.encrypted}) != len(args.encrypted):
                raise MigrationError("Select one to eight distinct local encrypted inputs.")
            key = read_key(args.key_file)
            results = []
            try:
                for path in args.encrypted:
                    run, report = inspect_incremental(path, key, args.work_dir)
                    results.append({"run":str(run),"report":report})
            finally:
                key = None
            if args.json:
                print(json.dumps({"results":results}, indent=2))
            else:
                for item in results:
                    print(f"Authenticated ZIP: {item['report']['counts'].get('files',0)} files; inventory only.")
                    print(f"Private run: {item['run']}")
                print("Plaintext archives stay local. No members extracted, deltas applied or test-message presence verified.")
                print("No source/phone changes. Restore unavailable. Completed earlier inputs remain saved if a later input fails.")
            return 0
        if args.command == "ios-inspect":
            from .database.ios_research import inspect_ios_store
            report = inspect_ios_store(args.database, device_role=args.device_role, lid_database=args.lid_database,
                                       timeout_seconds=args.timeout_seconds,
                                       max_input_bytes=int(args.max_input_gib * 1024**3))
            run = new_run(args.work_dir, "ios-research")
            write_report(run / "migration-report.json", report)
            if args.json:
                print(json.dumps({"run": str(run), "report": report}, indent=2))
            else:
                print(f"iOS reference inspection: {report['integrity_check']}; role: {report['device_role']} (caller declared).")
                print(f"Ordinary tables: {report['ordinary_tables']}; reference only, active account and primary mode unverified.")
                print(f"Private report: {run / 'migration-report.json'}")
                print("No source/phone changes. No conversion or restore readiness.")
            return 0
        if args.command in {"semantics", "review-text"}:
            from .database.semantics import audit_semantics, interactive_text_review
            limits = {"timeout_seconds": args.timeout_seconds, "max_input_bytes": int(args.max_input_gib * 1024 ** 3)}
            if args.command == "review-text":
                run, report = interactive_text_review(args.database, args.work_dir, **limits)
                print(f"Review result: {report['human_observations']['status']}")
                print(f"Private observations: {run / 'observations.json'}")
                print("Share only the result above, not the private text displayed during review.")
            else:
                report = audit_semantics(args.database, args.observations, **limits)
                run = new_run(args.work_dir, "semantic-evidence")
                try:
                    write_report(run / "migration-report.json", report)
                except BaseException:
                    if not any(run.iterdir()):
                        run.rmdir()
                    raise
                if args.json:
                    print(json.dumps({"report_path": str(run / "migration-report.json"), "report": report}, indent=2))
                else:
                    print(f"Structural evidence audited for {report['raw_message_rows']} raw rows.")
                    quotes = report["quote_star"]["quotes"]
                    stars = report["quote_star"]["star_state"]
                    if quotes["available"]:
                        print(f"Quote rows: {quotes['rows']}; consistent observed shape: {quotes['outcomes']['consistent_observed_shape']} (structural only).")
                    if stars["available"]:
                        print(f"Raw star state 1: {stars['raw_one_rows']}; unexpected states: {stars['unexpected_rows']}.")
                    print(f"Human observations: {report['human_observations']['status']}")
                    print(f"Private report: {run / 'migration-report.json'}")
            if args.command == "review-text" or not args.json:
                print("No rules promoted, no source/phone changes, no conversion or restore readiness.")
            return 0
        if args.command == "backup" and args.backup_action == "catalog":
            if args.catalog_action == "audit-remount":
                from .backup.remount import audit_remount
                def audit_progress(counts):
                    if not args.json:
                        print(f"Read {counts['files_hashed']} files / {counts['bytes_hashed']} bytes.", flush=True)
                run, report = audit_remount(args.backup_dir, args.catalog_dir, args.work_dir,
                                            timeout_seconds=args.timeout_seconds, progress=audit_progress)
                if args.json:
                    print(json.dumps({"run": str(run), "report": report}, indent=2))
                else:
                    print(f"Remount audit: {report['status']}; {report['files_hashed']} files / {report['bytes_hashed']} bytes.")
                    print(f"Private report: {run / 'audit-report.json'}")
                    print("Historical binding preserved. Stable volume identity, full backup, protection and recovery remain unverified.")
                return 0
            if args.catalog_action == "compare":
                from .backup.compare import compare_catalogs
                run, report = compare_catalogs(args.left_catalog, args.right_catalog, args.work_dir,
                                               timeout_seconds=args.timeout_seconds)
                if args.json:
                    print(json.dumps({"run": str(run), "report": report}, indent=2))
                else:
                    print(f"Comparison result: {report['status']}; {report['matched_files']} matching recorded files.")
                    print(f"Private report: {run / 'comparison-report.json'}")
                    print("Saved catalogs only. Current source bytes, copy protection and recovery remain unverified.")
                return 0 if report['contents_match'] else 1
            from .backup.catalog import create_catalog, verify_catalog
            def progress(counts):
                if not args.json:
                    print(f"Read {counts['files_hashed']} files / {counts['bytes_hashed']} bytes.", flush=True)
            if args.catalog_action == "create":
                run, report = create_catalog(args.backup_dir, args.work_dir,
                                            timeout_seconds=args.timeout_seconds, progress=progress)
            else:
                run = args.catalog_dir
                report = verify_catalog(args.backup_dir, run,
                                        timeout_seconds=args.timeout_seconds, progress=progress)
            if args.json:
                print(json.dumps({"run": str(run), "report": report}, indent=2))
            else:
                print(f"Catalog result: {report['status']}; {report['files_hashed']} files / {report['bytes_hashed']} bytes.")
                print(f"Private catalog: {run}")
                print("Source untouched. Matching reads do not establish full-backup or recovery verification.")
            return 0
        if args.command == "backup" and args.backup_action in ("extract-store", "build-candidate"):
            from .backup.builder import build_candidate, extract_store
            if args.backup_action == "extract-store":
                run, report = extract_store(args.backup_dir, args.work_dir, timeout_seconds=args.timeout_seconds)
                lines = [f"Extracted the selected WhatsApp store ({report['store_bytes']} bytes); integrity ok.",
                         f"Active-account evidence: {report['active_account_state']}"]
            else:
                run, report = build_candidate(args.backup_dir, args.extraction, args.conversion, args.work_dir,
                                              empty_sidecars=not args.no_empty_sidecars, timeout_seconds=args.timeout_seconds)
                lines = [f"Candidate backup built: {report['files']} file(s), {report['candidate_backup_bytes']} bytes; inspection {report['candidate_inspection_status']}.",
                         "WhatsApp store only. Nothing was restored."]
            if args.json:
                print(json.dumps({"run": str(run), "report": report}, indent=2))
            else:
                print("\n".join(lines))
                print(f"Private run: {run}")
                print("The source backup was only read. No phone was contacted.")
            return 0
        if args.command == "backup":
            from .backup.reader import inspect_backup
            if args.work_dir.resolve().is_relative_to(args.backup_dir.resolve()):
                raise MigrationError("Choose a report work directory outside the backup being inspected.")
            password = None
            if args.password_prompt or args.password_file:
                from .backup.encrypted import read_password
                password = read_password(args.password_file)
            try:
                report = inspect_backup(args.backup_dir, timeout_seconds=args.timeout_seconds, password=password)
            finally:
                password = None
            run = new_run(args.work_dir, "backup-inspect")
            try:
                write_report(run / "migration-report.json", report)
            except BaseException:
                if not any(run.iterdir()):
                    run.rmdir()
                raise
            if args.json:
                print(json.dumps({"report_path": str(run / "migration-report.json"), "report": report}, indent=2))
            else:
                device, info = report["device"], report["backup"]
                print(f"Backup of {device['product_type']} / iOS {device['ios_version']} ({device['ios_build']}); encrypted: {info['encrypted']}.")
                print(f"WhatsApp bundle version in manifest: {report['whatsapp_app']['bundle_version']}")
                if report["whatsapp"]:
                    print(f"Active-account evidence: {report['whatsapp']['active_account_state']}")
                print(f"Status: {report['status']}" + (" — " + ", ".join(report["blockers"]) if report["blockers"] else ""))
                print(f"Private report: {run / 'migration-report.json'}")
                print("The backup was only read. No phone or backup data changed; conversion and restore remain unavailable.")
            return 0 if report["status"] == "consistent" else 1
        if args.command == "interpret":
            from .database.interpretation import PROFILES, interpret_archive
            run, report = interpret_archive(args.archive, args.work_dir, PROFILES[args.profile], args.observations,
                                            timeout_seconds=args.timeout_seconds,
                                            max_input_bytes=int(args.max_input_gib * 1024 ** 3),
                                            max_archive_bytes=int(args.max_archive_gib * 1024 ** 3))
            if args.json:
                print(json.dumps({"run": str(run), "report": report}, indent=2))
            else:
                print(f"Interpreted {report['accounted_message_rows']} / {report['raw_message_rows']} raw message rows under {args.profile}.")
                for outcome, count in report["outcomes"].items():
                    print(f"{outcome}: {count}")
                print(f"Human observations: {report['human_observations']}")
                print(f"Private ledger and report: {run}")
                print("Archive reverified unchanged. No phone changes; conversion and restore remain unavailable.")
            return 0
        if args.command == "archive":
            from .database.archive import create_archive, verify_archive
            limits = {"timeout_seconds": args.timeout_seconds, "max_input_bytes": int(args.max_input_gib * 1024 ** 3),
                      "max_archive_bytes": int(args.max_archive_gib * 1024 ** 3)}
            if args.archive_action == "create":
                bundle, report = create_archive(args.input, args.work_dir, **limits)
            else:
                bundle, report = args.input, verify_archive(args.input, **limits)
            if args.json:
                print(json.dumps({"archive": str(bundle), "report": report}, indent=2))
            else:
                status = "created and verified" if args.archive_action == "create" else "verified"
                print(f"Private archive {status}: {bundle}")
                print(f"Preserved {report['counts']['message']} message rows, {report['counts']['chat']} chats and {report['counts']['identity']} identities.")
                print("Contains plaintext chats. Source snapshot, payloads, dispositions and relationships verified.")
                print("No source or phone data changed. Semantic normalization and iOS conversion remain unvalidated.")
            return 0
        if args.command == "normalize":
            from .database.normalization import plan_normalization
            report = plan_normalization(args.database, timeout_seconds=args.timeout_seconds,
                                        max_input_bytes=int(args.max_input_gib * 1024 ** 3))
            run = new_run(args.work_dir, "normalization-plan")
            try:
                write_report(run / "migration-report.json", report)
            except BaseException:
                if not any(run.iterdir()):
                    run.rmdir()
                raise
            if args.json:
                print(json.dumps({"report_path": str(run / "migration-report.json"), "report": report}, indent=2))
            else:
                print(f"Dry run reconciled {report['accounted_message_rows']} / {report['raw_message_rows']} raw message rows.")
                for disposition, count in report["dispositions"].items():
                    print(f"{disposition}: {count}")
                print(f"Private report: {run / 'migration-report.json'}")
                print("No canonical archive created. No source or phone data changed; restore unavailable.")
            return 0
        if args.command == "inspect":
            from .database.inspect import inspect_database
            report = inspect_database(args.database, timeout_seconds=args.timeout_seconds,
                                      max_input_bytes=int(args.max_input_gib * 1024 ** 3))
            run = new_run(args.work_dir, "inspect")
            try:
                write_report(run / "migration-report.json", report)
            except BaseException:
                if not any(run.iterdir()):
                    run.rmdir()
                raise
            if args.json:
                print(json.dumps({"report_path": str(run / "migration-report.json"), "report": report}, indent=2))
            else:
                print("SQLite integrity: ok; structural and aggregate inspection completed.")
                print(f"Raw rows: {report['messages']['rows']} messages; {report['schema']['ordinary_table_count']} ordinary tables.")
                print(f"Private report: {run / 'migration-report.json'}")
                print(f"Warnings: {len(report['warnings'])}; review the report before normalization.")
                print("No source or phone data changed. Normalization and restore remain unvalidated.")
            return 0
        if args.command == "pull":
            from .android.adb import Android
            device = Android(args.android_serial)
            if args.list:
                if args.source:
                    raise MigrationError("Choose --list or --source, not both.")
                candidates = device.discover()
                print(json.dumps({"candidates": candidates, "phone_data_modified": False}, indent=2))
                return 0
            if not args.source:
                raise MigrationError("Use pull --list, then select an explicit crypt15 path with --source.")
            output, report = device.pull(args.source, args.work_dir)
        else:
            from .crypto.crypt15 import decrypt_backup, read_key
            key = read_key(args.key_file)
            run = new_run(args.work_dir, "decrypt")
            output = run / "msgstore.db"
            output_created = False
            try:
                report = decrypt_backup(args.encrypted, key, output,
                                        max_input_bytes=int(args.max_input_gib * 1024 ** 3),
                                        max_output_bytes=int(args.max_output_gib * 1024 ** 3))
                output_created = True
                write_report(run / "migration-report.json", report)
            except BaseException:
                # A failed report write must not leave a successful-looking run.
                if output_created:
                    output.unlink(missing_ok=True)
                if not any(run.iterdir()):
                    run.rmdir()
                raise
            finally:
                key = None
        if args.json:
            print(json.dumps({"output": str(output), "report": report}, indent=2))
        else:
            print(f"Verified {args.command} output: {output}")
            if args.command == "decrypt":
                print(f"SQLite integrity: ok; {report['android_messages']} messages, {report['android_chats']} chats.")
                print("This file contains decrypted chats; keep the private work directory local.")
            print("Private migration-report.json saved beside the output. No phone data changed; restore unavailable.")
        return 0
    except MigrationError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Cancelled; no source or phone data was changed.", file=sys.stderr)
        return 130
    except Exception:
        print("Source operation failed; check local permissions, dependencies and USB access. No raw errors or secrets were logged.", file=sys.stderr)
        return 2
