# WhatsApp Android → iPhone Migration for macOS

Public source snapshot, official-transfer guidance and an experimental local
macOS research CLI. **No phone-to-phone migration by the Mac CLI is certified.**

## Start with the official transfer guide

Read [Android verification preparation and Move to iOS](docs/MOVE_TO_IOS.md).
It includes **Step 2: prepare WhatsApp two-step verification on Android before
starting the transfer**. The maintainer reports a successful Move to iOS run
without manually entering an SMS OTP; that outcome does not promise that another
account can skip registration verification. The WhatsApp PIN/password,
registration code, authenticator code and Apple pairing code are different.

[Machine-readable guidance](docs/MIGRATION_GUIDANCE.json) gives AI assistants the
same limits. Current official guidance also describes WhatsApp's in-app transfer
route; check the actual app and linked official instructions before choosing a
method. Move to iOS itself runs during iPhone setup.

## What this public repository contains

- Source code, generated tests, documentation and required upstream attribution.
- A new history-free root commit using public GitHub/noreply metadata.
- No original private Git graph, branches, PRs, issues, logs, native databases,
  backups, keys, private reports or local environment.

The original research repository remains private. Historical research records
mentioned below are context, not artifacts distributed here. Read
[public-source privacy and contribution guidance](docs/PUBLIC_RELEASE.md).

The CLI covers diagnostics, private source archives, semantic research, scratch
text conversion, backup-candidate building and guarded restore preflight. It is
experimental: research results are build-bound, and account identity, existing
history, backup safety and native restore behavior require their own evidence.
Official Move to iOS success does not validate the Mac database/restore path.
No GUI, certified no-reset migration, existing-history merge or cleanup feature
is offered as a finished product.

## Continue the research

For Claude, Codex or a new maintainer, start with [HANDOFF](docs/HANDOFF.md). It records the current checkpoint, actual evidence, local artifact discovery and the next concrete task. [ROADMAP](docs/ROADMAP.md) contains the complete phased plan; [TEST_PLAN](docs/TEST_PLAN.md) lists planned cases and acceptance gates; [RESEARCH_LOG](docs/RESEARCH_LOG.md) records completed checkpoints. These files are designed to survive conversation/context limits. Real chats, backups and keys stay local.

Historical private-lab captures completed transport/finalization; no captures or native data are distributed in this repository. [Native capture evidence](docs/NATIVE_CAPTURE.md) and the [checksum catalog](docs/BACKUP_CATALOG.md) track the separate verification gates. Whole-tree creation and independent reread completed; remount/protection and recovery gates remain. No full safety backup or device recovery is certified yet.

## Start here

On a compatible Apple Silicon Mac with Python 3.14 available, create your own environment:

```sh
git clone https://github.com/nikhilgdaniel/whatsapp-android-to-iphone-macos-public.git
cd whatsapp-android-to-iphone-macos-public
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-macos-arm64-py314.lock
python -m pip install --no-deps .
wamigrate doctor --offline --no-report
```

Doctor checks macOS/architecture, Python/SQLite, Homebrew/Git, ADB, iPhone utilities, crypto/Apple library imports, free space, connected devices, Android WhatsApp version and backup visibility, and existing iPhone trust/app version. It does not initiate pairing or change phone data. It can start the local ADB daemon and create ordinary host-tool state. Optional Full Xcode/ipatool checks are reported for later model experiments.

```sh
wamigrate doctor --offline --no-report
wamigrate doctor --json
wamigrate doctor --report local-check.json
```

`migration-report.json` is private (0600), local and excluded from Git. It contains aggregate prerequisites/versions without message bodies or raw device identifiers by default. `--include-device-identifiers` opts into serial/UDID in the private report. With multiple phones, select explicitly using `--android-serial` / `--iphone-udid`. `--workspace` checks another existing storage volume; `--required-free-gib` supplies a measured budget.

Exit codes: 0 = required checks requested by this invocation passed; 1 = required prerequisites missing; 2 = invocation/report error. Offline mode never establishes device readiness. `ready_for_restore` is always false.

## Current source-only commands

```sh
wamigrate pull --list
# After a fresh exported-key crypt15 file is prepared without cloud upload:
wamigrate pull --source /sdcard/Android/media/com.whatsapp/WhatsApp/Databases/msgstore.db.crypt15
# Use the exact output path printed by pull; decrypt prompts for the key locally:
wamigrate decrypt work/pull-REPLACE_WITH_RUN_ID/msgstore.db.crypt15
# Inspect the frozen local output without contacting either phone:
wamigrate inspect work/decrypt-REPLACE_WITH_RUN_ID/msgstore.db
wamigrate normalize work/decrypt-REPLACE_WITH_RUN_ID/msgstore.db --dry-run
wamigrate archive create work/decrypt-REPLACE_WITH_RUN_ID/msgstore.db
wamigrate archive verify work/archive-REPLACE_WITH_RUN_ID
wamigrate semantics work/decrypt-REPLACE_WITH_RUN_ID/msgstore.db
```

