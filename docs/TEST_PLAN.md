# Planned testing and evidence matrix

Latest executed update (2026-10-20): 831 generated tests pass after a restore
preflight review, including actual candidate scope, byte bindings across
confirmation, unknown encryption, future safety dates and UTC normalization.
Historical native results remain separate; the original private work folder is
not currently available for native replay. See [RESTORE](RESTORE.md).


Updated 2026-10-17. This is the forward test plan; [TESTING](TESTING.md) records tests already executed. There are 24 controlled corpus examples and 97 acceptance cases with stable IDs. These IDs are research cases, not names/counts of implemented pytest functions. **Rows are planned acceptance work unless the baseline section explicitly says what is already covered.** A passing synthetic case never establishes device compatibility.

## Baseline and evidence levels

At merged PR #6: 140 pytest cases pass on the original Mac; dependency consistency passes. Generated fixtures exercise doctor, pull, authenticated decryption, inspection, conservative planning, archive projection/verification and semantic evidence. Installed CLI native validation covers one Android 16/WhatsApp 2.26.40.76 snapshot, plus two manual text/direction observations. No native iPhone store, backup, restore, rollback, group migration or attachment transfer has been tested.

| Level | Meaning | What it cannot establish |
| --- | --- | --- |
| L0 | Reviewed pinned implementation/docs/hypothesis | Device compatibility or user-visible success |
| L1 | Automated generated fixture/negative test | Actual WhatsApp schema or device behavior |
| L2 | Read-only native source/store/backup inspection with provenance | In-app visibility or restore safety |
| L3 | Human matched source item with local phone UI | Every row, another build or authenticated instrumentation |
| L4 | Disposable-device conversion/restore/visibility and unrelated-state checks | Other version tuples or guaranteed recovery |
| L5 | Verified rollback and independent reproduction | All future app/OS versions or all unsnapshotted/server state |

Baseline native L2: stable crypt15/decryption/inspection/archive and structural sender/type evidence. Baseline L3: exactly one sent and one received code-0 direct-text sample. Archive aliases remain unverified identity evidence; all migration-ready flags remain false. No L4/L5 evidence exists.

Current targeted-research update: **507 generated tests pass**. Native Size audit verifies 421 saved hashes and valid header lengths: 400 integrity successes, 20 missing collations and one missing module/tokenizer. All 14 regular-WhatsApp discrepancies pass integrity/declared-FK checks; the one other-domain FK finding and 21 unavailable checks remain explicit. Android archive and two human observations replay unchanged; no group examples or primary iPhone baseline. [CURRENT_BACKUP_DECISION](CURRENT_BACKUP_DECISION.md) records the user decision to reuse the capture, unavailable independent storage and unpassed primary/device gates.

Historical 0.0.18 update: 484 generated tests passed. PR #20 is merged; PR #21 comparison changes are carried forward from its feature-branch merge. A native capture completed transport/finalization and both whole-tree checksum reads; remount handling/protected independent copies remain open. Edition-scoped store discovery and full-request wire options have generated regressions. No B-case safety/recovery gate is promoted by those facts; native Size policy and protected independent copies remain open.

## Record results without leaking chats

For each case record: ID, status (`planned`, `in_progress`, `passed`, `failed`, `blocked`, `not_applicable`), evidence level, tool commit/profile version, exact host/device/app build tuple, fixture seed or private dataset/run reference, input/candidate/catalog hashes, expected aggregate invariants, actual counts, failure reason and next action. Passing requires the stated oracle, not just exit status. An inapplicable case needs an explicit reason.

Keep phone serials/UDIDs, self identities, message text, names, timestamps that identify a real conversation, attachment paths, keys/passwords, complete snapshots and screenshots in protected local artifacts only. Sanitized GitHub summaries contain fixed reason codes/counts/versions and generated examples. Never upload private reports wholesale. Hashes/row fingerprints are not anonymization; retain sensitive bindings locally.

