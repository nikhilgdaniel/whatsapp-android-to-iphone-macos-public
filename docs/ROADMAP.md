# Complete research and implementation roadmap

Latest 2026-10-20: 0.0.29 closes three reproduced restore-preflight gaps and adds
full candidate binding across confirmation (831 local tests). See
[RESTORE](RESTORE.md) and [HANDOFF](HANDOFF.md). The original private work folder
is unavailable in this session; locate existing native inputs/backups before
Stage 3. No device step was performed or approved by this review.


Updated 2026-10-19. Current checkpoint: [HANDOFF](HANDOFF.md). Technical pipeline: [ARCHITECTURE](ARCHITECTURE.md). Test cases: [TEST_PLAN](TEST_PLAN.md). Safety requirements: [SAFETY](SAFETY.md). The phases below are a proposed work sequence; future device operations need their stated prerequisites and authorization.

## Status and dependencies

| Phase | State | Required result before advancing |
| --- | --- | --- |
| R0 Audit/environment/doctor | Complete for initial host | Pinned source audit, usable local tools and read-only diagnostics |
| R1 Extract/decrypt | Passed on one Android tuple | Stable protected source; authenticated plaintext; no source changes |
| R2 Inspect/preserve | Passed on current snapshot | Counted source and exact-source archive independently verified |
| R3 Interpret identities/types | Profile v1 implemented for direct text; other categories pending native evidence | Versioned profile; honest unsupported outcomes; self/sender evidence |
| R4 Inspect native iOS baseline | Companion structural observer, LID/group and hierarchy/joint-context/date/field/order/parent/media research implemented/native reads done; primary baseline unavailable | Exact build/account/domain/model evidence and native controlled samples |
| R5 Implement backup safety/codecs | WhatsApp-only candidate builder implemented (0.0.27, [BACKUP_BUILDER](BACKUP_BUILDER.md)). Read-only unencrypted reader and report/change-guard hardening implemented (generated backups); interrupted-manifest audit and fresh-only preservation adapter implemented/tested on generated data and real host SSD; native adapter capture/finalization completed; whole-capture creation+independent reread completed before remount, role-bound reference inspected; protected verified safety copies, encrypted codec and writer not started | Full untouched safety/pristine working copies, independent verification |
| R6 Build scratch text converter | v0 implemented (prepend-only direct text, independent verifier; [CONVERTER_V0](CONVERTER_V0.md)); app visibility unverified | 5–10 validated scratch messages using the real target schema |
| R7 Prove local transport/rollback | Guarded restore command implemented (0.0.28, [RESTORE](RESTORE.md)); first device test pending user go-ahead | Disposable-device no-reset/local-only visibility and recovery evidence |
| R8 Expand text/scale/groups | Not started | 100+ text then large history; independent group acceptance |
| R9 Media | Not started | Local attachment availability, paths/relationships and device playback |
| R10 Modern message semantics | Not started | Explicit support/unsupported behavior per feature |
| R11 Existing-history merge | Deferred | Both histories preserved; tested identity/dedup/conflict policy |
| R12 Product/GUI/distribution | Deferred | Reliable CLI, documented support matrix and protected engine interface |

R3 and offline R5 codec research can progress without a connected iPhone. R4 needs a consenting disposable target. Any target registration requires verified Android source and a pre-registration iPhone safety backup; the existence of an archive is insufficient. Build R5 before acquiring a registered native working baseline if that requires a state change. No phase authorizes a restore by itself.

## R0: audit and environment

Delivered: all ten requested projects plus the relevant watoi fork reviewed at pinned commits; doctor, Python environment and tool inventory; architecture/safety documents. Primary evidence and maintenance assessments are in [RESEARCH](RESEARCH.md).

Maintain: detect actual versions each run; preserve exact dependency/repository pins. Full Xcode and matching IPA acquisition are conditional future dependencies. Do not install them simply to match an assumed recipe. Refresh volatile upstream claims only when relevant and retain the dated audit rather than overwriting it silently.

## R1: stable Android extraction and authenticated decryption

Delivered on Android 16 / WhatsApp 2.26.40.76: bounded discovery of accessible scoped-storage crypt15, explicit selection, stable source/local hash checks, hidden local key input, authenticate-before-plaintext, SQLite checks and private reports. See [SOURCE_COMMANDS](SOURCE_COMMANDS.md) and [MILESTONE_1_RESULTS](MILESTONE_1_RESULTS.md).

Remaining compatibility: Android 15, another Android 16 OEM/storage profile, large backups and future headers/builds. Test exported-key workflows without cloud upload on each tuple. Password/passkey flows are not implemented raw-key substitutes. Never root/downgrade/uninstall to force access. Test A01–A08/C01–C06.

