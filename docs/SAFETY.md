# Safety and recovery design

Current commands cover diagnostics, source-only extraction/decryption, local inspection/planning, private source archives and scoped semantic evidence. See [HANDOFF](HANDOFF.md) for the current checkpoint. Device backup, iOS conversion, restore, rollback and deletion remain unimplemented. This document defines the required procedure for later migration work; important phones are not experimental restore targets.

## Current boundary

Doctor reads tool versions, ADB authorization and device metadata, accessible backup filenames, an existing iPhone trust session and WhatsApp app metadata. It never opens a WhatsApp database. It never initiates pairing, backup, restore, registration, app launch, encryption setting changes or Find My changes. It writes only its private local JSON report; Android tooling may create host keys/start its local daemon and Apple services may record ordinary diagnostic access. `--offline` avoids all phone queries.

Do not run the cloned repositories' scripts merely because they are present. No third-party EXE or APK has been executed. Real databases, media, credentials, backups and local reports are excluded from Git.

`pull` only reads an accessible full crypt15 file on the Android and writes a verified, private local copy. `decrypt` has no phone connection and modifies no input file. It writes a separate plaintext SQLite file only after authentication, bounds decompression and validates the result before promotion. Upstream wa-crypt-tools 0.1.0's decrypt function is not used because a synthetic regression reproduces its return of bytes after authentication failure. The adapter uses the reviewed header/key logic and verifies AES-GCM directly through PyCryptodome.

With a Google Account selected, pressing Back up may upload chats. Do not assume that a scheduling setting prevents a manual upload. A test account does not waive the local-only requirement. Inspect current options manually; if investigating offline setup, ensure both mobile data and Wi-Fi are off and stop before completing any operation whose cloud effects are unknown. Enabling Airplane mode alone may leave Wi-Fi enabled. Never send key screens or keys to the assistant.

## Before a migration experiment

Use consenting controlled WhatsApp accounts and a disposable/test iPhone with no irreplaceable data. Record exact app versions/builds, OS builds, host tools and hashes. Stop on unknown active account, unsupported schema/backup format, unresolved required identities, missing key or ambiguous device selection.

Protect the Android source before destination registration: create a fresh key-based backup manually, establish that its generation did not upload chats if strict local-only behavior is required, copy it stably, hash it, retain an independent encrypted source copy, authenticate decryption and count the actual rows. Retain original media where available. Do not root, downgrade, install modified APKs, uninstall WhatsApp or delete the source.

