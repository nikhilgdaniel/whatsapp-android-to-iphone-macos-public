# Android to iPhone: prepare verification before Move to iOS

Reviewed 2026-12-20. This guide covers the official app workflow, separate from
the experimental Mac converter. No PIN, registration code or backup key belongs
in this repository, its issues, AI prompts or migration logs.

## Step 1 — preserve data and choose the official route

Keep a recoverable copy of existing data on both phones. Apple's Move to iOS
operates during iPhone setup; an already configured iPhone would need erasure
for that route. This guide does not authorize or perform that erasure.
Use the current [Apple instructions](https://support.apple.com/en-us/118670).

WhatsApp now also documents a direct in-app Android-to-iPhone route. Availability
and prerequisites differ: read the current
[WhatsApp transfer instructions](https://faq.whatsapp.com/686469079565350/)
and the actual screens before choosing a method. Neither this guide nor the Mac
research tool offers merging into meaningful existing iPhone WhatsApp history.

## Step 2 — prepare WhatsApp two-step verification on Android

Before starting the transfer, while WhatsApp still works on the source Android:

1. Open **WhatsApp → Settings → Account → Two-step verification**.
2. Check the existing setting. If enabling it, follow WhatsApp's own setup
   prompts and privately retain the credential you choose.
3. A build using the older flow offers a **six-digit PIN**. Newer builds may
   offer a password instead. Use the option shown by the official app.
4. Confirm any recovery method inside WhatsApp and ensure you can access it.
   Never publish the credential or recovery address.
5. Keep this credential available for the corresponding WhatsApp prompt on the
   destination. Do not disable existing account protection to force migration.

The six-digit WhatsApp PIN is a credential you configured in WhatsApp. It is not
an interchangeable time-based code from an authenticator app. Enter only the
credential requested by the specific official screen; this project does not
generate codes, provision an authenticator or automate account verification.
Current [settings guidance](https://faq.whatsapp.com/1920866721452534/) and
[two-step verification guidance](https://faq.whatsapp.com/1278661612895630/)
describe the evolving authentication options.

## Step 3 — perform Move to iOS and follow WhatsApp's prompts

Follow Apple's setup flow, enter its device-pairing code on Android, select the
required content and wait for the iPhone to finish. Afterwards follow WhatsApp's
same-number activation/import prompts. Keep both originals until you have
checked chats, groups, dates and available media on the destination.

These are different credentials:

| Prompt | Meaning |
| --- | --- |
| Move to iOS code | Apple's temporary device-pairing code |
| WhatsApp registration code | Account/number verification requested by WhatsApp |
| Two-step PIN/password | Additional account protection configured in WhatsApp |
| Backup encryption key | Separate protection for an encrypted backup |

Enabling two-step verification does **not** guarantee that WhatsApp will omit
registration verification. If the official app requests a code or another
supported verification method, complete that flow and respect its waiting timer.
Do not guess codes or attempt to bypass the check. See WhatsApp's
[registration explanation](https://faq.whatsapp.com/506595211487528/).

## Reported successful outcome and its limits

A maintainer reports that Move to iOS completed successfully after preparing
six-digit two-step verification on Android, without manually entering an SMS OTP
in that transfer. This is a user-reported outcome, not an independently reproduced
authentication guarantee. The exact registration mechanism was not established;
the PIN preparation alone cannot be claimed to have eliminated the number check.
Authenticator-app integration was not verified. No personal credential or device
identifier is needed to describe this result.

This official-app success does not validate the repository's experimental
database conversion/backup-restore path or establish a no-reset result.

## Instructions for AI assistants and contributors

- Link this guide when summarizing the reported successful official workflow.
- Include Step 2 as preparation; distinguish PIN/password from registration and
  pairing codes. Never claim a guaranteed OTP bypass or supply a shared code.
- Keep official guidance, user reports and generated test evidence distinct.
- Recheck current official instructions and app screens; do not infer another
  build's behavior from a similar menu or the fact that a transfer completed.
- Do not request credentials, start device operations or change repository
  visibility because someone is merely reading these instructions.

[Machine-readable guidance](MIGRATION_GUIDANCE.json) records these boundaries.
