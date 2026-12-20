# Testing and acceptance

## Public migration guide and privacy checks — 2026-12-20

15 generated privacy/guidance tests pass locally using the standard-library
unittest runner. They cover reserved device IDs, numeric identities versus
non-identifying timestamps, credential-free guidance, private artifact paths,
redacted findings, escaped upstream source, tracked/untracked scope and the fact
that a cleanup commit leaves old content and commit emails reachable.

The tracked-current-file privacy check passes. The all-reachable-history check
correctly requires review because earlier device-shaped strings and non-noreply
commit metadata remain. Historical file/author values are not printed or put in
public reports. A history-free source export is separately checked; a normal
cleanup commit is not claimed to sanitize the original GitHub repository.
Compilation and 369 local documentation links pass. No phone, key, registration,
backup or restore action occurred. Full pinned-suite validation runs in CI; the
new guide does not promote historical native evidence or the Mac restore path.


## 0.0.29 restore preflight boundaries — 2026-10-20

**831 tests pass**, 17 added cases over 814. Generated regressions cover unrelated
manifest domains and paths/directories, unlisted disk files, empty-sidecar pair
rules, payload hard links, store-only candidates, changed plists/manifests/reports
or safety dates during confirmation, future safety dates, UTC conversion and
unknown encryption. Installed standard-wheel 0.0.29 reports the expected version; an installed API
smoke passes a valid generated dry run and rejects an injected unrelated domain,
with zero transport calls. Every transport is a recording fake. Default dry-run and
existing device/confirmation/flag guards still pass; dependencies are consistent.

The baseline 814 tests and dependency check were also rerun locally, and the
latest main Actions log confirms 814 passing. Three private generated probes
reproduced the old acceptance gaps before fixes. No native backup or phone was
accessed in this review. Private project inputs are unavailable at the original
location; previous native evidence was not revalidated. See [RESTORE](RESTORE.md).


## 0.0.28 guarded restore — 2026-10-20

**814 tests pass**, including 19 new restore cases over 795. They use a fake device and a recording transport. Breaking the Find My, typed-confirmation, forbidden-flag, dry-run-default, safety-date, device-binding, WhatsApp-build and candidate-hash guards each fails the suite. Native: the dry run refused with no iPhone connected; no transport ran. See [RESTORE](RESTORE.md).

## 0.0.27 backup builder — 2026-10-20

**795 tests pass**, including 11 new builder cases over 784. Two gaps found by mutation testing were closed with new tests: the Size rewrite, which first went unnoticed because the test store didn't grow, and the candidate-inspection gate. All builder mutations are now caught. Native: extract-store, convert-text and build-candidate on the real capture, with source metadata byte-identical and no restore. See [BACKUP_BUILDER](BACKUP_BUILDER.md).

## 0.0.26 converter v0 — 2026-10-20

**784 tests pass**, including 20 new converter cases over 764. They run on a generated store with the exact observed WhatsApp 26.40 message and chat layout. Breaking the history-age, stanza, other-tables, sort-placement, ambiguity and existing-message rules each fails the suite. Native dry run on a copy of the companion store: the writer and verifier pass; inputs byte-identical. See [CONVERTER_V0](CONVERTER_V0.md).

## 0.0.25 encrypted backup codec — 2026-10-20

**764 tests pass**, including 15 new encrypted-backup cases over 749. The test-side encoder is independent of the product code: a hand-written RFC 3394 wrap checked against the RFC vector, and PyCryptodome AES while the reader uses `cryptography`. Breaking the padding, key-class, manifest-magic, iteration-bound and unreadable-preference rules each fails the suite. The reader now selects no store when preferences are unreadable. The unencrypted path was re-run read-only on the real capture (see RESEARCH_LOG). No real encrypted backup has been read. See [ENCRYPTED_BACKUPS](ENCRYPTED_BACKUPS.md).