Registering the same number on the destination signs out the source. [WhatsApp documents this state change](https://faq.whatsapp.com/1197347060992858/). Do not trigger it until source copies and the pre-registration safety backup are verified. Never automate OTP entry or store registration secrets. New incoming messages during a snapshot/restore window require an explicit preservation plan; no blanket promise that all pending messages will be delivered is made.

## Backup roles

| Role | When | Allowed use |
| --- | --- | --- |
| Full safety snapshot | Before registration/state changes, with baseline device state recorded | Recovery only; never edited or used as conversion output |
| Source archive | Before Android logout | Retain encrypted original and independently verified hashes |
| Working baseline | Fresh after destination registration and native seed creation | Preserve one pristine copy; create independent editable working copies |
| Candidate | After conversion and all verification | Freeze exact approved bytes; separate from pristine baseline |
| Recovery working copy | On rollback | Restore from a new verified copy of safety; original remains untouched |

The safety backup contains the whole backup set, not just Manifest.db or ChatStorage.sqlite. Preserve metadata plists, all payload shards and relevant filesystem metadata. Encrypted backups also require the correct user-managed local backup password. Changing a manifest back cannot recover an overwritten payload. Do not promise that even a full device backup captures every cloud-synced item, eSIM/server state or post-snapshot message.

## Verify and freeze the safety snapshot

1. Confirm backup completion from status metadata and transport result. A folder's existence is not completion.
2. Inventory files and verify referenced payloads, sizes and readable metadata; open/decrypt representative payloads locally where appropriate. Independently verify the password if encrypted.
3. Create a SHA-256 catalog for every preserved file and metadata plist. Keep a copy of the catalog outside the backup, with its own checksum. Capture file counts, logical sizes, completion time and exact device/version binding without message contents.
4. Re-read the catalog against the safety copy. Document the backup's recovery test on a disposable device; until that is done, rollback is planned, not proven.
5. Freeze the completed snapshot using read-only permissions and macOS user-immutable flags after catalog creation. Keep the catalog outside to avoid modifying the snapshot. Explain that owner/root can undo these flags: they are an accidental-write guard, not tamper-proof storage.
   The current [catalog](BACKUP_CATALOG.md) also binds filesystem metadata. Applying protection can invalidate its signatures; retain the old evidence and create/independently verify a new catalog after approved protection. Do not alter an existing attempt merely to satisfy this planned step.
6. Keep another verified safety copy on separately protected local storage. FileVault or an encrypted APFS volume protects plaintext scratch data. Exclude the workspace from consumer sync folders and automated cloud uploads. On macOS, "Desktop & Documents Folders" iCloud sync uploads everything under `~/Documents` and `~/Desktop`; a 2026-10-20 check found this project there and it was moved to `~/Developer`.

Future code must reject identical/symlinked safety and working paths and shared-inode hardlinks. APFS copy-on-write clones are acceptable as independent logical files only after verification; they do not replace an independent recovery medium. Account for clone allocation growth and free space during rewriting.

## Storage budget

Let B be the measured full iPhone backup size, E the copied encrypted Android files, D the decrypted database and temporary database/index size, M copied media, and H operational headroom. A conservative first estimate is:

`required local free bytes >= 2B + E + 3D + M + H`

Use 3B if a full independent working baseline, editable copy and safety copy will coexist on the same volume. Add the external safety copy separately if on that volume. Encrypted manifest scratch, thumbnails and SQLite journaling can increase D/M. Measure real sizes and do not count APFS clone savings as guaranteed capacity. Doctor's default 5 GiB is only a research floor, not a migration-space estimate.

## Database and backup gates

Run full `PRAGMA integrity_check`, and `PRAGMA foreign_key_check` where declared foreign keys make it meaningful, on frozen input/scratch output. Absence of foreign-key errors does not validate Core Data links. Check entity IDs, PK allocation/counters and hierarchy, message→session/group-member/media links, reverse links, no zero/dangling relationships, last-message pointers/order, account-specific paths and unsupported-type reconciliation.

A coherent SQLite snapshot must include committed WAL data. Checkpoint only scratch copies, verify checkpoint completion, close handles and reopen. Never discard an unverified WAL/SHM file. Compare pre/post row counts and timestamp ranges with explained exclusions. Do not equate total inserted rows to all source history.

Validate Manifest.db integrity, Files payload existence, required directory records, keyed archive references, digest/size semantics, encryption/protection-class metadata, original target binding and all metadata plists. Reopen/decrypt the final backup independently. Stop on any unverified codec assumption.

## Restore approval and isolation

Implemented as `restore-candidate` in 0.0.28 ([RESTORE](RESTORE.md)). The everyday-iPhone decision in AGENTS.md replaces the disposable-device requirement below with the stated safeguards.


Only offer a restore on the approved disposable target after the exact transport strategy has been tested for the same version tuple. Show target identity locally, backup scope, iOS/app versions, candidate hash, expected reboot/setup behavior, safety-catalog status and rollback location. Require explicit confirmation of that concrete plan. Revalidate immediately before the operation; any modified input revokes the plan. No raw restore passthrough, default `--remove`, or silent system/settings flags.

Treat iOS 27 and supervision separately. [libimobiledevice issue 1746](https://github.com/libimobiledevice/libimobiledevice/issues/1746) is an unverified but material supervised-device data-loss report. The tool must not imply app-only restore safety based on manifest pruning alone.

Find My may block restore. [Apple's Mac guide](https://support.apple.com/guide/mac-help/mchla3c8ed03/mac) requires turning it off before restoring. If the verified test procedure needs that, provide manual Settings instructions at that future step. Keep it unchanged during diagnosis. Never request an Apple Account password inside this app. A disabled Find My state is not proof a restore is safe; Stolen Device Protection or managed-device restrictions may also affect the manual procedure. Re-enable protections manually after the verified operation.

## Failure and rollback

Before restore, failures leave the phone unchanged: retain source/safety, quarantine scratch/candidate output and regenerate from the pristine working baseline. Never repair by editing the sole original.

After a failed or incomplete restore, stop automatic retries. Keep the phone connected/powered while assessing its state; record sanitized transport errors and visible symptoms. A failure may occur after partial device changes. Do not repeatedly re-register WhatsApp, uninstall it, erase the phone or assume a second restore is harmless.

The future rollback flow verifies the safety catalog/password and the target binding, makes a separate recovery copy, presents the exact scope and asks for explicit restore confirmation. Restore through a previously validated recovery procedure, then verify the original app state and unrelated sentinel data. Rollback itself can require a reboot and may lose changes since the snapshot; it does not undo account-server registration changes. If the device cannot complete recovery, use Apple's supported recovery process with the user's safety backup. Never automatically erase or enter recovery mode.

## Acceptance and cleanup

Transport exit 0 means only the protocol completed. Accept a migration only after local WhatsApp launch, representative oldest/newest chats, incoming/outgoing direction, emoji/long text, stars, search, timestamps/order, current messaging, groups including removed members, reboot persistence and a second local backup agree with the report. Check unrelated device state too. Mark text-only placeholders and unsupported features explicitly. No iCloud upload/reinstall round trip qualifies under this project.

Keep safety/source copies until the user accepts the result and chooses retention. The later cleanup command must preview generated run-owned paths, reject broad/symlinked targets and require explicit confirmation for deletion. Use restrictive directories (0700) and files (0600), hidden key input and sanitized logs. APFS snapshots, SSD wear leveling and sync/backup copies make guaranteed secure erasure by overwriting impossible; encrypted workspace/key lifecycle and honest deletion reporting are the design. Python cannot promise complete in-memory zeroization of secrets. Do not market ordinary deletion as secure wiping.
