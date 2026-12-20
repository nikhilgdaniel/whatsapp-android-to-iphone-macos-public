# Local iOS store research (implemented 0.0.12; extended 0.0.16)

`wamigrate ios-inspect` inspects a separate local SQLite reference copy without contacting a phone, modifying the source, selecting an account or producing a migration candidate. It runs the shared frozen-copy integrity/change checks, then answers bounded Core Data research questions. This is an observer, not an iOS schema generator or conversion profile.

```sh
wamigrate ios-inspect work/REFERENCE-RUN/ChatStorage.reference.sqlite --device-role companion
```

`--device-role` is mandatory: companion, primary or unknown. It records a caller declaration, not device-role detection. Even `primary` leaves `primary_mode_baseline_verified`, `active_account_verified`, `same_account_as_android_verified`, `ready_for_conversion` and `ready_for_restore` false. A command cannot grant evidence by labeling its input.

The source must be a standalone SQLite reference without WAL/SHM/journal sidecars. The common inspector uses a private frozen copy, read-only/query-only SQL, integrity/FK checks, schema and time/size bounds, and hashes the source before/after. Existing tests cover those shared guarantees. Preparing a coherent native copy and verifying its provenance is a separate prerequisite; this command does not extract backups or automatically verify a catalog.

## Report boundary

The private 0600 report contains a source/schema hash, fixed known table counts, key/entity diagnostics, observed model-hash dictionary counts, seven candidate relationship checks, two candidate reverse-pointer checks, bounded numeric type/direction histograms and fixed JID namespace buckets. Unknown schema names, model UUIDs, row keys, message bodies, contact identities and raw JIDs are not exported. Unknown tables contribute a count only. An unfamiliar code or namespace remains unclassified; numeric codes are not assigned meanings.

Ordinary Core Data metadata/message/session tables must exist; a view cannot stand in for them. Optional shapes are unavailable rather than fabricated. NULL, zero, negative or unresolved references are counted separately. The observer never fills values, infers identity equivalence, equates a JID suffix with verified group semantics, or treats media rows as available files. Allocation/inheritance/model and relationship semantics remain unverified even when joins resolve.

## Native companion observations, recorded 2026-10-19

Exact captured tuple: iPhone18,1 / iOS 26.6.2 build 23G90 / WhatsApp 26.40.77 build 1088046803. The human confirms this is their companion-mode reference iPhone; it is excluded from restore. The same installed tuple was observed read-only again. The small Android snapshot is from a **disposable test phone**, not the real migration-source Android. No production Android extraction or same-account binding exists between these research inputs.

A regular-domain root store was copied to a new private local reference. Its actual SHA-256 matched the completed whole-capture catalog; an independent local-copy hash matched too. The copy has read-only mode bits and is not an editable candidate. The old catalog and all SSD attempts were preserved. See [NATIVE_CAPTURE](NATIVE_CAPTURE.md) for the historical whole-tree result and remount limitation; no new full backup was taken.

| Observation | Result |
| --- | --- |
| Ordinary tables / model entity-hash entries | 18 / 15 |
| Raw message / session rows | 14,052 / 782 |
| Group-info / group-member rows | 231 / 11,923 |
| Media-item / profile-pushname rows | 12,776 / 979 |
| Message → session | 14,052 resolve; no unmatched non-NULL rows |
| Message → group member | 5,165 resolve; 8,887 NULL |
| Message → media | 12,776 resolve; 1,276 NULL |
| Session → last message | 722 resolve; 60 NULL |
| Session → group info | 231 resolve; 551 NULL |
| Member → session / media → message | 11,923 / 12,776 resolve |
| Extra join rows in the seven candidate checks | 0 |
| Last-message session / media reverse-pointer mismatches in resolved positive cases | 0 / 0 |
| Session contact-JID buckets | 279 lid; 217 phone namespace; 231 group namespace; 2 broadcast; 53 unclassified |
| Member-JID buckets | 11,689 lid; 234 phone namespace |

These are raw rows and structural matches. They do not prove app-visible chat counts, full history, media availability, sender meanings, current group membership, primary-mode invariants, or the same account as Android. There are no controlled iOS UI samples, matching .momd reopen, validated PK allocation rules or primary-device baseline. No writer or restore was run.

## Next research gates

Retain this companion reference as role-specific evidence. Examine LID/phone mappings and group/member context without guessing identities; derive only proposed invariants until independent native/UI evidence exists. A conversion baseline requires a separately controlled primary-mode test iPhone and exact build/account provenance. The user currently has only the companion-mode reference iPhone. Do not promote it, re-register it or substitute its local history for the real Android source.

The 14 generated tests in `tests/test_ios_research.py` exercise privacy, reference-only role declarations, source preservation, candidate NULL/zero/unmatched links and reverse pointers, bounded code/namespace reporting, metadata failures/limits, missing/view-based core shapes, entity/key diagnostics and private CLI output. Their small SQLite fixtures are test inputs, never production iOS schemas.

## LID and group-context extension

Version 0.0.13/report schema 2 adds optional `--lid-database`, independently checked input stability, explicit pair topology/coverage and group-context partitions. [IOS_IDENTITY_CONTEXT](IOS_IDENTITY_CONTEXT.md) documents the profile, limits, native ambiguities and 18 additional tests. It does not promote identity, account, primary-role or migration readiness.

## Allocation and joint context extension

Version 0.0.14/report schema 3 adds bounded candidate hierarchy/root-counter diagnostics and a joint type/direction/session/member matrix. [IOS_ALLOCATION_CONTEXT](IOS_ALLOCATION_CONTEXT.md) records native counts and 25 new negative tests. Counter consistency is not a safe allocator; raw code combinations are not type/sender meanings. [CONVERSION_CONTRACT v1](CONVERSION_CONTRACT.md) separates these observations from future candidate/device acceptance gates. All readiness flags remain false.

## Field, date, ordering and structural profile extension

Version 0.0.15/report schema 4 adds fixed-field storage/null observations by the same joint contexts, numeric date hypotheses, last-pointer/date/sort/tie diagnostics and the hash-bound `ios-native-structure-v1` receipt. [IOS_FIELD_ORDERING](IOS_FIELD_ORDERING.md) records exact native counts, bounds, 38 new tests and the retained local-reference sidecar incident; [IOS_EVIDENCE_PROFILE](IOS_EVIDENCE_PROFILE.md) defines the receipt's limited authority. No required-attribute, epoch/unit, order, primary/build, sender or conversion/restore rule is promoted.

## Typed parent/media topology extension

Version 0.0.16/report schema 5 adds bounded parent graph and bipartite media topology in the same frozen snapshot. [IOS_TOPOLOGY](IOS_TOPOLOGY.md) records 31 new tests and exact companion-only results. `ios-native-structure-v1` is unchanged; the new findings live in the enclosing bound report, not a writer profile. [CONTROLLED_DEVICE_PLAN](CONTROLLED_DEVICE_PLAN.md) records the prepared/unexecuted native recipe and hardware dependency; no semantic/primary/migration gate is promoted.