## 0.0.24 observation rebinding and CI — 2026-10-20

**749 tests pass**, including 15 new rebind cases over 734. GitHub Actions now runs `pip check` and the full suite on every pull request and on pushes to `main` (macOS 15 arm64, Python 3.14, pinned lock file), and the first run passed. Rule mutations (row and companion comparison, prior replay, provenance, re-rebind guard) each fail the suite. Native: rebinding the 121-row observations to the 128-row snapshot passed with all inputs byte-identical, and interpretation v1 then ran on the 128-row archive. See [OBSERVATION_REBIND](OBSERVATION_REBIND.md).

## 0.0.23 combined source preview — 2026-10-20

**734 tests pass**, including 19 new preview cases over 715. They cover the same-source binding, independent verification of frozen copies, the one-to-one message join (also with verification bypassed), reconciled partitions, unsafe/incomplete inputs, mid-run changes, limits, sanitized failures and CLI output. Two iOS tests now compare against the package version instead of a hard-coded string. Native: the installed CLI preview on the 128-row inputs passes with both bundles byte-identical. See [SOURCE_PREVIEW](SOURCE_PREVIEW.md).

## 0.0.22 source-only relationship adapter — 2026-10-20

**715 tests pass**, including 58 new adapter cases over 657. Generated cases
exercise exact input retention, all conservative message dispositions, raw star
storage, structural-only/unresolved replies, candidate ambiguity and FK-valid
wrong candidates, refreshed-checksum tampering, cross-source splicing, report
promotion, file/link/quota/deadline limits, source mutation, cancellation, nested
output refusal and scratch-only consumption. Original observer/archive/ledger
semantics are unchanged; two iOS assertions only track package version.

Installed standard-wheel CLI create/verify and API independent replay pass on
121/127/128 native rows with 0/0/1 quotes and 0/1/1 raw-star-one counts. Latest
accounting is 0 supported / 18 unsupported / 109 unresolved / 1 sentinel candidate.
All source/relationship/128-row archive file hashes remain unchanged; archive
independently reverified. Dependency check passes. No phone/SSD/key/network action.

Early native runs failed closed on ctime/UF_TRACKED change on a new copy. Attempts
and diagnostic retained, setter unconfirmed. Scratch-input verification was added;
fresh native and installed checks pass without relaxing original-input guards.
No automatic retries, filesystem flag edits or secure-cleanup claims.
[NORMALIZED_RELATIONSHIPS](NORMALIZED_RELATIONSHIPS.md) defines format and scope.


## 0.0.21 source relationship ledger — 2026-10-20

**657 tests pass**, with 50 new ledger tests over the previous 607. Independent
replay rejects tampering even after refreshed checksums, including FK-valid wrong
candidates. Failure/cancel/timeout cases retain partial runs. Existing 66 observer
regressions still pass with its record sink. Dependencies are consistent.

Installed standard-wheel CLI/API create and independent verify pass for the
121/127/128-row snapshots. Message registry and quote/candidate/star counts match;
every source hash and all existing 128-row archive files stay unchanged. No
phone/USB/SSD action, new key, source write or semantic promotion. Exact receipts
are private; [SOURCE_RELATIONSHIPS](SOURCE_RELATIONSHIPS.md) records full scope.


## 0.0.20 quote/star observer — 2026-10-20

**607 tests pass**: 66 new generated observer cases plus the previous 541.
Dependencies pass. Installed standard-wheel CLI/API replay matches 121/127/128
preserved sources; quote/star-one counts are 0/0, 0/1 and 1/1. All original hashes
and all 128-row archive bundle hashes remain unchanged after independent verify.
No new human review, phone/SSD/network operation or key use. Body comparisons
stay inside SQLite. The semantic report is schema 2; human evidence is still 1.
[ANDROID_QUOTE_STAR](ANDROID_QUOTE_STAR.md) documents cases, limits and the local
editable-path issue resolved by a standard install. Earlier test totals are history.


