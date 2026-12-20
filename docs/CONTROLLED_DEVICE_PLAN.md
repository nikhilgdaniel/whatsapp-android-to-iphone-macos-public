# From local research to controlled migration tests

Updated 2026-10-19. The user asked to continue through the expansion stage and reconfirmed that **only the companion-mode reference iPhone is available**. That prevents completion of primary-baseline, conversion and restore acceptance. This document prepares the next work; it does not authorize account/device changes or claim those experiments ran.

## The eight user-facing steps

| Step | Current status | Evidence still required |
| --- | --- | --- |
| 1 Review/merge previous PR | PR #19 already merged at `7412223` | Preserve merged history |
| 2 Parent/media local checks | Implemented and exercised on companion reference, 0.0.16 | Meanings remain unverified; see [IOS_TOPOLOGY](IOS_TOPOLOGY.md) |
| 3 Controlled examples | 24-case synthetic recipe pack and private comparison oracles prepared; **not executed** | Separate controlled hardware/accounts and safe Android network state |
| 4 Primary baseline/safety | Blocked | Separate test iPhone, proven role/account/build, protected source and pre-registration safety/recovery evidence |
| 5 First 5–10-message converter | Blocked; writer absent | CC01–CC09 rules/evidence, including exact native semantics/allocation and safety prerequisites |
| 6 Controlled restore/rollback | Blocked; restore/rollback absent | Verified candidate, reviewed exact transport scope and concrete approval, disposable recovery/visibility proof |
| 7 Expand history/groups/media | Planned | Passed direct-text device proof, then independent group/media/scale acceptance |
| 8 Real Android migration | Deferred | Production source protected, exact supported tuple/features and same-account plan; meaningful target-history merge separately validated |

More companion queries cannot prove a primary baseline or app-visible transfer. Local checks are a useful checkpoint, not a substitute for step 4.

## Controlled corpus pack

[fixtures/native-corpus-plan-v1.json](../fixtures/native-corpus-plan-v1.json) defines the existing K01–K24 IDs from [TEST_PLAN](TEST_PLAN.md), synthetic seed text, stage and required private comparison oracle. Every case is `planned`, global execution is `not_executed`, and the pack authorizes no device action. Listed media assets are requirements only; they have not been generated, captured or transferred. These recipes do not specify SQL tables/types or expected production flags. Seed text is data to enter in the agreed test app later; never execute it as shell code.

Keep an actual case ledger privately, separate from this recipe. Record case ID, controlled role, exact device/app builds, pre/post snapshot hashes, source row binding, UI date/direction/sender observations, source/target relation evidence, expected versus actual result and unresolved differences. Phone numbers, names, messages, raw timestamps, paths, screenshots and private row IDs stay local. Publish only fixed case IDs, sanitized counts and accepted/blocked reasons.

For K21, a clustered send may not produce tied timestamps. Record the actual case; do not call a generated tie or edited DB row native evidence. For K23, naturally unavailable identities remain unavailable. For unsupported modern types, a reconciled unsupported outcome is preferable to invented support.

## Before any controlled account/device change

This section is future sequencing, not instructions to perform it on today's daily phone.

1. Establish a separate test iPhone and consenting controlled accounts. Record exact model/iOS/app builds and actual primary role independently of a CLI role declaration. The current companion copy cannot be promoted by relabeling it.
2. Preserve the Android test archive and the iPhone's untouched pre-registration full safety backup, with independently protected copy and recovery evidence. The companion-mode reference capture cannot serve as a different test phone's safety backup. Preserve existing encryption and credentials; never disable encryption to accommodate a reader.
3. Resolve the test Android's queued Google-backup state with the user without uploading history. It was last kept offline. No automatic internet/account changes or fresh group sends are authorized by this plan.
4. Map the same-number registration transition: registering the destination can log the source out. Protect and verify the needed source snapshot before any such agreed transition. Do not use the real Android history to create the initial corpus.
5. Discover the actual primary active account/store and exact model/schema. Keep raw state private. No downloaded/current IPA or hand-built schema can silently substitute for the installed native build.

Concrete state-changing steps must be reviewed when the actual hardware and protected inputs exist. Never request Apple credentials, OTPs or backup keys in chat. Unmodified-backup recovery and later candidate restore require the separate safety/approval gates in [SAFETY](SAFETY.md); this checklist grants neither.

## Evidence needed before writing 5–10 texts

Compare controlled native incoming/outgoing/plain/Unicode examples with Android source interpretations. Independently establish identity/account, timestamp epoch/precision, type/direction/sender rules, native required fields, Core Data allocation, session counters, last-message selection and ordering/ties. The existing companion has 44 below-maximum last pointers and nonmonotonic date/sort pairs; do not “fix” those by assumption.

Then implement a profile-bound scratch writer, preserving native unknown fields and every unsupported source disposition. Validate input/candidate bindings, source immutability, exact mapping ledger, SQLite integrity, explicit Core Data links/inverses and native model reopen where available. No meaningful existing destination history in the first experiment. [CONVERSION_CONTRACT](CONVERSION_CONTRACT.md) CC01–CC12 remains authoritative; none is satisfied by the recipe pack.

## Device proof and step-7 expansion

First prove recovery from an unmodified backup on the controlled phone under a concrete reviewed plan. A 5–10-message candidate follows only when verified. Validate local visibility, exact texts/direction/senders, search/order/preview, new messages, unrelated canaries, reboot persistence, second local-backup reconciliation and rollback. Transport exit 0 is not success; no iCloud round trip is an accepted workaround.

Expand only after direct-text device proof:

- 100+ known texts, then measured large synthetic histories with exact accounting and memory/disk/runtime budgets. Host-only generated benchmarks cannot establish device capacity.
- Groups separately: subject/session, each historical sender, self/PN/LID ambiguity, removed/admin/current members, oldest/latest/search/new messages and rollback. A resolved member link alone is not acceptance.
- Media separately: image/caption/thumbnail, video, voice note, document, sticker; verify original bytes, native paths/relationships, offline open/playback, reboot and second backup. Current media metadata rows are not files.
- Replies/stars/archive and modern types get their own verified mappings and explicit unsupported dispositions. Existing meaningful-history merging stays a later independent gate.

Stop on unexpected setup/erase requirements, unclear account/store selection, missing recovery, unsupported required fields or candidate mutation. Retain failed runs; do not retry destructively or hide failure by resetting the device.

## Immediate continuation

An [Android-only offline preparation track](ANDROID_CONTROLLED_CASES.md) can run
before separate primary iPhone hardware exists. It prepares four self-chat variants
without internet and preserves the existing crypt15 first. It is not delivery,
incoming/group or cross-platform acceptance. User UI actions and a post-case local
Android snapshot are still pending. The existing 24-case pack remains unexecuted.

The next dependency is controlled primary hardware and native/UI evidence. Until it exists, maintain the verified archive/reference research and preserve backup verification questions; do not manufacture a converter against the companion store. [HANDOFF](HANDOFF.md) records the exact implementation/test checkpoint and private inventory convention.
