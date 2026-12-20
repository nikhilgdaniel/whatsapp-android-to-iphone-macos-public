# Proposed architecture

Status: the full migration remains a design for later milestones. **Doctor, source-only `pull`/`decrypt`, local `inspect`, `normalize --dry-run`, private archive create/verify, structural `semantics` and user-operated `review-text` exist.** Native extraction/decryption, inspection and row accounting passed for Android 16 / WhatsApp 2.26.40.76; an evidence-preserving canonical source archive is implemented, while semantic normalization remains unverified; iOS conversion, device backup/restore, rollback and cleanup are not implemented. No version tuple is certified for migration. See [SOURCE_COMMANDS](SOURCE_COMMANDS.md), [RESEARCH](RESEARCH.md) and [SAFETY](SAFETY.md).

## Chosen approach

Build a Python CLI with independently testable adapters. Keep the first converter restricted to controlled-account text history and a disposable destination containing no meaningful history. Preserve the real destination schema and account layout. Do not generate a substitute Core Data schema, silently invent required values, or use iCloud to make injected chats visible.

Use the destination-created active database as the baseline, with WhatsApp-created examples for each supported record category. Compare a matching Core Data model when obtainable; existing SQL structure alone does not describe every Core Data or WhatsApp invariant. Preferred progression is B + C from the brief, with A as a compatibility oracle and possible writer alternative. Neither a native model nor row copying proves application-level correctness by itself.

## End-to-end pipeline

```mermaid
flowchart TD
    D[doctor: host and read-only device metadata] --> A[Discover fresh accessible Android crypt15]
    A --> H[Copy stable encrypted source; hash and preserve]
    H --> K[Hidden key input; local authenticated decryption]
    K --> I[Inspect copied Android schema and reconcile counts]
    I --> N[Private canonical archive and identity graph]
    N --> E[Source-bound type/sender evidence and versioned interpretation]
    E --> G[Group and unsupported-type validation]
    H --> S[Untouched full iPhone safety backup and checksum catalog]
    S --> R[Only after source verification: register controlled destination account]
    R --> W[Fresh destination backup; independent working copy]
    W --> P[Discover manifest domains and active account path]
    P --> T[Baseline native store, companion stores and native examples]
    T --> C[Version-specific converter: database copy only]
    G --> C
    C --> V[Database and semantic reconciliation]
    V --> B[Rebuild working backup payload and manifest metadata]
    B --> Q[Validate complete backup and freeze approved candidate]
    Q --> X[Separate disposable-device restore gate and explicit approval]
    X --> O[Local-only visual and functional verification]
    O --> Z[Success report; retain safety copy until acceptance]
```

The safety backup can be made earlier, but destination registration must wait for verified source extraction/decryption and a verified safety snapshot. Nothing after doctor runs in Phase 0. A production restore cannot be offered until the disposable-device gate has passed.

## Evidence before interpretation

Structural companion/type correlations and private human UI observations are separate from conversion rules. The current source has 66 system-companion rows with `from_me=1`, so direction must be interpreted after record category. Two selected code-0 direct-text rows were corroborated by the user (one incoming, one outgoing) and replayed against the exact source; this does not establish self identity or a global type map. A future versioned interpretation profile consumes scoped evidence while preserving archive v1 and its unresolved ledger. `review-text` displays content only when the user runs it in their own Terminal; agents must use body-free `semantics` audits/replays. See [SEMANTIC_EVIDENCE](SEMANTIC_EVIDENCE.md).

## Component boundaries

| Package | Responsibility | Inputs/outputs and boundary |
| --- | --- | --- |
| `cli.py`, `doctor.py` | Arguments, read-only prerequisites, private report | Source diagnostics, archive verification and semantic evidence commands implemented; no iPhone mutation subcommand |
| `android/` | Device selection, metadata, scoped discovery, stable extraction | Implemented bounded read-only ADB and hash-verified crypt15 copying; alternate profiles remain future work |
| `crypto/` | Authenticated crypt15 adapter | Implemented hidden local key input and bounded two-pass GCM verification; no upstream permissive decrypt call |
| `database/` | Read-only schema fingerprints, parser adapters, canonical archive | Frozen inspection, dry-run planning, private source archive v1 and source-bound semantic evidence implemented; complete semantic parser adapters remain future work; never alter original input |
| `conversion/` | Identity, groups and target-specific writes | Later: explicit capability profile; writes only to scratch copy |
| `iphone/` | USB enumeration and trusted metadata; later transport interface | Read-only probe implemented; autopair disabled |
| `backup/` | Backup catalog, hashing, cloning, account/path selection, MBFile codec | Later: encrypted and unencrypted formats have separate verified codecs |
| `restore/` | Approved transport plan, confirmation, rollback orchestration | Empty reservation; no callable restore implementation |
| `verification/` | Counts, graph invariants, backup validation and device acceptance | Later: machine verification plus user-observed results |

Python owns the migration rules and report contract. A later SwiftUI app invokes the engine through a versioned local JSON protocol; GUI code contains no SQL mappings. Rust is optional if measured performance or safer binary parsing justifies it. Core Data comparison can be a small native helper invoked against scratch files only.

