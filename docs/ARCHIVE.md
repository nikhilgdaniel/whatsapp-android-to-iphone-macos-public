# Private canonical source archive

Version 0.0.5 implements `wamigrate archive create` and `wamigrate archive verify`. The archive format is ours; it is not a replacement iOS WhatsApp schema. It preserves source evidence and a first structured projection. Semantic normalization and target conversion remain unverified.

```sh
wamigrate archive create work/decrypt-REPLACE_WITH_RUN_ID/msgstore.db
wamigrate archive verify work/archive-REPLACE_WITH_RUN_ID
```

Creation always uses a fresh private run directory; retries never update or overwrite an earlier archive. The same input produces stable dataset/record identifiers within archive format v1. IDs are scoped to the complete source-file hash, so changed backups produce a different dataset; cross-backup deduplication/merging is not implemented. Cross-version binary reproducibility is not promised.

## Bundle layout and privacy

```text
work/archive-<random-id>/     0700
    source.sqlite           0400 — exact frozen source bytes
    archive.sqlite          0400 — structured records, payloads and dispositions
    migration-report.json   0600 — completion record, hashes and aggregate counts
```

Both databases contain sensitive plaintext. Payload encoding is not encryption. Use a trusted encrypted local volume outside synchronization services; reports and data remain excluded from Git. The report's `chat_content_included: false` describes the report itself, while `bundle_contains_plaintext_chats: true` describes the bundle. Permissions are accidental-write guards, not immutable storage, secure erasure or protection from the owning account. This bundle is not an iPhone safety backup or an independently verified recovery copy on another medium.

The exact source copy preserves unknown tables/columns, indexes, views, triggers and virtual/shadow pages without executing their definitions or querying virtual/shadow data. This prevents unimplemented source features from disappearing when the parser improves. Media records retain their source metadata; attachment files have not been extracted.

Structured records project stored columns from ordinary core tables: `jid`, `chat`, `message`, optional `jid_map`, `message_media` and current/past group participant tables. Future stored columns are included in tagged payloads. Generated/hidden columns are not evaluated; their definitions/pages remain in `source.sqlite`. Other tables remain in the full snapshot, with an inventory identifying unprojected tables. The projection is not a complete interpretation of every WhatsApp entity.

## Structured representation

| Archive table | Preserved evidence |
| --- | --- |
| `metadata` | Format/encoding/writer versions, dataset ID and source/schema hashes |
| `identity` | Every JID row independently, source PK and complete tagged source values, including namespace/device/agent/raw address where present |
| `chat` | Every chat, including empty/hidden sessions, source PK, existing identity reference and a `g.us` group-candidate flag |
| `message` | Every raw row, source PK, existing chat/sender references, primary disposition, fixed reason codes and complete source payload |
| `alias` | All mapping rows and endpoint references; `unverified` evidence state, without collapsing identities |
| `media` | All media rows and existing message/chat references; no attachment copying |
| `membership` | Separate current/past table evidence and raw roles/state; no inferred admin or active/left semantics |
| `source_table` | All table objects, known ordinary counts and projection inventory; unqueried virtual/shadow counts are null |

References without an actual source target become null canonical links while their original values remain intact in payloads. Zero or negative references are not silently replaced with guessed contacts. This keeps canonical foreign keys valid without inventing contacts or dropping messages. Historical senders do not need current membership. Conflicting aliases and device variants remain separate rows.

Payload format `sqlite-tagged-v1` distinguishes NULL, TEXT, BLOB, INTEGER and REAL. Integers use decimal strings to preserve 64-bit values; reals use hexadecimal float strings. Text uses base64 of its exact UTF-8 bytes, including malformed byte sequences; blobs use separately tagged base64. Empty text/blob and NULL remain distinct. Bodies, names, raw JIDs, keys and paths stay inside private database payloads, never in the public-facing report.

Core `jid`, `chat` and `message` records require unique integer `_id` primary keys and the planning fields. Unknown core profiles fail rather than inventing an identity convention. Optional evidence is preserved where present. Source declared-FK violations are reported separately from canonical constraints; neither check establishes application semantics.

## Creation and independent verification

