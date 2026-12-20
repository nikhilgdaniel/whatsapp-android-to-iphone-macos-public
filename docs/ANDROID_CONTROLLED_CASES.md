# Android controlled cases: offline preparation

Updated 2026-10-20. This is the Android-only preparation track. It can advance
without the separate primary iPhone required for cross-platform acceptance in
[CONTROLLED_DEVICE_PLAN](CONTROLLED_DEVICE_PLAN.md). It does not satisfy any iOS
writer, account, restore or recovery gate.

## Observed preparation

- The user reconnected the disposable realme test Android. Authorized USB checks
  read Android 16 and regular WhatsApp 2.26.40.76 / versionCode 264007622.
- Initial settings showed Airplane mode off; a later read confirmed Airplane
  mode on and Wi-Fi off. No phone settings were changed by the agent.
- The user's main Chat backup screen shows Automatic backups **Off**, Back up
  over mobile data **Off**, and 64-digit end-to-end encryption enabled. The screen
  shows a Back up button and no active waiting/progress indicator. This updates
  the old UI observation; it does not prove there is no latent manual cloud job,
  no prior upload, or that enabling internet is safe. The selected Google Account
  remains private and is not removed. No encryption/key/account change is requested.
- USB discovery found three recognized full backup candidates, one crypt15. That
  existing crypt15 was explicitly selected, copied to a new private run and checked
  for stable remote metadata and matching remote/local hashes. Its 119,655 bytes
  are identical to the original crypt15 input already authenticated/decrypted.
- No new Android backup was generated and no iPhone backup or SSD operation was
  needed. The original source/archive and all earlier attempts remain preserved.

The copied backup is a preserved pre-case artifact, not proof of the current live
app database's exact contents. Its equivalence allows reuse of the original
authenticated source evidence; it does not prove a newer live row is absent.
Private bindings are in the ignored local handoff. Do not recover a key from chat
history; future decryption uses the human's hidden local prompt.

## Four prepared self-chat variants: current result

The latest authenticated source has 128 messages / 48 chats and one quote row.
Private matching finds all four candidate items. The positive star and the reply
quoting the first item are corroborated by UI and source relationship evidence.
All earlier 127 message rows are unchanged; original baseline rows remain intact.
See [ANDROID_SELF_CHAT_RESULTS](ANDROID_SELF_CHAT_RESULTS.md) for exact predicates,
limits and independently verified archive preservation.

Actual bodies differ from the original proposed WAMIG labels. The first, starred
and reply items match exact private bodies; the emoji item is prefix-matched and
its exact UI code points remain unverified. All share one LID chat with raw
from_me=1 / message_type=0 / sender_jid_row_id=0. These facts are scoped source
observations, not global K01/K03/K12/K13 acceptance, self identity or iOS rules.

The separate Local backup label was visible after the coordinated post-reply
capture. Cloud completion and latent-job state were not inferred. A changing
source initially stopped extraction; one delayed retry produced stable ciphertext.
All copies/attempts are preserved. Do not repeat the backup or key-entry steps.

## Observer and private relationship ledger complete

0.0.21 adds [private relationship-v1 records](SOURCE_RELATIONSHIPS.md) using the
existing read-only observer without changing its aggregate semantics. All 657
tests pass (50 new ledger cases), with installed CLI/API three-source creation/
independent verification and unchanged source/archive hashes. The one native
quote is structural-only evidence; unknowns remain unresolved.

The [source-only adapter](NORMALIZED_RELATIONSHIPS.md) is now implemented in
0.0.22: 715 tests (58 new) and installed/native independent replay pass. Exact
inputs and conservative dispositions are preserved; candidates stay structural-only
or unresolved. Next: read-only exact-source combined preview with archive v1.
No new phone/key/network/iPhone action; retain all artifacts.

## Online and group cases remain separate

Automatic-backup Off is a scheduling setting, not proof that an earlier manual
request was cancelled. No new internet-enablement step is authorized by this file.
Do not infer upload prevention solely from the mobile-backup toggle. Establish a
concrete local-only network/backup procedure before requesting any reconnect.

Controlled incoming/group cases also need a consenting second test account and
actual delivery/sender/UI observations. Never add an arbitrary contact merely to
create a group. Group metadata, historical membership, removed/admin states and
sender identities remain separate future cases. Companion iPhone joins cannot
replace this evidence. The production Android and companion-mode reference iPhone are
untouched by this offline preparation track.
