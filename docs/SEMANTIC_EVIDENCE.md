# Source message-type and sender evidence

Implemented in 0.0.6. This milestone collects evidence before interpreting source rows or writing an iOS database. It does not promote normalization rules, change archive v1 dispositions, or establish conversion/restore readiness.

## Current observer update — 2026-10-20

0.0.20 adds [quote/star observer v1](ANDROID_QUOTE_STAR.md) to the existing command;
the semantic report is schema 2. Human observation files remain schema 1, with
unchanged source binding and no automatic promotion. Fixed raw-state/quote
summaries are printed without bodies, keys or identities. The 128-row source has
one consistent observed-shape quote and one raw-star-one row; three-source replay
and archive reverification leave every input unchanged. Full suite: 607 passed,
including 66 new observer cases. Earlier baseline sections below remain historical.


## Commands and privacy boundary

Run a read-only structural audit of the local decrypted database:

```sh
wamigrate semantics work/decrypt-REPLACE_WITH_RUN_ID/msgstore.db
```

This uses the same bounded, frozen read-only snapshot as inspection. It produces aggregate type/direction/sender cross-counts, companion-table correlations, direct-peer relationship counts and candidate counts. It contacts neither phone and prints no message bodies, names, JIDs, source row IDs or attachment paths. Reports are private 0600 files under new 0700 run directories.

A person can review up to two candidate texts against the offline phone in their own local interactive Terminal:

```sh
wamigrate review-text work/decrypt-REPLACE_WITH_RUN_ID/msgstore.db
```

**This command displays private message text. Never run it through an agent tool, shared session, terminal recording, output redirection or an automated PTY. Do not paste its transcript into chat. Share only the final result.** Non-interactive input/output is rejected before database inspection; a TTY is a usability guard, not proof that an automated session is private. Keep Airplane mode on and Wi-Fi off while the queued Google backup remains unresolved.

The reviewer hides expected direction codes and asks the person to find matching text AND date/time in a one-to-one chat. Candidate timestamps are explicitly presented as an unverified Unix-millisecond interpretation in Mac local time and UTC. Select skip for any uncertainty. Terminal controls and line breaks are escaped. Candidate selection requires unique source references, code 0, a short text value, a direct-chat namespace and a zero sender reference with no matching identity row. Recognized system/media/template and other companion records are excluded. Identical text within the same displayed minute is excluded to reduce ambiguous matches; unfamiliar companions or schemas still require separate investigation. Selection is a hypothesis for human review, not a text parser certification.

`observations.json` records only source/schema hashes, private row IDs/digests and fixed responses. It contains no message bodies, but remains sensitive and ignored by Git. The file is a human attestation that can be edited locally; it is not authenticated app instrumentation. Replay binds observations to the exact database bytes, schema and eligible row fingerprints:

```sh
wamigrate semantics work/decrypt-REPLACE_WITH_RUN_ID/msgstore.db \
  --observations work/text-review-REPLACE_WITH_RUN_ID/observations.json
```

Changed source bytes, changed rows, unsafe files or malformed observations fail without publishing a report. Two matching directions produce `corroborated_on_this_snapshot`; missing matches produce `partial`, and contrary direction/type observations produce `contradicted`. None changes migration eligibility. Content fingerprints are private evidence, not anonymization or encryption.

## Native observations on 2026-10-17

Observed source: realme Android 16, regular WhatsApp 2.26.40.76; the previously verified local backup contains 121 raw message rows and 48 chat rows. This audit inspected a copy and made no phone/source changes.

| Raw type code | Rows | Structural evidence in this source |
| --- | ---: | --- |
| 0 | 15 | 13 with `from_me=0`, 2 with `from_me=1`; all have zero sender reference; no system/call/template/media companion |
| 7 | 66 | All have `from_me=1` and a `message_system` companion |
| 9 | 2 | Both have media companions |
| 25 | 1 | Template and media companions |
| 27 | 14 | Template companions |
| 28 | 10 | Template and media companions |
| 55 | 2 | None of the four companion families above; meaning remains unresolved |
| 62 | 6 | Media companions |
| 90 | 4 | Call-log companions |
| NULL | 1 | Previously preserved sentinel candidate; not an eligible message |

