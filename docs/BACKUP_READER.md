# Read-only iOS backup reader

Implemented in 0.0.8, hardened in 0.0.9 (first part of ROADMAP R5; supports R4). `wamigrate backup inspect` reads an existing local iOS backup directory, checks its structural consistency and discovers candidate WhatsApp databases. It never creates, modifies or restores a backup and never contacts a phone.

```sh
wamigrate backup inspect "$HOME/Library/Application Support/MobileSync/Backup/REPLACE_WITH_BACKUP_FOLDER"
```

macOS access controls may protect MobileSync; if access is denied, the user may need to grant the Terminal Full Disk Access. The private report is saved under `work/backup-inspect-<id>/migration-report.json` (0600 in a 0700 run directory). Exit 0 means `consistent`; exit 1 means `blocked` (the report is still written and lists the blockers) or the backup could not be read safely. Reports must be written outside the inspected backup; same-directory, descendant and resolved symlink aliases are refused before any report is created.

## What it checks

- **Required files.** `Info.plist`, `Manifest.plist`, `Status.plist` and `Manifest.db` must be regular files in an owned, non-symlink directory. `Status.plist` must report `SnapshotState` `finished`.
- **Encryption.** An encrypted backup (`IsEncrypted`) is read with `--password-prompt` or `--password-file` (0.0.25, [ENCRYPTED_BACKUPS](ENCRYPTED_BACKUPS.md)). Without a password, it reports metadata only, with the `encrypted_backup_password_not_provided` blocker.
- **Manifest.db.** It is read through the existing frozen-snapshot inspector (private copy, integrity check, read-only connection, time limit, change detection). It requires the observed `Files(fileID, domain, relativePath, flags, file)` layout.
- **Every Files row.**
  - `fileID == SHA1(domain + "-" + relativePath)`.
  - The MBFile keyed archive decodes by following `$top` and UID references, never fixed indexes.
  - The archived `RelativePath` matches the row, and the file type in `Mode` matches `flags` (1 file, 2 directory, 4 symlink).
  - Each file's payload at `<id[:2]>/<id>` exists, is a regular file (not a symlink) and has the archived size.
  - Each mismatch type is a blocker.
- **Diagnostics (not blockers).** Payload files no manifest row references, files without a parent directory record, protection-class counts and `IsFullBackup`.
- **Filesystem change guard.** Before and after the read, a private bounded catalog compares the backup root, every root entry (including all four required files), all hexadecimal payload-shard directories and their immediate entries. It compares device/inode, mode, owner, link count, size, mtime and ctime; ctime detects normal same-size writes even when the previous mtime is restored. Additions, removals, replacements and permission changes are detected. Names/signatures remain private and are never exported. Directory-descriptor access refuses linked shards; nested payload directories are outside this reader's supported layout.
- **Limits.** Filesystem catalogs and orphan scans share the operation deadline; catalogs have a bounded entry count. No report is published after a detected change or exceeded limit.

## WhatsApp discovery and active account

All domains containing `whatsapp` are discovered internally. In 0.0.11, report counts aggregate them into fixed labels `app`, `group`, `business_app`, `business_group` and `other_whatsapp`; arbitrary domain strings are never exported. Only the exact regular-WhatsApp app/group domains supply regular `ChatStorage.sqlite` candidates, at the root or under `data/<account>/`, with its `-wal`/`-shm` sidecar sizes and sibling `.sqlite` companion counts. Reported names are limited to `Contacts.sqlite`, `ContactsV2.sqlite` and `LID.sqlite`. Other basenames stay private and contribute only to `unrecognized_companion_sqlite_files`; an unfamiliar name is not a reason to delete or ignore that store in later research. Each candidate's payload must have a SQLite header.

Known Business stores are counted separately in `excluded_chatstorage_candidates.business`; they cannot compete with or replace a regular store. An unfamiliar WhatsApp domain containing a matching store yields `unclassified_whatsapp_store_scope`, counts it privately and prevents selection. All apps still undergo the full manifest/payload checks, including excluded Business payloads. This scopes discovery to regular WhatsApp; it does not establish an active account or add Business migration support.

