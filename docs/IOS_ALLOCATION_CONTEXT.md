# Core Data allocation and joint context observations (0.0.14)

Updated 2026-10-19. `ios-inspect` report schema 3 adds two read-only audits on the existing frozen SQLite reference path. It neither allocates IDs nor writes messages. Exact native reference: iPhone18,1 / iOS 26.6.2 build 23G90 / regular WhatsApp 26.40.77 build 1088046803, companion mode. The separate Android input is disposable-test data; no same-account pair exists.

## Metadata and candidate inheritance roots

`ios_coredata.py` inspects ordinary `Z_PRIMARYKEY` rows with `Z_ENT`, `Z_NAME`, `Z_SUPER` and `Z_MAX`. It counts malformed values, duplicate entity IDs/names, missing parents and cycles. Duplicate IDs are excluded from unambiguous traversal; the audit never chooses the largest counter. A missing shape is unavailable, not an invented zero counter.

The traversal treats NULL/zero parent as a candidate root, resolves ancestor chains, and compares valid root counters with maximum positive keys observed across the root's descendant entities. Child counters are not treated as independent allocators. All ordinary tables with `Z_PK` and `Z_ENT` participate, including unfamiliar names; names, entity IDs and actual key/counter values are excluded from the output. Invalid key/entity rows and unknown or unresolved entities remain separate diagnostics.

Limits: 4,096 metadata entities, 256 ordinary entity tables and 4,096 distinct entity observations per table, inside the existing frozen-copy SQL deadline. Exceeding a bound fails rather than publishing truncated evidence. Name-to-table similarity is reported only as an aggregate candidate count.

| Native observation | Count |
| --- | ---: |
| Metadata rows / unique valid entity IDs | 15 / 15 |
| Candidate roots / nonroot entities | 15 / 0 |
| Duplicate IDs or names; malformed metadata fields | 0 |
| Cyclic entities / unresolved hierarchy entities | 0 / 0 |
| Ordinary entity tables | 15 |
| Entities observed in rows / roots with observed keys | 13 / 13 |
| Entities observed across multiple tables | 0 |
| Name-derived table candidates | 13 |
| Invalid record key/entity rows; unknown/ambiguous or unresolved-root rows | 0 |
| Root counters compared / below observed keys | 13 / 0 |

This store has **no observed inheritance example**. Synthetic child/cycle tests validate our traversal logic, not WhatsApp's production hierarchy semantics. Counter consistency does not prove allocation, locking or reopen behavior. `allocation_rules_verified` and `safe_next_key_available` remain false.

## Joint message context

`ios_matrix.py` partitions each message once by session namespace context, bounded raw type/direction code and member-link state. It uses existence/count subqueries so duplicate target keys cannot multiply message counts. A duplicate session is ambiguous; NULL, zero, negative, noninteger, unresolved, multiply resolved, same-session and different-session member links remain distinct. Literal From-JID equality against session/member values is counted, without exporting those values.

Codes outside integer 0–255 are bucketed as `outside_range`; NULL and noninteger are separate. Context labels are fixed structural labels, not verified chat kinds. At most 1,024 cells are permitted; exceeding the limit fails closed. Cell totals must equal the raw message count before reporting success.

Native result: **14,052 messages, 81 cells, all rows accounted**. Within group-namespace rows with raw direction 0 and NULL member:

| Raw type code | Rows | From equals session contact | From equals member |
| --- | ---: | ---: | ---: |
| 6 | 143 | 143 | 0 |
| 10 | 192 | 191 | 0 |
| Total | 335 | 334 | 0 |

These are the same 335 rows previously seen only through marginal counts. Their meanings remain unknown. Do not label either code as incoming, system or safe to drop. No text was read for these audits and no human UI corroboration was added. The matrix's `type_and_sender_meanings_verified` is false.

## Verification performed

Twenty-five new generated tests cover root/child counter scope, missing parents, cycles and descendants, ambiguous metadata, invalid fields, unfamiliar entity tables, unknown record entities, resource limits, joint counts versus marginals, code redaction, missing/duplicate sessions, wrong/duplicate member targets and unavailable columns. A SQLite authorizer denies reading message text while both new audits run. Source bytes/mtime and false readiness flags are checked. Fixtures are synthetic logic inputs, never production schemas.

Full suite: **363 passed**. Dependency consistency passes. The reinstalled 0.0.14 CLI audited the existing local ChatStorage/LID copies; both input SHA-256 values match their private preparation provenance. Private outputs and exact artifact locations remain under ignored `work/`. No phone, source database or SSD attempt was modified; no backup, registration, conversion or restore ran.

[CONVERSION_CONTRACT](CONVERSION_CONTRACT.md) separates these observations from future writer evidence gates. [HANDOFF](HANDOFF.md) names the next safe task and device limitations.