Do not reset the phone between cases to hide a failed no-reset experiment. Record the starting/ending app/device state and earlier experiments that may affect interpretation. Stop after partial restore failure; retry is a new reviewed action.

## Controlled message corpus

Current Android-only track: [four offline self-chat variants](ANDROID_CONTROLLED_CASES.md)
of K01/K03/K13/K12. The 128-row authenticated source contains all four private
candidates and one quote row; the star and unique same-chat reply/target fields
are corroborated with UI evidence. Exact emoji/time UI comparison and self
identity remain open. [Source observations](ANDROID_SELF_CHAT_RESULTS.md) distinguish
these findings from global corpus acceptance. The [observer tests](ANDROID_QUOTE_STAR.md)
now pass (66 new; 607 total), with installed CLI/API native replay and unchanged
source/archive hashes. The [private relationship ledger](SOURCE_RELATIONSHIPS.md) now passes 50 new tests
(657 total) and installed three-source creation/verification. The [source-only adapter](NORMALIZED_RELATIONSHIPS.md) now passes 58 additional
cases (715 total; 734 with the 0.0.23 [source preview](SOURCE_PREVIEW.md)), installed CLI and independent three-source replay, retaining
conservative dispositions and exact input bytes. Candidates are not approved
relationships. All prior 127 message rows remain unchanged. The exact-source
archive is independently verified; no profile or iPhone rule is promoted. No
further phone backup/key entry is needed for those local tests.

A concrete [K01–K24 synthetic recipe](../fixtures/native-corpus-plan-v1.json) and [controlled-device sequence](CONTROLLED_DEVICE_PLAN.md) are prepared. Every case is planned/not executed; listed media assets are requirements only. No recipe authorizes phone/account/network state changes.

Use generated schemas for unit tests. For native acceptance, a consenting controlled-account pair prepares synthetic, uniquely identifiable content with a private case ledger and known ordering. Do not use someone's multi-year history first. A regular source app can contain business/template interactions without being WhatsApp Business; do not infer code meaning from the app edition.

The original snapshot lacks groups/stars/replies/polls/reactions. Keep the test phone offline now. Prepare new network-dependent cases only after the queued cloud backup has been safely resolved with the user; do not assume “Never” scheduling cancels a manual upload. Each new source backup receives a fresh run/hash, never overwrites the original, and gets its own evidence. Coordinate snapshots so messages arriving during backup/registration are not silently lost.

| Corpus ID | Known example | Required native comparison |
| --- | --- | --- |
| K01 | Single plain outgoing text | Correct author, text, date/time and direct session |
| K02 | Plain incoming text | Correct peer/sender, direction and session |
| K03 | Emoji, combining marks, RTL and non-Latin text | Exact Unicode without corruption; safe terminal display |
| K04 | Long/multiline/empty-like text and links | Exact supported content; no truncation or executing controls |
| K05 | Image | Local file/thumbnail and correct message relationship |
| K06 | Image caption | Caption separate from attachment; no text/media misclassification |
| K07 | Video | Local playback, thumbnail, duration/orientation where supported |
| K08 | Voice note | Local playback and native message type |
| K09 | PDF/document | Original name/bytes and offline open |
| K10 | Shared contact | Correct structured contact or explicit unsupported outcome |
| K11 | Location | Correct coordinate/type; static/live distinctions explicit |
| K12 | Reply | Correct referenced message/sender, including absent target |
| K13 | Starred text | Native star indicator and search/list consistency |
| K14 | Group creation/subject | Correct group session and metadata evidence |
| K15 | Group messages from several senders | Historical sender display, including self |
| K16 | Removed member/inactive group | Historical messages survive without fabricating current membership |
| K17 | Reactions | Correct target/actor/state or explicit unsupported outcome |
| K18 | Poll and vote changes | Correct state/relationships or explicit unsupported outcome |
| K19 | Archived chat | Correct archive state and new-message behavior |
| K20 | Stickers | Correct file/type/thumbnail and offline rendering |
| K21 | Same timestamp, out-of-order arrival, old/new boundaries | Stable ordering and correct last-message pointers |
| K22 | Edit/revoke/disappearing metadata | Respect current visibility/expiry; never resurrect by default |
| K23 | LID-only/phone alias/device variant/hidden-number peer | Explicit identity evidence, no guessed phone mapping |
| K24 | System notice and call entry alongside user texts | Context dispatch; no fake user text or wrong sender |