These are correlations, not universal numeric type definitions. In particular, 68 rows have `from_me=1`, but 66 of those are system-companion records. A future parser must establish record category before applying a user-message direction rule. It must not report all 68 as texts sent by the user or convert every unknown code to text.

All 18 incoming direct-chat rows with unique explicit sender references have a sender row ID exactly equal to the chat's peer identity row ID. This is structural consistency on this snapshot. LID/phone alias evidence is reported separately, without collapsing identities, proving self identity or validating hidden-number handling.

The user manually reviewed two selected code-0 zero-sender candidates on the offline phone: one sent text and one received text. Replay against the frozen source passed with two text matches, two direction matches and zero conflicts: **`corroborated_on_this_snapshot`**. This corroborates the sampled plain-text and direction interpretation. It does not prove that every code-0 row is text, every zero sender can be filled from the peer, or that an account's own JID has been identified. No private text, contact, sample timestamp or observation file is committed.

The unchanged archive independently reverified all 121 raw message rows, 48 chats and 589 identities. Its conservative disposition ledger remains unchanged: 0 supported, 18 unsupported, 102 unresolved and 1 sentinel candidate. A future semantic profile will be separately versioned so later evidence does not silently invalidate archive v1 verification.

There are no native group messages, participant records, positive starred cases, replies, polls or reactions in this snapshot. Generated fixtures establish code behavior only. iOS stores, media files, account registration, restore and post-restore behavior remain untested.

## Comparison with audited implementation code

These are pinned local code audits; neither implementation was executed against this source.

- [wamove Android reader at 989b268](https://github.com/alicin/wamove/blob/989b268cbfa2e0bc3285a45161eb23dde55ecaeb/src/wamove/android/msgstore.py) contains a static type map and sender/identity assumptions, skips categories and drops some unmatched records. Its map is useful as a hypothesis. The current source's companion evidence must be checked before adopting labels, alias collapsing or skip behavior.
- [no-reset schema shim at 571f8c7](https://github.com/MdShahnawazSheikh/whatsapp-android-to-iphone-no-reset/blob/571f8c756e442f5cfdc102467f08acc1f6d787d9/scripts/shim.sql) remaps types with a default text-code fallback, filters code 90 and handles LIDs through phone mappings. Our source's code-90 call-log companions and template/media families show why those transformations cannot be accepted without evidence. Unresolved LIDs must survive preservation even when no phone alias exists.

No implementation claim establishes compatibility with another WhatsApp build or with a modern iPhone. See [RESEARCH](RESEARCH.md) for the full repository audit.

## Validation and next gate

The suite has 140 passing tests: the previous 117 plus 23 semantic-evidence cases. New cases cover structural counts, exact-peer/alias distinction, source-bound matching and contrary observations, missing samples, source changes during review/replay, malformed/oversized/unsafe observations, private aggregate reports, non-interactive denial, terminal escaping, cancellation, companion/ambiguous-candidate exclusions and a real identity with ID zero. Reviewer tests display synthetic text only.

Native evidence consists of the structural audit, the user's two manual UI observations, their exact-source replay and independent archive reverification. Keep these levels separate from synthetic tests and future iPhone integration evidence.

Next, define a versioned interpretation profile for the corroborated source shape, preserving every unresolved record and leaving archive v1 stable. Establish self-account evidence before assigning an outgoing sender. Obtain a read-only native baseline from the exact destination WhatsApp build before designing a writer. Groups and each other message category need separate controlled evidence. No phone internet, new group creation, iPhone registration or restore is needed for the current source research.
