# Experimental source-only commands

Current incremental research (0.0.19): [inspect-incremental](ANDROID_INCREMENTALS.md)
authenticates local crypt15 ZIP payloads and inventories bounded member data, with
one hidden key prompt for the batch. It never extracts/applies deltas or verifies
test-message presence. `pull` remains full-file-only and `decrypt` remains a strict
standalone SQLite operation; do not silently route incrementals through either.

Version 0.0.2 adds `pull` and `decrypt`. These are our own extraction, authentication, staging and reporting layers. iOS conversion, device backup/restore and merging are not available. Real test-phone crypt15 extraction/decryption passed on 2026-10-17 for Android 16 and WhatsApp 2.26.40.76; 50 tests separately verify synthetic behavior.

## Device preparation

Use a controlled test account. Doctor observed an authorized realme test phone on Android 16 and regular WhatsApp 2.26.40.76. Initial accessible backup filenames were crypt14; the user reported a selected Google Account and end-to-end encrypted backup off.

Do not press Back up while a selected Google Account could receive chats. The current selector reportedly offers accounts without a None option. For this controlled experiment, the user kept Airplane mode on and Wi-Fi off, completed exported-key encryption setup offline, and tapped Back up once while still offline. WhatsApp then waited for Google/internet. A subsequent metadata-only discovery found a new full crypt15 file in an account-specific directory under the accessible package root. Our CLI copied its 119,655 encrypted bytes and verified stable source metadata and matching remote/local SHA-256. Authentication and SQLite validation remain pending; file visibility alone does not prove backup completeness.

This observation applies only to that test build and user-reported offline state. It does not establish offline setup support on other builds or prevent a queued Google upload after reconnection. Keep the phone offline until the pending cloud operation and future backup policy have been resolved manually. Do not enable internet to dismiss the waiting state. No iPhone operation occurred.

The user subsequently ran the hidden-prompt decrypt command locally. The report confirms AES-GCM verification, SQLite integrity `ok`, zero declared foreign-key violations, 297 tables, 121 raw message rows, 48 chat rows and 19 media rows. Source/output hashes were independently rechecked afterward; private output/report permissions are 0600 and the run directory is 0700. Media-row counts do not prove attachment files were extracted. The test key was disclosed in this conversation for user-requested transcription; it is not included in project files, reports, fixtures or Git. The engine does not persist it. Future production keys must remain outside chat/screenshots.

A full crypt15 backup must be created after the exported key is chosen, and that key must match the file. Password/passkey protection is not a raw-key substitute. Never send keys or key screenshots through chat. Keep Android registration unchanged and do not register the number on an iPhone.

## Discovery and extraction

```sh
source .venv/bin/activate
wamigrate pull --list
```

Discovery lists recognized full msgstore crypt14/15 backups under the accessible scoped package root with size and modification time. Incremental files are excluded. It does not open chat contents or copy files. Multiple Android devices require `--android-serial`; unauthorized targets fail. Alternate storage volumes and work profiles may require explicit investigation; a missing candidate is not proof that no backup exists.

When a fresh full crypt15 file has been prepared locally:

```sh
wamigrate pull --source /sdcard/Android/media/com.whatsapp/WhatsApp/Databases/msgstore.db.crypt15
```

Use an actually discovered path; the example is not assumed on every device. An explicit path may also be under verified `/storage/.../Android/media/com.whatsapp/` storage. Private app paths, path traversal, incremental files and crypt14 extraction are rejected.

The command captures source versions, checks size/modification time around hashing/copying, compares remote SHA-256 before and after with the local copy, and never promotes a changing or mismatched file. Failure to obtain a remote hash is a blocker. The current encrypted-input limit is 4 GiB. A timeout or disconnect preserves phone data and removes run-owned staging. There is no automatic backup-generation command.

Successful output is a fresh `work/pull-<random-id>/msgstore.db.crypt15`, permissions 0400, plus an aggregate 0600 report, inside a 0700 run. The local copy is an accidental-write guard, not tamper-proof storage or an independent recovery medium. The phone's source file is unchanged. `--work-dir` selects another private local volume; no cloud-synced directory should be used.

## Local authenticated decryption

```sh
wamigrate decrypt work/pull-REPLACE_WITH_RUN_ID/msgstore.db.crypt15
```

Replace the run placeholder with the path printed by pull. The command prompts for the exported hexadecimal key with echo disabled. There is no raw key/password command-line flag and no key environment variable. It does not contact a phone or network service.

For a user-managed local key file, use `--key-file /private/local/key.txt`. It must be an owned regular file, permissions 0600 or 0400, not a symlink/hardlink, and contain only a formatted 64-character hexadecimal key. The engine never creates or persists that key file; managing and deleting it is the user's responsibility. Prefer the hidden prompt. Python cannot promise full in-memory zeroization.

The default limits are 4 GiB encrypted input and 2 GiB plaintext output; `--max-input-gib` and `--max-output-gib` set finite positive bounds. Free space must cover the configured plaintext limit plus 64 MiB headroom. Decompression is incremental and bounded. Unknown archive/backup layouts fail; force/ignore-authentication modes are unavailable.

The adapter uses wa-crypt-tools for reviewed header parsing and key derivation, and PyCryptodome for streaming AES-GCM. In the installed 0.1.0 release, the upstream `Database15.decrypt` logs a bad tag but returns bytes; our engine never calls it. A first pass authenticates the entire ciphertext while discarding plaintext. Only then is a 0600 temporary plaintext file created; the second pass authenticates again, followed by bounded decompression, SQLite magic/integrity/foreign-key checks and a no-overwrite promotion. Key-bearing upstream logs are suppressed within the synchronous adapter and exceptions are sanitized.

The result is a new `work/decrypt-<random-id>/msgstore.db` containing sensitive plaintext. Input files are never edited, and no existing output is overwritten. On authentication, size, space, decompression or validation failure, no successful output/report is produced. Run-owned temporary files are removed. Ordinary file deletion is not guaranteed secure erasure on APFS/SSD.

## Reporting and limits

Each successful run stores a private `migration-report.json`. Decryption reports source/output SHA-256, sizes, crypto package version, authentication/layout result, SQLite integrity, raw message/chat/media-row counts and aggregate timestamp range where available. It includes no bodies, names, JIDs, phone numbers, raw serials or keys. `--json` prints a content-free result and local output path. All reports retain `ready_for_restore: false`.

Counts are preliminary base-table counts, not a normalized archive or proof that all message types/groups/media can migrate. The first parser requires actual `message`, `chat` and `jid` base tables. Unsupported schemas or declared foreign-key violations block promotion and need separate investigation. The full identity/group normalization milestone remains unimplemented.

CLI exit codes: 0 verified success (or discovery completed); 1 sanitized validation/prerequisite failure; 2 operational/unexpected failure with no raw details; 130 user cancellation. Never treat synthetic tests or source-only success as iPhone migration certification.
