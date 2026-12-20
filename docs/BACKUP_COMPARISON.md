# Saved backup-catalog comparison (0.0.17)

`wamigrate backup catalog compare` compares the recorded contents of two completed catalog-v1 runs. It does not create/copy/protect a backup, reopen source backup files, waive remount identity checks, or establish recovery. This is a host-side prerequisite for later copy validation, not a verified safety-copy feature.

```sh
wamigrate backup catalog compare \
  work/backup-catalog-LEFT_RUN \
  work/backup-catalog-RIGHT_RUN \
  --work-dir work --json
```

Use real run paths from the private local inventory. Both need completed creation bindings. No native backup pair was compared during implementation: tests and the installed CLI used newly generated local trees only. The existing SSD capture, phone data and real WhatsApp references were not accessed or changed for this feature.

## What matching means

The command freezes and validates each private catalog, streams its entries in path order, and compares exact relative path sets, directory/file kinds, regular-file recorded lengths, SHA-256 and SHA-1. Missing/extra paths, changed file records and kind mismatches produce `saved_catalog_contents_differ`. Matching recorded contents produce `saved_catalog_contents_match`.

Metadata is accounted separately. Inode, filesystem device, permissions, owner, timestamps and directory size can change when a copy is made/protected. They are counted as file/directory metadata differences rather than used to force portable content equality. Recorded file length must still match. A metadata difference is neither ignored preservation evidence nor proof of successful protection; ACLs, xattrs, resource forks, independent storage and device recovery are not established.

The command rejects identical catalog files, identical recorded source identities or identical source paths as obvious non-copy inputs. These checks do not prove physical independence or a different failure domain. The source and catalog files can also be historical. Even a match after a source has changed is possible and deliberately tested; `source_bytes_revalidated` is always false.

## Validation and bounds

- Bindings must be bounded catalog-v1 creation objects with valid digest, source identity and counts. Input files must be owned, private and single-linked; symlinks at input file/run boundaries are refused.
- Both catalog hashes must match their bindings before SQLite inspection and again after comparison. Binding hash/filesystem signatures are rechecked; mutations stop publication.
- Shared frozen-copy SQLite inspection enforces integrity, input stability, excluded virtual/view shapes and SQL deadlines. Only the expected ordinary entries table/columns are accepted; views/triggers cannot substitute.
- Validate typed relative byte paths, strict ordering/uniqueness, directory parents, root identity, bounded numeric signatures, regular-file/directory modes, link counts and fixed-length digest blobs. Reconcile all recorded file/directory/byte counts with each binding.
- Catalog size: at most 512 MiB each. Entries: existing catalog budget of 2,000,000 each. Default whole-comparison time: 120 seconds; `--timeout-seconds` is explicit and finite. Input hashing and merge loops share that deadline. A larger native pair has not been benchmarked.
- Output must be outside both recorded source trees and input catalog runs. Publication uses a new private run and exclusive 0600 files; inputs are not modified. Invalid inputs publish no completed receipt; generated comparison artifacts from tests are retained locally.

## Reports, privacy and exit status

The new private run contains `comparison-report.json` and `provenance.private.json`. Provenance binds input run locations and catalog/binding SHA-256 values; those stay private. Aggregate output includes recorded counts, matching/changed files, matching directories, kind mismatches, one-sided paths and metadata-difference counts. It contains no source paths, per-file hashes, identities, messages or arbitrary saved entry values. CLI JSON also includes its new private output-run path, as other local commands do.

Exit 0: saved catalog contents match. Exit 1: recorded contents differ, or invalid/changed inputs were refused (invalid input produces a sanitized error instead of a completed comparison report). Exit 2: invalid CLI invocation. A valid difference receipt is preserved for review.

These flags always remain false: `source_bytes_revalidated`, `copy_protection_verified`, `independent_failure_domain_verified`, `full_backup_verified`, `recovery_verified`, `ready_for_restore`. `source_metadata_match_required` is also false because metadata differences are measured separately. No automatic conversion/restore approval exists.

## Executed evidence

Full suite: **467 passed**, including 35 new comparison cases over the 432-test parent branch. Tests cover metadata drift, matching/differing sets and bytes, stale/missing sources without false freshness, aliases/hardlinks, output nesting, catalog tampering, malformed bindings/paths/signatures/digests/schema, mutation during comparison, bounds/timeouts, empty trees and CLI privacy/exit codes.

The installed CLI 0.0.17 created catalogs for three new generated trees, then compared a matching pair and a differing pair. Exit codes were 0 and 1, private reports were 0600, generated source hashes/mtimes/modes stayed unchanged, and all safety-authority flags stayed false. Exact local artifacts are in ignored inventory. No native-copy/SSD/device evidence added.

## Copy-safety workflow still to prove

A future protected copy needs its own actual preservation/capture plan, measured storage, independent protection and failure-domain evidence. Re-read actual source/copy with appropriate current verification, establish their own catalogs, compare recorded contents, retain source/protection histories and test recovery separately. Two sequential reads are not an atomic snapshot. Do not hardlink safety and working copies or alter an old catalog to accommodate metadata changes.

The current original-volume verifier remains strict. Its remount-device-number limitation, `IsFullBackup=false`, SQLite Size differences and protection/recovery gates remain unresolved. This comparator is not a remount bypass. See [BACKUP_CATALOG](BACKUP_CATALOG.md), [SAFETY](SAFETY.md), [HANDOFF](HANDOFF.md).


The separate [remount audit](BACKUP_REMOUNT.md), introduced in 0.0.18, can now explicitly read actual current contents under its narrow original-path/inode/other-metadata gates. This does not change this comparator's saved-only authority or establish stable volume identity/protected copies/recovery.
