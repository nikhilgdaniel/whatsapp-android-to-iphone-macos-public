# Source interpretation profile v1

Implemented in 0.0.7 (ROADMAP R3, TEST_PLAN I01–I08). Interpretation is a separate, versioned layer over a verified archive v1. It never rewrites `source.sqlite`, `archive.sqlite` or the archive report, and it does not change archive v1 dispositions.

```sh
wamigrate interpret work/archive-REPLACE_WITH_RUN_ID --profile android-direct-text-v1 \
  --observations work/text-review-REPLACE_WITH_RUN_ID/observations.json
```

The command verifies the archive, replays the observations against its preserved source, writes a private `work/interpretation-<id>/interpretation.sqlite` ledger (0400) and an aggregate `migration-report.json` (0600), then verifies the archive again and requires identical results. Reports contain fixed codes and counts only.

## Profile contract

A profile is a reviewed, static contract (`PROFILES` in `database/interpretation.py`):

- **Explicit selection.** `--profile` is mandatory. A profile lists the exact source schema fingerprints it was reviewed against; any other schema is refused with nothing published. A matching fingerprint is necessary, not sufficient: interpretation also requires source-bound human evidence for the same snapshot.
- **Category before direction.** Every non-structural row is first classified by companion records: `message_system*` → `system`, `message_call_log` → `call_log`, any other companion not in the profile's reviewed metadata list → `structured_or_unreviewed`, code 0 with text and no such companion → `text`, everything else → `unknown`. There is no `ELSE text` default. `from_me` is only read for `text` rows.
- **Reviewed metadata companions.** `android-direct-text-v1` allows `message_details`, `message_secret`, `message_send_count`, `receipt_device` and `receipt_user`. These are exactly the companions present on the two human-observed native samples. Any other companion on a code-0 row blocks interpretation and is reported as `companion:<table>`.
- **Sessions.** `s.whatsapp.net` and `lid` sessions are direct; `g.us` text is `unsupported` (`group_semantics_unverified`); other namespaces such as `broadcast` are `unsupported`.

## Sender representation

- **Outgoing** direct text uses the `account_owner_role`. No identity row is chosen for the owner: `sender_identity_id` is NULL. `from_me=1` is the protocol's own "sent by this account" flag, so a direct chat's outgoing text needs no self JID. The self JID is still unverified. It becomes required for group membership, mentions and confirming that both phones use the same account. That evidence contract stays open and does not block direct text.
- **Incoming** direct text with a zero sender reference uses the session peer (`direct_peer_fallback`). If an identity row with `_id=0` exists, the zero sender is ambiguous and stays unresolved. A sender equal to the peer is recorded as `explicit_peer`. Any other sender is unresolved (`sender_differs_from_direct_peer`); alias edges are not used to reconcile it.
- **LID peers stay LID identities.** The ledger records `peer_alias_state` (`phone`, `lid_with_unique_phone_alias`, `lid_without_unique_phone_alias`) using archive v1's two-way uniqueness rule. No identity is merged or phone number guessed; the target writer decides what it can represent.

## Evidence scope

Only the corroborated shape is interpreted: code 0, text, reviewed companions only, direct session, integer zero sender. Rows of that shape are `interpreted` only when the observations replay as `corroborated_on_this_snapshot`. The ledger distinguishes the observed samples (`human_observed_sample`) from rows interpreted by the same scoped rule (`corroborated_shape_rule`). Missing, partial or contradicted observations leave every text row `unresolved` with `text_shape_not_corroborated_for_snapshot`. Explicit-peer or NULL-sender text rows are outside the observed shape and stay unresolved. Structural archive-v1 reasons (missing chat, invalid fields, key collisions) and sentinel candidates pass through unchanged.

This is not a global type map and not migration readiness: `ready_for_conversion`, `ready_for_restore`, `self_identity_verified` and `group_semantics_verified` remain false.

## Native result: 2026-10-17

Installed CLI on the existing archive of the realme Android 16 / WhatsApp 2.26.40.76 snapshot with the existing two observations; no phone contact.

| Measurement | Result |
| --- | --- |
| Raw / accounted rows | 121 / 121 |
| Interpreted | 15 text: 13 incoming (`direct_peer_fallback`), 2 outgoing (`account_owner_role`) |
| Evidence basis | 2 human-observed samples, 13 by the scoped shape rule |
| Peer alias state | All 15 in LID sessions with a unique phone alias |
| Unsupported | 105: 66 system, 4 call log, 35 structured/media/template companions |
| Unresolved / sentinel | 0 / 1 |
| Archive | Verified before and after; all three files byte-identical; archive v1 dispositions unchanged (0 / 18 / 102 / 1) |

All 15 interpreted messages are in LID sessions. The future iOS writer must therefore establish how the exact destination build represents LID-addressed direct chats before any of them can be converted.

## Tests

15 generated cases in `tests/test_interpretation.py` cover the I01–I08 behaviour: unknown-schema refusal and mandatory profile, system `from_me=1` never interpreted as sent text, owner role without invented identity, zero/NULL/real-zero-ID senders, LID versus phone provenance and conflicting alias edges, unreviewed companions, missing/partial/contradicted/foreign observations, tampered archives, deterministic re-runs, private permissions and cleanup after failure. Mutating the system-category, real-zero-ID, corroboration and companion rules each makes the suite fail. Full suite: 155 passing.
