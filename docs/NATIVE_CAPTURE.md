# Native capture completion: first preservation-adapter result

Recorded 2026-10-18 (Asia/Kolkata). Implementation: engine `f627f17`, package 0.0.10, merged in PR #13 at `066f403`. This is native backup-transport/finalization evidence, not verified recovery or WhatsApp migration.

## Completed transport and host operations

After the user confirmed a new quiet window, a fresh existing-trust preflight matched iPhone18,1 / iOS 26.6.2 / regular WhatsApp 26.40.77 build 1088046803. Full capture was requested with `full=True`, filtering/unpacking/manifest patching disabled, and encryption/account settings unchanged. A separate exclusive SSD folder was used; all earlier attempts remain untouched.

The worker exited 0 after **7,843 seconds (2 h 10 m 43 s)** with `transport_completed_requires_verification`, zero warnings and no journal-close failure. The manifest reports unencrypted. The journal contains 1,055 operation intents and matching host completions: 1,053 move requests and two retained-removal requests. There are 134,423 recorded moves and two retained objects, zero host-operation failure records, and a closed session. No capture code was changed while it ran.

Independent small metadata reads found Info.plist, Status.plist, Manifest.plist and Manifest.db as regular files at the finalized device root; no Snapshot directory remains. Status reports `SnapshotState=finished`, `BackupState=new`, and **`IsFullBackup=false`**. The false flag is preserved as observed: requesting full capture and this returned metadata disagree in wording/semantics. Do not edit the flag or declare a verified full safety snapshot. Confirm its protocol meaning separately; flag false alone is not proof of missing files.

## Initial independent read-only inspection

The existing reader 0.0.10 completed its manifest/filesystem pass in 31 seconds without modifying the source. It inspected a frozen manifest copy and compared filesystem metadata before/after.

| Check | Result |
| --- | --- |
| Manifest SQLite integrity | `ok` |
| Manifest rows | 180,633 |
| File / directory / symlink records | 134,421 / 46,177 / 35 |
| Referenced payloads missing / nonregular | 0 / 0 |
| Unreferenced payloads | 0 |
| File-ID, MBFile decoding, mode/path mismatches | 0 observed |
| Recorded Size differences | 421 |
| WhatsApp database candidates in the initial reader | 2 combined across regular/Business; see scoped correction below |
| Reader result | blocked: `payload_size_mismatch`, `active_account_ambiguous` |
| Full payload digest/catalog verification | Creation and independent read later completed; see 2026-10-19 result below |
| Conversion / restore readiness | false / false |

The old interrupted attempt separately had 421 SQLite size differences and two internally readable ChatStorage candidates; its 21 available discrepancy digests matched. **Do not transfer those per-file results to this new capture** without new source-bound checks. The matching aggregate number is not evidence that these are identical files or bytes.

Capture completion is established by the transport result plus journal and final metadata, not merely an exit code or finished status flag. Recovery/safety verification remains open. No databases, Size fields, status flags or payloads were edited to make checks pass. No restore, account registration, encryption change, original-copy cleanup or media migration was performed.

## Next work

1. Retain this finalized attempt unchanged, including its private retention tree/journal and result. The earlier attempts and generated SSD canary remain as well. Keep binding/report locations only in the ignored inventory.
2. Build and independently verify a complete payload/metadata checksum catalog, with representative native checks and an evidenced policy for SQLite Size discrepancies. Never pad/truncate files or rewrite manifest Size values by guesswork.
3. Clarify the returned IsFullBackup flag versus the actual full request and self-contained payload coverage. Do not restart capture or alter the original just because the flag is false.
4. Resolve the actual active regular-WhatsApp store before native-schema profiling. Neither two stores nor the larger store automatically identifies the active account.
5. Protect the safety copy and an independent working baseline before conversion. Device recovery/migration still requires a separate disposable iPhone and explicit restore approval. The everyday linked iPhone remains excluded.

The phone can be disconnected after capture; these checks use local files only. Keep the SSD connected during verification. The original documentation milestone ended with no worker; the subsequent verification worker below has since completed. The original suite was 283 tests; verification changes bring it to 306.


## Verification checkpoint: edition scope and full-request evidence

On 2026-10-18, a new read-only frozen-manifest scan bound to this completed capture found one regular shared-domain root store and one WhatsApp Business shared-domain root store. Both app bundles occur in manifest Applications. The old reader grouped these together; their existence does not establish two regular accounts. Version 0.0.11 scopes candidates to the exact regular app/shared domains, counts Business candidates separately, and blocks unfamiliar store domains. It never selects a store because it is larger. A single regular root without an exact-build selecting preference remains `root_store_only_unconfirmed`; conversion remains blocked.