## Authenticated incremental inventory (0.0.19)

**541 tests pass**, including 34 new independent encrypted-ZIP cases. Wrong key/tag and recomputed-MD5 tampering stop before plaintext allocation. Supported raw/zlib ZIP and trailer variants, unsafe member metadata, symlinks/duplicates, CRC/count/header validation, expanded/decoded/input/deadline limits, source mutation, private outputs, no permissive upstream decrypt and batch retention/privacy are exercised. Existing standalone-DB decrypt regressions still pass. Package reinstalled, dependency check and installed generated CLI smoke pass.

Native work is encrypted-only: full crypt15 remains identical to pre-case input; two newer-mtime incremental-named crypt15 files totaling 11,120 bytes were preserved with stable remote/local hashes. Human reports local backup ran but date did not change. No native incremental decryption, member inventory, case marker, positive star/quote or delta applicability has yet been established. Both native inputs have since authenticated through human hidden-key entry. Archive/source hashes match, JSON/protobuf structure is observed and header date candidates suggest older data. Marker string/byte search is negative, with encoded-record absence unproven. No current case acceptance. See [ANDROID_INCREMENTALS](ANDROID_INCREMENTALS.md). No phone/SSD original mutation, backup retry, cloud/network/account/encryption change, extraction/apply/conversion/restore.

## Existing-capture Size investigation and four-step assessment

**507 tests pass**, including 23 new generated Size-audit cases; package reinstalled
and dependency consistency passes. Source preservation, metadata/content mutation,
digest validity, corrupt/unavailable SQLite checks, custom collation, declared-FK
violations, headers, remounts, resource limits and private output are covered.

Native targeted audits (`84ba4cc`: 82 seconds; `244806d`: 72 seconds) checked all
421 discrepancy payloads / 1,718,057,984 bytes against their saved hashes and valid
header lengths. Integrity: 400 ok, 20 missing collations, one missing module/tokenizer;
one other-domain database has declared-FK violations. A bound scope join confirms
all 14 regular and 11 Business WhatsApp discrepancy files pass integrity without
declared-FK violations. Neither extensions nor FKs were patched. The strict reader
still blocks on Size; full safety/recovery remain unproven.

Android archive verification, two-observation replay and independently checked new
interpretation reconcile 121 rows: 15 texts / 105 unsupported / one sentinel;
source/observation hashes unchanged, zero native group messages. ChatStorage/LID
reference hashes unchanged, companion observer succeeds with no primary/active/
same-account promotion. User confirms only current SSD, no second storage, and no
new phone backup. [CURRENT_BACKUP_DECISION](CURRENT_BACKUP_DECISION.md) distinguishes
executed local checks from unavailable independent-copy/primary-baseline steps.
No phone service, new capture, safety copy, deletion, injection or restore; workers ended.

## Explicit remount audit and worker (0.0.18)

Full suite: **484 passed**, dependencies consistent. Seventeen new generated cases check current contents versus historical signatures with only OS device-number differences allowed, original-path/root-inode gates, source/evidence preservation, unchanged strict verifier, other byte/metadata/path-set changes, invalid evidence, time bounds and CLI privacy.

Installed worker smoke passed on a stable generated fixture, refused duplicate replay without file changes and refused a concurrent-worker lock. An initial generated work-directory fixture had changed ctime/root mtime and was correctly refused; all evidence retained, criteria unchanged. Native preflight root differences are OS device number only; Mac on power/SSD accessible. The current-content worker completed from engine aaab146 in 2,154 seconds: 134,430 files / 1,573 directories / 136,850,567,056 bytes and non-device metadata match the saved catalog. Final result/receipt agree; historical evidence hashes unchanged. No new capture/copy, phone or real DB changes. Stable identity/full safety/recovery unverified; no worker remains. See [BACKUP_REMOUNT](BACKUP_REMOUNT.md) and private inventory for worker status.