## R2: inspect and preserve every raw row

Delivered: schema fingerprint, aggregate reference/identity analysis, dry-run reconciliation and private archive v1. Native 121-row source is preserved including unknowns and the sentinel candidate. All raw identity/device aliases survive. No complete semantic model is claimed.

Keep archive v1 stable. New profiles/representations must have explicit format versions and their own verifier. Preserve source bytes for future reinterpretation; count exclusions and errors instead of dropping rows. Test P01–P07 and retention invariants when new code is introduced.

## R3: versioned semantic interpretation — immediate next work

Current 2026-10-20: the [combined source preview](SOURCE_PREVIEW.md) (0.0.23, 734 tests) joins verified archive v1 and adapter v1 by exact source; native 128-row run reconciles with no promotion. Earlier: [source-only relationship adapter v1](NORMALIZED_RELATIONSHIPS.md)
is implemented in 0.0.22 over independently verified relationship-v1 bundles.
All 715 tests pass (58 new); dependency consistency, installed CLI and API
three-source independent replay pass. Exact input bundles and conservative
message dispositions are retained. Sources, relationship bundles and archive v1
remain unchanged; candidates stay structural-only/unresolved with no semantic
promotion. Early copy-metadata change failures are retained/documented; scratch
verification leaves original-input guards strict. Next: read-only combined source
preview joined to archive v1 by exact source/dataset, explicit exclusions and no
approved targets. No new device capture, key or iPhone action.

Deliver a separate interpretation layer/report over preserved source evidence. Suggested shape: profile ID/version; exact schema/app evidence binding; supported record predicates; evidence provenance; raw row → category/direction/sender-resolution/disposition ledger. Names/field layout remain a design choice, not an already-implemented API.

1. Separate system, user text, media/template and unknown records before interpreting direction flags. Never use an `ELSE text` default.
2. Define self-account evidence and reject missing/conflicting candidates. Namespace/device identity and phone/LID links stay explicit. An unambiguous direct chat may support a scoped peer-sender rule; group senders never come from a chat peer fallback.
3. Use code-0 UI evidence narrowly. Preserve distinction between observed samples and inferred rules. Changed builds/schema invalidate automatic selection until reviewed; a matching schema fingerprint does not independently prove meanings.
4. Preserve private source payloads and unresolved records while producing safe aggregate counts. Emit no phone numbers or contents in reports/logs.
5. Test all self/peer/group/alias/collision cases synthetically; replay current native observations; reverify the unchanged archive. No iOS-ready flag until required target semantics are known.

Exit: I01–I08 pass for the declared profile, exact accounting and documented unresolved cases. Self evidence may remain a stated blocker while independent profile work proceeds. No phone network change is needed.

## R4: exact-build native iOS evidence

The user-facing steps through expansion are tracked in [CONTROLLED_DEVICE_PLAN](CONTROLLED_DEVICE_PLAN.md). Parent/media local checks are complete for the explicit companion questions; a 24-case native recipe is prepared but unexecuted. Only the companion-mode reference iPhone is available, reconfirmed by the user. Primary baseline, scratch conversion and device acceptance/expansion remain blocked on controlled hardware and native rules.

Current evidence is companion-only: [IOS_RESEARCH](IOS_RESEARCH.md). The user has no disposable iPhone; their real Android has not been extracted. The 121-row disposable Android snapshot and companion iPhone are not a validated migration pair. Native role/schema observations may advance research; no primary conversion profile or restore is authorized by them.

First capture read-only model, iOS version/build, WhatsApp version/build and existing trust state. Do not register/reinstall/update merely to obtain a convenient schema. If fresh native examples require registration or new messaging, complete source/safety requirements and agree on that controlled device step first.

From a verified local backup, discover all WhatsApp domains/paths dynamically. Determine authoritative active account; a root `ChatStorage.sqlite` may be inactive alongside `data/<account>/`. Inventory ChatStorage/Contacts/LID/companions/sidecars where present. Stop if active selection is ambiguous.

Compare native examples for incoming/outgoing text, direct/group, empty/nonempty sessions, Unicode, timestamps, ties, stars and archive state. Examine entity IDs, inheritance, counters, links, last-message/preview/date values and opaque fields. If a matching IPA/model is available through user-managed authentication, verify exact build/model compatibility; never commit proprietary resources or credentials.

The implemented [structural evidence receipt](IOS_EVIDENCE_PROFILE.md) and [date/field/order audits](IOS_FIELD_ORDERING.md) bind observations only; they do not satisfy semantic/native-primary gates.

Deliver a sanitized schema profile with provenance, required invariants, unknowns and native example mapping kept privately. SQL integrity alone is insufficient. Test N01–N07. No target DB writer until invariants are evidenced.

