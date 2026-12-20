# iOS schema and active-account investigation

A completed iPhone backup and separate checksum-matching regular store have now been examined read-only. This is a **companion-device reference**, not a primary-mode conversion baseline. Exact tuple and structural findings: [IOS_RESEARCH](IOS_RESEARCH.md), [LID/group context](IOS_IDENTITY_CONTEXT.md). Active-account selection, same-account binding, matching model reopen and primary-mode invariants remain unverified. The Android snapshot is from a disposable test phone; the real Android history has not been extracted. A table name in third-party code remains only a candidate until observed.

## Capture the actual target

Record ProductType, iOS version/build, WhatsApp short version/build, trust/session status, encryption state and supervision status where discoverable. Metadata lookup is read-only; missing permissions mean unknown. Use the same account/number only after Android source protection and a pre-registration safety snapshot are verified.

Take a fresh native baseline with controlled incoming/outgoing text and group examples. Preserve the exact app build during the experiment; an app update invalidates the profile. Send no private content into public fixtures.

## Discover domain and account before database selection

Enumerate Manifest.db domains/relative paths and inspect the observed layout. Candidate domains include `AppDomain-net.whatsapp.WhatsApp` and `AppDomainGroup-group.net.whatsapp.WhatsApp.shared`; neither is an unconditional path rule. Candidate stores include ChatStorage, Contacts and LID databases, with matching sidecars.

The reviewed [wamove PR 1](https://github.com/alicin/wamove/pull/1) adds selection from the shared preference field `active-account`, using `data/<account>/ChatStorage.sqlite` when applicable. A legacy root store can remain present but inactive. That field/path is one observed profile; confirm the exact current build's authoritative account selection. Do not choose by modification time, size, file ID constant or a successful SQL query. Unknown/ambiguous active account is a blocker. Apply the prefix consistently to media and companion databases; never rewrite the preferences just to redirect WhatsApp.

## Core Data and semantic profile

Inventory `Z_METADATA`, `Z_PRIMARYKEY`, entity IDs/hierarchy, table definitions, constraints, indexes/triggers and schema/model metadata. Candidate entities include chat sessions, messages, group info/members and media items, but more structures may be required by the actual app. Preserve unknown metadata and binary fields.

Matching `.momd` resources can validate a persistent store through Core Data and reveal relationship/inheritance rules. Search the exact IPA resources rather than fixing a framework path. A currently downloadable App Store IPA may differ from the installed build. Verify version/build and model/store compatibility; do not silently update the phone to make them match. IPA authentication is user-managed, no Apple password or OTP is accepted by wamigrate, and no proprietary IPA/model is committed.

Compare native example rows by direction/type/chat kind. Missing samples are missing evidence. A common flag value cannot establish every required attribute. Empty-table numeric filling is specifically unsafe: zero may become a dangling Core Data relationship. Cloning complete rows is also unsafe when it duplicates stanza IDs, crypto state or opaque account-specific data.

## Invariants beyond SQLite integrity

- Entity IDs and PK allocation agree with current model hierarchy; counters exceed observed allocations without collisions.
- Every imported message has a valid session and correct direction, sender and scoped message ID.
- Group messages point to correct historical member records; inactive/current/admin semantics are not fabricated.
- Message order, session counters, latest message/date/preview pointers and read/unread behavior match native examples.
- Media relationships, reverse links, account-relative paths and companion identity records are consistent.
- No 0/dangling relationship is inserted where NULL is required; unknown required attributes block writing.
- Schema/model metadata survives; the resulting scratch store reopens through SQLite and, where available, the matching Core Data model.
- All committed WAL data is included before promotion; sidecars are never blindly removed.

Foreign-key checking covers only declared SQL constraints; Core Data links often need explicit queries. Native app launch, visible old/new chats, search, new-message ordering and second local backup are required evidence. A local-only migration must become usable without an iCloud indexing/reinstall workaround.

## Existing history

The initial disposable target has no meaningful destination history. Even so, preserve seed rows and native required metadata in the working baseline. Meaningful existing history blocks the first converter. A later merge needs account binding, aliases, scoped stanza/direction/sender deduplication, overlap/conflict handling, timestamp tie rules and preserved original native content; it is a separate milestone.

## Current bounded observations and writer boundary

The companion-only observer now includes candidate hierarchy/root-counter and joint type/direction/member diagnostics; see [IOS_ALLOCATION_CONTEXT](IOS_ALLOCATION_CONTEXT.md). No native inheritance sample, allocator or semantic target profile is established. [CONVERSION_CONTRACT v1](CONVERSION_CONTRACT.md) defines the missing evidence and scratch-only future writer boundary; it is not a database generator or restore authorization.


Fixed-field storage/null and date/order/pointer observations are now implemented; see [IOS_FIELD_ORDERING](IOS_FIELD_ORDERING.md). The [structural receipt](IOS_EVIDENCE_PROFILE.md) is source/schema-bound and cannot be loaded as a writer profile. All observed NOT NULL declarations being absent does not establish optional app attributes. Below-maximum last pointers and nonmonotonic date/sort pairs remain unexplained, not auto-repaired.