`pull` requires an explicit full crypt15 source, verifies remote/local hashes and source stability, and keeps an owned 0400 encrypted copy under a private 0700 run directory. `decrypt` authenticates before staging any plaintext, uses a bounded second pass, validates SQLite and produces a private aggregate report. No key argument, password guessing, crypt14 private-key extraction or iPhone operation is supported. See [SOURCE_COMMANDS](docs/SOURCE_COMMANDS.md).

Engine 0.0.29 tightens actual candidate scope, unknown-encryption rejection and UTC safety-date checks in the [restore preflight](docs/RESTORE.md). Engine 0.0.28 added a [guarded restore](docs/RESTORE.md) (`wamigrate restore-candidate`): a dry run by default, with strict checks and a typed confirmation, plus the Stage 3 runbook. Engine 0.0.27 added the [backup builder](docs/BACKUP_BUILDER.md): `backup extract-store` and `backup build-candidate` (a WhatsApp-only candidate backup, no restore). Engine 0.0.26 added the first scratch-only [converter](docs/CONVERTER_V0.md) (`wamigrate convert-text`), which prepends interpreted direct texts into a copy of an iPhone WhatsApp database. Engine 0.0.25 lets `backup inspect` read [encrypted iPhone backups](docs/ENCRYPTED_BACKUPS.md) with a hidden password prompt (tested on generated backups only). Engine 0.0.24 added [`rebind-observations`](docs/OBSERVATION_REBIND.md), which carries the human observations to a later snapshot when the observed rows are provably unchanged. Interpretation v1 then interprets 19 of 128 rows. Engine 0.0.23 added a read-only [combined source preview](docs/SOURCE_PREVIEW.md) (`wamigrate source-preview`) joining a verified archive and relationship bundle of the same source. Engine 0.0.22 added a [source-only relationship adapter](docs/NORMALIZED_RELATIONSHIPS.md)
through `wamigrate normalize-relationships create` / `verify`. It consumes verified
relationship-v1 evidence, retains the exact input bundle and adds conservative
per-message dispositions. Independent replay passes on all three test snapshots;
reply candidates stay structural-only/unresolved and migration eligibility stays
zero. Existing archives, ledgers and source files are unchanged.

Engine 0.0.21 adds [private source relationship records](docs/SOURCE_RELATIONSHIPS.md)
with `wamigrate relationships create` and `verify`. Per-message star states,
quote outcomes and capped candidate references are independently replayed against
an exact source copy. Native three-source checks pass, original files/archives
stay unchanged, and candidates remain structural evidence without migration
approval. No new phone backup or key entry is needed.

Engine 0.0.20 adds [read-only quote/star diagnostics](docs/ANDROID_QUOTE_STAR.md)
to `wamigrate semantics`. Generated tests and installed CLI/API replay match the
121/127/128-row test snapshots; the final source has one matching same-chat quote
and one raw-star-one row. All source/archive hashes remain unchanged. No semantic,
identity or iPhone conversion rule is promoted.

**848 tests passed for the reviewed source snapshot.** CI checks the public copy independently. On 2026-10-17, our CLI also extracted, authenticated and inspected a real test-phone crypt15 backup: realme Android 16, regular WhatsApp 2.26.40.76, 121 raw message rows, 48 chat rows and 19 media rows. SQLite integrity passed with zero declared foreign-key violations. Inspection found 59 LID/phone mapping rows, one unmapped LID chat, a negative chat-reference row and 102 zero sender references; no groups were present. These are counts and unresolved semantics, not migration eligibility. The user prepared the backup offline and entered the key in the local hidden prompt. Media files, complete parsing and iPhone migration remain unvalidated. Keep encryption keys out of chat and screenshots. See [inspection findings](docs/INSPECTION.md). A [normalization dry run](docs/NORMALIZATION_PLAN.md) accounted for all 121 rows. The [private archive](docs/ARCHIVE.md) now preserves the exact source plus 121 messages, 48 chats and 589 identity rows and passes independent source/projection verification. No row is marked supported for migration until sender/self rules and message semantics are verified. A [semantic evidence audit](docs/SEMANTIC_EVIDENCE.md) now distinguishes type and sender contexts: 66 system-companion rows carry `from_me=1`. Two manual offline UI samples (sent and received code-0 text) replayed successfully against this exact snapshot. [Interpretation profile v1](docs/INTERPRETATION.md) (`wamigrate interpret`) classifies record category before direction and interprets 15 direct texts under that scoped evidence; the other 106 rows remain unsupported or sentinel. Self identity, groups and iOS behavior remain unverified. A [read-only backup reader](docs/BACKUP_READER.md) (`wamigrate backup inspect`) checks local iOS backups and locates WhatsApp's chat store; its reports hide unfamiliar filenames/domain strings and reject detected filesystem changes. The completed native capture has also been inspected read-only; verification gates remain open. Encrypted backup reading has generated-fixture coverage; native encrypted reading remains unverified. [Saved-catalog comparison](docs/BACKUP_COMPARISON.md) now compares recorded paths/digests with separate metadata counts; it does not re-read native backup bytes or prove copy protection/recovery.