## Host, extraction and cryptography

Existing L1 tests cover many A/C cases; only the baseline tuple has native extraction/decryption evidence. Other versions and broader corruption/resource cases remain separate acceptance work.

| ID | Case / required oracle | Minimum evidence for scope claim |
| --- | --- | --- |
| A01 | Missing/unauthorized/offline/multiple Androids: no implicit selection or mutation | L1; L2 for each real USB profile |
| A02 | Android/media, account subdirectory, alternate storage/OEM and permissions: discover bounded paths or report unsupported | L1 + L2 per tuple |
| A03 | Explicit regular-WhatsApp package/build/user profile; Business/ambiguous account rejected | L1 + L2 |
| A04 | Copy stable fresh crypt15: before/after source metadata and source/local hashes agree | L1 + L2 |
| A05 | File changes/disconnect/read failure/truncation mid-copy: no completed output | L1; controlled hardware disruption later |
| A06 | Existing/symlink/hardlink/special-file/injected paths: no overwrite, escape or command injection | L1 |
| A07 | Local-only backup preparation on actual UI/build: no cloud-upload workaround | Manual L2 procedure; unknown network effects block claim |
| A08 | Insufficient disk/timeout/cancellation: bounded failure, retained earlier runs | L1 |
| C01 | Correct key/header/layout/compression: authenticated SQLite, expected counts/hash | L1 + native L2 |
| C02 | Wrong key/bad tag/recomputed checksum/truncated/corrupt ciphertext: no promoted plaintext | Independent-implementation L1 fixtures |
| C03 | Compression bomb/large output/header/resource bounds: fail closed, no uncontrolled allocation | L1 |
| C04 | Permissive upstream decrypt never called; logs/exceptions/argv/env contain no keys | L1 regression and code audit |
| C05 | Key prompt/protected descriptor/files, cancellation: no persisted secret or partial-success artifact | L1; manual local prompt usability |
| C06 | New crypt header/dependency release: isolate pin, repeat authenticated fixtures before adoption | L0 + L1 + native L2 |

## Preservation and interpretation

P cases have broad existing L1 coverage and the stated current native L2 archive result; I cases remain capability acceptance work even where current semantic tests overlap.

| ID | Case / required oracle | Gate |
| --- | --- | --- |
| P01 | Frozen snapshot/source/WAL changes: coherent read or explicit refusal; never drop committed WAL | L1 + native L2 |
| P02 | Empty/unknown/future tables, virtual/shadow data, hidden columns, triggers: retained bytes; no unsafe execution | L1 |
| P03 | NULL/TEXT/BLOB/64-bit/REAL/invalid UTF-8 lossless round trip | L1 |
| P04 | Every raw row, empty chat, unknown sender and alias retained; dispositions sum to raw total | L1 + L2 |
| P05 | Tampered source/archive/schema/payload/link/report and incomplete bundle fail independent verification | L1 |
| P06 | Retry in a fresh run: stable IDs for same source/format, no old artifact modification | L1 |
| P07 | Private permissions, safe staging, bounded SQL/report/disk failure, sanitized errors | L1 |
| I01 | Profile/build/schema/evidence binding: unknown profile never silently selected | L1 + L2 |
| I02 | Record category before direction: system `from_me=1` not a user-sent text | L1 + L2/L3 native categories |
| I03 | Self-account missing/conflicting/device/LID evidence: unresolved; no frequency/name heuristic | L1 + protected native L2 |
| I04 | Incoming direct sender: explicit peer/verified alias/scoped fallback; conflicting or ambiguous links unresolved | L1 + native L2/L3 |
| I05 | Zero/NULL/negative/real-zero-ID sender, missing chat, sentinel: distinguish cases without invented contacts | L1 + L2 |
| I06 | PN/LID/hosted/device variants and conflicting mappings: preserve namespaces and provenance | L1 + native L2/L3 |
| I07 | Human review skip/contradiction/stale source, private replay: never global promotion; terminal controls escaped | L1 + scoped L3; current two samples only |
| I08 | Separate versioned interpretation leaves archive v1 verifiable; all row outcomes reconcile | L1 + L2 |