## Version and capability profiles

A profile is keyed by Android WhatsApp version/versionCode + Android schema fingerprint; iOS WhatsApp short version/build + Core Data model/store fingerprint + active-account layout; iOS product/build version; and backup codec/transport version. Record model and OS but do not infer schema from them.

Fingerprint tables/views/columns/indexes/triggers, relevant SQLite pragmas, Core Data metadata/model hashes and entity hierarchy. Distinguish required fields from optional ones. Unknown required fields, unknown entity inheritance, unknown account selection or unsupported encryption block conversion. Record absence as unknown/unsupported; do not silently drop a required column because PRAGMA did not find it.

The minimal iOS examples include incoming/outgoing text, existing 1:1 sessions, group sessions and senders. Store only consenting synthetic examples in fixtures. Do not reuse account-specific message IDs, relationship PKs, crypto state, counters, push payloads or opaque binary fields from a different account. If these cannot be separated from necessary metadata, the adapter is unsupported.

## Canonical representation

Use a versioned local SQLite archive rather than a giant in-memory JSON list. It contains decrypted sensitive data and belongs in a restricted migration workspace. The public JSON report contains aggregate counts and versions only.

| Entity | Required semantics |
| --- | --- |
| Account | Local UUID, source/destination provenance and verified self identity; no frequency guessing |
| Identity | Opaque namespaced JID, server, user/device/agent components where known; raw source representation retained |
| Alias edge | PN↔LID or other verified link, originating store/row, validity evidence and ambiguity state |
| Chat | Stable source identity, kind, subject, archive state, source ordering and capability flags |
| Group | Group JID, subject, creation metadata, membership evidence and destination mapping |
| Participant | Identity, role, current/left/unknown membership; historical sender identity independent of current roster |
| Message | Source row ID, scoped stanza/key ID, sender, direction, integer UTC milliseconds, type, text/caption, star state and provenance |
| Reference | Reply/reaction parent identifiers and unresolved state; kept even when render support is deferred |
| Media | Source hash/path reference, MIME/size/duration/dimensions if observed, availability and planned target mapping |
| Disposition | Exactly one imported/excluded/unsupported/unresolved/error outcome per source record with a reason code |

Store original timestamps without lossy conversion; Cocoa time is derived as Unix milliseconds / 1000 − 978307200 only when the target field is verified to use that epoch. Stable message order uses source time and a deterministic source tie-breaker; preserve observed native ordering constraints.

## Identity resolution

Preserve complete addresses including `@s.whatsapp.net`, `@lid`, `@g.us` and device-specific structure. A LID is an opaque identifier, not a telephone number. Maintain source and target identity namespaces until an explicit alias relation is established. Number suffix matches and display names are never identity evidence.

Inspect Android `jid`, actual mapping tables and relevant group identities. Inspect destination ChatStorage, LID/Contacts companions and native sender/session relations. These are candidate names, not schema assumptions. Record conflicting many-to-one/one-to-many mappings rather than overwriting a dictionary entry. Never infer a hidden number. Retain unmapped identities in the private archive and block affected rendering until a supported target representation exists; report unresolved counts rather than quietly excluding all LIDs.

Bind self identity to the controlled test account and explicit source evidence; neither most-common group member nor newest chat is adequate. Check that the same number/account is used on both phones before conversion, without recording the number in a content-free report.

## Groups as a subsystem

Separate session identity, GroupInfo, member records and per-message sender links. Verify session type against native examples. Distinguish a current roster from historical message participants; removed members remain valid historical senders without being marked active. Preserve admins only where evidence supports the role and time scope.

Resolve incoming senders through destination member records. Validate group/session back-links, creation date where available, ordering, message counter, latest-message/date/preview pointers, unread/read behavior and members with only LID identities. Never assume numeric flags or admin/current status from a missing column. Group success requires on-device inspection of multiple historical senders, including a removed member, plus current messaging behavior.

## Target database writer

Always start from a validated copy of the exact installed build's active store. Native rows inform per-type attributes; statistical modes are hints, not proof that a nullable relationship is required. Empty tables provide no samples: create controlled native examples or stop.

Resolve Core Data entity IDs and inheritance dynamically. Allocate keys above both recorded counters and observed maxima, respecting entity hierarchy/allocation behavior from the model. Update counters with the transaction. Preserve metadata, constraints, triggers and opaque structures unless an audited adapter explicitly owns them. Parameterize values and quote introspected SQL identifiers safely.

Write all required message/session/group relationships transactionally. Recompute native ordering and last-message pointers after the batch, without accidentally rewriting unrelated sessions. Reopen and validate the resulting store; Core Data loading and SQLite integrity are separate checks. Do not rely on SQLite foreign keys to cover Core Data relationships. The first converter must refuse meaningful pre-existing destination history; merging is a later capability.

## Backup discovery and packaging

Enumerate actual Manifest.db Files rows, domains and candidate paths. Match payload IDs to the observed domain/path; `SHA1(domain + '-' + relativePath)` is an address, not a payload integrity digest. Existing identifiers are authoritative. Verify, rather than assume, the sharded `id[:2]/id` layout.

