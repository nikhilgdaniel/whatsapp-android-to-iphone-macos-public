# WhatsApp Android → iPhone Migration for macOS

[![macOS tests](https://github.com/nikhilgdaniel/whatsapp-android-to-iphone-macos-public/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/nikhilgdaniel/whatsapp-android-to-iphone-macos-public/actions/workflows/tests.yml)

[Project history](docs/PROJECT_HISTORY.md) · [Try the CLI](#try-the-cli-offline) · [Test plan](docs/TEST_PLAN.md)

> **Moving your chats today?** Start with the [official transfer guide](docs/MOVE_TO_IOS.md).
> The experimental Mac CLI has **no verified end-to-end iPhone restore**.

We set out to move WhatsApp history from Android to an already configured
iPhone without a factory reset, root, jailbreak or cloud conversion. The Mac
can now read an Android backup and write selected texts into a **scratch copy**
of an iPhone database. The next question is whether WhatsApp will accept and
display them on a primary iPhone.

## Before using Move to iOS

[Step 2 of the guide](docs/MOVE_TO_IOS.md#step-2--prepare-whatsapp-two-step-verification-on-android)
covers **WhatsApp two-step verification on Android before transfer**. The
maintainer completed one Move to iOS transfer without manually entering an
SMS code. That outcome doesn't guarantee you can skip registration verification.
Follow the verification prompts shown on your device.

Move to iOS runs during iPhone setup. The [guide](docs/MOVE_TO_IOS.md) also
links to WhatsApp's in-app transfer instructions and explains how the WhatsApp
PIN, registration code and Apple pairing code differ.
[Machine-readable guidance](docs/MIGRATION_GUIDANCE.json) records the same limits.

## What happened in the private tests?

| Research milestone | Recorded result |
| --- | --- |
| Development, October 17–20, 2026 | **113** distinct commits across branches · **42** merged pull requests · **14** GitHub push events |
| Android test phone | **3** authenticated snapshots · **128** message rows in the latest · **48** chats |
| iPhone backup | **136.9 GB** checked · **134,430** files reread after reconnecting the drive |
| Scratch conversion | **3** test texts added with an explicit mapping · **14,052** existing messages unchanged |
| Automated checks | **15 → 833** passing tests during development · [**848** on the public snapshot](https://github.com/nikhilgdaniel/whatsapp-android-to-iphone-macos-public/actions/runs/50587523179) |

**The first conversion added zero messages.** Of 19 texts the parser could
interpret, 16 had no matching chat and three were too recent to insert before
existing history. Only after we explicitly mapped three test texts to an empty
chat did the writer add them. The iPhone database came from a companion device.
We never restored that copy to a phone.

[Read the experiment and daily GitHub breakdown](docs/PROJECT_HISTORY.md) for
the backup that stopped near 100%, how we checked the replacement, and what
remains unproven. Including December publication work, the private project
reached **115 commits and 15 recorded push events**. GitHub counts branch
creations and PR merges separately. The exact number of terminal push commands
is unknown.

## What works today?

| Stage | Evidence | Limit |
| --- | --- | --- |
| [Extract and decrypt](docs/MILESTONE_1_RESULTS.md) | Android 16, regular WhatsApp 2.26.40.76, local crypt15 backup | One test phone. No production Android history used. |
| [Interpret messages](docs/OBSERVATION_REBIND.md) | 19 texts classified, 108 unsupported rows retained, one possible internal marker | Self-chat identity and group senders need more evidence. |
| [Inspect iPhone backups](docs/BACKUP_READER.md) | Read a real unencrypted companion backup and examined the WhatsApp store | [Encrypted reading](docs/ENCRYPTED_BACKUPS.md) has generated tests only. |
| [Convert text](docs/CONVERTER_V0.md) | Direct texts can be prepended to existing chats in a copy of the observed 26.40.77 store | No general history merge, group or media migration. |
| [Build a candidate](docs/BACKUP_BUILDER.md) | A 25.5 MB WhatsApp-only candidate passed local inspection | Acceptance by iOS and visibility in WhatsApp are unknown. |
| [Restore and recover](docs/RESTORE.md) | Automated checks use a simulated device. A dry run refused to proceed without a phone. | **Unverified on hardware.** The execution mode can change phone data. |

### Where contributors can help

- **Identity** — distinguish a self-chat from a direct chat when a WhatsApp
  identifier has no unique phone mapping. See the [identity findings](docs/OBSERVATION_REBIND.md).
- **Groups** — build generated cases for sender attribution and former members
  using the [controlled test plan](docs/TEST_PLAN.md). The Android sample had no groups.
- **Verification** — extend the [failure tests](docs/TESTING.md) for ambiguous
  stores, changed backup files and interrupted operations.

A primary-mode baseline, independent recovery copy and controlled device test
are still needed. The [roadmap](docs/ROADMAP.md) covers later work on attachments,
larger histories, merging and a macOS GUI.

## Try the CLI offline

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

The command above skips both phones and writes no report. With device checks enabled, doctor checks macOS/architecture, Python/SQLite, Homebrew/Git, ADB, iPhone utilities, crypto/Apple library imports, free space, connected devices, Android WhatsApp version and backup visibility, and existing iPhone trust/app version. It does not initiate pairing or change phone data. It can start the local ADB daemon and create ordinary host-tool state. Optional Full Xcode/ipatool checks are reported for later model experiments.

```sh
wamigrate doctor --json
wamigrate doctor --report migration-report-local.json
```

`migration-report.json` is private (0600), local and excluded from Git. It contains aggregate prerequisites/versions without message bodies or raw device identifiers by default. `--include-device-identifiers` opts into serial/UDID in the private report. With multiple phones, select explicitly using `--android-serial` / `--iphone-udid`. `--workspace` checks another existing storage volume; `--required-free-gib` supplies a measured budget.

Exit codes: 0 = required checks requested by this invocation passed; 1 = required prerequisites missing; 2 = invocation/report error. Offline mode never establishes device readiness. `ready_for_restore` is always false.

## Continue the research

The public project started with a clean source snapshot. The original repository
stays private. Its Git history, review threads, device backups, databases, keys
and personal reports are excluded. Please share generated examples and aggregate
results only. Read the [privacy checklist](docs/PUBLIC_RELEASE.md) before contributing.

Start with the [handoff](docs/HANDOFF.md) and [research log](docs/RESEARCH_LOG.md).
The [original audit](docs/RESEARCH.md) covers ten upstream projects and one
additional fork. The [test plan](docs/TEST_PLAN.md) separates 24 controlled
examples and 97 acceptance cases from the automated suite.

<details>
<summary>Android source commands and private local review</summary>

### Android source commands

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

For optional private text review, run `wamigrate review-text DATABASE` yourself in a local Terminal and follow [SEMANTIC_EVIDENCE](docs/SEMANTIC_EVIDENCE.md). It displays private content: never run it through an agent tool or paste its transcript into chat. Share only the final result. Observations remain private and do not promote conversion rules.

</details>

<details>
<summary>Implementation milestones and technical references</summary>

| Version | Feature |
| --- | --- |
| 0.0.29 | [Restore preflight](docs/RESTORE.md) checks actual candidate contents, encryption status, dates and changes during confirmation. |
| 0.0.28 | [Guarded restore](docs/RESTORE.md) defaults to a dry run. Device recovery remains unverified. |
| 0.0.27 | [Backup builder](docs/BACKUP_BUILDER.md) extracts the selected store and builds a separate candidate. |
| 0.0.26 | [Scratch writer](docs/CONVERTER_V0.md) prepends older direct texts to existing chats. |
| 0.0.25 | [Encrypted backup inspection](docs/ENCRYPTED_BACKUPS.md) uses a hidden local password prompt. |
| 0.0.24 | [Observation checks](docs/OBSERVATION_REBIND.md) carry evidence forward only for unchanged rows and context. |
| 0.0.23 | [Source preview](docs/SOURCE_PREVIEW.md) joins verified records from the same source. |
| 0.0.22 | [Relationship adapter](docs/NORMALIZED_RELATIONSHIPS.md) retains unsupported and unresolved rows. |
| 0.0.21 | [Relationship records](docs/SOURCE_RELATIONSHIPS.md) preserve star and quote evidence for independent replay. |
| 0.0.20 | [Quote and star diagnostics](docs/ANDROID_QUOTE_STAR.md) compare the three Android snapshots. |
| 0.0.19 | [Incremental inventory](docs/ANDROID_INCREMENTALS.md) authenticated two archives without applying deltas. |

Further reading covers [native capture](docs/NATIVE_CAPTURE.md), the
[decision to reuse that backup](docs/CURRENT_BACKUP_DECISION.md), [iOS identity](docs/IOS_IDENTITY_CONTEXT.md)
and [the original research environment](docs/ENVIRONMENT.md).

### Documentation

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

</details>

## Development

After changing engine source, reinstall the local package before running the installed CLI:

```sh
.venv/bin/python -m pip install --no-index --no-build-isolation --no-deps .
.venv/bin/python -m pytest -q
.venv/bin/python -m pip check
```

To recreate host dependencies, review `scripts/setup-macos.sh` and run it with zsh. It runs host-only diagnostics. It does not install full Xcode or authenticate to Apple. Diagnostics use standard-library Python; decryption needs the pinned research dependencies. GUI, history merging and cleanup remain unimplemented. Conversion and restore commands are experimental and require their documented gates.

GPL-3.0-or-later; see [LICENSE](LICENSE). Not affiliated with WhatsApp, Meta or Apple.
