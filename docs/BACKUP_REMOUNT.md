# Explicit current-content audit after remount (0.0.18)

Updated 2026-10-19. This adds a separate `backup catalog audit-remount` operation. The original strict verifier stays unchanged, and no historical catalog/binding is rewritten. The new receipt records a fresh read against saved contents while explicitly leaving stable-volume identity, full-backup, independent protection and recovery unverified.

```sh
wamigrate backup catalog audit-remount \
  /PATH/TO/ORIGINAL-CAPTURE \
  work/backup-catalog-ORIGINAL_RUN --work-dir work
```

The source must have the original recorded pathname/root inode and a different current OS device number. An unchanged device number is directed to strict `verify`; a changed inode/path is refused. This is a narrow diagnostic, not a general permission to ignore identity or metadata.

## What must pass

1. Bound private catalog/binding validation and complete saved-entry validation run before source payload hashing. Reuse bounded frozen SQLite inspection and private-input hash/change guards.
2. Re-read every current regular file using the anchored no-follow tree reader. Preserve existing ownership/link/filesystem/deadline checks and per-file/directory change detection.
3. Match exact path/kind, SHA-256, SHA-1 and every saved signature field except the transient OS device number. Inode, mode, owner, link count, size, mtime and ctime must still match. A new/missing file, changed bytes or any other metadata difference stops publication.
4. Reconcile all saved/current file/directory/byte totals and recheck historical evidence before publishing a separate new private audit/provenance receipt outside the source/catalog run.

No padding, manifest editing, snapshot resumption, permissions change, rebinding or automatic retry occurs. Failures retain worker evidence and all source files. A successful report means `remount_content_audit_match` for this one read, not full device-backup or recovery certification. Sequential per-file reads are not an atomic filesystem snapshot or ongoing protection.

## Authority and reports

`current_source_bytes_match_saved_catalog`, `metadata_excluding_os_device_number_match`, `recorded_path_and_root_inode_match` and `os_device_number_changed` are true only after the complete audit passes.

`stable_volume_identity_verified`, `historical_binding_modified`, `strict_catalog_verification_passed`, `full_backup_verified`, `copy_protection_verified`, `recovery_verified` and `ready_for_restore` remain false. A volume UUID was not captured by the legacy catalog, so a matching pathname/inode/contents does not retroactively establish that identity. The original verifier still refuses its changed OS number.

Public reports expose fixed labels/counts only. Historical/current root identities, source path and catalog/binding hashes remain in the private provenance file. Reports are new owned 0600 files; neither old catalog nor source is modified.

## Research worker

`scripts/run_remount_audit.py` accepts an owned private plan containing source/catalog/work locations, timeout and exact engine version/commit. Plans and source paths stay local; do not paste them into GitHub. The helper checks loaded version/revision, uses one persistent nonblocking lock, and refuses replay through an exclusive start marker. Lock files are retained and released by descriptor close, not deletion. No resume/retry operation exists.

Run under host sleep prevention for large reads. The plan's worker folder retains start metadata, append-only aggregate progress, a final result or a fixed error-class failure. A failure does not create a completed audit receipt. Reusing a plan fails; a separately reviewed attempt needs a new private plan. Do not start a second worker while one is active. The public command itself does not prevent sleep.

## Executed host tests and native state

Full suite: **484 passed**, including 17 generated remount tests over 467. Cases cover historical evidence/source preservation, unchanged strict verifier, byte/mode/path-set/root/path discrepancies, nested output, malformed or changed evidence, finite time bounds and private CLI output.

Installed worker smoke: a generated historical-device-number fixture passed, duplicate replay preserved old files and was refused, and a held worker lock prevented a second start. An earlier newly created work-directory fixture developed file ctime/root mtime changes; the worker correctly stopped despite matching bytes. That failed scenario was retained. A stable generated fixture passed without relaxing criteria. The cause of the earlier external metadata changes was not established.

Native preflight found SSD readable with about 1,301.4 GiB free, root inode/other signature fields matching except OS device number, and Mac on AC power. No phone service was used. One worker ran from engine `aaab146` / 0.0.18 and **completed successfully in 2,154 seconds (35 m 54 s)**. Final counts: **134,430 files / 1,573 directories / 136,850,567,056 bytes**. All current source file hashes/path/kind and non-device metadata matched the historical catalog; totals reconciled. Final worker result equals its separate audit receipt, and historical binding/catalog hashes were rechecked against provenance without changes.

The worker ended; session 17755 is no longer active. Do not poll/restart it or re-read the whole tree for a status check. Exact completed worker/receipt/provenance locations remain in private inventory. This adds successful as-of-audit current-content evidence, without stable-volume/full-backup/protection/recovery authority. There was no new capture/copy, source mutation, phone change or restore.

Existing IsFullBackup=false, SQLite Size discrepancies, protected independent copy, stable-volume identity and recovery/device acceptance remain open even if this read later passes. See [HANDOFF](HANDOFF.md), [BACKUP_CATALOG](BACKUP_CATALOG.md), [SAFETY](SAFETY.md).
