# Converter v0: direct text, prepend only (0.0.26)

`wamigrate convert-text` writes interpreted Android direct texts into a **scratch copy** of an iPhone `ChatStorage.sqlite`. It is the first writer in the project. It never touches a backup, a phone or its inputs, and it does not restore anything.

```sh
wamigrate convert-text work/archive-ID path/to/ChatStorage.copy.sqlite \
  --observations work/…/observations.json --profile android-direct-text-v1 [--session-map private-map.json]
```

## Why it is shaped this way

The user has no spare iPhone and accepted using the non-disposable reference iPhone for experiments, with safeguards ([AGENTS.md](../AGENTS.md)). The converter was therefore built against a copy of that phone's companion store, which runs the same WhatsApp build (26.40.77). A main-device store from the same build must still be checked before any restore.

Read-only aggregates of the native store drove every choice:
- Entities are roots, with no triggers.
- `Z_MAX` is at least the highest key.
- Each chat's `ZLASTMESSAGE` and its message's `ZLASTSESSION` back-pointer always agree (722/722).
- `ZSORT` is unique per chat, consecutive, and often negative for synced history; each chat's `ZMESSAGECOUNTER` exceeds its highest sort.
- Dates are Cocoa seconds.
- `ZPUSHNAME` and the chat's `ZLASTMESSAGETEXT` are protobuf records, not plain text.

**Because chat previews and last-message records are complex, v0 never creates or modifies chats.** It only **prepends older history** into chats that already exist in the target. Each imported row sits below the chat's native `ZSORT` range and must be dated strictly earlier than its first native message. Synced history already looks like that, so no chat field, pointer, preview or counter changes.

## What one imported row contains

| Field | Value | Basis |
| --- | --- | --- |
| `Z_PK` | Above both `Z_MAX` and the highest existing key; `Z_PRIMARYKEY.Z_MAX` updated | Native counter invariant |
| `Z_ENT`, `ZMESSAGETYPE` | Message entity; 0 | Native |
| `ZISFROMME`, `ZFROMJID`/`ZTOJID` | Direction from interpretation; peer JID in `ZFROMJID` (incoming) or `ZTOJID` (outgoing) | Native direct text |
| `ZMESSAGEDATE` | Android ms ÷ 1000 − 978307200 (Cocoa) | Reference-2001 window; ms interpretation corroborated on source |
| `ZSORT` | Consecutive, ending just below the chat's lowest native sort, in date order | Native history layout |
| `ZSTANZAID`, `ZTEXT` | Android message key and text | Same protocol IDs; a key that already exists in the target is skipped |
| `ZPUSHNAME` | Incoming: `{4:0}` (72% of native incoming). Outgoing: the **target account's own** minimal record, a constant 1,343 of 1,344 times. A young account with no minimal record yet gets its own field 3 composed into that dominant shape `{3: …, 4: 0}` (0.0.29). Otherwise a reported fallback | Native protobuf shapes |
| `ZDOCID` | Sequential above the highest existing value | Native: near-unique |
| `ZMESSAGESTATUS` | 8 | Dominant for read history; **meaning unverified** |
| Fixed fields | `Z_OPT` 1, `ZFLAGS` 16777216, `ZGROUPEVENTTYPE` 2, `ZDATAITEMVERSION` 3, `ZSPOTLIGHTSTATUS` −32768, counts 0 | Dominant native values |
| `ZMEDIAITEM`, `ZMESSAGEINFO`, `ZSENTDATE`, `ZSTARRED`, others | NULL | Native allows NULL (for example 26 native texts have no media item) |

**Unverified choices** are listed in every report: the status, the dominant flag values, the metadata and the NULL links. Only the app on the phone can confirm them.

## Safety checks

- **Inputs:** the archive is verified and interpretation is re-run fresh. The target is a standalone copy with no sidecars. The exact message and chat column sets, root entities and a trigger-free store are required. Matching is by exact JID or a private one-to-one map, and ambiguous JIDs are never guessed.
- **Planning:** every interpreted row gets exactly one outcome:
  - `inserted`
  - `target_session_absent`, `target_session_ambiguous`, `mapped_session_missing`
  - `already_present_in_target`
  - `not_older_than_existing_history`
  - `text_unavailable`
- **Independent verifier** (separate read-only connections):
  - SQLite integrity and foreign keys pass.
  - The table set and schema are identical.
  - **Every other table and every pre-existing message are byte-identical.**
  - Only the planned rows were added, with their planned values.
  - Only the message counter changed.
  - Sort positions are unique and stanza IDs stay unique.
  - Imports sit strictly below native sort positions and dates, in date order.
  - JIDs and direction are consistent with the chat, and each counter still exceeds its sort positions.
- **Output:** a private `0400` candidate in the native WAL header mode as a single file, a private ledger, and an aggregate report with `app_visibility_verified: false` and `ready_for_restore: false`.

## Native dry run (2026-10-20, copy of the companion reference, no phone action)

The 128-row test archive was run with the rebound observations against a copy of the companion store. All inputs were byte-identical afterwards.
- **Without a map:** 19 interpreted rows: 3 matched an existing chat but are not older than its history, and 16 had no matching chat. Nothing was added, and all 14,052 messages plus 16 other tables were verified unchanged.
- **With a private one-entry map** to an empty chat: the self-chat's 3 sent texts were added, verified, integrity ok, WAL header kept, metadata policy `target_account_constant`.

This proves the writer and verifier on the real layout. It says nothing yet about what WhatsApp will display.

## Tests

20 generated cases in `tests/test_converter_v0.py`, on a generated store with the exact observed layout (`tests/ios_store_fixture.py`):
- the happy path (prepend, fields, counter, WAL, permissions, no leaks)
- the explicit map
- the newer-than-history rule
- stanza collisions
- ambiguous JIDs
- unreviewed layouts, triggers and inheritance
- maps that aren't one-to-one or aren't private
- uncorroborated evidence
- the metadata fallback
- sidecars
- six kinds of tampering the verifier must catch
- sanitized failure
- the CLI

Deliberately breaking the history-age, stanza, other-tables, sort-placement, ambiguity and existing-message rules each fails the suite.

## Next (Stage 2, then Stage 3)

1. **Backup builder (offline):** replace `ChatStorage.sqlite` in a copy of a backup and update its `Manifest.db` record (Size, and digest if present). Preferably also build a **WhatsApp-only backup** for a faster partial restore. Test on generated backups.
2. **First device test, with the user's go-ahead at each step:**
   - The user turns Find My off.
   - Take a fresh safety backup.
   - Register the **test phone's** number as the main device on the iPhone, and send one message in the self-chat so that chat exists natively.
   - Take a backup, then convert, building the session map from the native self-chat.
   - Restore, then check in WhatsApp.
