# Android schema investigation plan

The test phone's crypt15 backup has been authenticated and inspected locally: Android 16, regular WhatsApp 2.26.40.76, 297 table objects (291 ordinary, 1 virtual, 5 shadow), 121 raw message rows, 48 chat rows and 19 media rows; SQLite integrity passed with zero declared foreign-key violations. `wamigrate inspect` now captures actual structure and aggregate relations in a private report. See [native observations and limitations](INSPECTION.md). The broader leads below remain investigation requirements, not universal schema declarations. Doctor detects package `com.whatsapp` and app version/versionCode without opening the database.

Latest 2026-10-20 source: the authenticated post-reply snapshot has 128 messages,
48 chats, 591 identities, 59 aliases and 20 media metadata rows. Schema matches
both earlier sources. One native same-chat quote and positive star are observed;
this is not a global schema/semantic rule. Exact-source archive independently
verified. [ANDROID_SELF_CHAT_RESULTS](ANDROID_SELF_CHAT_RESULTS.md) records evidence
and next generated observer tests. The original 121-row result above is baseline
history; preserve it separately.

## First capture

Record manufacturer/model, Android release/SDK, regular WhatsApp package/version/build, ADB authorization, Android user/work-profile context, backup generation time, source file size/hash and crypto adapter version. Discover mounted/user storage and accessible package-media roots; do not assume `/sdcard/WhatsApp`. The current doctor searches filenames only under `/sdcard/Android/media/com.whatsapp` to bounded depth. Alternate volumes, private work profiles and OEM permissions remain unresolved, not proof that no backup exists.

Enable key-based encrypted backup manually on a test account, preserve the key privately and generate a fresh backup after key setup. Verify that no Google upload is triggered if preparation must also be strictly local. A key created after the file cannot decrypt the old file. Never read `/data/data/com.whatsapp` through root/run-as, change permissions or install another APK.

## Read-only schema capture

After authenticated decryption, freeze the copied database. If sidecars exist, obtain a coherent scratch snapshot before `immutable=1`: opening a changing or WAL-dependent file as immutable can hide data. Hash the frozen input and open a URI in read-only mode. Do not run the legacy shim on the only decrypted copy.

The inspector records table/column/index/FK metadata, application_id and user_version, hashing raw sqlite_schema definitions rather than exporting SQL/default/trigger literals. Its versioned structural fingerprint excludes row counts. It excludes virtual/shadow data queries and never executes views. Reports still include schema identifiers and must remain private. SQL identifiers are quoted and PRAGMA arguments parameterized.

## Candidate relations to discover

| Concern | Observed leads | Validation required |
| --- | --- | --- |
| Identity | `jid`, raw string/user/server, optional device identifiers | Preserve complete namespaced values and self/companion types |
| Alias | `jid_map`, `lid_row_id`/`jid_row_id`, display-name companions | Validate direction, cardinality and conflicts; do not infer identity from names |
| Sessions | `chat`, JID references, subject/archive/hidden metadata | Explain all chats, including empty/hidden/system kinds |
| Messages | `message`, chat/sender references, key ID, time, direction, type/text/star | Exact columns/types, NULL cases and key uniqueness scope |
| Media | `message_media`, actual media directories | One-to-many joins, paths, captions, sizes and missing files |
| Groups | `group_participant_user`, group metadata tables | Current/admin/removed state and historical senders |
| Modern types | Event/poll/reaction/reply companions | Preserve provenance and unsupported outcomes; no silent downgrade |

`messages`, `chat_view.raw_string_jid`, `group_participants` and `legacy_available_messages_view` are not reliable current interfaces. A compatibility shim is useful for a controlled watoi comparison only. Prefer a versioned normalized parser for the engine.

## Counts and reconciliation

Count raw messages/chats/groups/media independently before joining. Compare joined counts to detect row multiplication or loss from missing references. Record unknown message types and NULL key/sender/chat/timestamp fields as explicit dispositions. Determine whether album containers, system events and revoked rows belong in totals; never compare an eligible subset with the raw total as if equal.

Compute earliest/latest integer UTC milliseconds for both raw and eligible history. Preserve deterministic order when timestamps tie. The report may include aggregate times/counts but never bodies, phone numbers, JIDs or participant names. The private archive keeps row-level provenance to diagnose each excluded/unresolved record.

## Milestone 1 acceptance

A controlled test backup is copied with stable size and matching independent hashes; authenticated decryption yields a real SQLite file; integrity succeeds; wrong-key, truncated/corrupt data and stale-key/file combinations fail without a promoted plaintext output or leaked secret. No iPhone registration/modification is needed. Accurate complete parsing is the following milestone.
