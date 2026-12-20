# Next milestone: versioned source normalization and controlled cases

Continuation entry point: [HANDOFF](HANDOFF.md). Complete future sequence: [ROADMAP](ROADMAP.md), next phase R3. Planned acceptance cases: [TEST_PLAN](TEST_PLAN.md), I01–I08. Executed checkpoints: [RESEARCH_LOG](RESEARCH_LOG.md).

The controlled Android extraction/decryption proof of concept passed on 2026-10-17. Our CLI copied a stable crypt15 backup with matching remote/local hashes, authenticated it and validated the resulting SQLite database. Observed tuple: realme Android 16, regular WhatsApp 2.26.40.76, wa-crypt-tools 0.1.0 header/key adapter with our mandatory AES-GCM verification. The private report records 121 raw message rows, 48 chat rows, 19 media rows, integrity `ok` and zero declared foreign-key violations. Post-run input/output hashes and private filesystem permissions were independently verified. No iPhone operation occurred. See [SOURCE_COMMANDS](SOURCE_COMMANDS.md).

The user completed exported-key setup and requested a backup with Airplane mode on and Wi-Fi off. Although WhatsApp waited for Google/internet, the local crypt15 file was usable. This is one observed build, not a promise for other versions. Keep the phone offline while the pending cloud stage remains unresolved. The test key was disclosed in conversation for transcription but was not saved by the engine or committed. Real keys must remain outside conversation history.

## Next deliverable

`wamigrate inspect` is now implemented and was run against the frozen local plaintext copy. It discovered actual tables, columns, indexes, declared relationships and message companion tables, produced a structural fingerprint and reconciled aggregate references. See [INSPECTION](INSPECTION.md). It found 120/121 message rows with a matching chat, 102 zero sender references, 59 valid LID/phone map rows, one unmapped LID chat and no group messages. These are evidence for explicit normalization rules, not reasons to discard records.

A mandatory `normalize --dry-run` now reconciles all 121 source rows, with supported count zero and explicit unresolved/unsupported/sentinel-candidate outcomes; see [NORMALIZATION_PLAN](NORMALIZATION_PLAN.md). Generated group cases exercise sender logic without bringing the phone online.

A private canonical source archive v1 now exists: [ARCHIVE](ARCHIVE.md). It retains exact source bytes, all core rows and per-message dispositions/reasons, with independent projection verification. The next step is a versioned semantic interpretation layer over that preserved evidence, rather than another source export. Reconcile all dispositions to the raw total; never label 121 rows as 121 eligible messages. Preserve complete namespace/device identifiers privately and represent LID aliases without guessing phone numbers. Establish self-identity evidence and direction/chat-aware sender rules without assuming zero references are corrupt. Validate numeric message meanings with controlled cases before conversion. No real database should be modified and no iPhone operation is needed.

Source semantic evidence is now implemented; see [SEMANTIC_EVIDENCE](SEMANTIC_EVIDENCE.md). The structural audit found 66 system-companion rows with `from_me=1`, so raw direction flags cannot globally identify user-sent messages. The user matched one sent and one received code-0 zero-sender text in the offline phone UI; exact-source replay corroborated both. All 18 unique explicit incoming direct senders also equal their chat peers structurally. No archive/planner rules were promoted. Next, version a narrowly scoped interpretation profile, establish self-identity evidence and plan the exact-build native iOS baseline. Unknown types and every unresolved source row remain preserved.

The current backup has no groups, positive starred case, replies, polls or reactions. Those capabilities need controlled test-account examples and a fresh verified backup after the pending cloud operation has been resolved safely. Do not enable phone internet just to dismiss the Google waiting state. Media files remain a separate future extraction/availability task.

## Completed source milestone procedure

## Inputs needed

A controlled regular-WhatsApp Android account on a USB-authorized phone, exact app version/versionCode, enough protected local storage, a fresh accessible crypt15 file and the user's matching exported key. Do not use an important multi-year database for the first implementation. Both device and account setup steps remain manual.

## Work order

1. Re-run doctor on the connected Android. Inspect current user/work-profile context and actual accessible storage volumes if the bounded standard-root search fails. Stop before private/root/downgrade extraction.
2. On the test phone, inspect the current encrypted-backup UI. Choose the exported key option where offered, keep the key privately and create a fresh backup only after confirming how to avoid Google Account upload. Existing password/passkey mode is not an offline raw-key substitute. Do not ask for the key through chat.
3. Implement `pull` with explicit device and source selection, minimum output permissions, fresh run directory, size/time stability checks and remote/local hashes where supported. Copy into a temporary file, verify, then atomically promote. Refuse overwrite of an unrelated/existing source. Preserve an independent encrypted original.
4. Inspect the actual crypt header with the audited library, preserving only content-free format metadata. The pinned 0.1.0 release passes our synthetic header/key tests, but its permissive decrypt method is bypassed by mandatory direct AES-GCM verification. If the actual header is unsupported, test exact source commit b16a805a394b8e243334f286dcf30f262e60db4f in a separate venv; resolve protobuf/version compatibility explicitly.
5. Implement hidden interactive key input (or a protected file descriptor) and a local library adapter. Validate expected root-key encoding without echoing it. Never put the key in argv/environment, print key objects, enable upstream debug logging or expose raw exceptions. Review the installed version's authentication behavior before use.
6. Stream/bound output size and decompression; authenticate the entire backup before promoting plaintext. Wrong key, bad tag, truncation, corruption and disk exhaustion must leave no valid-looking promoted output. Do not permit force/ignore-authentication modes.
7. Validate SQLite magic and integrity on the frozen output, record source/output hashes and aggregate table/count metadata only. Source schema parsing/normalization is the subsequent milestone, although a simple raw-message count can confirm a useful database.
8. Document exact observed device/app/format/library versions and all exclusions. Retain encrypted original; label plaintext clearly and keep it out of sync/Git. Do not change iPhone registration or try a restore.

## Acceptance gate

| Check | Required result |
| --- | --- |
| Provenance | Exact Android/WhatsApp versions and selected source recorded privately |
| Stable extraction | Size/time stable and copied hash matches independent source evidence |
| Authentication | Correct key works; wrong key, truncated/corrupt backup fail closed |
| SQLite | Real readable SQLite file and full integrity check succeeds |
| Secret protection | No key in command lines, reports, logs, exception text or committed files |
| Recoverability | Original encrypted copy untouched and independently retained |
| Isolation | No iPhone changes, no Android private-storage modification, no upload |

A successful extraction/decryption establishes only this milestone. It says nothing yet about iOS schema compatibility, groups, media, merging or safe no-reset restoration.