I07 update (0.0.24): observations can be rebound only to rows proven identical with their full context ([OBSERVATION_REBIND](OBSERVATION_REBIND.md)). Still the same two human samples, with no new review. The self-chat is not distinguished by profile v1 (open).

Status at 0.0.7 (`android-direct-text-v1`): I01, I02, I04, I05, I07 and I08 have L1 coverage plus native L2/L3 for the direct-text shape only. I06 covers PN/LID provenance and conflicting edges; device variants and hosted identities remain planned. I03 is partial: no heuristic is used and outgoing direct text uses an owner role, but no self-identity evidence contract exists. Details: [INTERPRETATION](INTERPRETATION.md).

## Native iOS schema and backup artifacts

Current native L2 evidence is companion-only: N01 metadata, partial N02/N03 discovery and partial N05 candidate structural diagnostics. These do not establish a primary/active-account conversion baseline. See [IOS_RESEARCH](IOS_RESEARCH.md). The production Android has not been extracted and the test source is not a bound migration pair. Generated database tests cannot establish WhatsApp's production schema. In particular, never make a “passing” fixture by inventing missing Core Data relationships.

| ID | Case / required oracle | Gate |
| --- | --- | --- |
| N01 | Exact model/OS build/app build and existing trust captured; no autopair/update/registration | L1 probe + native L2 |
| N02 | Manifest domains and root/nested account stores: authoritative active-account discovery; ambiguity blocks | L1 + native L2 |
| N03 | All companion stores/media paths and coherent sidecars discovered for active account | L2 |
| N04 | Native incoming/outgoing/direct/system/group seeds: required attributes and relationships evidenced | L2 + L3 |
| N05 | Entity IDs/inheritance/PK counters/nullable links/last-message pointers: explicit invariant queries | L1 logic + native L2 |
| N06 | Matching IPA/model exact-build check and store reopen where available; mismatch blocks that path | L2; resource stays private |
| N07 | App/schema update or inactive root store: profile invalidated; never select by size/mtime | L1 + L2 |
| B01 | Full backup completion/status/payload coverage and target binding independently verified | L1 + native L2 |
| B02 | Safety/pristine working/candidate paths separate; reject symlink/shared inode/hardlink alias | L1 + local filesystem checks |
| B03 | Safety checksum catalog, read-only/immutable guard and independent protected copy; edits detected | L1 + native L2 |
| B04 | Encrypted password/keybag/manifest/payload codec correct; wrong password fails without leak | L1 + native L2, distinct from unencrypted. **0.0.25: L1 passed** with an independent test-side encoder ([ENCRYPTED_BACKUPS](ENCRYPTED_BACKUPS.md)); native L2 pending an encrypted real backup |
| B05 | MBFile UID graph/directory entries/size/digest/protection metadata round-trip | Independent L1 codec oracle + native L2 |
| B06 | File-ID derivation and payload layout validated from observed backups, no fixed WhatsApp ID/path | L1 + L2 |
| B07 | Working copy retains unrelated payloads/metadata; manifest and payload writes consistent | L1 + native L2 |
| B08 | Disk-full/interruption/stale WAL/disconnect: incomplete candidate never ready; prior copies survive | L1, controlled native cases later |
| B09 | Final candidate reopen/decrypt/integrity/catalog/semantic checks independent of writer | L1 + native L2 |
| B10 | Input/candidate mutation after plan: invalidate approval; hash-bound target plan | L1 before device restore |

