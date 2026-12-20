# Interrupted full capture: finalization investigation

Updated 2026-10-18 (Asia/Kolkata). Read-only research on the retained capture of the everyday linked iPhone. The user authorized investigation and prohibits deletion. No existing SSD object was changed, moved or removed; no phone service was contacted during this investigation.

The 0.0.9 audit below is historical. The subsequent 0.0.10 host-adapter fix and its limits are in [FINALIZATION](FINALIZATION.md); it does not change this stopped capture.

## What actually stopped

The third fresh attempt reached 99.999265% at 6,570 seconds, then exited at 6,573 seconds with `move_would_overwrite`. The capture transport did not return success. Root Status.plist reports `SnapshotState=moving`, `BackupState=new`, `IsFullBackup=true`; root Manifest.plist is empty and root Manifest.db is absent.

Our guard prechecks every destination and rejects an existing object before delegating any move in that message. This caused the observed stop. The installed library permits replacement when moving regular files and uses `shutil.move` for directories; its directory behavior must not be assumed equivalent to protocol replacement. The pinned libimobiledevice implementation removes existing destinations before renaming. We must not run that replacement behavior unchanged under the user's no-deletion instruction. See [pinned reference implementation](https://github.com/libimobiledevice/libimobiledevice/blob/fa0f79190142bc309307967c058f89c1b36eb6b8/tools/idevicebackup2.c#L2557).

The exact failed move mapping was not saved by the original helper, so the blocked destination cannot now be proved. Pre-created empty placeholders/directories are plausible collisions, not an established identification of the request. A future run must retain the private operation mapping and warning count on failure. The audit-stage 0.0.9 helper added those diagnostics while retaining strict refusal; that version did **not** fix finalization compatibility. The later 0.0.10 adapter is documented separately, with fresh native validation still pending.

## Read-only native findings

The device root has the payload files. `Snapshot/` contains the staged Manifest.plist (371,629 bytes), Manifest.db (233,852,928 bytes) and empty shard directories. The staged manifest explicitly reports `IsEncrypted=false`. No backup encryption setting was changed to obtain this result.

| Check | Observed result |
| --- | --- |
| Manifest SQLite integrity / declared-FK violations | `ok` / 0 |
| Manifest rows | 180,619 |
| File / directory / symlink records | 134,413 / 46,171 / 35 |
| Referenced regular-file payloads absent | 0 |
| File-ID / archive decoding / mode problems | 0 observed |
| Unreferenced payload entries | 0 |
| Payloads differing from recorded Size | 421: 273 smaller, 148 larger; none empty |
| Mismatch file headers | All 421 are SQLite; 406 differences are multiples of 4,096 bytes |
| Mismatches in WhatsApp domains | 25, including two ChatStorage.sqlite candidates |
| Two ChatStorage integrity checks / declared-FK violations | Both `ok` / 0, on frozen private scratch copies |
| Recorded SHA-1 Digest on mismatched files | 21 present and matched actual bytes; 400 absent |
| Full backup payload hashes / checksum catalog | Not performed |
| Transport completion / verified safety copy / restore readiness | No / no / false |

The candidate stores have recorded/actual sizes 798,720/757,760 and 21,409,792/19,492,864 bytes. These describe two candidates, not a verified choice of the active account. One is in the recognized regular-app shared domain; another is in a different WhatsApp-related domain, exposed only as a fixed category. No active-account preference selected a store. Do not choose the larger database automatically or combine them.

The measured sum of actual referenced payload lengths is 136,529,528,924 bytes (about 127.2 GiB). The earlier phone-used-storage preflight reported about 46.8 GiB; that indicator did not bound the observed backup footprint. Revisit the storage probe/estimate before relying on it for tighter-capacity devices. This attempt had ample SSD capacity.

