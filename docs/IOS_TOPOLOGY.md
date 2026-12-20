# Parent and media topology (0.0.16)

Updated 2026-10-19. `ios-inspect` report schema 5 adds `relationship_topology`. It observes typed parent/message/media relationships on a frozen local reference; it does not infer replies, attachments, account ownership or valid production insertion rules. Existing `ios-native-structure-v1` remains an observation receipt, not a writer profile; topology is a new section of the enclosing source/schema-bound report.

Reference: iPhone18,1 / iOS 26.6.2 build 23G90 / regular WhatsApp 26.40.77 build 1088046803, **companion mode**. The user reconfirmed only this daily phone is available. No primary baseline or same-account pair with the disposable Android source exists; real Android remains unextracted.

## Typed edges and limits

Only positive integer keys/references are carried into the private in-memory graph. Unexpected text/blob/noninteger values are classified in SQL and never exported or coerced into IDs. NULL, zero, negative, noninteger, unresolved and multiply resolved references remain distinct. Invalid or duplicate source keys cannot become graph nodes. Fixed context labels reuse the existing type/direction/session/member expressions; unavailable context does not hide otherwise measurable links.

Parent links distinguish self, same-session, different-session and invalid session references. Session equality compares typed positive references only; it does not prove authoritative session/account selection. Graph traversal includes only unique positive keys and unambiguous targets, is iterative and linear, and distinguishes cycle members from tails reaching cycles. Cycle findings are structural; no automatic repair or row dropping exists.

Media is a **bipartite** graph. A message key and media key with the same number are different nodes. Forward and reverse partitions independently reconcile source rows; reciprocity, conflicting reverse messages, same/different/invalid session context, shared targets and duplicate targets remain explicit. A reciprocal pair is not a corrupt cycle or proof of an attachment file.

Budget: at most 250,000 combined message/media rows and 1,024 context cells, plus existing input-size and SQL limits. Both raw input counts and all row partitions reconcile before publication. Exceeding bounds fails instead of reporting truncated results. No capacity claim is made for larger histories.

No message text, identities, parent/media IDs, file paths, raw timestamps or unknown schema names/values enter output. The graph is used only for aggregate diagnostics and is never persisted as a public mapping.

## Native observations

| Parent observation | Count |
| --- | ---: |
| Source message rows / context cells | 14,052 / 81 |
| NULL parent references | 13,917 |
| Same-session parent candidates | 135 |
| Other reference/source states | 0 |
| Unique graph nodes / resolvable edges | 14,052 / 135 |
| Cycle components/members/self cycles/tails reaching cycles | 0 each |

These 135 links are not declared 135 replies. Controlled UI comparison is missing. All unique message rows participate as graph nodes, including those with no parent edge.

| Media observation | Count |
| --- | ---: |
| Message rows / media rows | 14,052 / 12,776 |
| NULL forward media links | 1,276 |
| Reciprocal message-to-media candidates | 12,776 |
| Reciprocal media-to-message candidates | 12,776 |
| Shared targets or other states in either direction | 0 |

Earlier raw-type-0 peer examples often also had media links; reciprocity therefore does not identify attachment categories. Attachment files, paths, bytes, thumbnails and offline playback were not inspected, copied or validated. No reply/attachment rule or readiness flag was promoted.

## Executed validation

Full suite **432 passed**, including 31 new generated topology cases over 401. Coverage includes sentinels, strict numeric typing, missing shapes/context, duplicate source/target keys without multiplied counts, invalid sessions, self/cycles/tails, shared/conflicting reciprocal links, separate node namespaces, empty stores, source preservation, denied text/media-path reads, count reconciliation and resource limits. A 20,000-node generated chain exercises iterative traversal, not production WhatsApp schema or device capacity.

The reinstalled CLI 0.0.16 audited existing private ChatStorage/LID copies. Both input SHA-256 values and mtimes matched private provenance before/after; no sidecars were created on the new reference. Exact paths/reports remain in ignored `work/`. The old reference/sidecars and all SSD attempts were retained. No phone, original source/SSD database, account, network, backup setting or production Android change occurred.

## What remains

Local relationship audit is complete for these explicit reference questions. Primary/UI meanings and conversion are still unavailable. [CONTROLLED_DEVICE_PLAN](CONTROLLED_DEVICE_PLAN.md) records steps 1–8, the prepared 24-case recipe and actual hardware blocker. Do not extend companion findings into a production converter. [CONVERSION_CONTRACT](CONVERSION_CONTRACT.md) and [SAFETY](SAFETY.md) keep all native/safety/restore prerequisites intact.
