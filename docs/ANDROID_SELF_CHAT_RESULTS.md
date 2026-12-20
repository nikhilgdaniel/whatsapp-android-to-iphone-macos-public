# Android self-chat source observations — 2026-10-20

The post-reply full crypt15 has now been authenticated/decrypted by the human
through the local hidden key prompt. Read-only inspection binds the ciphertext,
extraction receipt and plaintext hashes. No key was requested again or recovered
from chat. Exact bodies, identities, times, screenshots and row evidence stay in
ignored private work. Source hashes remain unchanged.

## Three preserved snapshots

| Check | Original baseline | Before reply | Post-reply |
| --- | ---: | ---: | ---: |
| Encrypted bytes | 119,655 | 125,338 | 125,317 |
| Raw message rows | 121 | 127 | 128 |
| Chat rows | 48 | 48 | 48 |
| Quote rows | 0 | 0 | 1 |
| Integrity | ok | ok | ok |
| Declared-FK violations | 0 | 0 | 0 |

All three structural schema fingerprints match. The final snapshot adds exactly
one message to the 127-row source; none of those 127 message rows is removed or
changed in any column. Relative to baseline, seven rows are added and all 121
original message rows are unchanged. This is an exact local comparison using
observed primary keys, not a generic merge/deduplication algorithm or a claim
that other tables stayed unchanged. Smaller encrypted size does not predict
fewer rows. The earlier six additions include raw codes 0 (four), 7 (one), 62
(one); meanings for 7/62 remain unassigned.

Reads use the shared inspector's bounded, validated immutable scratch snapshots.
No SQL writes target source databases. No phone/SSD or network operation was
needed for the post-decryption inspection and archive.

## Four controlled candidates

The first photo showed three self-chat bubbles and a positive star. A subsequent
photo visibly shows the fourth bubble quoting the first. Actual bodies differ
from the proposed WAMIG labels; earlier negative WAMIG searches do not test these
examples. Private actual-body/prefix matching gives:

| Variant | Source/UI evidence | Scope limit |
| --- | --- | --- |
| K01 plain self-chat text | One exact body match | Exact displayed date/time not independently matched |
| K03 emoji subset | One prefix match; source bytes retained | Exact emoji code points not transcribed/compared by the human |
| K13 starred text | One exact body match; raw starred=1 agrees with photo | One positive sample; unstar/change behavior untested |
| K12 same-chat reply | One exact reply candidate, one quote row attached to it, unique target agrees with photo | One self-chat example; missing/ambiguous/cross-chat/group targets untested |

All four occupy the same LID-addressed chat and have raw from_me=1,
message_type=0, sender_jid_row_id=0. Only the starred example has starred=1.
Self phone/LID equivalence and delivery state are not inferred from these values
or from self-chat ticks. No old source-bound human review is reused for this new
source, and no interpretation profile is promoted automatically.

## Verified quote/target relationship on this snapshot

The only new message is the private exact reply-body match. There is exactly one
message_quoted row whose message_row_id equals that reply's primary key. The
reply and target share a chat. Each quoted field below equals the matched target
message's corresponding field:

- key_id, chat_row_id and parent_message_chat_row_id (the latter equals target chat);
- from_me and sender_jid_row_id;
- timestamp, message_type and text_data.

The quoted key/direction/target-chat combination identifies exactly one message
in the current source. These independent comparisons corroborate this one native
same-chat relationship; text alone is not used as a general target-lookup rule.
The zero-quote earlier snapshot therefore predated this captured relationship,
without implying that the user's UI operation failed.

Do not generalize these equalities to cross-chat quotes, hidden/missing targets,
key collisions, different senders, groups or another app build. Exact UI Unicode,
timestamp semantics and broader corpus acceptance remain separate questions.
No iOS relationship or writer rule follows from this Android observation.

## Exact-source archive preserved and independently verified

Existing archive-v1 creation and a separate verifier both pass for the final
snapshot: 128 messages, 48 chats, 591 identities, 59 aliases, 20 media metadata
rows and zero memberships. The complete source copy exactly matches the decrypt
receipt hash. All 297 table objects remain preserved in that copy. There is no
attachment-file extraction or group evidence.

Archive v1 does not have a dedicated quote projection. The quote table remains
intact in source.sqlite, while the structured message projection retains all raw
message fields. This is preservation, not implemented semantic normalization.
Conservative dispositions reconcile to 128: zero supported, 18 unsupported, 109
unresolved, one sentinel candidate. The archive is private plaintext and is not
an iPhone safety backup or an independent physical recovery copy.

## Reproducible observer and next local task

The planned observer is now implemented in 0.0.20 through `wamigrate semantics`.
66 generated quote/star tests and the full 607-test suite pass. Installed CLI/API
replay reports the expected 0/0/1 quote and 0/1/1 raw-star-one counts across all
three sources. All hashes and the independently reverified archive stay unchanged.
[ANDROID_QUOTE_STAR](ANDROID_QUOTE_STAR.md) specifies outcomes, limits and scope.
This does not create a per-row normalized quote relation or promote semantics.

The [private relationship ledger](SOURCE_RELATIONSHIPS.md) is now implemented in
0.0.21, with 50 new generated tests (657 total). Installed CLI/API creation and
independent verification pass for all three sources; source/archive hashes remain
unchanged. The observed reply has one structural candidate and the star remains
raw evidence. No semantic/identity rule was promoted.

The [source-only adapter](NORMALIZED_RELATIONSHIPS.md) is now implemented in
0.0.22: 715 tests (58 new) and installed/native independent replay pass. Exact
inputs and conservative dispositions are preserved; candidates stay structural-only
or unresolved. Next: read-only exact-source combined preview with archive v1.
No new phone/key/network/iPhone action; retain all artifacts.

Broader K01–K24
acceptance, incoming/group behavior, self identity and all iPhone safety, primary
baseline, conversion and restore gates remain open. The reference iPhone is a
companion only, and production Android has not been extracted. See
[HANDOFF](HANDOFF.md), [TEST_PLAN](TEST_PLAN.md) and [ARCHIVE](ARCHIVE.md).