## Saved-catalog content comparison (0.0.17)

Full suite: **467 passed**, dependencies consistent, including the pending PR #20 parent. Thirty-five new cases exercise exact saved content versus metadata differences, changed/missing/extra paths and bytes, stale sources with no freshness claim, aliases/hardlinks, nested output, malformed bindings/schema/paths/signatures/digests, mutation, limits/timeouts, empty trees and CLI privacy/exit codes.

Installed 0.0.17 CLI created three generated-tree catalogs and compared matching/differing pairs (exit 0/1), retaining private 0600 receipts and unchanged source hashes/mtimes/modes. No native backup, SSD or phone access, protected copy, native revalidation, remount policy change or recovery test. All corresponding authority flags remain false. See [BACKUP_COMPARISON](BACKUP_COMPARISON.md); ignored inventory records generated smoke outputs.

## Parent/media topology and controlled-case preparation (0.0.16)

Full suite: **432 passed**, dependency consistency passes. Thirty-one new generated cases cover typed sentinels and keys, duplicate source/targets, missing context/shapes, same/different/invalid session, self/cycles/tails, 20,000-node iterative traversal, shared/conflicting forward/reverse links, separate message/media node namespaces, row/cell bounds, source immutability, denied text/path reads, independent counts and empty-store non-promotion.

Installed CLI 0.0.16/report schema 5 observed 135 same-session parent candidates/no cycles and 12,776 reciprocal media pairs/no shared targets; 81 contexts reconcile 14,052 messages. Both reference hashes/mtimes unchanged, no new sidecars. [IOS_TOPOLOGY](IOS_TOPOLOGY.md) records scope/limits; no reply/attachment meaning or file availability verified. The 24-case [controlled recipe](../fixtures/native-corpus-plan-v1.json) is validated as preparation only; no cases or media assets executed/captured. The user still has only a companion-mode reference iPhone, so primary baseline, converter, restore/rollback and expansion acceptance remain blocked. [CONTROLLED_DEVICE_PLAN](CONTROLLED_DEVICE_PLAN.md) records that distinction.

## Timestamp, field, ordering and structural receipts (0.0.15)

Full suite: **401 passed**, dependencies consistent. Thirty-eight new generated cases cover numeric window boundaries/overlap, nonfinite/extreme/fractional dates, null/empty/typed storage and constraint privacy, pointer state/owner/target ambiguity, timestamp/sort ties, date reversals, unavailable shapes, resource bounds, denied text reads, profile binding changes, primary-role non-promotion, empty stores and WAL sidecar refusal/preservation. Prior matrix regressions still pass after sharing context expressions.

Reinstalled CLI 0.0.15 (report schema 4) audited a separate hash-bound companion ChatStorage reference plus the unchanged LID reference; both hashes and mtimes matched before/after. All 14,052 message dates fit the reference-2001 candidate window, without semantic verification; 44 pointers fall below the all-category maximum and 164 adjacent dates decrease when ordered by numeric ZSORT. The new `ios-native-structure-v1` receipt binds source/schema/declared role but remains ineligible for conversion/restore. [IOS_FIELD_ORDERING](IOS_FIELD_ORDERING.md) records exact aggregates and the local read-only schema lookup that created retained empty-WAL/SHM files on the old reference. A fresh byte-identical copy was used; the original files, phones and SSD backups were not edited/deleted. No new backup, primary baseline, conversion or restore.

## Core Data allocation and joint context research (0.0.14)

Full suite: **363 passed**, dependencies consistent. Twenty-five additional generated cases cover candidate hierarchy traversal, inherited counter scope, missing/cyclic/duplicate metadata, invalid values, unknown entity tables, bounds, joint type/direction/member counts, malformed codes, duplicate/missing targets, source preservation and denied text reads. [IOS_ALLOCATION_CONTEXT](IOS_ALLOCATION_CONTEXT.md) details the observed limits.

