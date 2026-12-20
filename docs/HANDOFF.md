# Research handoff: start here

Updated 2026-12-20. This is the durable starting point for Claude, Codex or another maintainer. The roadmap is a plan, not authorization to perform every future device operation. Update this document after meaningful work so continuation does not depend on a chat transcript.

## Public research history — 2026-12-20

[Project history](PROJECT_HISTORY.md) separates the private October experiments
from the December publication and the public CI run. Use it for activity counts
and the two conversion outcomes. The public snapshot passed [848 automated
tests](https://github.com/nikhilgdaniel/whatsapp-android-to-iphone-macos-public/actions/runs/50587523179).
The earlier October totals below describe their individual checkpoints.

A useful next software task is a generated regression case for ambiguous
self-chat identity when no unique phone mapping exists. Keep automatic mapping
unresolved without corroborating evidence. No same-account primary-device test,
in-app visibility or recovery has been demonstrated.

## Public distribution checkpoint — 2026-12-20

The owner approved a separate public repository for the reviewed history-free
snapshot. This public copy has one new root commit and includes source,
generated tests and documentation only. The original research repository remains
private; its history, branches, reviews, comments, artifacts and private/native
files were not imported. Links to its private review records are plain historical
provenance labels. They cannot be used to retrieve data from this public copy.

Public landing/privacy documents are adapted for standalone use; the reviewed
Python code, fixtures, dependency pins and CI workflow are unchanged. The reviewed
snapshot passed 848 tests, and the public repository runs its own checks.
See [PUBLIC_RELEASE](PUBLIC_RELEASE.md) and [MOVE_TO_IOS](MOVE_TO_IOS.md).
Historical approvals and results below do not authorize future device work.

## Read in this order

1. [Project boundaries](../AGENTS.md), then this handoff.
2. [ROADMAP](ROADMAP.md): complete work sequence, deliverables and acceptance gates.
3. [TEST_PLAN](TEST_PLAN.md): stable test-case IDs, corpus, evidence requirements and failure cases.
4. [ARCHITECTURE](ARCHITECTURE.md), [SAFETY](SAFETY.md), [SEMANTIC_EVIDENCE](SEMANTIC_EVIDENCE.md).
5. [RESEARCH](RESEARCH.md) and pinned `research/evidence/` for upstream findings. The original Phase 0 sections are historical; this handoff and later milestone reports describe current progress.

## Mission and non-negotiable constraints

Build our own auditable local macOS CLI to migrate regular WhatsApp from Android 15/16 to an already-configured recent iPhone. No factory reset, root, jailbreak, modified/downgraded APK, paid migration dependency, cloud conversion or uploaded chat history. Same WhatsApp number; existing iPhone history merging is a separate late milestone. SwiftUI comes after a reliable CLI.

Preserve exact installed app/build and schema evidence. Use a copy of the destination-created active-account store/native rows and matching model evidence where available. Never invent a production `ChatStorage.sqlite` schema or treat a commercial tool/README claim as proof. No iPhone tuple is currently supported for migration.

## Current checkpoint

### Public guidance and privacy review — 2026-12-20

The maintainer reports that an official Move to iOS transfer succeeded after
six-digit two-step verification preparation on Android, without manual SMS OTP
entry in that run. [MOVE_TO_IOS](MOVE_TO_IOS.md) adds explicit Step 2 preparation,
keeps PIN/password, registration and pairing codes distinct, and does not infer
that the PIN removed number verification. Authenticator integration and the
precise registration mechanism were not independently verified. Current official
WhatsApp guidance also describes an in-app cross-platform transfer; historical
Move-to-iOS-only assumptions below are dated research, not current advice.
[MIGRATION_GUIDANCE](MIGRATION_GUIDANCE.json) provides the same boundaries for AI
assistants. This official-app outcome is not evidence for the Mac restore path.

The latest checked main is merged PR #42 (`a4703b0`); this session changes docs,
privacy checks and synthetic identifiers, not device or migration logic. A drive
label, backup-age anecdote and realistic test device IDs were removed; personal
usage wording was generalized. High-signal current-file checking is added to CI.
Private native files and local audit details remain ignored and untouched.

[PUBLIC_RELEASE](PUBLIC_RELEASE.md) distinguishes sanitized current files from
old Git blobs and author/committer emails. History still needs release review.
A new commit does not make the existing private repository safe to expose; keep
its visibility unchanged pending that review. A history-free source export is
prepared separately without deleting artifacts or rewriting existing refs.

Next: review the cleaned commit/export and choose a public release approach.
Keep research evidence and private provenance local. No registration, reset,
backup, restore, account-setting change or authentication-code collection was
performed by this session.


### Latest: restore preflight review (0.0.29)

Main was checked directly on GitHub through merged PR #40 (`2c2aa1c`), with
814 tests and dependency checks passing in Actions. Source preview, observation
rebinding, encrypted-backup reading, scratch conversion, backup building and the
restore command already exist; do not rebuild those completed features.

Generated regressions reproduced three 0.0.28 preflight gaps: extra unrelated
manifest records passed with the same store hash, unknown backup encryption was
accepted, and future safety dates passed the age test. 0.0.29 validates actual
manifest/disk scope, binds all candidate bytes across confirmation, requires
explicit encryption-off and compares dates in UTC with a nonnegative age.
The displayed summary must also remain unchanged. **831 local tests pass** (17
new cases over 814); dependencies pass. See [RESTORE](RESTORE.md). Implementation commit `84447c8`;
PR #41 (private research record),
branch `fix/restore-preflight-boundaries` (open for review).

The original local checkout, virtualenv and ignored private work folder became
unavailable during this session. A separate checkout was obtained from GitHub;
no private/native data was recovered from GitHub, re-extracted or accessed. A
fresh isolated environment was created there. Locate the existing private data
and backup locations before native work. User location question is pending.
Historical native evidence below remains historical, not revalidated by this
review. No phone, SSD, registration, capture or restore action occurred.

Next: inspect the current primary/account/baseline and safety prerequisites using
existing private artifacts once located. Treat AGENTS.md's recorded experiment
direction as conditional; obtain the user's explicit go-ahead for each concrete
device-changing step. The safety review does not grant registration/restore
approval or establish native behavior. Existing captured data must be preserved.

### Earlier checkpoints


2026-10-20 reply checkpoint: the post-reply full authenticated locally and
independent read-only inspection now finds **128 messages / 48 chats**, integrity
ok, zero declared-FK violations and the same schema as both earlier snapshots.
Exactly one message was added to the 127-row source; every previous message row
is unchanged across all columns. All 121 baseline rows also remain unchanged.

All four private self-chat candidates are found in one LID chat. The star remains
set. One quote row attaches to the only new message; quoted key/chat/parent-chat,
direction/sender, timestamp/type/body match the original plain-text target, with
exactly one key/direction/chat candidate. This corroborates one native same-chat
reply and a positive star, not broad type, identity or iOS semantics. Emoji is
still prefix-matched; exact UI Unicode/time comparison remains uncompleted.

Existing archive v1 was created and independently reverified: 128 messages,
48 chats, 591 identities, 59 aliases, 20 media metadata rows, zero memberships.
The full source hash matches the decrypt receipt; quote data stays in the exact
source copy because v1 has no quote projection. Dispositions: 0 supported,
18 unsupported, 109 unresolved, 1 sentinel candidate. No profile/rule promotion.

Engine **0.0.22** adds `normalize-relationships create` / `verify`: a versioned
source-only adapter consuming independently replayed relationship-v1 input. It
retains an exact input bundle and every message's conservative disposition/raw
star state, quote evidence and candidate witnesses. Candidates remain structural-only
or unresolved; supported count is zero. Archive v1, relationship v1, observer v1
and semantic profiles are unchanged. See [NORMALIZED_RELATIONSHIPS](NORMALIZED_RELATIONSHIPS.md).

**715 tests pass**, including 58 new adapter cases over 657; dependency consistency
and installed standard-wheel CLI create/verify pass. API create/independent replay
matches all three sources: 121/127/128 messages, 0/0/1 quotes and candidates,
0/1/1 raw star-one counts. Latest dispositions remain 0 supported / 18 unsupported /
109 unresolved / 1 sentinel candidate. All original source/relationship hashes and
all independently reverified 128-row archive files are unchanged.

Early native attempts failed closed on a new copy's ctime/UF_TRACKED flag change;
separate checks found unchanged bytes. Diagnostics/attempts are retained, flag
setter unconfirmed. Verification/consumption now uses isolated scratch inputs
before materializing saved copies. Fresh runs pass with original-input guards
unchanged; no flag edits, ignored signature fields or automatic retries.

This feature starts from merged PR #32 (private research record)
at `132c077`. Implementation commit `0410c81`; PR #33 (private research record),
branch `feat/source-normalized-relationships` (open for review). Private native binding/summary,
installed CLI receipts, preserved early attempts and archive replay are indexed
in the ignored local inventory. No new phone, key, network, backup or SSD action.

Engine **0.0.23** adds `source-preview` ([SOURCE_PREVIEW](SOURCE_PREVIEW.md)). It joins the
verified archive v1 and adapter v1 bundles of one exact source into fixed aggregates. The native
128-row run reconciles 128/48/591/59/20/0 core counts, 1 star, and 1 quote with one same-chat
candidate. Dispositions are unchanged (0/18/109/1) and both inputs are byte-identical afterwards.
**734 tests pass** (19 new). Branch `feat/combined-source-preview` (Claude took over the
previous agent's uncommitted module and completed it).

Engine **0.0.24** adds `rebind-observations` ([OBSERVATION_REBIND](OBSERVATION_REBIND.md)). The two
121-row human observations were proven identical, with their full chat/identity/companion context,
in the 128-row snapshot and rebound there. Interpretation v1 on the 128-row archive: 19 text
interpreted (13 incoming, 6 outgoing; 2 observed, 17 by scoped rule), 108 unsupported (quoted reply
included), 0 unresolved, 1 sentinel. **3 interpreted outgoing texts are in one LID chat with no phone
alias, consistent with the self-chat; profile v1 cannot tell a self-chat from a normal direct chat.**
CI now runs the tests on every PR (#35). 749 tests pass.

Engine **0.0.25** reads **encrypted** iPhone backups in `backup inspect` (`--password-prompt` /
`--password-file`; [ENCRYPTED_BACKUPS](ENCRYPTED_BACKUPS.md)), tested only on generated encrypted
backups. The test-side encoder is independent: a hand-written RFC 3394 wrap and PyCryptodome AES. The
reader now selects no store when WhatsApp preferences exist but are unreadable. A native read-only
re-run on the real unencrypted capture matches the 0.0.11 result (only the known 421 Size blockers;
root regular store selected, unconfirmed; 1 Business store excluded) in 36 s. 764 tests pass.

**2026-10-20 direction change (user decision, recorded in AGENTS.md):** no spare iPhone exists, and Move
to iOS after a reset kept stalling. The user accepts the non-disposable reference iPhone as the experiment target,
with safeguards: Find My off by the user, a fresh local safety backup, the iCloud backup, the **test
account first**, and an explicit go-ahead per device step.

Engine **0.0.26** adds the first writer, `convert-text` ([CONVERTER_V0](CONVERTER_V0.md)). It is
scratch-only and prepend-only: interpreted direct texts go below native history in chats that already
exist, so no chat field changes. An independent verifier proves every other table and pre-existing
message is byte-identical. Native dry run on a copy of the companion store: mechanics and verifier pass
on the real 26.40 layout (3 rows via a private map to an empty chat; 14,052 messages unchanged).
784 tests pass.

Engine **0.0.27** adds Stage 2: `backup extract-store` and `backup build-candidate`
([BACKUP_BUILDER](BACKUP_BUILDER.md)). The candidate is a WhatsApp-only backup: the converted store,
an updated manifest record and empty WAL/SHM, with byte-identical plists. Native dry run on the real
capture: extracted store identical to the reference; the candidate is 3 files / 25.5 MB, inspection
consistent, source unchanged. No restore. 795 tests pass.

Engine **0.0.28** adds `restore-candidate` ([RESTORE](RESTORE.md)), the only phone-changing command. It is a dry run by default, with device/version/Find My/candidate/safety-backup guards, a typed confirmation phrase, a re-check after confirmation, fixed `--skip-apps` flags and no retry. Native dry run refused safely with no iPhone connected. 814 tests pass. **The Stage 3 runbook is in RESTORE.md.**

**Next: Stage 3, the device test, which needs the user's go-ahead at each step:**
1. The user turns Find My off.
2. A fresh local safety backup goes to the SSD, with both devices on direct Mac ports.
3. Register the **test phone's** number as the main device on the iPhone (the test phone goes online briefly for the code) and send one message in the self-chat.
4. Take a new backup, then extract-store, convert-text with a self-chat session map, and build-candidate.
5. Restore the WhatsApp-only candidate with `restore-candidate` (dry run first, then `--execute` with the typed phrase).
6. Check in WhatsApp; rollback is the safety backup.

Next (older note): source-side research is now mostly measured. The real blocker for conversion (R6) and
restore (R7) is a **controlled primary-mode iPhone** ([CONTROLLED_DEVICE_PLAN](CONTROLLED_DEVICE_PLAN.md)).
Until one exists, offline options are:
- (done in 0.0.24) re-bind the human observations to the 128-row snapshot;
- a deliberate self-chat representation in the interpretation profile;
- (done in 0.0.25, L1 only) the encrypted-backup codec (B04): [ENCRYPTED_BACKUPS](ENCRYPTED_BACKUPS.md). Native L2 needs a real encrypted backup;
- (done) CI.

Earlier capture details are retained in [RESEARCH_LOG](RESEARCH_LOG.md); do not
repeat historical backup/decrypt instructions.

PR #23 is merged to main at `de2f4fc`. The user chose the existing capture and
**no further phone backup**. [CURRENT_BACKUP_DECISION](CURRENT_BACKUP_DECISION.md)
records the four-step assessment. Targeted Size research (`84ba4cc`, classification
`244806d`) verified all 421 affected payload hashes and header lengths: 400 pass
integrity, 20 need custom collations, one needs a module/tokenizer. One other-domain
database has declared FK violations. All 14 affected regular-WhatsApp files and all
11 Business files pass integrity with no declared-FK violations. Strict Size/full/
recovery flags stay false; nothing was repaired. User confirms only this SSD;
internal free space cannot hold the 136.9 GB capture, so independent safety copy
is unavailable. Fresh Android replay preserves 121/121 rows: 15 scoped texts,
105 unsupported, one sentinel, no groups. Hash-bound iOS references pass but remain
companion-only without active/same-account/primary proof. No phone service,
capture, safety copy, deletion or restore. Both targeted workers ended. **507 tests**
and dependency consistency pass; internal research module installed locally.

PR #22 is merged to main at `0435732`; comparison and remount-audit code are now on main. The native read-only remount audit **completed successfully** from engine `aaab146` / 0.0.18 in **2,154 seconds (35 m 54 s)**: 134,430 files / 1,573 directories / 136,850,567,056 bytes matched the saved hashes and all recorded metadata except OS device number. The final worker result and audit receipt agree; historical binding/catalog hashes were freshly checked against receipt provenance and are unchanged. Session 17755 ended; do not poll/restart it or repeat the full read merely for status. [BACKUP_REMOUNT](BACKUP_REMOUNT.md) records scope. Stable-volume identity, strict legacy verification, IsFullBackup/Size policy, protected independent copy, recovery and restore readiness remain open. Private inventory has completed receipt/worker locations; no phone/capture/copy operation occurred.

**Dataset correction confirmed by the user:** the Android snapshots are from the disposable test phone (121, then 127 and 128 raw message rows). No real production Android history has been extracted. The reference iPhone has companion WhatsApp only; no primary-mode test iPhone is available. The two research inputs are not an established same-account migration pair. Do not register, unlink or restore the reference iPhone.

| Area | Actual evidence as of this checkpoint |
| --- | --- |
| Host | Apple Silicon, macOS 15.7.9, Python 3.14.4; isolated `.venv`; full Xcode absent, IPA tooling deferred |
| Android | User-authorized disposable realme test phone, Android 16, regular WhatsApp 2.26.40.76 / versionCode 264007622; USB debugging authorized at last check |
| Network state | Latest USB check: Airplane ON / Wi-Fi OFF. User UI shows automatic backups OFF, mobile backups OFF, encryption ON and no active backup progress. Google Account remains selected; latent job/upload history unverified. Keep offline for the controlled subset |
| Source protection | Stable ADB crypt15 pull with source/local hash agreement; authenticated local decryption; source preserved |
| Local plaintext | Latest 128 messages / 48 chats / 20 media metadata rows; integrity ok, FK zero. Exact baseline retained separately |
| Identity | Latest 591 JID rows / 59 mappings; baseline 589 identities retained. LID/device identities preserved, self equivalence unverified |
| Archive v1 | Latest exact source and projections independently verified: 128 messages / 48 chats / 591 identities. Quotes remain in source.sqlite; attachment files not copied |
| Conservative planner | Latest: 0 supported, 18 unsupported, 109 unresolved, 1 sentinel candidate; reconciles to 128. No semantic rules promoted |
| Type/sender evidence | 66 system-companion records also have `from_me=1`; 18 unique explicit incoming direct senders equal their chat peers |
| Human review | One sent and one received code-0 zero-sender text matched manually on the offline phone; exact-source replay: `corroborated_on_this_snapshot`, zero conflicts |
| Interpretation v1 (baseline only) | 121/121 accounted: 15 text interpreted (13 incoming peer fallback, 2 outgoing owner role; 2 observed, 13 by scoped rule), 105 unsupported (66 system, 4 call log, 35 structured/media/template), 0 unresolved, 1 sentinel. All 15 in LID sessions with a unique phone alias. Archive byte-identical and reverified |
| Local iPhone backup | New capture transport/finalization completed in 7,843 seconds, zero warnings, 1,055 host operations/134,423 moves/two retained objects. Metadata finished, unencrypted, IsFullBackup=false (meaning unresolved). Initial read-only manifest integrity ok, 180,633 rows, all 134,421 files present; 421 Size differences all have SQLite headers; 21 available MBFile SHA-1 digests match, 400 have no digest. Both ChatStorage integrity checks pass; no WAL/SHM entries. These are new completed-capture checks. Exact-domain inspection leaves only Size blocked and separates one regular/one Business root; regular account selection remains unconfirmed. Whole-tree creation+independent read matched (historical before remount); selected regular reference freshly matches saved content hash. Full current-content remount audit subsequently passed, excluding only OS device number; stable identity/protection/recovery still unverified. Old interrupted attempt untouched |
| Backup reader | `backup inspect` 0.0.11 (regular/Business candidates separated; schema 3) has fixed-name/count reporting and bounded filesystem metadata change guards; initial completed-layout reader tested on generated backups; separate read-only interrupted-staging audit has native evidence |
| Test suite | 715 passing tests (58 new adapter cases over 657), dependencies consistent; standard-wheel 0.0.22 installed and CLI create/verify/native replay passes. Native ZIP authentication completed; incremental chain/schema decoding remains absent. Full-source quote/star observations are separate, scoped evidence. Earlier native remount/Size checks remain historical evidence; no recovery/primary proof |
| iPhone | The user's iPhone is a **non-disposable reference device: read-only steps only** (metadata, user-approved local backup), never a restore/conversion target. WhatsApp there is a linked (companion) device; do not log it out, update or re-register it. Unrelated cloud history must remain separate from the controlled test account. Read-only USB metadata: iPhone18,1, iOS 26.6.2, WhatsApp 26.40.77 build 1088046803; phone storage used about 46.8 GiB. Interrupted native manifest and candidate SQLite integrity audited; companion-only structural reference now recorded; no protected native safety/recovery backup or primary/active-account conversion profile; no registration/conversion/injection/restore attempted |
| Missing native cases | Controlled Android groups, broader star/reply cases, polls, reactions, attachment files; iOS sender/member UI meanings and primary baseline. Companion structural group observations alone are not acceptance |

The local source has 15 code-0 rows (13 raw direction 0, 2 raw direction 1), but only two UI samples were reviewed. Do not generalize those observations into a global code map. Do not call all 68 `from_me=1` rows messages sent by the user.

## What is implemented

`restore-candidate` (guarded; dry run by default), `backup extract-store`, `backup build-candidate`, `convert-text` (scratch only), `rebind-observations`, `source-preview`, `normalize-relationships create/verify`, `relationships create/verify`, `doctor`, `pull`, `decrypt`, `inspect-incremental`, `inspect`, `normalize --dry-run`, `archive create`, `archive verify`, `semantics`, `interpret`, `backup inspect`, `backup catalog create/verify/compare/audit-remount`, `ios-inspect` with optional `--lid-database` (read-only sources), and human-operated `review-text`. Internal `backup/staging.py` supports read-only interrupted-manifest research; it is not a finalizer or public recovery command.

Conversion, public device-backup CLI, restore, rollback, merge and cleanup commands are not implemented. `scripts/start_fresh_iphone_backup.py` is a research full-backup helper with the new preservation adapter, not a production backup manager; see [IPHONE_BACKUP_RESTART](IPHONE_BACKUP_RESTART.md). Directory placeholders are not capabilities. `ready_for_conversion` and `ready_for_restore` remain false.

| Code | What the next agent should know |
| --- | --- |
| `src/wamigrate/cli.py` | Command/report boundary and sanitized failures |
| `local.py` | Private run allocation, no-follow regular inputs, hashes and no-overwrite publication |
| `android/adb.py` | Explicit device/source selection and stable read-only pull |
| `crypto/crypt15.py` | Header/key adapter, mandatory two-pass AES-GCM authentication and bounded plaintext |
| `crypto/incremental.py` | Separate authenticated ZIP inventory for local incremental research; no members extracted, databases opened, deltas applied or test-message claims |
| `database/inspect.py` | Coherent frozen snapshot, read-only SQL, schema fingerprint, deadlines and aggregate inspection |
| `database/normalization.py` | Conservative disposition planning shared with archive v1 |
| `database/archive.py` | Exact-source retention, lossless typed projection and independent verification |
| `database/semantics.py` | Structural evidence and exact-source human observation replay; no rule promotion |
| `backup/operations.py` | Fresh-only journaled move/copy/remove adapter; retention, exclusive rename, failure stops; no resume/replay API |
| `database/ios_identities.py`, `database/ios_context.py` | Explicit pair topology/coverage and group context; values stay private, meanings/readiness false; see IOS_IDENTITY_CONTEXT |
| `database/ios_coredata.py`, `database/ios_matrix.py` | Candidate hierarchy/root counter diagnostics and joint type/direction/member partitions; no allocator, semantic mapping or writer |
| `database/ios_fields.py`, `database/ios_ordering.py`, `database/ios_profile.py` | Fixed-field/null/date and literal ordering diagnostics; source-bound structural receipt; requiredness/epochs/order/role/readiness unverified |
| `database/ios_topology.py` | Bounded typed parent cycles and reciprocal/shared media topology; no reply/attachment meaning or file availability claim |
| `database/ios_research.py` | Role-declared, reference-only Core Data observer; fixed aggregates, no writer or active-account/primary proof |
| `backup/catalog.py` | Whole-tree private SHA-256/SHA-1 catalog and independent read; binds metadata, no recovery claim |
| `backup/compare.py` | Saved catalog path/kind/length/digest comparison with separate metadata counts; always false current-source/protection/independence/recovery authority |
| `backup/remount.py`, `scripts/run_remount_audit.py` | Explicit current-byte/metadata audit with changed OS number, preserved old binding, one revision-bound research worker; stable identity/full safety/recovery false |
| `backup/sqlite_sizes.py` | Internal catalog-bound targeted Size hash/header/integrity/FK diagnostics and fixed extension-failure labels; no waiver or restore capability |
| `backup/encrypted.py` | Read-only iOS 10.2+ keybag/password/class-key/Manifest.db/payload decryption; keys stay in memory; see [ENCRYPTED_BACKUPS](ENCRYPTED_BACKUPS.md) |
| `backup/reader.py` | Read-only iOS backup inspection: plists, Manifest.db/MBFile, payload coverage, WhatsApp store and active-account evidence; see [BACKUP_READER](BACKUP_READER.md) |
| `database/source_preview.py` | Read-only exact-source join of verified archive v1 + adapter v1 into fixed aggregates; see [SOURCE_PREVIEW](SOURCE_PREVIEW.md) |
| `restore/guarded.py` | Guarded restore of a WhatsApp-only candidate: dry run by default, binding/version/Find My/safety checks, typed phrase, re-check, `--skip-apps` only, no retry; see [RESTORE](RESTORE.md) |
| `backup/builder.py` | Extract the selected store from a backup; build a WhatsApp-only candidate backup with independent reader check; see [BACKUP_BUILDER](BACKUP_BUILDER.md) |
| `conversion/text_v0.py` | Scratch-only prepend converter for interpreted direct texts into existing iOS chats, with independent candidate verifier; see [CONVERTER_V0](CONVERTER_V0.md) |
| `database/observation_rebind.py` | Carries human observations to a later snapshot only when the observed rows and their full context are identical; schema-2 provenance; see [OBSERVATION_REBIND](OBSERVATION_REBIND.md) |
| `database/interpretation.py` | Versioned profiles; category-before-direction ledger over a verified archive; owner role for outgoing; see [INTERPRETATION](INTERPRETATION.md) |
| `iphone/probe.py` | Read-only existing-trust lookup; no autopair |

Never switch to upstream wa-crypt-tools 0.1.0's permissive `Database15.decrypt`: its bad-authentication behavior has a synthetic regression. Keep authenticated decryption in our adapter. Do not silently upgrade dependencies or replace archive v1 classification logic when adding interpretation.

## Resume safely on this Mac

1. Inspect `git status`, branch, remotes and recent history; check GitHub PR state before creating a new branch. Preserve concurrent changes and merged history. Work from current main or the intended open PR; never silently discard another agent's work.
2. Confirm the actual project directory and available private inputs. On the original Mac it is `~/Developer/whatsapp-migrator` (moved there on 2026-10-20). **Never keep this project under `~/Documents` or `~/Desktop`: iCloud Desktop & Documents sync is on for this Mac,** and `work/` holds decrypted chats and iPhone database copies. `work/HANDOFF.local.md`, if present, supplies relative local artifact paths and prior hashes. That file and all `work/` data are ignored and must stay local. Verify ownership, permissions and hashes before trusting any input. The earlier local ChatStorage reference now has retained sidecars after a preliminary non-immutable read; use the new byte-identical 0400 reference recorded in the inventory, never delete/checkpoint the old files. Do not open references with SQLite `mode=ro` alone; use the shared frozen-copy inspector.
3. On a fresh clone, private data will be absent. Run synthetic tests and continue design; ask the user to provide protected local inputs when necessary. Do not upload/download real chats through GitHub or recover secrets from chat history.
4. Use the existing environment or follow [ENVIRONMENT](ENVIRONMENT.md). After source edits reinstall the regular package before testing the installed CLI; tests import source directly:

```sh
.venv/bin/python -m pip install --no-cache-dir --no-index --no-build-isolation --no-deps .
.venv/bin/python -m pytest -q
.venv/bin/python -m pip check
```

5. Run only the read-only checks needed for the next task. Existing generic examples:

```sh
.venv/bin/wamigrate archive verify work/archive-REPLACE_WITH_RUN_ID
.venv/bin/wamigrate semantics work/decrypt-REPLACE_WITH_RUN_ID/msgstore.db \
  --observations work/text-review-REPLACE_WITH_RUN_ID/observations.json
```

Replace placeholders using the private local inventory. Do not paste databases/observations or full JSON from arbitrary files into tool output. Use fixed aggregate fields. Do not rerun extraction/decryption or ask for a key just because the conversation is unavailable.

**Never invoke `review-text` on real data through an agent tool, including an allocated PTY.** It deliberately displays bodies in the human's own Terminal. Agent automation may replay its saved observations with `semantics`. Do not repeat the user's private transcript in a report.

## Other research tracks: iPhone backup reader and LID session evidence

R3 profile v1 is done for the corroborated direct-text shape ([INTERPRETATION](INTERPRETATION.md)). The biggest open risk is now on the destination side: whether a local-only restore can make inserted chats visible. Source work should follow what the target needs.

1. **Done in 0.0.9:** the read-only backup reader and privacy/change-detection hardening ([BACKUP_READER](BACKUP_READER.md)), on generated backups. Reports expose no arbitrary companion basenames/domain strings; changes to payload filesystem metadata prevent report publication. This is not full payload checksum verification. The encrypted-backup codec is still open. Establish whether a local Finder backup already exists before making another one; never disable existing encryption just to use this reader.
2. **Current prerequisite:** [NATIVE_CAPTURE](NATIVE_CAPTURE.md). The preservation adapter completed native transport and finalization; worker ended normally and initial inspection completed. Do not start another backup or resume the old capture. Preserve all attempts. Current Size/store worker ended normally: all 421 differing payloads are SQLite; 21 available digests match and 400 lack digests; both standalone stores pass integrity. Do not waive Size from these counts. The catalog/independent read finished; no worker remains. Next: source-bound Size/digest and remount identity policies, safety protection and regular active-store evidence. The missing ForceFullBackup wire option is now identified and corrected only for future requests; no new capture or returned-flag edit. Existing metadata or file lengths must not be changed to bypass gates.
3. **R4 with the user (read-only only).** Exact connected-device/app metadata is recorded above. The selected companion reference was individually verified against the completed catalog before inspection; it is not a primary conversion baseline. If encrypted, preserve it and implement the encrypted reader separately; never disable encryption to fit our current reader. The non-disposable reference iPhone remains excluded from restore experiments.
4. **LID sessions.** All 15 interpreted messages are in LID-addressed direct sessions. Find out from native examples how the exact destination build stores LID sessions and their phone aliases before designing the writer.
5. **Self identity** is only needed for groups, mentions and same-account checks. Outgoing direct text uses the owner role. Defer the self-evidence contract until a controlled group corpus exists.
6. New source categories (groups, replies, media, stars) need a fresh controlled backup after the phone's queued Google backup is resolved safely with the user. Keep the phone offline until then.

## Next safe task and external dependency

**Current user decision:** use the existing capture for offline research, with no
new phone backup just to change a flag. Native Size research is now recorded in
[CURRENT_BACKUP_DECISION](CURRENT_BACKUP_DECISION.md). Only this SSD is available;
only the companion-mode reference iPhone is available. Independent safety storage, controlled
Android group/advanced cases and primary iPhone evidence are actual dependencies.
Do not repeat checksum or companion scans for status, or re-label companion data
as primary evidence. Historical checkpoint details below remain context.

The extended observer has now inspected hash-bound ChatStorage/LID copies. Native pair shape: 11,378 rows, 4,564 pairs, 6,814 missing phones; 42 phone candidates have multiple LIDs, 4,471 pairs pass only a strict topology test. Candidate group context: 6,280 rows; 5,165 member links resolve within the session and 1,115 are NULL. Mixed From-JID patterns prevent one universal sender-field rule. See [IOS_IDENTITY_CONTEXT](IOS_IDENTITY_CONTEXT.md); no identity or sender meanings promoted. Completed in 0.0.14: candidate hierarchy/root counter diagnostics and joint type/context bookkeeping. Native 15 metadata entities are roots; 13 have observed keys, with zero counters below observed keys. All 14,052 messages reconcile into 81 joint cells. The 335 group-shaped raw-direction-0/NULL-member rows split into type 6 (143) and type 10 (192), with meanings still unknown. This store has no native inheritance example. See [IOS_ALLOCATION_CONTEXT](IOS_ALLOCATION_CONTEXT.md). Completed in 0.0.15: timestamp/storage/null and ordering/pointer diagnostics. Native 14,052 message dates fit only the reference-2001 window among three tested candidates, but epoch/unit remains unverified; 1,763 have fractional values. Forty-four last pointers are below the all-category numeric maximum; 800 date-tie groups contain 2,463 rows; sorting by numeric ZSORT produces 164 adjacent date decreases. None is automatically corruption or a repair rule. The structural receipt binds source/schema hashes and caller role; primary/build/semantic/migration claims remain false. Completed in 0.0.16: typed parent/media topology. Native 135 same-session parent edges, no cycles; 12,776 reciprocal message/media pairs, no shared targets; all 14,052 rows reconcile across 81 contexts. No reply/file semantics promoted. Local relationship questions are now measured. The next dependency is a separate controlled primary iPhone and native/UI evidence, as the user again confirmed only the companion-mode reference phone exists. [CONTROLLED_DEVICE_PLAN](CONTROLLED_DEVICE_PLAN.md) has the eight-step status and prepared K01–K24 recipe; none of those controlled cases ran this session. Independent host work in 0.0.17 now adds saved-catalog content comparison, tested only on generated trees. It does not change current strict remount binding or certify a safety copy. Next independent backup task: define current-source remount identity and protected-copy/protection validation without editing historical bindings; any actual large native copy needs concrete paths/storage and preservation checks. In 0.0.18 the SSD became available; the explicit full current-content audit completed successfully in 2,154 seconds with 134,430 files/136,850,567,056 bytes matching, preserving old evidence and requiring every other recorded field/hash to match. No new capture or copy. Worker ended; no repeat read is needed for a status update. Stable-volume identity/protected-copy/Size/full-flag/recovery remain separate. Do not fabricate a converter against companion schemas. The [conversion contract](CONVERSION_CONTRACT.md) names CC01–CC12 evidence gates; none is automatic conversion approval. The 14,052 raw iPhone message rows are companion data, separate from the Android test corpus (121-row baseline, now 128-row post-reply source). Do not compare them as a migration reconciliation. No real Android extraction is needed for offline engine research now. Primary-mode/restore experiments require a separate controlled iPhone; none is available. Plans to acquire a baseline do not authorize registration or changes to the companion-mode reference device.

## Decisions already made

- Python owns the engine and schema iteration; SwiftUI is later. Rust remains optional, not a rewrite requirement.
- Use own code and synthetic tests; reuse reviewed library components behind bounded adapters. Upstream scripts are research, never trusted executables.
- pymobiledevice3 is the proposed transport behind an interface; libimobiledevice remains an independent comparator. Neither has a validated restore here.
- Preserve aliases and device variants as evidence; no stripping JID domains or guessing phone numbers. Treat groups separately, including historical senders.
- Destination-created active-account database plus native samples is preferred; an exact matching Core Data model is a validation aid, not guaranteed availability or correctness.
- Immutable safety backup, pristine working baseline and editable candidate are separate. The Android source archive is not an iPhone safety backup.
- No iCloud backup/reinstall workaround. If local restore does not produce locally visible chats, that experiment failed the objective.
- Initial iOS experiment excludes meaningful destination WhatsApp history. Merging requires independent design/testing later.

## Questions that remain open

Which source evidence reliably identifies the owner and their LID/device aliases? What do unreviewed template/media/business/system codes mean? How can the queued cloud backup be cancelled without upload? Which domains and account directory are authoritative on the actual iPhone? Which Core Data/app invariants are required? Can a verified local backup/restore preserve configured device state on the exact iOS build, and can rollback recover it? None is resolved by a README or successful SQLite insertion.

No action to cancel backup, change accounts, enable internet, acquire an IPA, register a number or restore a phone is implied by this document. Follow [SAFETY](SAFETY.md) and the concrete current user authorization.

## Required end-of-session update

Before handing off, update the checkpoint, exact commit/PR, executed tests and evidence, remaining questions and next concrete task here. Add an entry to [RESEARCH_LOG](RESEARCH_LOG.md), update ROADMAP/TEST_PLAN statuses only when their evidence gates pass, and refresh the ignored local inventory if paths change. Distinguish implemented code, synthetic tests, structural native observations, human attestations and disposable-device success. Keep uncertainty explicit.

Commit only code, generated fixtures and sanitized aggregate documentation. Publish a focused PR with a detailed description; avoid merging another agent's work or your PR without the user's instruction. State remaining device prerequisites plainly. The next agent should be able to continue from repository files without the conversation.
