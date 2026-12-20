# Backup builder (0.0.27)

Stage 2 of the transfer plan: get the WhatsApp store out of a backup, and put a converted one back in as a **small WhatsApp-only candidate backup**. Nothing here writes into the source backup, contacts a phone or restores anything.

```sh
wamigrate backup extract-store BACKUP_DIR                       # private, hash-bound copy of the selected store
wamigrate convert-text ARCHIVE work/store-extract-ID/ChatStorage.sqlite --observations … --profile …
wamigrate backup build-candidate BACKUP_DIR work/store-extract-ID work/convert-ID
```

## extract-store

1. Runs the normal read-only `backup inspect` and uses **exactly the store it selected** (root store, or the preference-selected account store). The only tolerated source blocker is the known `payload_size_mismatch` metadata issue. Ambiguity, missing stores and every other blocker refuse.
2. Encrypted backups are refused for now (the reader can decrypt them; the builder does not yet).
3. Copies the payload into `work/store-extract-<id>/ChatStorage.sqlite` (0400), runs a SQLite integrity check, and checks the backup's four metadata files are unchanged.
4. Writes `binding.private.json`: backup path, metadata hashes, domain, path, file ID, recorded and actual size, store SHA-256. The report holds counts only.

## build-candidate

Before building, it checks:
- the extraction belongs to this backup, and the backup's metadata is unchanged since extraction;
- the conversion's `baseline_sha256` equals the extracted store's hash, so the candidate was made from **this** store;
- the converted file still matches its conversion report;
- the backup still selects the same store.

It then writes `work/backup-candidate-<id>/backup/<same folder name>/`:

| Part | Content |
| --- | --- |
| `Info.plist`, `Manifest.plist`, `Status.plist` | Byte-identical copies of the source |
| `Manifest.db` | Same schema DDL and `Properties`. `Files` holds only the store's domain-root and parent directory records (verbatim), the store record with **Size set to the new length** (and Digest updated if present), and, by default, **empty `-wal` and `-shm` records** |
| Payloads | The converted store, plus two zero-length sidecars |

The empty sidecars are a deliberate mitigation. On the phone, WhatsApp's database usually has a live WAL. Restoring a new main file next to an old WAL could make SQLite replay unrelated frames. Restoring empty sidecars should overwrite it. This is **unverified on a device**. A source backup that already contains store sidecars is refused rather than guessed, and `--no-empty-sidecars` leaves them out.

**Independent check:** the normal reader must rate the candidate `consistent` and select the same store, and the payload must carry the converted bytes with a matching manifest record. The source backup's metadata is rechecked at the end.

## Native dry run: 2026-10-20 (no phone action)

Run on the real completed capture on the SSD:
- **extract-store:** 31 s. Root regular store selected (`root_store_only_unconfirmed`), integrity ok, store byte-identical to the earlier reference copy. Its manifest Size was stale (one of the 421 known discrepancies); the candidate records the real size.
- **convert-text,** using the private self-chat map: 3 texts added, and all 14,052 existing messages verified unchanged.
- **build-candidate:** 16 s. **3 files, 25.5 MB**, inspection `consistent`, source metadata byte-identical.

This is the first complete candidate. It was built against the **companion** store, so it is not meant to be restored. The real Stage 3 candidate must come from a fresh backup taken after the test account is registered as the main device.

## Tests

11 cases in `tests/test_backup_builder.py` cover:
- the end-to-end pipeline on generated backups: only the store's domain is present, plists are identical, Size is rewritten, sidecars are empty, and the reader selects the same store;
- no sidecars;
- a conversion made from another store;
- a changed backup and a tampered candidate;
- an extraction from another backup;
- encrypted and ambiguous sources;
- existing sidecars;
- private extraction files;
- the record rewrite (Size, RelativePath, Digest);
- a candidate that fails inspection;
- the CLI.

Deliberately breaking the binding, Size rewrite, backup-changed, sidecar, inspection and same-backup checks each fails the suite.

## What is still unknown (Stage 3 answers it)

- Whether a WhatsApp-only backup restores only those files and leaves the rest of the phone alone. That is expected without `--remove` or `--system`, but not yet proven on iOS 26.
- Whether iOS accepts a backup whose manifest lists only one domain.
- Whether WhatsApp shows the prepended history, and whether the unverified field choices are accepted.