Status at 0.0.9: the generated reader suite also covers U02 report basename/domain privacy and B08 ordinary payload/filesystem change detection, including restored mtime. This is a metadata guard, not B03 safety catalog creation or payload-digest verification. No native L2 evidence was added.

Status at 0.0.8 (read-only reader): B01 (status, payload coverage), B05 (MBFile decoding only, no round trip) and B06 (file-ID derivation, payload layout, no fixed WhatsApp ID) have L1 coverage on generated backups. B04 is detected and refused only. No native L2 yet. See [BACKUP_READER](BACKUP_READER.md).

Status at 0.0.12: 14 observer regressions exercise role/privacy/metadata/link boundaries. The catalog creation and independent reread cover the checksum portion of B03 on this capture, before SSD remount. B03 remains incomplete: no protected independent full safety copy or recovery test. Current selected-reference SHA-256 matches the historical catalog; that is not a new full-tree pass. B01/B05 remain partial (IsFullBackup=false and 421 Size differences are preserved). No N04/N06 or W/D gate is promoted.

Status at 0.0.13: 18 additional L1 cases and scoped L2 companion observations cover explicit LID pair ambiguity/coverage and group context, extending partial N05 only. A many-LID phone candidate is not collapsed; NULL member links remain accounted. Sender/type/member-state meanings, primary baseline and same-account binding remain unverified. No G/W/D acceptance gate passes from those counts. See [IOS_IDENTITY_CONTEXT](IOS_IDENTITY_CONTEXT.md).

Status at 0.0.14: 25 additional L1 cases cover candidate inheritance/root counters, malformed/duplicate metadata, unknown tables/entities, bounds, joint context reconciliation, duplicate target protection and denied message-text reads. Native L2 companion references have 15 roots/13 compared counters/zero below observed, plus 14,052 messages in 81 cells. N05 remains partial: no native inheritance sample or proven allocator. N04 sender/type UI semantics, primary baseline and W/D gates remain open. See [IOS_ALLOCATION_CONTEXT](IOS_ALLOCATION_CONTEXT.md) and [CONVERSION_CONTRACT](CONVERSION_CONTRACT.md).

Status at 0.0.15: 38 additional L1 cases cover fixed-field storage/null and constraint privacy, timestamp hypothesis bounds/overlap/nonfinite/extreme/fractional values, pointer owner/target ambiguity, ties/sort/date discrepancies, unavailable shapes, source preservation, bounds, denied text reads, profile binding changes/non-promotion and sidecar refusal/preservation. Native companion-only L2 observations extend partial N05; source/schema binding changes cover only the receipt aspect of N07, not installed-build or active-store detection. N04/N06/primary/UI and W/D gates remain open. See [IOS_FIELD_ORDERING](IOS_FIELD_ORDERING.md), [IOS_EVIDENCE_PROFILE](IOS_EVIDENCE_PROFILE.md).

Status at 0.0.16: 31 generated topology cases cover typed/duplicate/missing parent/media edges, iterative cycles/self/tails, cross-session and shared/conflicting reverse links, unavailable contexts, bounds, privacy, unchanged sources and independent row reconciliation. Companion-only L2: 135 same-session parent candidates/no cycles, 12,776 reciprocal media pairs/no shared targets, 81 contexts reconcile 14,052 messages. Reply/file meanings remain unverified. Partial N05 only; no native K/W/D/G/M or scale migration acceptance. The user reconfirmed no separate primary test iPhone. See [IOS_TOPOLOGY](IOS_TOPOLOGY.md).