The native iPhone data is **companion-mode reference data**; the Android snapshot is from a **disposable test phone**. The real Android history has not been extracted, and no same-account migration pair is established. [Read-only iOS research](docs/IOS_RESEARCH.md) (`ios-inspect`) now records Core Data structure, candidate relationships and [LID/group context](docs/IOS_IDENTITY_CONTEXT.md), with all migration-readiness flags false. [Hierarchy and joint-context audits](docs/IOS_ALLOCATION_CONTEXT.md) extend those structural observations; the [conversion evidence contract](docs/CONVERSION_CONTRACT.md) defines the gates for a future writer, which remains unimplemented. [Date, field and ordering observations](docs/IOS_FIELD_ORDERING.md) and a [source-bound structural receipt](docs/IOS_EVIDENCE_PROFILE.md) extend that research without verifying insertion or display rules. [Parent/media topology](docs/IOS_TOPOLOGY.md) is now measured; [controlled-device cases](docs/CONTROLLED_DEVICE_PLAN.md) are prepared but unexecuted because no separate test iPhone is available.

For optional private text review, run `wamigrate review-text DATABASE` yourself in a local Terminal and follow [SEMANTIC_EVIDENCE](docs/SEMANTIC_EVIDENCE.md). It displays private content: never run it through an agent tool or paste its transcript into chat. Share only the final result. Observations remain private and do not promote conversion rules.

## Original Phase 0 session result

- Audited all ten requested repositories plus the kwvg/watoi fork used by the newer recipe; full clones retained under ignored `research/upstream/`.
- Recorded exact upstream commits, maintenance/issue evidence, compatibility gaps and architecture decisions.
- Installed ADB and iPhone utilities with Homebrew, created `.venv`, pinned the installed Python environment and initialized this local Git repository.
- Implemented read-only doctor and **15 passing tests**; dependency consistency and helper imports pass.
- Live check: Apple Silicon, macOS 15.7.9, Python 3.14.4; neither phone detected. Roughly 17 GiB free is a research budget only. Full Xcode is absent and IPA tooling is deferred.
- No phone data, real WhatsApp database or iPhone backup was modified. No account registration, key entry, cloud upload or restore occurred.

The major findings are active-account database selection, unsafe empty-table relationship inference in a recent converter, unresolved group behavior, differing stable/current crypto packages, and unverified iOS 27 restore behavior. The reference blog's final iCloud round trip does not satisfy the local-only requirement. No current device/version tuple is certified for migration.

## Documentation