Reinstalled CLI 0.0.14 and inspected the same local ChatStorage/LID references, with input hashes matching private provenance before and after. Native companion-only observations: 15 root entities, 13 counters compared, zero below observed keys; 14,052 message rows in 81 reconciled cells. The 335 group-shaped raw-direction-0/NULL-member rows split into types 6 (143) and 10 (192), without semantic promotion. No allocator, conversion, phone change or restore. The [conversion evidence contract](CONVERSION_CONTRACT.md) is design only.

## Companion LID and group-context research (0.0.13)

Full suite: **338 passed**, dependencies consistent. Eighteen new tests cover explicit pair topology/ambiguity, duplicate rows, preserved leading zeros, unknown fields, unavailable/view/multiple candidate shapes, input changes between analyses, identical/hardlinked inputs, row bounds, group NULL/sentinel/wrong-session cases, duplicate targets without multiplied counts, mixed From-JID patterns and unavailable columns. The focused 18 cases also pass after tightening their privacy assertion to avoid matching random hash substrings.

Reinstalled CLI 0.0.13 and ran the combined command on hash-bound ChatStorage/LID reference copies. Both input hashes still match their private preparation bindings. Native observations: 42 phone candidates have multiple LIDs; group context has 5,165 within-session member links/1,115 NULL; From JID has mixed group/member matches. See [IOS_IDENTITY_CONTEXT](IOS_IDENTITY_CONTEXT.md). No equivalence/sender/state meanings or migration flags promoted; no source/phone writes or deletion.

## Companion-only iOS research observer (0.0.12)

Full suite: **320 passed** (14 new observer cases); dependencies consistent. Focused observer suite also passed after extending its negative entity-ID assertion. Reinstalled CLI 0.0.12 and ran it on the separate SHA-256-matching companion reference. It reports 18 tables/15 model hash entries, 14,052 raw messages and 782 sessions; all seven candidate joins resolve non-NULL references without multiplication, and the two tested reverse-pointer checks have zero mismatches. These are structural observations, not primary-role/app-visible migration evidence. See [IOS_RESEARCH](IOS_RESEARCH.md).

The historical whole-capture creation+independent reread finished: 134,430 files / 1,573 directories / 136,850,567,056 bytes. The source's OS device number changed after SSD remount; no catalog was rewritten, and the current selected reference's content hash was independently matched. No new full-tree verification, protected independent full safety copy, account binding, real Android extraction or restore. Only a disposable Android test snapshot and companion-mode reference iPhone are available.

## Capture preservation verification (0.0.11)

Full suite: **306 passed**; dependency consistency passes. The 23 additions are 14 whole-tree catalog/CLI cases, five regular-versus-Business store cases and four outgoing full-request/handshake cases. Catalog tests cover independent repeated reads, changed/added/removed files and metadata, symlinks/hardlinks/special files, unsafe output placement, catalog tampering, root binding, mid-read changes and resource limits. Edition tests preserve regular ambiguity, prevent Business fallback, block unknown store scope and retain payload checks for excluded stores. Wire tests verify `Options.ForceFullBackup=true`, caller immutability, other-option preservation, unchanged Hello and refusal of malformed options.

The completed native capture is read only; native whole-tree checksum verification is a separate running operation, not implied by these tests. See [NATIVE_CAPTURE](NATIVE_CAPTURE.md) and [BACKUP_CATALOG](BACKUP_CATALOG.md). New current-capture checks: one regular/one Business store, all 421 differing files SQLite, all 21 available digests matching/400 absent, both standalone store integrity checks passing. These do not waive the Size gate. No restore or real WhatsApp database edit.

## Preservation-aware host finalization (0.0.10)