Resolve the **active account** using authoritative current-build preferences and candidate stores. Root `ChatStorage.sqlite` can coexist with `data/<account>/ChatStorage.sqlite`. Do not select the largest/newest/root database by convenience. Ambiguous preferences, missing referenced stores or multiple unsupported accounts block packaging. Active-account choice applies to companions, WAL/SHM and media as well.

Read Info.plist, Manifest.plist and Status.plist. An encrypted backup requires the local backup password, keybag handling, per-file keys, protection classes, padding and encrypted manifest handling. The password is distinct from the WhatsApp backup key. Preserve encryption setting; never silently turn it off.

Decode NSKeyedArchiver via `$top` and UID references, not fixed `$objects` indexes. Preserve native MBFile metadata, real UID types, parent/root directory records, size, digest semantics, protection class and account-specific paths. Payload replacement and manifest updates are one staging operation with recovery journal and atomic promotion. Validate encrypted and unencrypted metadata/payload round trips independently before any restore.

SQLite WAL can contain committed data absent from the main file. Obtain main database and sidecars coherently, work only on scratch, checkpoint successfully, close all handles and recheck integrity and counts. Do not delete WAL merely to simplify packaging. Unknown companion-store consistency blocks conversion.

## Restore and rollback decision

Expose a transport interface, not a raw pass-through for arbitrary flags. Candidate strategies are a full same-device working backup restore and a curated app-domain restore. Neither is assumed safe or app-scoped merely because unrelated Files rows were removed. Retain explicit plan scope, target UDID binding, source backup ID, exact flags and expected reboot/Setup Assistant behavior.

The no-reset experiment must document preservation of unrelated sentinel data, no account-cloud workaround, app launch, visible history, search/new-message behavior and rollback. Treat iOS 26 and 27 as separate validation tuples. Supervised devices are excluded until the reported iOS 27 behavior is resolved experimentally. Do not transplant `--system --settings --reboot` from a README into a default.

The future restore command requires a fresh explicit confirmation showing the concrete candidate hash, scope, device, versions and rollback location. A previously approved candidate becomes invalid after any edit. Never mark migration complete on transport success alone.

## State and report contract

Persist a local operation journal using generated run IDs. Stages: DISCOVERED → SOURCE_COPIED → SOURCE_AUTHENTICATED → NORMALIZED → SAFETY_VERIFIED → TARGET_PROFILED → CONVERTED → VERIFIED → APPROVED → RESTORED → DEVICE_VALIDATED. FAILED preserves evidence and original inputs. A stage records versioned input/output hashes and cannot be reused after its dependencies change.

Reports separate source total from eligible total, created rows from reused/native rows, and supported messages from exclusions. Reconcile:

`source total = imported + excluded + unsupported + unresolved + errors`

Then compare the destination before/after delta, per-chat/group totals privately, media availability/transferred counts, first/last timestamps and all invariants. Public reports contain aggregate results without bodies, names, phone numbers or JIDs. Raw UDID/serial are opt-in local diagnostics only. `ready_for_android_extraction` is a prerequisite result; `ready_for_restore` stays false in Phase 0.

## Delivery sequence

1. Completed: research, dependencies, scaffold, read-only doctor and initial safety tests.
2. Source-only pull/decrypt are implemented with synthetic tests. Next acceptance gate: a fresh test-phone crypt15 backup and local-only authenticated decryption. Stop before any iPhone change.
3. Accurate Android counts/schema profiles and explicit identity/disposition normalization.
4. Native iOS fixture/profile collection and a 5–10 message scratch-store conversion.
5. Backup codec/manifest verification, then approved disposable-device transport and rollback experiments.
6. 100+ text messages, large history/performance, then independent group acceptance.
7. Images/videos/voice/documents/stickers/thumbnails; modern references and metadata later.
8. Existing-history merge after identity/dedup/rollback invariants are proven; SwiftUI last.


## Conversion contract checkpoint

[CONVERSION_CONTRACT v1](CONVERSION_CONTRACT.md) defines the canonical provenance/disposition boundary, exact-build evidence gates CC01–CC12 and proposed scratch-only writer transaction. It is design documentation, not executable conversion. Current [hierarchy/joint-context observations](IOS_ALLOCATION_CONTEXT.md) use companion reference data and leave allocation/sender/type meanings unverified. No primary baseline, bound migration pair, writer or device acceptance exists.


The read-only iOS observer now emits fixed-field/date/order findings and a source-bound [structural receipt](IOS_EVIDENCE_PROFILE.md). This sits before semantic profile selection and scratch conversion; no automatic promotion exists. Preserve ambiguity, timestamp precision and pointer/category uncertainty; see [native field/order evidence](IOS_FIELD_ORDERING.md).


The enclosing observer report now also contains typed [parent/media topology](IOS_TOPOLOGY.md). Graph consistency does not prove reply/media semantics; all conversion flags remain false. [CONTROLLED_DEVICE_PLAN](CONTROLLED_DEVICE_PLAN.md) separates completed local work, prepared native recipes and blocked primary/device acceptance. No companion-store writer is an acceptable shortcut.