## R5: backup manager and codecs

Current decision: [use the existing capture](CURRENT_BACKUP_DECISION.md), with no new phone backup merely to change a flag. Targeted Size audits verify 421 saved hashes and header lengths; 400 integrity checks pass, 21 need missing host SQLite features. All 14 regular-WhatsApp discrepancies pass integrity with no declared-FK violations. Source interpretation was reverified on all 121 rows. Only this SSD and the companion-mode reference iPhone are available, so independent safety copy and primary-baseline steps are blocked by resources; no permission or data fixes are implied.

[Explicit remount audit](BACKUP_REMOUNT.md) now re-reads current contents without changing historical binding or strict verification. Native audit passed on the existing completed capture in 2,154 seconds (134,430 files / 136,850,567,056 bytes). No new capture; worker ended. Stable-volume identity/protected safety/Size/full-flag/recovery remain open; do not repeat the read for status.

[Saved-catalog comparison](BACKUP_COMPARISON.md) is implemented/tested on generated trees in 0.0.17. Matching recorded paths/digests does not establish current source bytes, protected copies, independent storage or recovery. Native copy validation and strict remount identity remain open.

A new native capture has completed transport/finalization, while the old interrupted capture is retained unchanged. See [NATIVE_CAPTURE](NATIVE_CAPTURE.md). [FINALIZATION](FINALIZATION.md) implements the preservation-aware host fix and more conservative storage budgeting; The whole-tree catalog and independent reread completed ([BACKUP_CATALOG](BACKUP_CATALOG.md)); remount identity and protected independent safety-copy verification remain open. Regular/Business discovery is separated, and a missing full-request wire option is fixed for future attempts. SQLite Size policy, exact regular-account evidence, full-flag interpretation and safety protection remain open. Readable staged files do not satisfy the safety gate.

Implement full backup capture and immutable safety catalog first; preserve the whole backup set and independently protected copy. Distinguish pre-registration safety, pristine native working baseline and editable candidate. Size storage from measured bytes with headroom; no hardlink aliasing between roles. Verify passwords locally for encrypted backups; never log or persist them.

Implement manifest discovery and MBFile keyed-archive decoding by UID graph. Verify observed file-ID derivation, parent/root entries, payload locations, lengths/digests, protection classes and encrypted/unencrypted manifest/keybag formats separately. Build round-trip synthetic tests and compare unchanged backups with independent tools. Do not assume payload replacement plus Size editing is enough.

Deliver candidate journal, interruption recovery, atomic completion record, frozen candidate catalog and verifier. A verified source archive cannot substitute for this. Test B01–B10. Rollback remains planned until a device recovery drill passes.

## R6: scratch-only text conversion

[CONVERSION_CONTRACT v1](CONVERSION_CONTRACT.md) defines exact inputs, evidence gates CC01–CC12, canonical provenance/dispositions, future writer transaction and verification boundaries. It is a specification, not executable conversion. Current [allocation/context observations](IOS_ALLOCATION_CONTEXT.md) do not satisfy semantic/allocation gates.

Initial destination: disposable iPhone with no meaningful WhatsApp history, while preserving native seed rows and unrelated device state. Use a private copy of the exact active native database; preserve metadata/schema/unknown fields. Allocate Core Data keys/entities correctly with no zero/dangling links, duplicate stanza IDs or copied crypto/account state.

Map 5–10 known incoming/outgoing direct texts: correct identity, source IDs, Unicode, timestamps/order, session counters and last-message pointers. Replies/stars/groups require dedicated mappings; never invent required values to make insertion succeed. Unsupported source rows remain accounted for.

Deliver a separately verified scratch store, comparison report and candidate backup. Reopen with SQLite and the matching model if available; these do not prove app visibility. Test W01–W06, without modifying an original database or phone.

## R7: disposable-device transport and recovery

Before any operation, inspect exact installed transport code/options, USB/trust conditions, supervision, backup encryption and Find My restrictions. Produce a concrete plan showing target binding locally, full candidate hash, actual scope/options, expected reboot/setup behavior, untouched verified safety copy and recovery procedure. Find My/password steps are manual only when actually required. Never use raw restore passthrough or assume pruning a manifest makes restore app-only.

Proposed experiments, each separately gated: backup/verify a controlled device, prove recovery from an unmodified backup on that test device, then restore a 5–10-message candidate. Keep unrelated sentinel device data and check it after every experiment. A full device restore may have wider effects even when the migration candidate changes only WhatsApp data.