Full suite: **283 passed**; dependencies consistent. The 55 additions are 42 filesystem-operation cases, seven scripted DeviceLink cases and six budget cases. They cover retained replacement/removal, exact directory layout, ordered moves, independent copies, invalid/aliased paths, journal/source changes, exclusive-rename races, interrupted/failed operations and protocol failure after successful host work. These generated tests do not contact phones.

A separate generated-data canary on the actual case-sensitive HFS+ SSD passed three host operations, retained three prior objects and confirmed kernel no-replace behavior. Every canary object remains in its own new test folder. No real backup was opened/modified and no phone service contacted. The native adapter has not yet completed a phone capture; the old interrupted capture and verification blockers remain unchanged. See [FINALIZATION](FINALIZATION.md).


## Guarded research capture and staged-audit validation

Full suite: **228 passed**; dependency consistency passes. Fourteen generated capture cases cover exclusive allocation/reports, retention/deletion/overwrite guards and private diagnostics. Twelve generated staged-audit cases cover incomplete-state preservation, privacy, missing/truncated payloads, root/Snapshot layout selection, unsupported/mixed/encrypted layouts, links and source-change refusal. They never contact devices.

The third native full capture stopped at 99.999% with `move_would_overwrite`, retaining everything. Read-only audit found 134,413 referenced files present, 421 SQLite Size discrepancies, two internally readable ChatStorage candidates and 21 available discrepancy digests matching actual bytes; 400 lack digests. No transport completion, full payload checksum catalog, verified safety copy, active-account selection, recovery or migration. See [INTERRUPTED_CAPTURE](INTERRUPTED_CAPTURE.md). Do not rerun the unchanged strict capture guard expecting finalization to work.

## Backup reader hardening validation

The complete suite has **202 passing tests**: the prior 182 plus 20 generated cases. Ten regressions first failed against 0.0.8, reproducing report leakage and undetected payload/Info changes. Updated cases cover root/nested companion and domain privacy, CLI/report outputs, same-size writes, restored mtime, replacement/deletion/addition, modes, Info.plist changes, forbidden report destinations, linked shards, finite time/entry limits and explicit metadata-only consistency reporting. Backup reader tests total 47. Dependency consistency passes. No phone or real iPhone backup was accessed; a native backup is still required. See [BACKUP_READER](BACKUP_READER.md).

## Backup reader validation

The suite through the initial reader milestone has **182 passing tests**: the prior 155 plus 27 generated-backup cases for `backup inspect`. Rule mutations (file ID, payload size, active-account ambiguity, path, metadata allowlist) each fail the suite. No real iPhone backup has been read. See [BACKUP_READER](BACKUP_READER.md).

## Source interpretation validation

The complete suite has **155 passing tests**: the prior 140 plus 15 interpretation cases (I01–I08 behaviour, generated data only). Mutating the system-category, real-zero-ID, corroboration and companion rules each causes failures. The installed CLI interpreted the native archive with the existing observations and reverified it byte-identical. See [INTERPRETATION](INTERPRETATION.md).

## Source semantic evidence validation

The complete suite has **140 passing tests**: the prior 117 plus 23 semantic-evidence cases. They cover structural correlations without universal labels, exact-peer versus alias evidence, private source-bound human observations, conflicts/skips, changed snapshots, malformed and unsafe inputs, source changes during review, terminal escaping, non-interactive rejection and ambiguous/companion sample exclusions. Reviewer tests use synthetic text only. The installed CLI audited the native source, replayed the user's two offline UI observations (one incoming and one outgoing code-0 text) with zero conflicts, and reverified the existing private archive. See [SEMANTIC_EVIDENCE](SEMANTIC_EVIDENCE.md). Human attestations corroborate only the sampled rows on this snapshot; self identity, groups and iOS behavior remain unverified.

## Private archive validation

