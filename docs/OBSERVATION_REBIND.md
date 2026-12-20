# Re-binding human observations (0.0.24)

Human observations (`review-text`) are bound to the exact source snapshot they were made on. A later backup of the same phone has a different hash, so the original observations no longer apply to it, even when the observed messages are unchanged. `wamigrate rebind-observations` carries them forward **only when that can be proven**.

```sh
wamigrate rebind-observations work/decrypt-OLD/msgstore.db \
  work/text-review-OLD/observations.json work/decrypt-NEW/msgstore.db
```

## What it requires

1. **Original observations replay on their own snapshot.** The prior source must be the one they were made on, and their result is kept: corroborated, partial or contradicted.
2. **Same schema** fingerprint in both snapshots, and a **different** target snapshot.
3. **Every observed row is identical, together with its context.** For each observed message, these must match exactly (typed, lossless digests):
   - the full message row (all columns)
   - its chat row
   - the session identity row
   - the sender identity row
   - every row, in every table, that references the message through `message_row_id` (details, receipts, secrets, quotes and so on)

   A single changed receipt is enough to refuse.
4. **The original observation file is unchanged** throughout. A file that was already rebound cannot be rebound again; always start from the original.
5. **Independent replay on the target** through the normal evidence reader and eligibility rules, with the same result. For example, a new message with the same text in the same minute makes a sample ambiguous and refuses.

The output is a private `observations.json` with `evidence_schema: 2` and method `human_offline_ui_match_rebound_unchanged_rows`. Its required `derived_from` block records the prior source hash, schema, original observation hash, original method and number of rows rechecked. The evidence reader rejects edited provenance: a wrong row count, an invented method, or an origin equal to the target itself.

`interpret` records `human_observation_derivation` (`direct` or `rebound_unchanged_rows`) in its report and ledger metadata. **No new human review happens.** Rebinding moves existing evidence to identical rows; it never covers new messages by itself. New messages are only interpreted through the existing scoped shape rule, exactly as on the original snapshot.

## Native result: 2026-10-20

The 121-row observations were rebound to the 128-row snapshot. Both observed rows and their full context were identical, and the status stayed `corroborated_on_this_snapshot` on both. Sources, the observation file and the archive were byte-identical afterwards.

Interpretation v1 on the 128-row archive with the rebound observations:

| Measurement | Result |
| --- | --- |
| Accounted | 128 / 128 |
| Interpreted | 19 text: 13 incoming (peer fallback) and 6 outgoing (owner role); 2 human-observed and 17 by the scoped rule |
| Unsupported | 108: 67 system, 4 call log, 37 structured/media/template, including the quoted reply (`companion:message_quoted`) |
| Unresolved / sentinel | 0 / 1 |

**New finding:** 3 of the interpreted outgoing texts are in a single LID chat with no unique phone alias. That is consistent with the test phone's chat with itself (the self-chat cases). Profile v1 treats it as an ordinary direct chat with an LID peer: it cannot tell a self-chat from a chat with someone else. Before conversion, the target writer needs a deliberate self-chat representation and the self-identity evidence that is still unverified.

## Tests

15 generated cases in `tests/test_observation_rebind.py`:
- rebinding and interpretation on a later snapshot
- direct versus rebound derivation
- seven kinds of change to an observed row or its context (text, time, companion values, added and removed receipts, identity), plus a no-op update that must still pass
- unrelated changes elsewhere
- schema change, same snapshot and deleted rows
- the wrong prior snapshot
- re-rebinding and edited provenance
- target eligibility
- CLI output

Deliberately breaking the row comparison, companion comparison, prior replay, provenance check and re-rebind guard each fails the suite.