Status at 0.0.17: 35 generated comparison tests cover saved path/kind/length/digest equality, metadata drift, stale sources with false freshness, malformed/aliased/mutated input refusal, limits and private receipts/CLI exit codes. This supports an explicit content-comparison portion of B03 only at L1. No actual safety copy, current native source comparison, remount waiver, protection, independent failure domain or recovery evidence added. See [BACKUP_COMPARISON](BACKUP_COMPARISON.md).

Status at 0.0.18: 17 new remount cases exercise current-byte reads, non-device metadata strictness, root/path preservation, no historical binding rewrite, malformed/changed evidence refusal, unchanged original strict verifier and private CLI results. Worker generated smoke also passed replay/lock refusal. Native original-capture audit passed in 2,154 seconds: all 134,430 files/136,850,567,056 bytes and non-device metadata match saved catalog, with original evidence unchanged. This adds current-content L2 evidence only; full B03/stable identity/protection/recovery and W/D gates remain incomplete. See [BACKUP_REMOUNT](BACKUP_REMOUNT.md).

## Scratch conversion and disposable-device experiments

All W/D migration cases are planned. Tests may create synthetic scratch databases, but production output must use a native exact-build baseline. Device restore/recovery requires the concrete approval and safety gates in [SAFETY](SAFETY.md).

| ID | Case / required oracle | Gate |
| --- | --- | --- |
| W01 | Insert 5–10 direct texts into copy: content/direction/identity/session exact | L1 mapping + native L2 |
| W02 | Core Data keys/entities/counters and all link/reverse-link invariants valid | L1 + native L2; matching model reopen if available |
| W03 | Unicode/timestamp timezone/ties/earliest/latest/preview/session counters correct | L1 + native L2 |
| W04 | Preserve native seed/schema/metadata/unknown values; no copied crypto or duplicate stanza state | L1 + L2 |
| W05 | Unsupported source cases fully accounted; meaningful existing target history blocks POC | L1 + L2 |
| W06 | Retry/cancel/failure: no source/baseline change, no duplicate candidate mutation | L1 + L2 |
| D01 | Target/version/supervision/Find My/trust/backup scope actual, plan reviewed before restore | L2 + explicit user confirmation |
| D02 | Controlled unmodified-backup recovery drill: original app/unrelated canaries restored | L4/L5 on disposable tuple |
| D03 | Candidate local restore: no factory reset/cloud fallback; unexpected setup/erase behavior stops claim | L4 |
| D04 | WhatsApp opens and exact 5–10 messages visible with correct direction/order/Unicode | L4 + private manual UI ledger |
| D05 | Oldest/newest search/session preview/star/archive behavior and new messaging consistent | L4 for declared supported features |
| D06 | Reboot persistence and second local backup reconcile messages/links with candidate | L4 + independent L2 inspection |
| D07 | Unrelated local contacts/notes/photos/settings/apps canaries survive as applicable | L4; record backup exclusions/server state |
| D08 | Controlled failure response: no automatic retry/erase/re-registration; recovery independently verified | L1 response logic + reviewed disposable recovery |
| D09 | Rollback to safety via separate recovery copy; known original data restored and losses since snapshot explained | L5; not proof of server/eSIM/cloud state recovery |

## Expansion: groups, scale, media, modern types and merging

All native migration cases below are planned, including cases partially represented by generated group fixtures today.

