# Conversion evidence contract v1

> **2026-10-20 update:** a first scratch writer exists: [CONVERTER_V0](CONVERTER_V0.md). The user's decision in AGENTS.md replaces CC11's disposable device with the non-disposable reference iPhone under stated safeguards. CC02, a main-device baseline, is still required before any restore.

Updated 2026-10-19. This is the proposed boundary between the verified Android archive and a future exact-build iOS writer. It is not an implemented converter, restore plan or migration-eligibility decision. `ios-inspect` schema 5 supplies observations for this contract; it does not satisfy it. Every readiness flag remains false.

## Roles and inputs

The 121-row Android source is disposable-test data. The 14,052-row iOS reference comes from the user's daily **companion** iPhone. They are not a bound source/destination pair. The production Android has not been extracted. No primary-mode test iPhone is available. These references support research on separate structures; their counts must never be presented as a migration reconciliation.

A future conversion request needs the following independently validated private inputs. Missing evidence stops candidate creation rather than selecting a default.

| ID | Required evidence | Current state |
| --- | --- | --- |
| CC01 | Verified exact Android archive, source SHA-256, installed app/build, schema fingerprint and exhaustive row-disposition ledger | Test archive verified; production source absent |
| CC02 | Destination-created active-account baseline bound to exact iOS/app build, schema/model metadata, account selection and verified primary role | Companion reference only; caller declaring `primary` is not proof |
| CC03 | Same-account ownership evidence and namespace-preserving identity profile; conflicts represented explicitly | No bound migration pair; LID topology is candidate evidence only |
| CC04 | Scoped message-category, direction and sender profiles with native records and controlled UI corroboration | Android direct-text interpretation scoped to this snapshot; no iOS semantic profile |
| CC05 | Exact-build Core Data entity/hierarchy/allocation and relationship rules; required attributes, uniqueness, counters and inverse pointers accounted | Structural observations only; no safe allocation recipe |
| CC06 | Timestamp epoch/units, precision, ordering/ties, last-message and unread/read behavior verified from controlled samples | Numeric timestamp/sort/pointer patterns observed; no destination semantic acceptance |
| CC07 | Category-specific policy for unsupported records, captions/stars/replies/media and group state; no silent drops | Source dispositions retained; target behavior unverified |
| CC08 | Protected untouched full safety copy, independent working baseline, full validation and recovery evidence | Capture/checksum evidence exists; safety/recovery gates remain open |
| CC09 | Converter and reconciliation profile version pinned; deterministic collision handling and complete output ledger | Specification only; writer absent |
| CC10 | Candidate checks: source/baseline unchanged, SQLite integrity, explicit Core Data invariants, exact accounting and native model reopen where available | Observer logic tests do not validate a candidate |
| CC11 | Disposable-device local-only restoration, app/UI/search/new-message/reboot and rollback evidence for the exact supported tuple | No separate test iPhone; no device experiment |
| CC12 | Explicit human approval of the concrete restore candidate, devices, preservation scope and rollback procedure | No restore proposed or authorized |

CC01–CC09 are prerequisites for a future first candidate. CC10 checks that candidate; CC11 establishes the device procedure on disposable hardware. CC12 applies to each real restore, after all earlier gates. A passing SQLite check, resolved join, zero process exit code or high message count cannot replace any gate. An initial proof of concept excludes meaningful existing destination WhatsApp history; merging requires a separate contract and test corpus.

## Canonical representation

Keep the existing archive v1 unchanged. A future interpretation/conversion layer references it rather than rewriting its lossless projections or silently changing its classifications. Canonical records must retain private provenance: source snapshot, source table/key with original SQLite value type, profile/evidence version, and a disposition for every source row. No source row disappears when an interpretation is unavailable.

- **Identities:** separate exact namespaced JIDs, LIDs, phone aliases, device/companion forms, owner role and group IDs. Preserve unknown formats and missing mappings. Candidate edges carry their evidence and ambiguity; neither removing a domain nor selecting the first pair proves equivalence. Leading zeros and original value types survive.
- **Chats and groups:** preserve source chat IDs and group IDs separately from destination keys. Group subject, historical participants, sender, admin/removed/current state and last-message pointers require their own evidence. A group-shaped namespace does not establish those meanings.
- **Messages:** record category before direction; sender may be owner role, explicit peer/member or unresolved evidence. Preserve text, original timestamps, source stanza/message IDs, reference edges and supported metadata privately. Unknown categories keep an explicit unsupported disposition. `NULL`, zero and absent fields remain distinct.
- **Attachments and references:** keep database metadata distinct from actual file availability, checksum, destination path and thumbnail readiness. Captions can be retained without claiming the file transferred. Replies, reactions, polls and disappearing state remain unsupported until their linked records and semantics are independently validated.

The report contains only aggregate counts, fixed schema labels and readiness reasons. Content, raw identities, device identifiers and artifact paths remain in private local artifacts. Encryption keys, Apple credentials and WhatsApp OTPs are never part of the archive/profile/report contract.

## Mapping decisions that remain prohibited

