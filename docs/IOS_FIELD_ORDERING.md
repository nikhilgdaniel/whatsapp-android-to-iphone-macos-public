# Timestamp, field and ordering observations (0.0.15)

Updated 2026-10-19. `ios-inspect` report schema 4 adds fixed-field storage/null patterns, numeric date hypotheses and literal ordering/pointer diagnostics. All use the shared frozen-copy inspector. There is no converter, timestamp transform, required-attribute profile or ordering repair.

Exact reference remains iPhone18,1 / iOS 26.6.2 build 23G90 / regular WhatsApp 26.40.77 build 1088046803, **companion mode**. The Android archive is unrelated disposable-test data; no production Android extraction or primary migration pair exists. Code does not infer the installed build from SQLite.

## Privacy, bounds and missing evidence

Only allowlisted field names, aggregate SQLite storage classes, fixed context labels and bounded raw codes appear. The audits never select message text, field values, raw timestamps, date minima/maxima, stanza IDs, JIDs, defaults, arbitrary type strings or unfamiliar column names for output. Empty text and empty blobs are counted separately from NULL. Declared type strings are reduced to SQLite affinity; declared NOT NULL is separate from empirical presence. Neither proves what the app requires.

Message fields: `Z_OPT`, `ZMESSAGETYPE`, `ZISFROMME`, `ZCHATSESSION`, `ZGROUPMEMBER`, `ZMEDIAITEM`, `ZPARENTMESSAGE`, `ZMESSAGEDATE`, `ZSENTDATE`, `ZSORT`, `ZSTANZAID`, `ZSTARRED`, `ZFLAGS`, `ZFROMJID`, `ZTOJID`. Session fields: `Z_OPT`, `ZLASTMESSAGE`, `ZLASTMESSAGEDATE`, `ZGROUPINFO`, `ZARCHIVED`, `ZUNREADCOUNT`, `ZMESSAGECOUNTER`. Missing fields/context are unavailable rather than invented.

Message storage counts share the exact context/type/direction/member partition used by the prior matrix. Each field's five storage-class counts and the cells' row counts must reconcile. At most 1,024 field cells are allowed; ordering audits refuse more than 1,000,000 message or session rows. The existing input-size and SQL deadlines also apply. Bounds fail instead of publishing truncated evidence. These are research budgets, not supported migration capacities.

## Timestamp hypotheses

The version-1 hypothesis window is fixed: 2009-01-01 inclusive to 2100-01-01 exclusive UTC. Three arithmetic candidates are tested without selecting one: Unix seconds, Unix milliseconds, and seconds relative to 2001-01-01 (978,307,200 seconds after the Unix epoch). Candidate windows can overlap; matching only one of these windows still does not verify the field's epoch, unit or meaning. Dates outside the window remain accounted, without being called corrupt. No current-time heuristic is used.

| Field | NULL | Integer storage | Real storage | Fractional | Finite numeric | Fits reference-2001 candidate window |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Message `ZMESSAGEDATE` | 0 | 12,289 | 1,763 | 1,763 | 14,052 | 14,052 |
| Message `ZSENTDATE` | 9,857 | 86 | 4,109 | 4,109 | 4,195 | 4,195 |
| Session `ZLASTMESSAGEDATE` | 63 | 684 | 35 | 35 | 719 | 716 |

All numeric values are positive and finite on this reference; zero text/blob values occur in these date columns. Neither Unix candidate window matches a native numeric value. The three session dates outside the reference-2001 window remain unexplained. `ZSENTDATE` is numerically below `ZMESSAGEDATE` in 153 rows, above it in 4,042 and equal in zero; 9,857 are noncomparable. Do not assign send/receive/receipt meanings from these comparisons or coerce a missing date to zero. Preserve fractional precision until a target rule is verified.

## Field presence by context

The 81 message cells reconcile to 14,052 rows. All 15 allowlisted message columns and all seven allowlisted session columns exist, but **none declares NOT NULL**. That does not authorize omitting them from a future insertion.

| Message field | NULL rows |
| --- | ---: |
| `Z_OPT`, `ZMESSAGETYPE`, `ZISFROMME`, `ZCHATSESSION`, `ZMESSAGEDATE`, `ZSORT`, `ZSTANZAID`, `ZFLAGS` | 0 each |
| `ZGROUPMEMBER` | 8,887 |
| `ZMEDIAITEM` | 1,276 |
| `ZPARENTMESSAGE` | 13,917 |
| `ZSENTDATE` | 9,857 |
| `ZSTARRED` | 14,025 |
| `ZFROMJID` / `ZTOJID` | 4,394 / 8,521 |