The active account follows one observed profile: the `active-account` key in the shared group preferences (`Library/Preferences/group.net.whatsapp.WhatsApp.shared.plist`), as used by the reviewed wamove PR 1. This is not yet verified for the exact build on the user's iPhone, and the report says so (`active_account_evidence_level`).

| State | Meaning |
| --- | --- |
| `preference_selects_account_store` | The preference names an account and that account's store exists |
| `preference_store_missing` / `preference_invalid` | Blocked; nothing selected |
| `ambiguous_without_preference` | Several stores and no preference; blocked, nothing chosen by size, date or path |
| `root_store_only_unconfirmed` / `single_account_store_unconfirmed` | Only one candidate exists; selected, but explicitly unconfirmed |
| `no_chatstorage_candidate` | Blocked |

A WAL sidecar on the selected store is reported (`selected_store_has_wal`). Any later copy of the store must include its committed WAL data.

## Privacy

Only allowlisted metadata is reported: product type, iOS version/build, backup and manifest versions, snapshot state, encryption flag, backup date and WhatsApp's bundle version from the manifest. Device names, serials, UDIDs, phone numbers, file paths, file IDs and the account directory name are never written to the report or printed. The chat database is not opened beyond its 16-byte header in this version.

## Consistency limits and report version

Backup inspection reports now use **`report_schema: 3`**. The domain keys are fixed labels rather than raw domains, and store records include `unrecognized_companion_sqlite_files`. Schema 3 adds `scope: regular_whatsapp`, edition-specific labels and excluded candidate counts. Consumers must not interpret the old combined candidate count as regular multi-account evidence.

`read_consistency_guard` is `filesystem_metadata_before_and_after`; `payload_content_digests_verified` is false. The filesystem catalog hashes metadata, not payload contents. This detects ordinary concurrent changes but is not an atomic snapshot, a tamper-proof checksum catalog, MBFile payload-digest verification, or a verified safety backup. Filesystem timestamp precision and actors able to manipulate metadata limit what it can prove. Stop Finder/device backup activity before inspecting a protected completed copy. `consistent` means these implemented structural checks passed; it never establishes restore readiness.

## Tests

52 generated-backup cases in `tests/test_backup_reader.py`, built by `tests/backup_fixture.py` in the observed MobileBackup2 layout with synthetic secrets planted in identifying fields. They cover:

- root-store and account-store backups, ambiguous stores, and missing, invalid or non-string preferences
- WAL reporting, encrypted and unfinished backups
- missing, resized and symlinked payloads
- file ID, MBFile, path, mode and flag mismatches
- orphans and missing directory records as diagnostics
- backups without WhatsApp
- unsafe directories, required files and plists, and an unexpected `Files` layout
- a backup changing during the read
- the MBFile decoder: reordered objects and bad UID graphs
- CLI exit codes and private permissions
- root/nested store reports with identifying unknown filenames and domain strings
- same-size writes, restored mtime, replacement/deletion/addition, permission changes and `Info.plist` changes after inspection; no completed report is published
- report paths inside the backup (including symlink aliases), linked payload shards, finite deadlines and bounded catalog size
- explicit report-schema and payload-digest limitations

Unchanged-backup cases assert the input remains untouched and no planted secret reaches reports; mutation-injection cases alter generated fixtures deliberately and assert refusal without report publication. The full suite has 202 passing tests. Deliberately breaking the file-ID, size, ambiguity, path and allowlist rules each fails the suite.

These are generated backups that follow documented and observed conventions. No real iPhone backup has been read yet, so the layout, the preference key and the companion-mode behaviour still need native L2 evidence.

## Next

1. With the user's approval, make a local backup of the user's iPhone and run this command on it. The phone is the user's everyday device, so only read-only steps are allowed: never a restore target.
2. Profile the selected `ChatStorage.sqlite` read-only (Core Data metadata, entities, how LID sessions are stored) without exporting content.
3. (Done in 0.0.25, generated backups only) The encrypted-backup codec: see [ENCRYPTED_BACKUPS](ENCRYPTED_BACKUPS.md).

For actual file-content preservation, use the separate [whole-capture catalog](BACKUP_CATALOG.md). Structural inspection still does not perform payload digest verification.