| Observation | What it supports | What it does not establish |
| --- | --- | --- |
| Android two UI samples corroborate scoped code-0 sent/received text; interpretation accounts for 15 texts | Source-bound direct-text interpretation | The meaning of iOS code 0, all Android codes or migration support |
| iOS 15 metadata entities are roots; 13 roots with rows have counters at least their observed keys | Consistency on this companion snapshot | A global `MAX(Z_PK)+1` allocator, inheritance rules on another store, `Z_OPT` rules or safe insertion |
| 4,471 LID/phone pairs pass a strict two-sided topology check; 42 phone candidates have multiple LIDs | Candidate identity topology and explicit ambiguity | Verified account equivalence or permission to collapse identities |
| 5,165 group-shaped rows have same-session member links; 1,115 have NULL links | Literal candidate relationship coverage | Every sender, membership state, or a default value for NULL links |
| Group-shaped, raw-direction-0, NULL-member rows split into type 6 (143) and type 10 (192) | A narrowed set for future semantic sampling | That either type is a system event, incoming message or ignorable row |
| 12,776 media-item rows exist | Metadata row count | 12,776 attachment files, or a universal rule that every media relationship denotes a visible attachment |

Literal From-JID comparisons are mixed, so there is no universal sender-field rule. Do not infer owner identity from frequency, treat `from_me` as sufficient before category, fill missing relationship IDs with zero, duplicate opaque account/crypto fields from template rows, or infer native semantics from generated test fixtures.

## Future writer transaction

This section specifies intended behavior; none of these writer operations is implemented.

1. Verify immutable source and baseline bindings and the applicable CC01–CC09 receipts before allocating a new private scratch candidate. Refuse input/output aliases and an incompatible build/schema/model/profile. Never open the source, safety copy or baseline for mutation.
2. Plan all dispositions and collisions before insertion. Allocate object IDs only under the validated exact-build hierarchy/counter profile; never choose the largest conflicting metadata row. Existing duplicate stanza IDs, uncertain identities or unresolved required links stop the affected supported conversion rather than guessing. Preserve unrelated native schema, metadata and rows.
3. Apply the bounded planned transaction to scratch only. Maintain keys, optimistic-lock fields, required relationships, session/group state and last-message pointers according to the validated profile. Create a private source-to-target ledger and before/after counts. A failure retains the candidate and diagnostic evidence without publishing it as usable.
4. Independently verify CC10. Reconcile `all source rows = converted + unsupported + unresolved + documented non-message/sentinel rows`, with disjoint dispositions. Reconcile actual inserted rows against the ledger, not against the unrelated companion reference's total. Check every required link and reverse pointer explicitly; declared foreign keys alone are insufficient.
5. Publish an exclusive private candidate plus a sanitized report only after validation. Candidate creation does not authorize backup injection or restore. Backup metadata/manifest editing, transport, UI acceptance and rollback remain separate gates.

A future candidate report must identify contract/profile versions, exact private input bindings, evidence states, disposition totals, per-feature losses, collision counts, integrity/link results and blocked reasons. A candidate is not a successful migration until the locally restored app is verified on the controlled device. Never use an iCloud round trip as a local-only acceptance workaround.

## Backup gate remains independent

The completed capture and its explicit remount content audit passed without changing historical bindings. Targeted audits verify all 421 Size-mismatching payload hashes/header lengths; 400 pass integrity, with 21 host-extension checks unavailable. All 14 regular-WhatsApp discrepancies pass integrity and declared-FK checks. This does not establish Apple's Size policy or full recovery. Returned `IsFullBackup=false`, independent safety storage/protection and primary-mode evidence remain unresolved. The user chose to reuse this capture: no repeat backup merely to obtain a different flag. See [CURRENT_BACKUP_DECISION](CURRENT_BACKUP_DECISION.md). No Size/metadata/binding edits or restore waiver.

## Next evidence collection

Safe work now: add read-only field/invariant diagnostics and synthetic failure cases, using already hash-bound references and fixed aggregate output. Specify native sample questions before requesting any new device state. Timestamp/storage/null/order patterns are now recorded in [IOS_FIELD_ORDERING](IOS_FIELD_ORDERING.md); the [structural receipt](IOS_EVIDENCE_PROFILE.md) binds source/schema/declared role without semantic authority. [Parent/media topology](IOS_TOPOLOGY.md) is now measured on the companion reference without semantic promotion. Controlled primary/UI cases and category eligibility for last-message selection remain missing; see [CONTROLLED_DEVICE_PLAN](CONTROLLED_DEVICE_PLAN.md). All remain observations until matched to private controlled UI samples. Primary baseline, account binding and device acceptance require separate controlled hardware; the companion-mode reference iPhone remains excluded.

Related: [HANDOFF](HANDOFF.md), [IOS_ALLOCATION_CONTEXT](IOS_ALLOCATION_CONTEXT.md), [INTERPRETATION](INTERPRETATION.md), [IOS_IDENTITY_CONTEXT](IOS_IDENTITY_CONTEXT.md), [SAFETY](SAFETY.md), [TEST_PLAN](TEST_PLAN.md).
