# Whole-capture checksum catalog

Implemented in 0.0.11. These commands read a completed local capture; they never contact a phone, restore, delete or write into the source. They complement [backup inspection](BACKUP_READER.md). A matching catalog is preservation evidence, not recovery or full-backup certification.

```sh
# Use the whole capture parent, including data, retention and journal:
wamigrate backup catalog create /PATH/TO/FINALIZED-CAPTURE --work-dir work
# Independently read every source file again using the returned private run:
wamigrate backup catalog verify /PATH/TO/FINALIZED-CAPTURE work/backup-catalog-REPLACE_WITH_RUN_ID
```

Stop capture/Finder backup activity first. Keep the SSD mounted and the Mac awake until both passes end. The research worker uses caffeinate; the public catalog commands do not manage sleep themselves. A pass over a large external HFS+ tree can take much longer than reading a few large files. No completion percentage or time guarantee is inferred from file count.

## What is preserved and checked

Every regular file gets streaming SHA-256 and SHA-1 hashes; SHA-1 is available for a separate comparison with observed MBFile digests, not as the preservation hash. All directories and files are bound to relative paths and device/inode, mode, owner, link count, size, mtime and ctime. Directory-descriptor reads refuse symlinks, multiply-linked files, special files, other owners and filesystem crossings. Changes during a file read or directory traversal stop publication. Entry and time limits bound traversal.

The private run is outside the source. It contains `catalog.sqlite` (0600), a source/catalog binding, aggregate creation report, and a uniquely named report for each successful verification. Paths and per-file hashes stay private. An incomplete pass retains its partial catalog without a completed binding. Nothing is deleted after failure. Retry creates a new run; there is no resume or repair command.

Verification checks the saved catalog hash, inspects a frozen SQLite copy, independently reads every source file, compares signatures/hashes, reconciles entry totals and rechecks the catalog hash. Additional, removed or changed entries fail verification. The source root's inode/device binding prevents accidentally verifying another attempt. It is intentionally not a portable-copy verifier: another copy needs its own catalog and an explicit comparison of content and metadata.

## Limits and safety gate

Two sequential matching reads are not an atomic filesystem snapshot, a tamper-proof ledger or a proof that the phone supplied everything. The catalog does not capture ACLs, extended attributes, resource forks or every filesystem property. A process able to change the source and private evidence can defeat local checks. The backup's own expected digests, SQLite coherence, app/account selection, encryption codecs and missing device/server state are separate questions.

`full_backup_verified`, `recovery_verified` (in verification reports) and `ready_for_restore` stay false. Exit 0 from creation means only `created_requires_independent_reread`; verification success means `source_bytes_and_metadata_match`.

Do not change an existing capture's permissions/flags to bypass a gate. On the current ownership-disabled HFS+ SSD, mode bits alone do not protect a safety copy. Separate protection/independent-copy work remains required. Changing permissions/flags or relocating files may invalidate metadata bindings; after an explicitly approved protection step, retain earlier evidence and establish a new catalog over the protected copy. Never edit an old catalog to make it pass.

The native first and second passes must be recorded separately. A running creation pass is not a verified catalog. Worker/version and private locations are in the ignored local handoff; aggregate progress alone is not completion.


## Remount limitation observed 2026-10-19

The first native creation and independent reread both completed: 134,430 files / 1,573 directories / 136,850,567,056 bytes. The SSD's OS device number later changed on reconnection. Current catalog verification binds that transient number, so it can refuse the original volume after remount even when file bytes are identical. Preserve the old binding/result; do not change it or claim a new full-tree pass. A selected reference file can independently be compared by its saved content hash for read-only research, with the metadata difference disclosed. This does not restore full-tree safety readiness. A stable-volume identity and remount policy remains planned.


## Portable saved-content comparison

Version 0.0.17 adds `backup catalog compare LEFT_RUN RIGHT_RUN`: exact recorded paths/kinds/file lengths/digests, separate metadata differences, immutable inputs and private receipts. [BACKUP_COMPARISON](BACKUP_COMPARISON.md) defines validation and limits. This is saved-catalog evidence only: no current backup read, protection, independent storage or recovery claim; no remount-binding relaxation. Native source/copy comparison is not yet executed.


## Separate remount audit, not rebinding

Version 0.0.18 adds [BACKUP_REMOUNT](BACKUP_REMOUNT.md): re-read the original capture after an OS device-number change while requiring the original path/inode, all other saved metadata and all contents. Preserve legacy evidence and strict verify; publish only a separate receipt, with stable identity/full-backup/protection/recovery false. Native engine aaab146 completed this separate audit successfully in 2,154 seconds: all 134,430 files / 1,573 directories / 136,850,567,056 bytes match. Historical binding/catalog unchanged, legacy verifier/stable identity/full safety/recovery still unverified. Worker ended; do not repeat it for status.
