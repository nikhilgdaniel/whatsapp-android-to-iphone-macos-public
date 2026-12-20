# Repository audit

**2026-12-20 guidance update:** WhatsApp's current
[Android-to-iPhone article](https://faq.whatsapp.com/686469079565350/) now describes
an in-app transfer as well as the setup-only Move to iOS option. Statements in the
October audit about an official Move-to-iOS-only route are historical. Use the
[current public guide](MOVE_TO_IOS.md), distinguish account verification from the
two-step credential, and do not extrapolate experimental Mac compatibility.


Audit date: 2026-10-17. This is a source and history review, not a completed migration. Original audit sections describe Phase 0; later source extraction, archive and text observations are recorded in [RESEARCH_LOG](RESEARCH_LOG.md). Use [HANDOFF](HANDOFF.md) for current status and [ROADMAP](ROADMAP.md) for the remaining plan.

## Decision

Proceed with a Python CLI research engine. Use ADB to discover and later copy an accessible, fresh crypt15 backup; use an audited wa-crypt-tools adapter for local authenticated decryption; normalize identities and history; write only to a copy of a database produced by the destination WhatsApp build. Use pymobiledevice3 as the proposed Python transport and libimobiledevice as an independent reference and diagnostic tool. Do not ship a restore path until a disposable-device experiment proves it meets the no-reset and no-cloud requirements.

No reviewed project establishes a generally reliable migration for every Android 15/16 → iPhone 17 Pro → iOS 26/27/current WhatsApp combination. There is credible implementation material and author-reported success, but no independent device validation in this session. No migration support is advertised yet.

## Evidence and method

All ten requested repositories and kwvg/watoi were cloned with full history. README files, relevant code, SQL, tests, licenses, recent commits and a bounded issue/PR sample were inspected. No upstream install, extraction, conversion or restore script was executed. Public EXE/APK files were not executed. Counts below are reachable commits at the recorded HEAD, not a maintenance guarantee. Last commit dates describe the default branch; GitHub pushed_at can include other branches.

Full SHA and metadata: [repositories.json](../research/evidence/repositories.json). Selected issue bodies: [critical-issues.json](../research/evidence/critical-issues.json). The inspected open wamove PR and diff: [wamove-pr1.json](../research/evidence/wamove-pr1.json). At the original Phase 0 audit, no real phone databases or backups had been obtained; later authorized local Android work is recorded in the milestone reports.

## Repository inventory

| Repository | HEAD | Last default-branch commit | Commits | Assessment |
| --- | --- | --- | --- | --- |
| [residentsummer/watoi](https://github.com/residentsummer/watoi/tree/4ede6ffdc165c986b4a3d763d114f988519da2e7) | `4ede6ffdc165` | 2022-01-03 | 48 | Dormant legacy importer; experimental reference |
| [ElDavoo/wa-crypt-tools](https://github.com/ElDavoo/wa-crypt-tools/tree/b16a805a394b8e243334f286dcf30f262e60db4f) | `b16a805a394b` | 2026-10-06 | 466 | Actively maintained crypto library; preferred adapter candidate |
| [Jalquin/whatsapp-android-ios-migration-notes](https://github.com/Jalquin/whatsapp-android-ios-migration-notes/tree/2065b5ee309f91aab7490c180dfeb53dfa5051a2) | `2065b5ee309f` | 2026-08-23 | 1 | One-commit research notes; useful hypotheses |
| [MdShahnawazSheikh/whatsapp-android-to-iphone-no-reset](https://github.com/MdShahnawazSheikh/whatsapp-android-to-iphone-no-reset/tree/571f8c756e442f5cfdc102467f08acc1f6d787d9) | `571f8c756e44` | 2026-10-15 | 1 | One-commit recipe; device success claimed, independently unverified |
| [thegkops/whatsapp-android-to-iphone](https://github.com/thegkops/whatsapp-android-to-iphone/tree/f08ae4385b71922b6d444b5a906678552b5d826d) | `f08ae4385b71` | 2026-06-01 | 2 | Two-commit prototype; reject generated schema/backup writer |
| [Inzyz/whatsapp-android-to-iphone](https://github.com/Inzyz/whatsapp-android-to-iphone/tree/45ccf8a4aa600420be81bd34bef9f83c5b170ce3) | `45ccf8a4aa60` | 2026-10-01 | 1 | One-commit experimental writer; explicitly no real-device restore test |
| [MobitrixTechnology/Mobitrix-WhatsAppTrans](https://github.com/MobitrixTechnology/Mobitrix-WhatsAppTrans/tree/9bf8968b152dce7e3a78651d7bcfab2d9c641fa8) | `9bf8968b152d` | 2022-04-01 | 12 | Archived legacy parser/exporter; unsuitable engine |
| [alicin/wamove](https://github.com/alicin/wamove/tree/989b268cbfa2e0bc3285a45161eb23dde55ecaeb) | `989b268cbfa2` | 2026-09-29 | 5 | Five-commit recent prototype; useful design with concrete correctness gaps |
| [libimobiledevice/libimobiledevice](https://github.com/libimobiledevice/libimobiledevice/tree/fa0f79190142bc309307967c058f89c1b36eb6b8) | `fa0f79190142` | 2026-06-10 | 1899 | Maintained protocol infrastructure; restore behavior needs device testing |
| [doronz88/pymobiledevice3](https://github.com/doronz88/pymobiledevice3/tree/d1e971b6fbf84a35c7af8195e4d801f3689658c6) | `d1e971b6fbf8` | 2026-10-16 | 3898 | Actively maintained protocol infrastructure; proposed Python transport |
| [kwvg/watoi](https://github.com/kwvg/watoi/tree/2b63dd3dc192b763a5a374af0eabf2915803eff0) | `2b63dd3dc192` | 2021-08-21 | 44 | Dormant fork actually pinned by newer recipe |

## Code findings by project

### 1. residentsummer/watoi

[Importer implementation](https://github.com/residentsummer/watoi/blob/4ede6ffdc165c986b4a3d763d114f988519da2e7/watoi/main.m) loads an NSManagedObjectModel from a supplied `.momd`, opens an existing iOS store with NSPersistentStoreCoordinator, fetches existing sessions/members and inserts managed objects. Core Data allocates entity storage; this is stronger than inventing SQL tables. However, application semantics are still hard-coded: field names, legacy message queries, type values, sender assumptions and message statuses. It guesses the account owner from frequent group membership, makes media placeholders and materializes messages per chat in memory.

The default HEAD requires `chat_view.hidden` and `legacy_available_messages_view`; modern schemas cannot be presumed to contain them. [Issue 57](https://github.com/residentsummer/watoi/issues/57) reports that exact missing-view failure. The backup helper uses a fixed root file ID and edits the archived Size field rather than a general manifest implementation. Last default-branch change is 2022; not GitHub-archived, but dormant. Use for Core Data experiments and mapping history, not as a current turnkey engine.

### 2. ElDavoo/wa-crypt-tools

[Key15](https://github.com/ElDavoo/wa-crypt-tools/blob/b16a805a394b8e243334f286dcf30f262e60db4f/src/wa_crypt_tools/lib/key/key15.py) handles a 32-byte root key and derives a backup encryption key; [Database15](https://github.com/ElDavoo/wa-crypt-tools/blob/b16a805a394b8e243334f286dcf30f262e60db4f/src/wa_crypt_tools/lib/db/db15.py) performs AES-GCM authentication. Tests include wrong-key/failure and current-format cases. This is the preferred decryption candidate; do not reimplement the cipher based on guessed offsets.

Important packaging difference: audited source declares 0.2.0 and protobuf 7.x; PyPI installed 0.1.0 with protobuf 5.27.5 in this environment. Imports pass, but this does not prove support for the actual current backup. Version and format negotiation remain Milestone 1 work. Source logging/repr paths can expose key material, including a debug root-key message and invalid-key exceptions. The future adapter must suppress upstream logs, sanitize exceptions and keep keys out of argv, environment and reports. A password/passkey is not interchangeable with the exported root key.

### 3. Jalquin notes

[The repository](https://github.com/Jalquin/whatsapp-android-ios-migration-notes) contains a single long README and no executable implementation or test harness. It discusses PN/LID reconciliation, companion stores, group ordering, encrypted MBFile metadata, preserving App Group parent entries and a partial MobileBackup2 restore. It reports iOS 26.x observations, Find My error 211, reboot-dependent activation and Setup Assistant appearing after restore. These are useful investigation leads; they are author observations, not independently established protocol guarantees.

It has one commit and no declared license. Do not copy its prose or example code into a distributed engine without resolving permission. Its commercial-tool explanation is a hypothesis, not evidence of every vendor’s implementation.

### 4. MdShahnawazSheikh/no-reset

The [shim](https://github.com/MdShahnawazSheikh/whatsapp-android-to-iphone-no-reset/blob/571f8c756e442f5cfdc102467f08acc1f6d787d9/scripts/shim.sql) reconstructs legacy tables from normalized Android tables, resolves mapped LIDs and excludes unresolved LID chats. It maps polls/events to text and imports stickers separately. [Build script](https://github.com/MdShahnawazSheikh/whatsapp-android-to-iphone-no-reset/blob/571f8c756e442f5cfdc102467f08acc1f6d787d9/scripts/05-build-watoi.sh) pins **kwvg/watoi at 2b63dd3**, not residentsummer HEAD. That distinction matters: kwvg queries `messages` and unfiltered `chat_view`; residentsummer HEAD queries a legacy view and hidden column absent from this shim. The included null-safety patch does not modernize the entire importer.

The pipeline uses a fixed root ChatStorage ID, unencrypted backups, fixed numeric post-processing, and updates Size through `$objects[1]`. Some last-message fixes affect rows beyond newly allocated sessions. It deletes sidecars without an explicit checked checkpoint. The restore script has no interactive confirmation or measured rollback validation. It claims OPPO Android 15 → iPhone 17/iOS 27.0.1/WhatsApp 26.40.77 with 524,105 messages. One commit, no issue history or independent reproducible device evidence: a recipe to study, not a compatibility certification.

### 5. thegkops

[Converter](https://github.com/thegkops/whatsapp-android-to-iphone/blob/f08ae4385b71922b6d444b5a906678552b5d826d/src/convert.py) creates a small invented Core Data-like schema and entity IDs, leaves real model metadata unestablished, and strips JID domains. Reject it as a destination database writer. [Backup writer](https://github.com/thegkops/whatsapp-android-to-iphone/blob/f08ae4385b71922b6d444b5a906678552b5d826d/src/iphone.py) assumes an AppDomain path, manufactures MBFile archives with dictionary-shaped UID references, overwrites payloads in the chosen backup and preserves only Manifest.db. Restoring that manifest alone cannot recover overwritten payloads. Backup selection can pick an unrelated recent backup.

The password fallback invokes a `--password` option that is absent from the installed wadecrypt help; do not promise offline password decryption. A two-commit repository with broad README claims and no observed device validation is insufficient. Its orchestration is research material only. Do not execute its installation/extraction workflow on the phones.

### 6. Inzyz

[Writer](https://github.com/Inzyz/whatsapp-android-to-iphone/blob/45ccf8a4aa600420be81bd34bef9f83c5b170ce3/wa2ios/ios/chatstorage.py) works against an existing store, introspects columns, advances Z_PRIMARYKEY counters and reconciles ordering/last-message links. Its Android reader has a modern normalized-table parser and explicit LID mappings. Backup cloning and metadata handling are more careful than thegkops.

The README explicitly says synthetic end-to-end tests were performed but **no restore to a real iPhone**. The clone contains no committed tests directory to reproduce that claim. The SQL writer still samples common values and falls back to fixed flags/statuses, silently omits absent columns, assumes a root ChatStorage path and gives newly discovered historical members active/non-admin defaults. It supports unencrypted backups and expects a manual restore. Useful adapter/verifier design reference; no validated device support or safe merge certification.

### 7. MobitrixTechnology

[Android parser](https://github.com/MobitrixTechnology/Mobitrix-WhatsAppTrans/blob/9bf8968b152dce7e3a78651d7bcfab2d9c641fa8/src/androidpareser.cpp) reads database rows and writes per-chat text files; the exposed modern query even reads `key_remote_jid` without selecting it. [iOS parser](https://github.com/MobitrixTechnology/Mobitrix-WhatsAppTrans/blob/9bf8968b152dce7e3a78651d7bcfab2d9c641fa8/src/twaios2android.cpp) reads ZWA tables and exports history. The repository includes Windows executables, an old developer APK and references to unavailable headers/build components. It does not expose a complete modern Android-to-iOS ChatStorage writer plus MobileBackup2 restore engine.

It is archived, last updated in 2022, and has no declared license. [Issue 2](https://github.com/MobitrixTechnology/Mobitrix-WhatsAppTrans/issues/2) reports the APK is obsolete. Do not install it or port its extraction scheme. The code demonstrates database parsing in a vendor-associated public project; it does **not** prove that current paid products use the exact proposed pipeline or lack other proprietary mechanisms.

### 8. alicin/wamove

[Writer](https://github.com/alicin/wamove/blob/989b268cbfa2e0bc3285a45161eb23dde55ecaeb/src/wamove/ios/chatstorage.py) uses an existing database, reads entities/counters, samples native values, handles groups and PN/LID aliases, and links media/thumbnails. It does not simply clone a WhatsApp row verbatim: inserts are assembled with sampled values and numeric defaults. [Backup implementation](https://github.com/alicin/wamove/blob/989b268cbfa2e0bc3285a45161eb23dde55ecaeb/src/wamove/ios/backup.py) decodes keyed archives, unwraps keybags, encrypts payloads/Manifest.db and retains parent entries. It hard-codes the shared domain/root DB. [Transport](https://github.com/alicin/wamove/blob/989b268cbfa2e0bc3285a45161eb23dde55ecaeb/src/wamove/ios/device.py) uses pymobiledevice3 and requests system/settings/reboot restore options. Synthetic tests are present.

Two concrete problems are addressed by [open PR 1](https://github.com/alicin/wamove/pull/1): active stores under `data/<account>/` may coexist with an inactive root store; empty tables cause `_required` to fill nullable integer relationships with zero. The inspected diff selects the active account from shared preferences and avoids empty-table inference. Its device-success statement remains author-reported, and group membership/display problems are explicitly unresolved. Five commits in one recent publication burst do not establish ongoing maintenance. Best recent design reference, with these fixes required before any experiment.

### 9. libimobiledevice

[idevicebackup2](https://github.com/libimobiledevice/libimobiledevice/blob/fa0f79190142bc309307967c058f89c1b36eb6b8/tools/idevicebackup2.c) implements real MobileBackup2 backup/restore messaging and exposes system/settings/reboot/remove options. These are device-wide restore semantics, not a transactional WhatsApp-only write API. The library is maintained protocol infrastructure; the reviewed branch has substantial history and backup issues remain active. The installed Homebrew release is 1.4.0.

[Issue 1746](https://github.com/libimobiledevice/libimobiledevice/issues/1746) reports iOS 27 restore data loss in a supervised-device context. This is an unresolved user report, not a general proof that all iOS 27 restores erase devices. It blocks inferring safety from an older recipe. Also, `idevicepair validate` calls a handshake helper that can pair when no record exists; doctor must not invoke it. `ideviceinfo --simple` avoids automatic pairing, but cannot replace validated trusted-session checks.

### 10. pymobiledevice3

[Mobilebackup2Service](https://github.com/doronz88/pymobiledevice3/blob/d1e971b6fbf84a35c7af8195e4d801f3689658c6/pymobiledevice3/services/mobilebackup2.py) exposes backup and restore, including `system`, `settings`, `reboot`, `copy`, `remove` and `skip_apps`. Its options are mapped into actual device protocol fields. The implementation is actively changing, so exact version pinning and integration tests are essential.

Prefer its async Python API behind a small transport interface for structured errors/progress and secret handling; retain libimobiledevice for comparison. Do not embed its generic CLI as our security boundary. Connection helpers default to automatic pairing; doctor explicitly uses `autopair=False`, USB-only selection, existing-pair validation and bounded subprocess isolation. No developer mode or remote tunnel is assumed necessary for local lockdownd/MobileBackup2. Installed 11.33.1 is import-tested; its full backup/restore behavior has not been device-tested here.

## Reference article audit

[The July 8, 2026 write-up](https://n4ze3m.com/blog/recovering-whatsapp-chat-history-android-to-iphone-with-open-source-tools) reports POCO Android 16 to iPhone 17, 325,647 source messages, and 323,782 imported messages across 139 chats. It pulls a scoped-storage crypt15 file after enabling a key, decrypts locally, uses kwvg/watoi with a normalized-to-legacy SQL shim, and opens a matching IPA model against an existing store. Unmapped LIDs are excluded; media becomes captioned placeholders. Its backup helper changes payload and Size metadata, not a complete authenticated manifest rebuild.

Crucially, the author says chats were initially absent after the local restore and appeared only after an iCloud backup, WhatsApp deletion/reinstallation and cloud restore. That final procedure uploads history and violates this project’s local-only requirement. The claimed indexing explanation is unverified; wrong account paths and missing pointers are alternative hypotheses. Do not reproduce the cloud round trip or treat imported row counts as visible-message proof. IPA retrieval authenticates to Apple; model acquisition must be a separate user-managed process without credentials in our app.

## Official baseline

[WhatsApp’s Android-to-iPhone guide](https://faq.whatsapp.com/686469079565350/) still specifies Move to iOS and a new/reset destination, regular WhatsApp and the same number. [Apple’s Move to iOS guide](https://support.apple.com/en-us/118670) also places transfer in device setup. WhatsApp’s [transfer troubleshooting](https://faq.whatsapp.com/1039228717453239/) distinguishes same-platform QR transfers from cross-platform transfer. A QR-code anecdote is not evidence of a supported configured-iPhone import API.

[WhatsApp’s encrypted-backup help](https://faq.whatsapp.com/490592613091019/) now describes passkeys, passwords and a 64-digit key option. The local path requires the actual exported root key matching the new file. Verify the current UI and accessible local backup on the test phone; enabling E2E cloud backup alone is not proof of an accessible crypt15 file. Ensure automatic Google Account uploads are disabled if strict no-upload includes backup preparation. Do not initiate a backup during doctor.

## Recommended architecture and component decisions

| Concern | Decision | Evidence gate |
| --- | --- | --- |
| Host/CLI | Python 3.11+ package; tested locally on 3.14.4/arm64 | Reproduce dependency snapshot; doctor tests |
| Extraction | Targeted ADB metadata discovery then user-selected stable crypt15 copy | Source hash, size/time stability, fresh backup, OEM/work-profile permissions |
| Cryptography | wa-crypt-tools adapter with strict authentication and sanitized errors | Synthetic and actual-format wrong-key/corruption tests; installed/source version gap resolved |
| Normalization | Typed versioned private IR with source provenance and identity graph | Reconcile every row as imported/excluded/unsupported/unresolved/error |
| iOS store | Exact-build existing active-account DB plus native seed examples; exact Core Data model comparison where available | Schema fingerprint, metadata/model compatibility, valid relationships; no numeric guessing |
| Group state | Separate mapper and validator | Incoming sender, old/new members, inactive state, identity and on-device display |
| Backups | Untouched full safety snapshot; fresh independent working copy; discover manifest domains and active account | MBFile/keybag round trip, payload checks, complete parent entries, measured storage |
| Restore | pymobiledevice3 behind adapter; no flags preselected as safe | Disposable-device no-reset/no-cloud test and rollback for the exact tuple |
| Merging | Deferred | Same-account identity provenance, duplicate resolution and independent history preservation |
| GUI | Deferred SwiftUI frontend | Reliable CLI migrations first |

## Follow-up: installed crypto authentication behavior

Source-only development reproduced an important release difference with synthetic fixtures: installed wa-crypt-tools 0.1.0 logs a failed AES-GCM tag but returns decrypted bytes. The audited newer checkout raises an authentication exception. Our 0.0.2 adapter retains reviewed header/key handling but never calls the installed permissive decrypt method; PyCryptodome verifies the complete tag before disk plaintext and again before output promotion. Independent cryptography-generated fixtures test wrong keys, recomputed-checksum tampering, truncation and resource limits. This is synthetic evidence; actual fresh crypt15 compatibility on the connected phone is still pending.

## Unanswered questions and decisive experiments

1. Does the source build expose a complete fresh crypt15 backup without Google upload or privileged extraction? Establish using a controlled account; do not change registration yet.
2. Does installed wa-crypt-tools 0.1.0 support that header/authentication/compression format? Compare with audited current source in isolated environments before choosing a crypto pin.
3. Which AppDomain/AppDomainGroup and account directory are active on the exact destination? Resolve through manifest plus authoritative preferences; stop if ambiguous.
4. Are iOS LID/Contacts stores necessary for visible sender identities? Inventory all companions; retain unknown identities without guessing telephone numbers.
5. Can 5–10 native-profile text messages appear immediately after a local-only restore? No iCloud workaround qualifies. Observe app open, reboot, search, new-message behavior and second local backup.
6. What minimum backup scope and options preserve all configured-device data on each iOS build, including supervision? Evaluate full-copy and curated partial transports only on a disposable device. Do not generalize from exit code 0.
7. Are correct existing group rows required for historical groups? Validate non-current groups and removed senders before claiming group support.
8. Can matching IPA model resources be acquired without updating the destination? Store schema/model hashes and build numbers; no proprietary IPA/model redistribution.
9. Can rollback restore both app and unrelated device state, and what about messages received after the snapshot? A backup cannot recover server/session changes or missing post-snapshot content automatically.

## Initial matrix (historical Phase 0 snapshot)

The table below preserves the original audit scope. The current Android source result and remaining iPhone matrix are in [HANDOFF](HANDOFF.md) and [ROADMAP](ROADMAP.md).

| Target | Phase 0 status | Migration status |
| --- | --- | --- |
| macOS 15.7.9, Apple Silicon, Python 3.14.4 | Executed locally; CLI and dependency imports verified | Engine not implemented |
| Android 15, regular WhatsApp, authorized USB | Targeted; no device connected | Unvalidated |
| Android 16, regular WhatsApp, authorized USB | Targeted; no device connected | Unvalidated |
| iPhone 17 Pro or equivalent, iOS 26.x | Metadata inspection targeted; exact model/build unknown | Disposable-device experiment required |
| iPhone 17 Pro or equivalent, iOS 27.x | Metadata inspection targeted; separate transport risk gate | No safe no-reset claim |
| Existing meaningful destination history | Detect/preserve before research; no merge code | Out of first proof-of-concept scope |
| Business, multiple/ambiguous accounts, supervised devices | Outside initial migration scope | Stop until dedicated validation |

## Licensing and reuse

The new project is GPL-3.0-or-later. watoi, wa-crypt-tools, wamove, Inzyz and pymobiledevice3 declare GPL-family licensing; libimobiledevice separates LGPL library and GPL utility licensing. Preserve file-level notices for any future reuse and review distribution dependencies. Jalquin and Mobitrix have no detected license grant: reference their observations, do not copy code. No upstream conversion code or proprietary Core Data model is bundled into this engine. The checked-out GPL license text is retained as the new project license.