Installed pymobiledevice3 **11.33.1** was inspected: `backup(full=True)` initializes local status/removes an old local manifest but sends `MessageName=Backup` and TargetIdentifier **without `Options.ForceFullBackup`**. The reviewed upstream source has the same omission ([pinned source](https://github.com/doronz88/pymobiledevice3/blob/d1e971b6fbf84a35c7af8195e4d801f3689658c6/pymobiledevice3/services/mobilebackup2.py)). Independent [libimobiledevice --full construction](https://github.com/libimobiledevice/libimobiledevice/blob/fa0f79190142bc309307967c058f89c1b36eb6b8/tools/idevicebackup2.c) sets ForceFullBackup=true; its [request encoder](https://github.com/libimobiledevice/libimobiledevice/blob/fa0f79190142bc309307967c058f89c1b36eb6b8/src/mobilebackup2.c) nests the options under `Options`.

The research adapter now adds that outgoing option for future Backup requests and records it in future capture plans. Generated wire tests pass, but this change has not been tested on a phone. It does not retroactively change what the completed capture requested or prove why iOS returned IsFullBackup=false. Preserve the returned flag and independently establish content coverage. No new capture is being started just to change the flag.

The [whole-capture catalog](BACKUP_CATALOG.md) implementation was committed as `ec4aae9` before the worker started. It reads all preserved data, metadata, journal and retention files and will independently reread them after creation. At that earlier checkpoint the first pass was still running. Both passes have since completed, as recorded below. Worker and private binding locations are in the ignored inventory. Do not start a parallel catalog pass, disconnect the SSD or infer success from a partial SQLite catalog. Size/digest semantics, protection/independent copies, active-account evidence and recovery remain open.


### Completed current-capture Size/store checks

The 0.0.11 read-only inspection completed against this capture: blocker `payload_size_mismatch` only; one regular candidate, one excluded Business candidate and zero unknown-scope candidates. Regular selection remains `root_store_only_unconfirmed`.

An independent frozen-manifest analysis checked every regular-file record against its payload length. All **421** differences have SQLite headers. **21** have an observed 20-byte MBFile Digest; SHA-1 over their actual payloads matches all 21. **400** have no recorded digest. These results are newly bound to this completed capture; they are not inherited from the old interrupted attempt. No size waiver or manifest repair was applied.

Both root ChatStorage files independently passed `PRAGMA integrity_check` on frozen private copies; neither has a WAL/SHM entry in the captured store discovery. This checks those two stores, not all 421 SQLite files, Core Data relationships, active-account correctness or user-visible history. Private schema/hash bindings and aggregate reports are retained locally. The separate native Size/store worker has ended normally; the whole-tree catalog worker has subsequently completed (see below).


## Whole-capture read completion observed 2026-10-19

The saved creation report and independent successful verification both reconcile **134,430 regular files, 1,573 directories and 136,850,567,056 logical bytes** across the entire capture/retention/journal tree. Verification status is `source_bytes_and_metadata_match`; the catalog worker ended and no verification process remains running. The nine additional files over the Files-table payload count belong to capture metadata/journal/retention; the catalog is deliberately over the whole preserved attempt. This completes those two reads, not B03 safety protection or recovery. Full safety/recovery/restore flags remain false.

After the SSD was reconnected, its OS filesystem device number changed. The catalog binds that number and intentionally refuses silently treating another root/device as the same source. The current root inode matches; the selected regular payload differs only in device number, with all other saved signature fields matching. We did not edit/rebind the old catalog or rerun the whole 127.5 GiB tree. Its successful whole-tree result is historical evidence from before remount, not a newly executed current-tree verification.

For separate companion research, the current regular payload was read with stable before/after descriptors, its actual SHA-256 matched the saved catalog, and a new local copy independently matched that hash. See [IOS_RESEARCH](IOS_RESEARCH.md). This proves the selected reference's bytes, not current whole-tree metadata agreement. Stable volume identity/remount handling needs a dedicated catalog policy before production safety use; do not weaken all metadata checks to bypass it. No SSD payload, catalog binding or status/Size field was modified.


## Current-content remount audit completed 2026-10-19

The separate [remount audit](BACKUP_REMOUNT.md), engine `aaab146` / 0.0.18, subsequently re-read the complete capture and passed in **2,154 seconds**: **134,430 files / 1,573 directories / 136,850,567,056 bytes**. All current hashes, paths/kinds and metadata except the changed OS device number matched the historical catalog. Its original binding/catalog remained unchanged and their hashes were independently checked against the new receipt. This supersedes the earlier “no current whole-tree read” limitation as content evidence only. The strict old verifier/stable-volume identity, Size/full-flag, protected independent copy and recovery gates remain unresolved. No phone operation or new capture/copy/restore; worker ended and should not be polled/restarted.


## Existing-capture decision and targeted diagnostics — 2026-10-19

The user chooses this capture and no new phone backup. [CURRENT_BACKUP_DECISION](CURRENT_BACKUP_DECISION.md) records the source-bound 421-file hash/header/integrity audit and returned-flag assessment:400 integrity successes,20 missing collations,one missing module/tokenizer; all 14 regular and 11 Business WhatsApp discrepancy files pass integrity without declared-FK violations. The 21 unavailable checks and one declared-FK finding are elsewhere. Metadata is unchanged and strict Size/full safety/recovery gates remain open. No separate storage or primary test iPhone is available. Repeating the same companion backup would not establish either. Workers ended; no new capture/copy/phone operation.