No allowlisted message field contains empty text on this reference. Zero NULL/empty stanza IDs is not a uniqueness or ID-generation rule. A NULL star flag is not automatically false, and the 27 non-NULL values do not establish 27 UI-starred messages.

Within peer-namespace/raw-type-0 cells, raw direction 0 has 2,175 rows and 2,149 non-NULL media links; raw direction 1 has 2,093 rows and 2,093 non-NULL media links. These are unverified raw type/direction codes. They demonstrate why a non-NULL media relationship cannot by itself classify a visible attachment. No attachment file was tested or migrated.

## Last-message pointers and ordering

Pointer owner/target keys must be unambiguous positive integers before date comparisons. NULL, zero, negative, noninteger, unresolved, duplicate target, invalid target/session reference, wrong-session, invalid owner and ambiguous owner are distinct states. Existence/count queries avoid multiplying rows or selecting an arbitrary duplicate target.

| Native observation | Count |
| --- | ---: |
| Sessions | 782 |
| NULL last-message pointers / unique same-session targets | 60 / 722 |
| Pointer at session's numeric maximum message date | 678 |
| Pointer below session's numeric maximum message date | 44 |
| Pointer at a tied numeric maximum (subset of 678) | 180 |
| Noncomparable pointer dates | 0 |
| Session date equals / below / above pointed message date | 506 / 182 / 23 |
| Session date vs pointed message noncomparable | 11 |
| Within-session timestamp tie groups / rows / sessions | 800 / 2,463 / 324 |

The maximum includes **all raw message categories**, not a verified set of UI-visible messages. The 44 below-maximum pointers are not declared wrong. Do not replace last-message selection with `MAX(date)` or assume the session date copies the pointed row.

Ordering by finite numeric `ZSORT` within uniquely resolved sessions gives 14,052 comparable rows / 722 sequence starts. Adjacent date increases: 11,506; equalities: 1,660; decreases: 164. No native sort ties or excluded sort/date rows occurred. This does not prove sort-key generation, gap handling or a universal display order.

Generated ambiguous cases exclude the entire session if its numeric sort keys tie, rather than let SQLite choose an arbitrary `LAG` order. Invalid sort/session rows and noncomparable dates are counted separately. Numeric date comparisons do not imply timestamp semantics.

## Verification and reference preservation

The installed CLI 0.0.15 audited hash-bound local ChatStorage/LID references. Both hashes and mtimes match their private bindings before and after; report/profile bindings agree. Reports and private locations stay in ignored `work/`. No phone, original SSD backup, account, network or production Android change occurred.

A preliminary schema lookup during this session opened the old local reference with SQLite `mode=ro` without `immutable=1`; SQLite created a zero-byte WAL and a 32,768-byte SHM beside it. The ordinary inspector correctly refused that path. All those files were retained without deletion/checkpoint. Database bytes still matched saved provenance. A separate owned 0400 byte-identical reference was created only after verifying the known database hash and absent/empty WAL/journal; this is research-copy recovery, not a general sidecar bypass or backup-safety waiver. Use the new reference in the private inventory. For future schema questions, use the frozen-copy inspector; never connect directly to reference files with `mode=ro` alone.

Thirty-eight generated tests cover numeric boundaries/overlap/nonfinite/extreme values, fractional dates, missing shapes, typed storage/nulls, default/type-name privacy, pointer partitions, duplicates and malformed owner/target keys, ties, reverse dates, resource limits, denied message-text reads, changed bindings, primary-role non-promotion, empty stores and WAL sidecar refusal/preservation. They validate our logic, not production WhatsApp requirements. See [TESTING](TESTING.md).

## Next native questions (not actions authorized here)

1. Match controlled primary-device incoming/outgoing text and UI times privately, including fractional precision, before promoting any timestamp or type/direction rule.
2. Compare the visible last item against date/sort and type/category for below-maximum pointer cases. Explain category eligibility; do not repair them by assumption.
3. Observe tied-date ordering and the effect of a new message on sort/session counters using a controlled primary baseline.
4. Establish required/default/relationship fields using matching model/native controlled evidence; copying an entire opaque native row is not a safe template policy.
5. Separate historical sender/member/parent/star/media semantics from field presence. Media bytes and playback remain a separate subsystem.

These require a separately agreed controlled corpus/hardware plan. The companion-mode reference iPhone stays excluded from registration, conversion and restore. [IOS_EVIDENCE_PROFILE](IOS_EVIDENCE_PROFILE.md) describes the implemented observation profile; [CONVERSION_CONTRACT](CONVERSION_CONTRACT.md) keeps the writer gates open.