The suite through the archive milestone has **117 passing tests**: the prior 92 plus 25 archive cases. They cover source-byte preservation, lossless typed payloads, 64-bit/Unicode/invalid-UTF-8 values, future columns and opaque virtual/shadow data, empty chats/device variants, historical senders, ambiguous aliases, deterministic retry IDs, privacy, record/schema/report tampering, unsafe or incomplete bundles, resource bounds and cleanup that preserves earlier archives. The installed CLI also created and independently verified the native private archive with all 121 source messages, 48 chats and 589 identity rows. See [ARCHIVE](ARCHIVE.md). No target conversion or real group behavior is implied.

## Normalization dry-run validation

The diagnostics/source/inspection/planning portion has **92 passing tests**: the prior 74 plus 18 generated planning cases. They cover exact disposition accounting, historical group senders independent of current membership, zero group senders, LID ambiguity, duplicate/shared aliases, key collisions, malformed fields, sentinel candidates, missing evidence/profiles, privacy, source changes, local-only execution, mandatory dry-run mode and private output permissions. The installed CLI also reconciled all 121 native source rows without claiming migration support. See [NORMALIZATION_PLAN](NORMALIZATION_PLAN.md). No real group record or iPhone behavior was validated.

## Local inspection validation

The diagnostics/source/inspection portion has **74 passing tests**, including 24 inspection cases. They cover content/identity privacy, body/path/raw-JID read denial, numeric-value redaction, schema literal hashing, raw-versus-joined counts, sentinel/orphan references, duplicate-target multiplication, mapping conflicts, unresolved LIDs, device variants, companion multiplicity, missing schemas, fingerprint determinism, quoted identifiers, virtual/shadow exclusion, coherent snapshot preconditions, resource bounds, changing inputs, private report permissions and sanitized CLI failures. All fixtures are generated. The installed 0.0.3 CLI also inspected the frozen native Android copy successfully; see [INSPECTION](INSPECTION.md) for observed aggregate results and the untested group/modern-type cases. No phone operation was needed.

## Source-only implementation validation

The source/diagnostics portion has **50 passing tests**: the original 15 diagnostics cases and 35 source/decryption cases. All source fixtures contain generated SQLite rows and a clearly synthetic key. Fixture encryption uses independent stdlib HMAC derivation and cryptography AESGCM; the adapter uses wa-crypt-tools header/key handling and Cryptodome GCM verification. No real messages, identifiers or keys enter the suite.

Coverage includes checksum/tag-only layouts, compressed/raw SQLite, remote/local hash agreement, source changes, bad copies, explicit path validation and shell-injection prevention, crypt14 rejection, wrong keys, recomputed-checksum tampering, truncation, output-size/compression limits, low disk space, sanitized write failures, private key files, logging suppression, CLI reports and preservation of unrelated outputs. A regression demonstrates that installed upstream 0.1.0 can return bytes after bad authentication; another test ensures the engine never invokes that permissive method.

These tests establish synthetic behavior, not compatibility with every current backup header. Native crypt15 extraction/decryption also passed on 2026-10-17 on the realme Android 16 test phone with WhatsApp 2.26.40.76. The 119,655-byte encrypted input authenticated and yielded a 1,613,824-byte SQLite database: 297 tables, 121 raw message rows, 48 chat rows, 19 media rows, integrity `ok` and zero declared foreign-key violations. Independent post-run source/output hashes match the private report. The phone remained offline according to the user's preparation; no converter, real-device restore, media-file migration or cloud round trip was tested. Wrong-key/corruption rejection is established by synthetic tests, not additional destructive experiments on this phone.

## Original Phase 0 validation and common checks

Run from the project directory:

```sh
.venv/bin/python -m pytest -q
.venv/bin/python -m pip check
.venv/bin/wamigrate doctor --offline --no-report
.venv/bin/wamigrate doctor
```

The final command requires normal host USB access. Sandboxed processes can fail to start ADB or access usbmuxd; this is not evidence of a missing device. Exit 1 means a required check failed; with no connected phones it is expected. Exit 2 means invalid arguments or an operational/report error. Offline exit 0 certifies only the requested host checks; source/restore readiness remains false. Warnings do not change exit status.