| ID | Case / required oracle | Gate |
| --- | --- | --- |
| G01 | Group ID/subject/session/creation evidence and last-message pointers correct | L1 + native L2/L4 |
| G02 | Incoming member/self messages and PN/LID senders shown correctly | L1 + native L3/L4 |
| G03 | Removed/left/historical sender independent of current membership | L1 + native L4 |
| G04 | Admin/current/inactive state and group metadata not fabricated | L1 + native L2/L4 |
| G05 | Missing/hidden-number member and ambiguous alias remain explicit; no wrong attribution | L1 + native L4 |
| G06 | Group oldest/latest/search/new messages/reboot/second backup and rollback verified | L4/L5 |
| S01 | 100+ known texts reconcile fully and remain usable | L1 scale + native L4 |
| S02 | Large generated history, e.g. 300,000+ rows: exact accounting, no memory blowup | Measured L1; L4 only if actually tested |
| S03 | Many chats/groups/aliases/media and timestamp ties: deterministic ordering/resources | Measured L1 + native samples |
| S04 | Retry/interruption/low space with large input: no prior output loss or duplicates | L1 |
| M01 | Images/captions/thumbnails: exact file hash, target links and offline preview | L1 + native L4 |
| M02 | Videos: copy/hash, metadata and offline playback | L1 + native L4 |
| M03 | Voice notes: native type, duration and offline playback | L1 + native L4 |
| M04 | Documents: safe names/MIME/bytes and offline open | L1 + native L4 |
| M05 | Stickers: format/native rendering/thumbnail | L1 + native L4 |
| M06 | Missing/corrupt/duplicate/path-traversal media: explicit outcome; no escape/leak | L1 + native availability samples |
| M07 | Media after reboot/second backup/recovery; original source retained | L4/L5 |
| X01 | Replies: valid/missing/cross-chat target and quoted sender identity | L1 + native L4 |
| X02 | Reactions: actor/target/add/remove and alias changes | L1 + native L4 |
| X03 | Polls: question/options/votes/change state; unsupported opaque state preserved | L1 + native L4 |
| X04 | Static/live location and contact cards: semantic fields or explicit unsupported outcome | L1 + native L4 |
| X05 | Disappearing/view-once/expiry/revoke/edit: no default resurrection or policy fabrication | L1 + controlled native L4 |
| X06 | Template/business/system/call categories: no unknown-to-text flattening | L1 + native L2/L3/L4 per supported type |
| X07 | Unknown future types preserved and reconciled, compatibility profile fails safely | L1 + new-build L2 |
| E01 | Same account binding and phone/LID/device identity conflicts | L1 + native L2 |
| E02 | Exact duplicate/overlap/edit conflicts use proven scoped IDs, never body/time alone | L1 + native L4 |
| E03 | Same group/chat represented differently and PK collisions: no duplicate/lost sessions | L1 + native L4 |
| E04 | Preserve all preexisting native history/seed/relationships/media/unrelated device data | L1 + native L4 |
| E05 | Idempotent retry, tie ordering and explicit conflict policy | L1 + native L4 |
| E06 | Merged-history rollback and second-backup reconciliation | L5 |
| U01 | Clean-machine pinned setup and dependency/license notices | Independent reproduction |
| U02 | No secrets/content in argv/env/logs/reports/telemetry/crash output; no network chat processing | L1 audit + runtime observation |
| U03 | Measured disk budget, workspace ownership/encryption guidance and cancellation recovery | L1 + clean-machine/local-volume check |
| U04 | Cleanup previews only owned runs, refuses broad/aliased paths, explicit deletion confirmation | L1 before feature release |
| U05 | SwiftUI engine contract/events and truthful readiness/errors; no UI-owned conversion rules | L1 after reliable CLI |
| U06 | Published exact tuple/feature matrix and independent no-reset/local-only reproduction | L5 for each advertised tuple |

## Running and reporting work

Use meaningful tests for the change, then the required project suite/dependency checks. Installed CLI tests need regular package reinstall after source edits; see [HANDOFF](HANDOFF.md). Keep native acceptance reports private and commit only sanitized conclusions with exact scope. Do not equate planned IDs with automated test count or mark an entire table passed because one related fixture passed.

A feature is claimable only when its declared native/build/backup scope meets the gate. Unknown active account, unsupported required schema/identity, missing safety copy, failed candidate verification, pending cloud-upload risk or absent explicit restore approval blocks the dependent operation. Continue independent synthetic/design work where possible. Record the blocker; do not bypass it with root, cloud, reset, guessed values or a paid tool.