Require explicit user confirmation of the exact restore/recovery plan. Revalidate candidate immediately before acting. Stop on unexpected erase/reset/setup requirements rather than quietly weakening the objective. A failed restore may have partially changed the device; no automatic retry, account re-registration or cleanup.

Acceptance: WhatsApp shows the exact messages locally, launches normally, search/order/new messages work, unrelated data survive, persistence survives reboot and a second local backup agrees. No iCloud indexing/reinstall step. Perform and document rollback. Test D01–D09. A failed local-visibility experiment remains failed even if transport exits 0.

## R8: text scale and groups

After direct-text POC passes, progress to 100+ known messages, then production-like synthetic large history (for example 300,000+ rows, a test target rather than a supported capacity claim). Measure runtime, peak memory, allocated disk, temporary amplification and retry behavior. Establish resource budgets from measurements; avoid full-table materialization.

Groups are a separate release gate: subject/ID, participants, historical incoming sender, self, removed members, admin/current/left state, inactive groups and LID-only/hidden-number identities. Do not synthesize a current member list from historical senders. Preserve unknown membership evidence. Real controlled group cases and visual target validation are mandatory; synthetic group tests are not native evidence.

Create groups only after the pending cloud-backup state is safely resolved with the user. Test G01–G06/S01–S04, oldest/newest cases and tied timestamps. Large-row counts never substitute for message-level correctness checks.

## R9: media

Incrementally implement images/captions/thumbnails, videos, voice notes, documents, then stickers. Copy source attachments read-only with safe paths, content hashes and availability tracking. Reconstruct actual target relationships, account-relative paths and indexes from native examples. Resolve duplicates and missing/corrupt files explicitly. Do not imply a metadata row is an available attachment.

Test M01–M07 for local preview/open/playback and offline access after reboot/second backup. Text-only stages label media unsupported/placeholders without claiming attachments transferred. Respect view-once/expiration semantics; no attempt to recover inaccessible private content.

## R10: modern semantics

Add replies, reactions, polls, locations, contacts, disappearing-message metadata and other types separately. Preserve typed relationships and represent missing targets, poll state, edits/revocations and expiry honestly. Encrypted/opaque payload preservation does not mean semantic support. Test X01–X07 and native exact-build examples before advertising each capability.

## R11: merge meaningful destination history

Only after basic migration works. Bind same account explicitly; preserve separate PN/LID/device evidence; scope message identities by chat/direction/sender as proven. Define handling of overlapping, duplicated, conflicting and edited messages, timestamp ties, duplicate groups and PK collisions. Never deduplicate solely by timestamp/body or a bare key ID.

Always work from a fresh pristine native baseline with a recoverable untouched original. Define user-reviewable conflict policy and prove retry idempotency. Compare complete original target rows/relationships and unrelated state before/after. Test E01–E06; block meaningful existing history until this gate passes.

## R12: reliable CLI and later macOS app

Once independent migrations/rollback are reproducible, implement a stable engine API/events/report schema, cancellation and recovery semantics, protected workspace lifecycle and packaging. Cleanup previews run-owned paths and requests deletion confirmation; deletion on SSD/APFS is not guaranteed secure erasure. Check licensing/dependency notices before distributing reused code.

SwiftUI wraps the engine and does not own migration rules. Keep Apple/WhatsApp credentials out of the app. Publish exact validated tuples/features/exclusions rather than “supports current WhatsApp.” Test U01–U06 and an independent reproduction before release. General Android 15/16 or iOS 26/27 support is never inferred from a single device.

## Initial compatibility matrix

| Tuple | Evidence now | Required expansion |
| --- | --- | --- |
| macOS 15.7.9 arm64 / Python 3.14.4 | Source CLI and tests executed | Clean-machine setup/packaging later |
| Android 16 / realme / WA 2.26.40.76 | Extract/decrypt/inspect/archive; 2 human text observations | Broader native corpus, other OEM/storage profiles |
| Android 15 / regular WhatsApp | Not tested | Repeat R1–R3 on actual schema/build |
| iPhone 17 Pro or equivalent / iOS 26.x | Target only, no native evidence | R4–R7 separately for actual build |
| Recent iPhone / iOS 27.x | Target only, no native evidence | Separate transport/recovery experiment; no extrapolation from iOS 26 |
| Supervised devices / Business / multi-account ambiguity | Excluded initially | Dedicated discovery and evidence; stop until supported |
| Meaningful existing target WhatsApp history | Excluded from first converter | R11 required |

## Session/release discipline

Choose the smallest next task that advances an unmet gate. Implement it, run meaningful tests, record native evidence only if actually observed, publish a focused PR and update the handoff/log. Re-run wider checks only when changes/failures justify it. Do not replay destructive experiments for a progress report. Plans and checklists never grant blanket permission for device state changes.