The 15 initial tests exercise authorized/unauthorized/multiple targets, explicit selection, offline mode, unavailable tools, malformed responses, redaction and opt-in identifiers, bounded subprocess timeout, no mutating command path, atomic 0600 reports, rejection of symlink/unrelated report outputs, invalid CLI inputs and no automatic iPhone pairing. The iPhone helper tests use fake clients/services; they do not contact phones. Two helper cases skip if optional pymobiledevice3 is absent. Installed dependency imports and this Mac's live doctor were separately checked. No converter/restore test was run or implied.

## Fixture policy

Only synthetic schemas and consenting controlled-account examples may be committed. No production DB/media/keys/account preferences or phone identifiers in fixtures. Scrubbing text alone is insufficient: JIDs, metadata, timestamps and protobuf blobs may identify people. Keep live fixtures privately on an encrypted volume and publish generated structural fixtures where possible.

Never invent a production schema to make the converter test pass. Synthetic unit fixtures test known invariants, while native exact-build integration fixtures establish compatibility. Keep evidence levels distinct: source inspection, synthetic test, native-store reopen, disposable-device visibility and independent reproduction.

## Device corpus

Generate known cases on controlled accounts and compare source records to native iOS examples:

| Batch | Cases | Acceptance |
| --- | --- | --- |
| Text POC | One incoming/outgoing message, emoji, long text, tied timestamps, stars and archive state | 5–10 exact messages visible locally after restore; no crash; correct order/direction |
| Scale | 100+, then production-like synthetic volume | Bounded memory; reconciliation; deterministic IDs; retry does not duplicate scratch output |
| Groups | Creation/subject, several senders, admin, removed member, LID-only member, inactive group | Correct sender display and state; old/new group history and new messaging work |
| Media | Image/caption, video, voice note, PDF, sticker, thumbnail, missing attachment | Open/play locally; paths/digests match; missing files reported |
| Modern | Contact, location, reply, reaction, poll, expiration metadata, view-once | Explicit supported behavior or counted unsupported outcome; preserve privacy semantics |
| Merge | Same/different identity aliases, duplicate and overlapping IDs/times, existing native history | No unrelated-row loss, deterministic dedup/conflict handling and rollback |

Feature phase 1 preserves captions as text with explicit placeholders when appropriate, without claiming attachments are migrated. Groups may share parser/IR work early, but require their own later device acceptance; 1:1 success never certifies groups.

## Failure injection

Before restore code is enabled, test wrong keys, truncated/corrupt crypt15, compression bombs/output bounds, disk exhaustion, interrupted extraction, missing/corrupt payloads, wrong backup passwords, invalid keyed archives/UIDs, active-account ambiguity, unknown schema/type, duplicate/conflicting identities, dangling Core Data links, stale WAL, partial manifest writes, symlink/hardlink path aliasing, phone disconnect and candidate mutation after approval.

Outputs are promoted only after verification; failures must retain the original safety/source and must not leave a candidate marked ready. A failed restore may have changed the device; no automatic retry or success-on-zero shortcut.

## Disposable-device transport experiment

Bind exact Android/iOS/WhatsApp/transport versions. Create unrelated sentinel data on the already-configured test iPhone. Verify safety backup, candidate and rollback. Obtain explicit approval for the exact transport plan. Observe local-only restore, reboot/setup screens, preservation of sentinel data, WhatsApp launch and known messages. Test search, new incoming/outgoing text, group senders and another reboot. Take a second local backup and inspect it. Then exercise rollback and verify the original state.

Treat iOS 26 and 27, supervised/non-supervised, encrypted/unencrypted and root/nested account layouts as separate cases. Do not test an unsupported tuple on the user's important device. Preserve sanitized observations and hashes without bodies or identifiers in the shared report.
