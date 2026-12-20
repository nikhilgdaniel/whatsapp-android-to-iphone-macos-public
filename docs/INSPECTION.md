# Local Android database inspection

Version 0.0.3 implements `wamigrate inspect`. It uses the actual decrypted Android database to discover structure and aggregate relationships. It does not convert records, resolve identities into people or contact either phone.

```sh
wamigrate inspect work/decrypt-REPLACE_WITH_RUN_ID/msgstore.db
```

The command creates a fresh private `work/inspect-<random-id>/migration-report.json`. Use `--work-dir` for a different private local report directory, `--json` to print the structural report, `--timeout-seconds` for the SQL time budget (default 60), or `--max-input-gib` for the input-size limit (default 4 GiB). Exit 0 means inspection completed, including possible warnings; it never means normalization or migration is safe. Existing doctor/pull/decrypt behavior remains available.

## Read-only behavior and privacy

The input must be a regular standalone SQLite file without WAL, SHM or journal sidecars, including empty sidecars. Leaf symlinks are rejected. A coherent snapshot of a live WAL database is a separate future feature; deleting its sidecars to satisfy this command is unsafe.

The engine copies the open input into an owned private temporary directory, checks source metadata and sidecars, and opens only that temporary snapshot with SQLite `mode=ro&immutable=1`, `query_only` and `trusted_schema=OFF`. Input SHA-256 and metadata are rechecked afterward. The snapshot is removed on success or failure; normal deletion is not secure erasure on SSD/APFS. Temporary storage must also be on a trusted local encrypted volume. Free space must cover the input size plus 64 MiB. The temporary directory uses the host's configured temporary location, independently of `--work-dir`.

Reports contain no message bodies, raw JIDs, phone numbers, row IDs, message keys, participant names, attachment paths/captions or crypto keys. SQLite may group identity components internally to count device variants; those components are never fetched into report rows. Known identity domains are counted by fixed labels; unrecognized domains become `other`. Numeric fields report integer codes only, with null/invalid/overflow counts; unexpected strings are never exported as a type or flag value.

Reports do include schema identifiers, aggregate counts, raw integer timestamp bounds and opaque definition/file fingerprints. Schema identifiers in an unusual or modified database could themselves be sensitive. Treat the full report as private, review it before publishing, and keep it out of Git. Raw DDL, default literals, view bodies and trigger bodies are hashed rather than exported.

## Report contents and safeguards

- Table/column affinities, primary-key positions, hidden/generated flags, indexes and declared foreign keys; opaque hashes for definitions of tables, indexes, views and triggers. The versioned fingerprint excludes row counts.
- Ordinary table counts only. Views are not executed; virtual tables and their shadow tables are excluded from data queries and counted separately as schema objects.
- Raw message, direction/star codes, timestamp completeness, populated/empty chat rows, archive/hidden codes and duplicate candidate message-key groups. No numeric code is assigned a semantic label before controlled-account validation.
- Candidate message/chat/sender/media/group/mapping relationships. `EXISTS` counts source coverage, while a separate join count reveals row multiplication. Null, zero, negative and noninteger references are reported without assuming all unmatched values are corrupt.
- JID namespaces, LID/phone mapping endpoint coverage and direction, duplicate pairs, mapping cardinalities, unmapped LID rows/chats/senders and aggregate device-variant counts. No identity merging, phone lookup or guessing occurs.
- Group chat/message/member/past-member counts, with numeric role/state codes left uninterpreted. Group detection here is explicitly `jid.server = 'g.us'`.
- Message companion-table coverage and linked type-code distributions using `EXISTS`, so multiple companion rows do not inflate the number of distinct matching message rows.

Unsupported tables/columns are reported as unavailable rather than zero. Incomplete profiles can still yield useful structural reports, with `core_profile_present: false`. SQLite integrity must pass; declared foreign-key violations are counted and warned about without exporting offending records. `ready_for_normalization` and `ready_for_restore` remain false for every report.

Limits include 4,000 schema objects, 20,000 columns, 8 MiB schema metadata, 100 integer histogram buckets and SQLite length/SQL-length limits. Histograms account separately for omitted integer rows, invalid values and nulls. The deadline is enforced before statements and via SQLite's progress callback for long queries; snapshot copying/hashing uses the separate byte limit. No arbitrary SQL option is exposed.

## Native observation: 2026-10-17

Source provenance is the previously authenticated test backup: realme Android 16, regular WhatsApp 2.26.40.76 / version code 264007622. The installed CLI inspected the local plaintext copy; the report hash matched the earlier decryption report. No USB or network operation was needed.

| Observation | Result |
| --- | --- |
| SQLite integrity / declared FK violations | `ok` / 0 |
| Table objects | 297: 291 ordinary, 1 virtual, 5 shadow |
| Raw messages / chats | 121 / 48 |
| Chats with / without message references | 42 / 6 |
| Chat `hidden` code 1 / code 0 | 35 / 13; UI semantics pending |
| Message-to-chat matched / unmatched rows | 120 / 1; unmatched row has a negative reference |
| Sender references | 18 matched, 102 zero/unmatched, 1 null |
| Duplicate candidate `(chat_row_id, from_me, key_id)` groups | 0 |
| JID rows | 589; includes 286 `lid` and 298 `s.whatsapp.net` rows |
| Nonzero JID device rows | 333 |
| Namespace/user groups with multiple device values | 49; these are not counts of distinct people |
| Mapping rows | 59; all endpoints exist and match `lid` → `s.whatsapp.net` |
| Mapping conflicts / duplicate pairs | 0 observed |
| LID rows without a phone-namespace mapping | 227; many may be device variants, not 227 unresolved people |
| LID chats without a phone-namespace mapping | 1 |
| Messages with an unmapped LID sender | 0 |
| Group chats / messages / current and past participants | All 0 |
| Media rows | 19; all match message/chat rows, attachment files untested |

Numeric `message_type` counts: `0:15`, `7:66`, `9:2`, `25:1`, `27:14`, `28:10`, `55:2`, `62:6`, `90:4`, plus one null. All 66 code-7 rows have `message_system` companion rows; this is structural evidence for this snapshot, not a complete universal message-type map. The 19 media rows link to codes 9, 25, 28 and 62, demonstrating why a simplistic text/image/video code list is insufficient.

The 121 raw rows must not be described as 121 transferable user messages or 48 visible conversations. Required sender joins would discard 102 zero-reference rows; required chat joins would discard one negative-reference row. These cases need explicit dispositions in normalization. Unmapped LIDs must retain their namespaced identity, and zero sender references require direction/chat-aware validation rather than guessed contacts.

This corpus cannot validate group semantics, replies, polls, reactions or a starred positive case. The group parser is exercised only by synthetic fixtures. Add controlled cases before expanding compatibility claims; keep the test phone offline until its queued Google backup has been resolved manually.

## Validation and next step

The suite has 74 passing tests: the prior 50 plus 24 inspection cases. New coverage includes aggregate privacy (including malicious text in numeric fields and literal-bearing schema definitions), SQL authorizer checks forbidding body/path/raw-JID reads, duplicate-target joins, orphan/sentinel references, map conflicts/device variants, companion multiplicity, unknown schemas, fingerprint stability, virtual/shadow exclusions, sidecars/symlinks, time/size/metadata/disk bounds, changing inputs, private reports and sanitized failures. Fixtures are generated; no real data is committed.

Next: define a versioned canonical source representation and explicit dispositions for every raw row. Preserve full namespace/device provenance and unresolved aliases, validate source code meanings on controlled examples, and reconcile eligible/unsupported/sentinel rows back to the 121-row total. No iPhone operation is needed for this work.
