# Normalization dry run

Version 0.0.4 adds `wamigrate normalize --dry-run`. It checks row accounting and candidate normalization blockers using the existing frozen local database. It creates an aggregate plan only: no canonical archive, row export, identity merge, iOS conversion or phone operation.

```sh
wamigrate normalize work/decrypt-REPLACE_WITH_RUN_ID/msgstore.db --dry-run
```

`--dry-run` is mandatory. There is no write-mode normalization implementation. Reports are saved under a fresh private `work/normalization-plan-<random-id>/migration-report.json`. Other options: `--json`, `--work-dir`, `--timeout-seconds` and `--max-input-gib`. Exit 0 means the plan reconciled, not that any messages are eligible for transfer.

## Accounting and privacy

The planner shares inspection's exact validated temporary snapshot, read-only connection, SQL deadline, byte/resource limits, sidecar rejection, integrity checks and post-analysis source hash check. It requires actual ordinary `message`, `chat` and `jid` tables with the planning fields. Incomplete profiles fail without a plan. Optional alias/roster evidence is explicitly marked unavailable.

Every raw message row receives exactly one primary disposition:

| Disposition | Current meaning |
| --- | --- |
| `sentinel_candidate` | Negative integer chat reference with null type/timestamp; preserved as an unverified shape, never silently discarded |
| `unresolved` | Structural reference/key/field issue, missing or ambiguous alias evidence, or unverified sender/self rule |
| `unsupported` | No blocking condition above, but message-type semantics are unverified or the session namespace is unsupported |
| `supported` | Reserved for a later verified semantic profile; always zero in this implementation |

Priority is sentinel shape, unresolved conditions, then unsupported. Reason counts are separate, overlap, and exclude sentinel candidates. Do not sum them to obtain a message total. No disposition means a source row has been deleted, nor does `unsupported` establish that future migration is impossible.

Checks include missing/duplicate chat and identity targets, noninteger references/fields, missing/nontext keys, duplicate candidate message keys and LID evidence uniqueness in both directions. An unresolved LID is preserved without guessing a phone number. This is a conservative planning gate, not a requirement that every future destination representation expose a phone number.

`from_me` values 0/1 select candidate incoming/outgoing checks; these rules still need controlled-account semantic validation. Code 1 requires verified self-account evidence, which this command neither guesses nor accepts from an unverified option. Code 0 with a zero/null direct-chat sender needs a verified peer rule. An incoming group message needs an explicit unique sender reference. Current membership is not required for a valid historical sender. Current-roster gaps are nonblocking exact-source-ID diagnostics, not proof a member left; alias differences can also explain them.

Reports contain fixed reason names, aggregate counts and opaque source/schema fingerprints, without bodies, row IDs, raw JIDs, message keys, attachment paths or names. Message types, timestamp units, membership ranks and target capabilities remain unverified. All archive/normalization/restore readiness flags remain false. Archive creation is now available separately through [archive create/verify](ARCHIVE.md); preserving raw records does not itself require known display semantics. This dry-run command still creates no archive.

## Native result: 2026-10-17

The installed CLI ran on the previously authenticated realme Android 16 / regular WhatsApp 2.26.40.76 plaintext copy, without phone or network access.

| Measurement | Result |
| --- | --- |
| Raw/accounted rows | 121 / 121 |
| Supported | 0 |
| Unsupported pending semantic validation | 18 |
| Unresolved | 102 |
| Sentinel candidates | 1 |
| Non-sentinel self-identity reason | 68 |
| Non-sentinel peer-sender-rule reason | 34 |
| Non-sentinel message-type validation reason | 120, overlapping the other reasons |
| Native group messages | 0; real group behavior remains untested |

No non-sentinel message had an unmatched chat, a duplicate candidate message key or an unresolved LID alias under these checks. Inspection's unmapped LID chat has no messages affecting this plan; empty chats and their identities still need preservation in a future archive. The negative-reference row is a candidate shape, not confirmed disposable metadata.

Input SHA-256 matches the earlier decryption report and retained plaintext file. Input bytes remain unchanged, and report/run permissions are 0600/0700.

## Generated tests and next work

The full suite has 92 passing tests, including 18 new planning cases. Generated examples cover direct/group messages, a removed member as a historical sender, missing group senders, mapped/unmapped LIDs, conflicting/duplicate/shared aliases, duplicate keys, invalid fields, unknown namespaces, missing schema/evidence and sentinel candidates. Tests assert exact accounting, no body/raw-JID reads, no private values in reports, unchanged sources, private permissions, no phone calls, mandatory dry-run mode and rejection if the source changes during planning.

These tests validate logic against our generated schema. They do not replace WhatsApp-generated group examples or establish iPhone rendering.

The separate [private canonical archive v1](ARCHIVE.md) now preserves full source bytes plus a provenance/disposition projection. Next, develop the versioned interpretation rules over that archive. The archive preserves source records and namespaced/device identities with generated retry and round-trip tests. Extend its interpretation rules without replacing unsupported values with invented display semantics. Verified self identity, message meanings and real groups remain separate evidence requirements before a target converter can claim support. The phone can stay offline throughout this development.
