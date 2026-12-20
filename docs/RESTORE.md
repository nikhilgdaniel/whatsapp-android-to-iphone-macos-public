# Guarded restore (0.0.29) and the Stage 3 runbook

`wamigrate restore-candidate` is the only command in this project that changes data on a phone. It restores a **WhatsApp-only candidate** from `backup build-candidate` onto the iPhone it was built for.

```sh
wamigrate restore-candidate work/backup-candidate-ID --safety-backup /Volumes/…/SAFETY_BACKUP_FOLDER            # dry run
wamigrate restore-candidate work/backup-candidate-ID --safety-backup /Volumes/…/SAFETY_BACKUP_FOLDER --execute  # real
```

## Guards (all must pass; any failure sends nothing)

| Check | Requirement |
| --- | --- |
| Device | Exactly one USB iPhone, existing trust validated (no pairing), and its UDID equals the candidate's Manifest UDID and folder name |
| Versions | The iPhone's iOS version/build and WhatsApp build equal those in the candidate's backup; ".0" suffixes are normalised |
| Find My | Reported **off** (unknown counts as not off) |
| Encryption | The iPhone must positively report backup encryption **off**; unknown is rejected (the candidate is unencrypted) |
| Candidate | Passes the reader; the store hash matches the report; actual manifest records contain only the selected store, optional empty WAL/SHM pair and its parent directories in one domain; disk entries match exactly |
| Safety backup | A separate folder; same UDID; `SnapshotState` finished; dated **after** the candidate's source backup and **within the preceding 24 hours**, using UTC (future dates rejected); readable, with no blockers other than the known Size issue; at least 1,000 files |
| Person | `--execute` given, an interactive Terminal, and the exact phrase `RESTORE <first 8 hex of the store hash>` typed. There is **no `--yes`** |
| Re-check | Every check runs again after confirmation; argv, store hash, hashes/sizes of every candidate metadata/payload file and the displayed summary must match |

Transport: `idevicebackup2 -u <udid> -s <udid> restore --skip-apps <candidate>/backup`.
- **No** `--system`, `--settings`, `--remove` or `--copy`: the code refuses to add them, and the tests check it.
- `--skip-apps` stops the restore from triggering app re-installs.
- The iPhone **reboots** afterwards; that is the tool's default.

It runs **once, with no automatic retry**. Output goes to a private `transport.private.log`, and the report records the exit code and `app_visibility_verified: false`.

**Native check (2026-10-20):** a dry run against the real candidate (built from the companion store, so it should not be restored) refused before contacting anything, because no iPhone was connected. No transport ran.

## 0.0.29 preflight review and limits

Three generated regressions reproduced acceptance in 0.0.28: an extra HomeDomain
record alongside an unchanged chat store, unknown backup encryption and a future
safety timestamp. These now fail closed. Re-checking only argv/store hash also
missed changes to candidate plists or manifest; all candidate files and the
reviewed summary are now compared across confirmation.

Scope validation reads an owned frozen manifest, allows at most 64 records and
hashes files in bounded chunks. Candidate metadata files are limited to 64 MiB;
individual store payloads to 8 GiB. Unlisted files, directory links, hard-linked
files, unrelated domains/paths, nonempty or incomplete sidecar pairs fail. This
is byte/scope verification, not proof of iPhone restore behavior, source-account
identity, primary registration or recoverability. There remains an interval
between the final check and the external restore tool; prevent concurrent writes
to candidates. Checksums are not signed authenticity.

**831 tests pass** (17 additional cases over 814), all using generated backups,
injected device metadata and recording transports. No real transport was run in
this review. The original local checkout/private work folder became unavailable;
this session used a separate recovery checkout. Historical native receipts were
not revalidated. Locate the existing private inputs/backups and complete the
primary-mode baseline, safety and explicit device-step approval requirements
before Stage 3. Do not run a companion candidate merely because preflight passes.

## Stage 3 runbook: first device test with the test account

Every step marked **(you)** happens on your phone or Mac. Every device-changing step needs your explicit go-ahead in chat. If anything looks wrong, stop: the safety backup and your iCloud backup are the way back.

1. **(you) Plug both devices directly into the Mac** (no hub), with the Mac on its charger. Do Not Disturb on.
2. **Fresh safety backup** of the iPhone to a new folder on your external backup drive. This is the rollback point.
3. **(you) WhatsApp on the iPhone:**
   1. Unlink this linked device.
   2. Register the **test phone's number** as the main device; the test phone goes online briefly for the code. **When WhatsApp offers to restore chats from iCloud, choose Skip.** Do not import unrelated cloud history into the controlled test account.
   3. Open the chat with yourself and send one message, so that chat exists natively.
4. **New backup** of the iPhone to another new folder. This one is the conversion baseline.
5. On the Mac:
   1. Run `backup extract-store` on that backup.
   2. Build a private session map from the native self-chat to the Android self-chat.
   3. Run `convert-text`, then `backup build-candidate`.
6. **(you) Turn Find My off** (Settings → your name → Find My).
7. **Dry run** `restore-candidate` with the step 4 backup as `--safety-backup`; check the plan.
8. **(you) Approve, then run** `restore-candidate … --execute` in your own Terminal and type the phrase. The iPhone reboots.
9. **(you) Open WhatsApp** and check the self-chat: do the 3 older messages appear above your new one, in order, with the right times? Does WhatsApp still work normally?
10. Turn Find My back on. Report what you saw. If WhatsApp misbehaves, restore the step 2 safety backup.

What the result teaches:
- **The messages appear:** the core method works, and the tool can be widened (more chats, then the real account).
- **They don't appear, but WhatsApp works:** the restored database is inspected to see whether WhatsApp kept, rewrote or ignored the rows.
- **WhatsApp breaks:** roll back, and the unverified field choices become the first suspects.