Creation reuses inspection's owned frozen snapshot, input hash/change/sidecar checks and read-only SQL deadline. It copies the snapshot exactly, streams projections with bounded reference caches and writes only the fresh archive database. The per-message ledger uses the same SQL as the dry-run planner, avoiding a separate set of classification rules.

Before publishing the completion report, the engine checks its own schema, SQLite integrity, canonical foreign keys, every projected payload/link/ID against the preserved source, every message disposition/reason, counts and hashes. The original input must still match after all analysis. A partial directory without the completion report is not a verified archive. Failed creation removes only its newly allocated run directory; earlier archives and the input are retained.

`archive verify` performs a separate read-only check. It requires a private owned directory, exactly the expected three regular owned private files, no symlinks/hard links and matching hashes/sizes. It validates a private copy of the canonical database against a fresh read-only snapshot of the retained source. Modified schema, records, links, payloads, dispositions or report fields fail, including changed records whose manifest checksum was recomputed. The verifier reconstructs a fixed content-free result rather than echoing arbitrary report fields.

Checksums provide consistency/change detection, not signed authenticity: someone able to replace all source, archive and report bytes can fabricate a different internally consistent bundle. Preserve independent evidence/hashes for recovery decisions. Verification neither edits files nor repairs a broken bundle automatically.

Limits: default 4 GiB source and 8 GiB total bundle, with `--max-input-gib`, `--max-archive-gib` and `--timeout-seconds` overrides. SQLite page quotas reserve report space, payloads are capped at 16 MiB per projected row, and disk exhaustion fails without promotion. Existing inspection schema/SQL limits apply. The SQL/projection deadline does not make file copying/hashing a strict wall-clock operation. Temporary plaintext snapshots are removed normally, which is not guaranteed secure erasure on SSD/APFS.

## Native result: 2026-10-17

The installed CLI created and independently verified the archive from the already authenticated realme Android 16 / WhatsApp 2.26.40.76 test database. No phone or network operation was involved.

| Measurement | Result |
| --- | --- |
| Retained source size | 1,613,824 bytes, exact original/decryption-report hash |
| Structured archive size | 917,504 bytes |
| Messages / chats / identity rows | 121 / 48 / 589 |
| Alias / media / membership rows | 59 / 19 / 0 |
| Source table inventory | 297 objects, including unqueried virtual/shadow tables |
| Dispositions | 0 supported, 18 unsupported, 102 unresolved, 1 sentinel candidate |
| Source / canonical SQLite integrity | `ok` / `ok` |
| Source / canonical declared-FK violations | 0 / 0 |

All 121 message rows, empty chats and unmapped identities remain represented. Neither the possible sentinel nor unsupported message types are deleted. No real groups, attachment files, source display semantics or iPhone behavior are certified by this result.

## Additional native result: 2026-10-20

Archive v1 was created and independently reverified from the authenticated
post-reply source: 128 messages, 48 chats, 591 identities, 59 aliases, 20 media
metadata rows and zero memberships. All 297 source table objects remain in the
exact source copy, whose hash matches the decrypt receipt. Dispositions reconcile:
0 supported, 18 unsupported, 109 unresolved, 1 sentinel candidate. Source hash
remains unchanged. Earlier archives are preserved separately.

The native quote is preserved in source.sqlite; v1 has no dedicated quote
projection. This is not semantic normalization or a second physical recovery
copy. [ANDROID_SELF_CHAT_RESULTS](ANDROID_SELF_CHAT_RESULTS.md) records the scoped
star/quote observations and next planned observer tests.

## Tests and next milestone

The suite has 117 passing tests: prior 92 plus 25 archive cases. Generated tests cover exact source bytes, Unicode/binary/64-bit/invalid-UTF-8 round trips, future columns, preserved unknown/virtual data, empty chats/device variants, removed group senders, ambiguous aliases, deterministic retry IDs, privacy, corrupt or modified artifacts, source constraint violations, bounded schema/report tampering, incomplete/unsafe bundles, output/time/input bounds and cleanup without losing previous archives.

Next: use this private evidence-preserving archive to develop versioned interpretation rules and controlled source/native-iOS examples. Verified self identity, sender fallback, message meanings and real groups remain separate requirements. iPhone schema discovery, conversion and restore are later work; the archive is not ready for them automatically.
