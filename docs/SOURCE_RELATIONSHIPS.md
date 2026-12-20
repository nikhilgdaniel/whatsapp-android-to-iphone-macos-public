# Private source relationship ledger v1

Engine 0.0.21 adds independently verifiable per-message star states and per-quote
source/candidate records. This is our evidence format, with no target schema or
semantic migration approval. Existing archive v1 stays unchanged.

```sh
wamigrate relationships create work/decrypt-REPLACE_WITH_RUN_ID/msgstore.db
wamigrate relationships verify work/relationships-REPLACE_WITH_RUN_ID
```

No phone, key, internet or SSD operation is needed. Input is a frozen local source
copy. Creation allocates a new private run every time and checks all records
before publishing its completion report. Verification is a separate read-only
replay from the retained source, not just a saved-checksum comparison.

## Bundle and privacy

```text
work/relationships-<random-id>/        0700
    source.sqlite                     0400 — exact frozen source
    relationships.sqlite              0400 — private evidence records
    migration-report.json             0600 — completion and private bindings/counts
```

The source contains plaintext chats/identities; the ledger contains sensitive
message keys, source row references and typed raw star/reference values. These
are excluded from Git and public logs. The report contains no message bodies or
row identities, but its source hashes are private bindings, not anonymization.
`--json` displays that private report, not the row ledger. Permissions guard
accidental writes; this is not encrypted storage, filesystem immutability or a
second physical recovery copy. Store outside sync services on trusted local
storage. No cleanup/deletion command is added.

Every failed or cancelled creation keeps its allocated directory, any source
copy/partial database and a failure marker where possible. No completion report
means no completed ledger. A verifier rejects incomplete/extra files and never
repairs or deletes them. Earlier runs are never overwritten or reopened to write.

## Stored records

- `metadata` binds format/schema 1, observer v1, source/schema hashes, dataset ID,
  writer version and the diagnostic ordinal contract; semantics remain false.
- `message_state` retains every integer source message ID, its source-scoped UUID,
  typed raw `starred` payload and raw-zero/raw-one/null/unexpected/unavailable
  state. No messages or possible sentinels are skipped. Missing star column is
  unavailable, not a fabricated NULL or unstarred value.
- `quote_observation` retains one row per supported quote projection, optional
  existing child UUID, the observer outcome, structural-only/unresolved evidence
  state, fixed namespace bucket, typed required reference projection and mismatch
  field names. There is no migration-approved target column.
- `quote_candidate` retains at most two candidate source IDs and UUIDs per quote,
  with a composite FK ensuring each UUID matches its source message ID. Candidate
  positions are deterministic. Ambiguity stores two witnesses, not an exact total
  count or a choice between them. A unique but mismatched/out-of-scope candidate
  remains evidence, never automatic normalization approval.

Message UUIDs deliberately use the existing archive-v1 source-hash namespace:
identical exact source bytes produce the same IDs; a different snapshot produces
another dataset. Cross-snapshot deduplication/merging is not implemented.

Quote ordinals index an ordered required-reference projection, using explicit
BINARY ordering and capped-key projection. They are not native primary keys or
ROWIDs. Ties with identical projected fields are interchangeable; conflicting
quote rows stay separate. Oversized/invalid keys project to NULL without replacing
the original: all quote columns, bodies, unknown fields and unprojected entities
remain intact in the complete source copy. This is not a lossless dedicated
projection of every quote column. An existing but unsupported quote object/layout
fails rather than silently publishing zero quotes.

The observer's [fixed outcomes and narrow scope](ANDROID_QUOTE_STAR.md) are reused
through a private record sink, with aggregate output unchanged. Body comparisons
still stay inside SQLite. Records only describe source structure; they do not
verify self identity, epoch, Unicode display, message eligibility, groups or iOS.
No prior human observation is rebound to another source automatically.

## Creation and verification

The shared inspector freezes/validates the input and checks its final hash. The
writer copies those source bytes, streams registry/quote/candidate records into
a new page-limited SQLite file, checks schema/integrity/FKs, and reconstructs all
records before completion. Only the newly allocated bundle is written.

The independent verifier requires the exact three private, owned regular files,
no symlinks/hard links, supported format/schema and bounded hashes/sizes. It takes
an owned scratch copy of the ledger, validates the engine-defined schema before
querying records, and independently replays every metadata value, message state,
quote and candidate against a freshly frozen retained source. Changed rows,
missing/extra candidates, edited flags/counts or schema changes fail even with
refreshed checksums. File signatures and hashes are rechecked afterward.

Checksums and reconstruction establish consistency, not signed authenticity.
Replacing the source, all records and every binding can fabricate another
internally consistent dataset; external extraction/decrypt receipts remain
separate evidence. Do not silently change the observer/projection under format
v1; future semantics require an explicit version/codec decision.

Defaults: 4 GiB input, 8 GiB bundle, 60-second shared SQL deadline. The output
ceiling is 16 GiB; the existing observer ceilings remain 2M messages, 100K quotes
and 4096-byte projected keys. Row ceilings are checked before writing registry
records. SQLite page quotas reserve report space; disk/copy failures leave partial
runs uncompleted. Copying/hashing is not a strict wall-clock deadline. Temporary
owned verification snapshots are discarded normally, without secure-erasure
claims; user inputs and saved run directories are preserved.

## Executed validation — 2026-10-20

50 generated ledger tests plus prior regressions: **657 passed**, dependencies
consistent. Tests cover source/archive UUID compatibility, exact source retention,
raw/malformed/unknown star storage, stable quote order/duplicate rows, missing/
ambiguous/self/conflicting targets, field/scope dispositions, recomputed-checksum
tampering (including FK-valid wrong candidates), report/schema/permission/link
rejection, quotas, mutation, cancellation, sidecars and private CLI output.
Existing 66 observer cases still pass after adding its record sink. Two iOS tests
change only the package-version assertion.

Installed standard-wheel CLI create/verify and API replay pass on:

| Source | Message states | Quote observations | Candidate references | Raw star one |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 121 | 0 | 0 | 0 |
| Before reply | 127 | 0 | 0 | 1 |
| After reply | 128 | 1 | 1 | 1 |

Every original source hash remains unchanged. The existing 128-row archive was
independently reverified and all bundle-file hashes remain unchanged. Exact
paths/receipts are private. No new key, human review, phone/USB/SSD action,
account/network change, normalization rule or iPhone restore occurred.

The [source-only normalization adapter](NORMALIZED_RELATIONSHIPS.md) is now
implemented separately in 0.0.22. It independently verifies this format, retains
an exact input copy and preserves structural-only/unresolved states alongside
conservative message dispositions. This format/observer and archive v1 remain
unchanged. No candidate becomes an approved target or iOS-ready message.
