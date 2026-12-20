# Read-only Android quote/star observer

Engine 0.0.20 adds `android-quote-star-observer-v1` to the existing command:

```sh
wamigrate semantics work/decrypt-REPLACE_WITH_RUN_ID/msgstore.db
```

The private semantic report is now schema 2 and contains a versioned `quote_star`
section. Human-review evidence remains schema 1 and is neither imported nor
promoted automatically by this observer. No new phone operation, key entry,
source write, archive-format change or conversion command is involved.

## Report and scope

`star_state` counts raw integer 0, integer 1, NULL and unexpected values; unexpected
source values are never echoed. Absence of the column is unavailable, not zero.
The native positive-star observation is one sample, not a global numeric meaning.

`quotes` is available only for ordinary stored tables with the observed fields
and single integer-affinity `_id` primary keys on message/chat/jid. Missing or
unsupported layouts have a fixed reason and no invented zero counts. Views and
virtual/shadow tables are not executed. The enclosing semantics command retains
its own existing profile requirements; observer availability is not a promise
that every unrelated schema passes that command.

Each quote receives exactly one outcome in the priority order below. No rows are
removed or repaired. Duplicate quote rows count separately; candidate lookup
reads at most two matches, never chooses an arbitrary match, and never searches
by body alone. Keys are compared with BINARY collation and scoped by direction
and parent chat. Namespace values are bucketed inside SQL, with unknown values
reported only as `other`; phone/LID identifiers are never collapsed.

| Outcome | Observation |
| --- | --- |
| invalid_reference_shape | Invalid child/chat/direction/key shape, or invalid target identifier |
| conflicting_quote_rows | More than one quote row attaches to the same child |
| missing_reply | No uniquely keyed child message |
| unresolved_chat_identity | Child chat has no uniquely keyed identity context |
| outside_same_chat_scope | Quote/parent/child chats differ |
| missing_target | No exact key/direction/chat target |
| ambiguous_target | At least two exact candidates, regardless of body matches |
| self_reference | Candidate is the child itself |
| field_mismatch | Quoted fields differ from the unique target |
| outside_observed_shape | Consistent fields but outside the narrow native raw shape |
| consistent_observed_shape | Fields and the narrow raw shape agree; semantics remain unverified |

Comparisons cover key, chat, direction, sender, timestamp, type and body. Storage
types must also match; text uses BINARY comparison even if a column declares
NOCASE. NULL is not silently replaced by zero. Body comparisons occur entirely
inside SQLite; body values never cross into Python or reports. Overlapping field
mismatch counts are separate from the exclusive outcome totals. Context counts
cover only rows reaching context lookup, not all quotes.

The narrow observed shape is a same-chat LID example with raw outgoing flag 1,
zero sender and type 0 on child and target, positive integer timestamps and
nonempty text; an actual identity row zero makes that shape unreviewed. Incoming,
explicit/NULL sender, phone/group/unknown namespaces and cross-chat examples do
not inherit native acceptance. This is a field-shape diagnostic, not full message
eligibility: system/media/other companion classification remains separate. A
shape match does not prove self identity, epoch, delivery, quote editing/expiry,
app compatibility, semantic normalization or any iOS mapping. All promotion and
conversion/restore flags stay false.

## Bounds and preservation

The shared inspector freezes a private standalone source, refuses sidecars,
checks integrity/FKs, enforces its SQL deadline/limits and verifies the original
hash afterward. The observer adds hard ceilings of 2,000,000 message rows and
100,000 quote rows, with no partial success above those bounds. Internal callers
may lower ceilings but cannot raise them. Key strings are limited to 4,096 UTF-8
bytes before entering Python; empty/NUL/BLOB/oversized keys remain unresolved.

These are resource ceilings, not large-history compatibility/performance claims.
Repeated lookups depend on source indexes and may hit the existing SQL deadline;
copying/hashing is not a strict wall-clock deadline. No new source indexes or
SQLite schema are created. Saved reports have private source/schema bindings;
do not publish them wholesale. The observer itself remains aggregate-only. 0.0.21 separately adds a
[private relationship ledger](SOURCE_RELATIONSHIPS.md) through an internal record
sink, leaving these aggregate semantics unchanged; no complete raw quote
projection or semantic normalization is implied.

## Executed validation — 2026-10-20

66 generated tests cover exact lookup versus body-only/case-insensitive guesses,
missing/ambiguous targets, conflicting/orphan/self quotes, field/storage mismatch,
chat/namespace/sender distinctions, unexpected star states, empty/unavailable
layouts, unsupported primary keys, view exclusion, byte/row/deadline bounds,
sidecar preservation, mutation detection, SQL/Python body isolation and safe CLI
output. Full suite: **607 passed**, including prior regressions. Dependencies pass.
Two iOS tests changed only their package-version assertion to 0.0.20.

Installed standard-wheel CLI and API replay confirm:

| Preserved source | Raw messages | Quote rows | Consistent observed shape | Raw star integer 1 |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 121 | 0 | 0 | 0 |
| Before reply | 127 | 0 | 0 | 1 |
| After reply | 128 | 1 | 1 | 1 |

All source hashes remain unchanged. The 128-row archive was independently
reverified and all three bundle files retain their previous hashes. Archive v1
still keeps quote data in the complete source copy, not a dedicated projection.
No USB/SSD/phone/network state changes or human review were needed for replay.
Native data remained private; [source observations](ANDROID_SELF_CHAT_RESULTS.md)
retain the UI evidence and its limits.

An editable-install path file was hidden on this host and ignored by Python;
clearing its flag did not persist between invocations. A standard local wheel
installation resolved the command import problem across invocations. The initial
repair receipt is retained privately; no legacy environment files were manually
deleted. The setup script already recommends a standard install.

The next observer consumer is now implemented as [relationship ledger v1](SOURCE_RELATIONSHIPS.md)
in 0.0.21. It independently replays per-row evidence and preserves source bytes;
all existing observer tests pass. Further work is a versioned source-only
normalization adapter with explicit structural-only/unresolved states. Aggregate
counts or a single candidate never constitute conversion approval.
