# Combined source preview (0.0.23)

`wamigrate source-preview ARCHIVE ADAPTER` joins an archive v1 bundle and a normalized relationship bundle that come from the **same exact Android source**. It reports how the core entities (messages, chats, identities, aliases, media metadata, memberships) connect to the star and reply evidence. It is read-only and aggregate-only: no candidate is approved, no rule is promoted, and nothing is written outside a new private run.

```sh
wamigrate source-preview work/archive-REPLACE_WITH_RUN_ID work/normalized-relationships-REPLACE_WITH_RUN_ID
```

## What it checks

1. **Safe inputs.** Both bundles must be owned, private (no group/other permissions), have exactly the expected files, and contain no symlinks or hard links. A size limit applies to the source and to both bundles combined. The output directory must be outside both bundles.
2. **Independent verification on frozen copies.** Both bundles are copied into a private scratch directory and verified there with the existing `archive verify` and `normalize-relationships verify` logic. The originals are only read.
3. **Same source.** Source SHA-256, schema fingerprint and dataset ID must be identical in both bundles, and each must match its verified report.
4. **One-to-one message join.** Every archive message must match exactly one adapter message by archive message ID and source row, with the same disposition and reasons. Counts must agree with both reports.
5. **Reconciled partitions.** Message contexts (disposition × star state × chat shape × reply state), reply evidence, candidate witnesses (0/1/2) and candidate chat context must each add up to their totals.
6. **No change during the run.** File signatures and hashes of both original bundles must be unchanged at the end. Otherwise the run is retained with `failure.private.json` and no completion report.

The report holds fixed codes and counts plus private input hashes. It has no message text, keys or identities, and every readiness, semantic and approval flag stays false. Media counts describe metadata rows, not available attachment files.

## Native result: 2026-10-20

The installed 0.0.23 CLI ran on the 128-row archive and its matching relationship bundle. It made no phone, key, network or SSD access, and both input bundles were byte-identical afterwards.

| Measurement | Result |
| --- | --- |
| Core counts | 128 messages, 48 chats, 591 identities, 59 aliases (all with both references), 20 media metadata rows (each linked to one message), 0 memberships |
| Dispositions | 0 supported, 18 unsupported, 109 unresolved, 1 sentinel candidate |
| Stars | 1 raw-one (unresolved, direct-shaped chat), 126 raw-zero, 1 null (the sentinel) |
| Replies | 1 quote with exactly one candidate target in the same chat; evidence `structural_only` |
| Links | 127 messages reference a chat (1 does not: the sentinel); 18 have an explicit sender identity; no group-shaped chats |

These are structural joins on one disposable-phone snapshot. They do not establish message meanings, self identity, group behaviour, attachment availability or anything about the iPhone.

## Tests

19 generated cases in `tests/test_source_preview.py`:
- the full join and fixed aggregates
- unresolved quotes and group-shaped chats
- inputs from different sources
- refreshed-checksum tampering of the adapter, and tampering of the archive
- extra, missing, symlinked and over-permissioned input files
- inputs changing mid-run
- invalid limits, nested output and the size limit
- sanitized unexpected failures
- CLI text and JSON output
- a join check that still catches disposition drift when verification is bypassed

Deliberately breaking the same-source, change-guard, one-to-one-join, archive-verification and unexpected-file checks each fails the suite.

The module was started by the previous agent (uncommitted, with no tests or docs); this release completes it.