The first audit prototype looked only in Snapshot shards and consequently reported payloads absent. That was a layout assumption, not observed loss. Its private report is retained as superseded. The tested reader now detects wholly-root versus wholly-Snapshot payloads and refuses mixed layouts rather than guessing. The reconciled root-payload report above supersedes that prototype.

## What the size differences mean

Do not call the mismatches corruption, silently edit Size metadata, pad/truncate the payloads, or waive the safety gate. All affected files being SQLite and the available digests matching support a metadata/snapshot explanation, but do not establish its cause or complete restore semantics. Internal SQLite integrity also does not prove that all messages or latest transactions were captured.

An earlier [iOSbackup PR](https://github.com/avibrazil/iOSbackup/pull/26) and the author's [MVT investigation](https://github.com/mvt-project/mvt/discussions/316) report SQLite size discrepancies in iOS 14/15 backups, including recorded hashes matching actual bytes. These are primary reports and useful hypotheses, not validation of iOS 26.6.2 or this unencrypted capture. No code from that proposed encrypted-backup workaround was run. Keep existing reader mismatch blockers until an independently tested policy can distinguish evidenced snapshots from truncation.

## New research reader and limits

`src/wamigrate/backup/staging.py:inspect_staged_backup` audits only the observed incomplete profile: moving status, empty root manifest placeholder, no root manifest DB, and an unencrypted staged manifest. Payloads must be wholly in root shards or wholly in Snapshot shards. It checks the frozen manifest, IDs, MBFile metadata, file existence/type/size and source filesystem metadata before/after. It reports fixed aggregates and never sets conversion/restore readiness. It does not promote files, rewrite status, repair a manifest, hash every payload or turn the capture into a verified safety backup. It is an internal research API, not a public recovery command.

Twelve generated cases cover source-byte/mtime preservation, report privacy, absent/truncated payloads, unsupported/encrypted/finished layouts, links, changes during inspection, root versus Snapshot payloads, mixed-location refusal and missing/linked placeholders. Two more capture tests cover private move-map retention and path validation before diagnostic retention. Full suite: **228 passed**; dependency consistency and whitespace checks pass. These are synthetic tests, separate from the native aggregate observations above.

## Prerequisites identified by this investigation

1. Preserve all stopped attempts and the source-bound private diagnostics. No cleanup or mutation of the retained attempt. No fake finished status or replay of an uncaptured move message; the old phone handshake is gone.
2. **Host implementation now delivered in 0.0.10; native validation pending:** implement a preservation-aware protocol adapter on generated fixtures. Journal each operation before acknowledgement, validate its source/destination and ordering, and preserve replaced/removed *run-owned* objects in a separate exclusive retention tree instead of deleting bytes. Restrict it to a newly allocated attempt; never apply it to the stopped original or unrelated SSD data. Reject symlinks, path escapes, ancestor/descendant conflicts, aliasing and unsupported file kinds. Keep no-overwrite publication and explicit interruption states. Do not simply weaken `NoDeleteDeviceLink` or delegate directory replacement to `shutil.move`.
3. **Generated coverage now delivered; native validation pending:** test realistic finalization: empty manifest placeholder, existing empty/nonempty shard destination, multiple ordered moves, collisions, removal requests, partial host failure, retained bytes, warning accounting, source changes and final completion handshake. Record path mappings privately and only fixed counts in shared logs.
4. Resolve the SQLite Size policy with reproducible fixtures, recorded digests where available and independent native evidence. Preserve bytes; do not repair metadata by guessing. Investigate the storage-estimate discrepancy.
5. After host validation, plan another isolated native capture window; unresolved Size policy remains a verification gate, not something to repair by guessing during capture. Current user authorization is for local full backup, never restore/account/encryption changes. No automatic retry was launched during this investigation. A fresh completed capture still needs independent manifest/payload/hash checks and a protected safety copy before migration work.

The readable interrupted databases may support explicitly labeled read-only schema research on independent private copies. They are not a completed safety baseline, an active-account selection oracle or permission to write a real WhatsApp store.
