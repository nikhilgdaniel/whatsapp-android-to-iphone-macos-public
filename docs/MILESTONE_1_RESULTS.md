# Milestone 1: native Android extraction and decryption

On 2026-10-17, our `wamigrate` CLI copied and authenticated a controlled test phone's crypt15 backup and produced a locally validated SQLite database. This establishes source extraction/decryption for one observed device/app combination. It does not establish Android-to-iPhone migration compatibility.

## Observed environment

| Component | Observed value |
| --- | --- |
| Source | realme test phone, Android 16 / SDK 36 |
| WhatsApp | Regular `com.whatsapp`, version 2.26.40.76, version code 264007622 |
| Host | Apple Silicon, macOS 15.7.9, Python 3.14.4 |
| Backup | Full crypt15 file under an account-specific directory in the accessible package media root |
| Format | AES-GCM ciphertext with MD5 trailer; MD5 is a layout/checksum aid, not authentication |
| Adapter | wa-crypt-tools 0.1.0 header parsing/key derivation; direct Cryptodome AES-GCM verification |
| Destination | No iPhone connected or modified during this test |

Android 15, other Android 16 builds, WhatsApp Business, other WhatsApp builds and every iOS/WhatsApp destination combination remain unvalidated by this result.

## Procedure and evidence

1. The user identified this as a disposable test phone with a small chat history and enabled USB debugging. Read-only diagnostics confirmed ADB authorization and the installed app version.
2. The user reported that a Google Account was selected and the account selector offered no None option. To avoid upload, the user kept Airplane mode on and Wi-Fi off, selected the exported 64-character hexadecimal key option and completed encryption setup offline.
3. After the user tapped Back up offline, WhatsApp waited for Google/internet. Metadata-only discovery nevertheless found a local full crypt15 file. This observation does not imply the cloud stage was cancelled or that a future reconnection cannot upload it.
4. Our `pull` command copied the encrypted file into a new private run directory. It checked source size/time stability and matched the local SHA-256 against remote hashes before and after extraction. The retained encrypted file has permissions 0400.
5. The user ran `decrypt` in a local Terminal and entered the key through the hidden prompt. Our adapter authenticated the entire ciphertext before writing plaintext, authenticated again during the bounded output pass, and ran SQLite integrity/declared foreign-key checks before publishing the result.
6. The agent inspected the content-free local report and independently rehashed the encrypted input and plaintext output. Both matched the report. The plaintext and report have permissions 0600 inside a 0700 run directory.

The engine does not persist the key or accept it as a raw command-line argument. The user disclosed this test key in conversation for transcription; that exposure is outside the hidden-prompt protection. No key, real database, backup, chat body, JID, account-directory identifier or device serial is included in this report or committed to the repository. Production keys must stay outside chat/screenshots.

## Verified aggregate results

| Measurement | Result |
| --- | --- |
| Encrypted input | 119,655 bytes |
| Decrypted SQLite output | 1,613,824 bytes |
| Authentication | AES-GCM passed |
| SQLite integrity | `ok` |
| Declared foreign-key violations | 0 |
| Tables | 297 |
| Raw `message` rows | 121 |
| Raw `chat` rows | 48 |
| Media database rows | 19 |
| Independent post-run input/output hashes | Both matched private report |
| Phone data modified by extraction/decryption | No |
| Ready for iPhone restore | No |

These counts are raw database counts. Forty-eight chat rows are not yet evidence of 48 populated or migration-eligible conversations. Nineteen media rows do not establish that any attachment files were copied. Declared foreign-key checks cannot validate relationships that WhatsApp does not declare as SQLite constraints.

## Automated validation and limits

The implementation has a separate 50-test synthetic suite. Its source cases cover wrong keys, tampered/truncated ciphertext, recomputed MD5 tampering, output/decompression limits, source changes, hash mismatches, unsafe paths, secret-free reporting and cleanup after failures. These cases use generated data; they are not repeated destructive experiments on the test phone.

The installed upstream `Database15.decrypt` can return bytes after an authentication failure. Our implementation never calls that method; regression tests establish both the upstream behavior and the adapter's mandatory verification. See [source command design](SOURCE_COMMANDS.md) and [test coverage](TESTING.md).

This result does not validate complete source parsing, JID/LID resolution, groups, message eligibility, media files, iOS conversion, existing-history merging, backup injection, restore, rollback or visual display in WhatsApp. An independently retained recovery copy on another local medium has not been verified. Local permissions and hashes are useful checks, not immutable storage or secure erasure guarantees.

## Next milestone

Build `wamigrate inspect` for the frozen local plaintext copy. Discover actual tables/columns/indexes, produce a structural fingerprint and reconcile message/chat/sender joins before implementing normalization. Inventory message types, group relations and JID/LID mapping cardinalities while keeping row-level identities private. Do not modify the original database or a phone. See [the next milestone plan](NEXT_MILESTONE.md).

Keep the test phone offline until its queued cloud operation and future backup policy have been resolved manually. No iPhone registration or restore is needed for schema inspection.

## Implementation history

- Source-only CLI implementation and synthetic verification (private research record)
- Offline discovery and checksum-verified extraction observation (private research record)
- Native decryption result and updated next milestone (private research record)

Those commits were already on `main` before this report's pull request. This report consolidates their evidence; it does not reintroduce the implementation as a new diff.