| Document | Contents |
| --- | --- |
| [HANDOFF](docs/HANDOFF.md) | Start here: current status, safe resume, code map and next task |
| [ROADMAP](docs/ROADMAP.md) | Complete research/implementation phases and dependency gates |
| [TEST_PLAN](docs/TEST_PLAN.md) | Planned controlled corpus, stable case IDs and evidence levels |
| [RESEARCH_LOG](docs/RESEARCH_LOG.md) | Completed checkpoints, decisions and session update template |
| [RESEARCH](docs/RESEARCH.md) | Repository-by-repository audit, pinned code links, evidence, matrix and open questions |
| [ARCHITECTURE](docs/ARCHITECTURE.md) | Complete proposed pipeline, identity/group model, account selection, transport gates |
| [SAFETY](docs/SAFETY.md) | Immutable safety snapshots, verification, concrete restore approval, rollback and cleanup design |
| [ENVIRONMENT](docs/ENVIRONMENT.md) | Actual installed dependencies, repeatable setup and remaining prerequisites |
| [ANDROID_SCHEMA](docs/ANDROID_SCHEMA.md) | Current-device schema discovery and count/decryption acceptance |
| [INSPECTION](docs/INSPECTION.md) | Implemented inspect command, native schema/identity findings, privacy and limits |
| [NORMALIZATION_PLAN](docs/NORMALIZATION_PLAN.md) | Mandatory dry-run accounting, generated group tests and remaining evidence |
| [SEMANTIC_EVIDENCE](docs/SEMANTIC_EVIDENCE.md) | Structural type/sender evidence, private human review, native findings and remaining gates |
| [CONVERSION_CONTRACT](docs/CONVERSION_CONTRACT.md) | Design v1: canonical provenance, evidence gates and future scratch-writer boundary |
| [CONTROLLED_DEVICE_PLAN](docs/CONTROLLED_DEVICE_PLAN.md) | Step-by-step actual status, K01–K24 recipe and primary hardware dependency |
| [IOS_TOPOLOGY](docs/IOS_TOPOLOGY.md) | Typed parent cycles and reciprocal/shared media links, with semantic limits |
| [IOS_FIELD_ORDERING](docs/IOS_FIELD_ORDERING.md) | Timestamp hypotheses, field/null patterns and literal pointer/sort/tie observations |
| [IOS_EVIDENCE_PROFILE](docs/IOS_EVIDENCE_PROFILE.md) | Versioned source-bound structural receipt; no writer eligibility |
| [IOS_ALLOCATION_CONTEXT](docs/IOS_ALLOCATION_CONTEXT.md) | Candidate hierarchy/root counters and joint type/direction/member observations |
| [IOS_RESEARCH](docs/IOS_RESEARCH.md) | Companion-role Core Data observations, privacy and missing primary baseline |
| [BACKUP_REMOUNT](docs/BACKUP_REMOUNT.md) | Explicit current-content audit after remount, preserving legacy binding and safety limits |
| [BACKUP_COMPARISON](docs/BACKUP_COMPARISON.md) | Compare saved catalog contents across copies; no current-byte/protection/recovery claim |
| [BACKUP_CATALOG](docs/BACKUP_CATALOG.md) | Private whole-capture checksums and independent re-read; no recovery claim |
| [BACKUP_READER](docs/BACKUP_READER.md) | Read-only iOS backup inspection, active-account evidence, privacy and limits |
| [INTERPRETATION](docs/INTERPRETATION.md) | Versioned interpretation profile v1, sender representation, evidence scope and native result |
| [ARCHIVE](docs/ARCHIVE.md) | Private source snapshot, structured records, row ledger and independent verification |
| [IOS_SCHEMA](docs/IOS_SCHEMA.md) | Native store/model evidence, active-account paths and semantic invariants |
| [TESTING](docs/TESTING.md) | Executed tests, fixtures, failure injection and device acceptance |
| [MILESTONE_1_RESULTS](docs/MILESTONE_1_RESULTS.md) | Native Android crypt15 test procedure, verified results, limitations and implementation history |
| [SOURCE_COMMANDS](docs/SOURCE_COMMANDS.md) | Implemented pull/decrypt commands, limits, key handling and observed source validation |
| [NEXT_MILESTONE](docs/NEXT_MILESTONE.md) | Source milestone evidence and next Android schema inspection plan |
| [Research evidence](research/README.md) | Dated snapshots, cloning/reproducibility policy |

## Development

After changing engine source, reinstall the local package before running the installed CLI:

```sh
.venv/bin/python -m pip install --no-index --no-build-isolation --no-deps .
.venv/bin/python -m pytest -q
.venv/bin/python -m pip check
```

To recreate host dependencies, review `scripts/setup-macos.sh` and run it with zsh. It runs host-only diagnostics. It does not install full Xcode or authenticate to Apple. Diagnostics use standard-library Python; decryption needs the pinned research dependencies. GUI, history merging and cleanup remain unimplemented. Conversion and restore commands are experimental and require their documented gates.

GPL-3.0-or-later; see [LICENSE](LICENSE). Not affiliated with WhatsApp, Meta or Apple.

Historical private-lab capture decision (2026-10-19): [reuse the existing backup](docs/CURRENT_BACKUP_DECISION.md), with no new phone capture. Targeted checks verify all 421 mismatching payload hashes; all 14 affected regular-WhatsApp databases pass integrity and declared-FK checks. Independent safety storage and a primary-mode test iPhone remain unavailable; conversion/restore stay blocked.

[Authenticated incremental inventory](docs/ANDROID_INCREMENTALS.md) is available in 0.0.19. It accepts local crypt15 ZIP research inputs with a hidden key prompt; no archive extraction, delta application, full-database reconstruction or test-message verification is claimed. Both native ZIPs authenticated successfully. Their JSON/protobuf structure is observed, but older date candidates and absent literal test markers leave current-case capture unverified.
