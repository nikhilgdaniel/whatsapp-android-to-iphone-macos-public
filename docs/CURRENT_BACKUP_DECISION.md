# Continue with the existing capture

Updated 2026-10-19. The user explicitly chose the current capture and no further
phone backup. This decision supersedes suggestions to repeat capture merely to
change a metadata flag. All existing SSD attempts remain untouched. It authorizes
offline research, not changes to the daily phone or a restore.

## Four requested steps

| Step | Work performed | Result / limit |
| --- | --- | --- |
| 1 Investigate backup metadata | Catalog-bound scan of the manifest; targeted hash/header/SQLite checks of all 421 size discrepancies; review of the actual capture request implementation | Current capture is retained for research. Physical payload lengths agree with their SQLite headers; the manifest discrepancies and false full flag remain recorded, not repaired or waived. See below |
| 2 Independent safety copy | Reviewed recorded attempts, current storage and SSD protection; user confirmed only this SSD is available | Three locally recorded stopped attempts and one completed transport are not four verified safety copies. There is one whole-capture catalog. Mac free space is about 21.3 GiB; it cannot hold the 136.9 GB capture. No separate physical copy can be made with the available storage |
| 3 Android validation | Independently reverified the archive, replayed the saved two human observations, rebuilt and independently checked the interpretation ledger | All 121 rows accounted; scoped direct-text evidence holds. Native group/advanced-feature acceptance is unavailable on this snapshot |
| 4 Primary iPhone baseline | Rechecked hash-bound ChatStorage/LID references and the current structural observer; evaluated role/account requirements | Companion research reference remains valid. No primary-mode baseline or same-account pair exists. A fresh backup of the same companion phone would not supply either |

Steps 2 and 4 are **assessed but cannot be completed with today's storage and
hardware**. Step 3 validates only the cases actually present. Neither a checklist
nor this report promotes missing device evidence to a passed test.

## What the existing capture proves

The completed preservation-aware capture finished transport/finalization with no
warnings. Its manifest has 180,633 entries and 134,421 regular payloads, all found
in the original inspection. The full preserved tree, including metadata/journal/
retention, contains 134,430 files / 1,573 directories / 136,850,567,056 bytes.
Creation, independent read and the later explicit remount content audit passed.
The latter took 2,154 seconds; do not repeat it for a status update. Historical
bindings/catalogs remain unchanged.

This establishes local content preservation and provides useful companion schema
evidence. It does not prove all device state is represented, app-visible recovery,
physical-copy independence, active-account selection or primary-mode behavior.

## Targeted SQLite Size audit

Internal research API: `wamigrate.backup.sqlite_sizes.audit_sqlite_sizes`. It is
deliberately separate from the strict backup reader and supplies no restore CLI.
Engine `84ba4cc` completed the first targeted audit in 82 seconds. All 421
mismatching files (1,718,057,984 bytes total) matched their saved SHA-256 and SHA-1.
All had valid page sizes and valid in-header page counts, were page aligned, and
had exactly `page_size * page_count` actual bytes. In 148 cases the actual payload
is larger than MBFile Size; in 273 it is smaller. Twenty-one recorded MBFile SHA-1
digests match the actual payload; 400 entries have no such digest.

SQLite integrity succeeded on 400 files. On 21 files the host check was
unavailable; that result must not be called a passed integrity check or proof of
corruption. Among the 400 integrity successes, 399 had no declared foreign-key
violations and one had violations. This is a database count, not a violation-row
count. Native extensions, foreign-key semantics and application validity require
separate interpretation; no rows are fixed or omitted.

The follow-up error-classification audit (`244806d`, 72 seconds) identified 20
missing custom collations and one missing module/tokenizer. It keeps only fixed
failure labels publicly and per-payload observations in a private 0600 ledger.
It does not invent replacement implementations or load third-party extensions.
A separate frozen-manifest join, bound to that ledger's hash and the original
manifest catalog hash, establishes the scope:

| Fixed domain scope | Size discrepancies | Integrity ok | Host check unavailable | Declared FK violations (databases) |
| --- | ---: | ---: | ---: | ---: |
| Regular WhatsApp app/shared domains | 14 | 14 | 0 | 0 |
| WhatsApp Business app/shared domains | 11 | 11 | 0 | 0 |
| Other domains | 396 | 375 | 21 | 1 |

Neither the unavailable extension checks nor the declared-FK finding is in the
regular or Business WhatsApp domains. Business remains outside initial product
scope. These results narrow research blockers; they do not certify full device
recovery or establish the cause of the Size differences.

SQLite only treats a nonzero in-header page count as valid when the change
counter agrees with the version-valid-for number. A matching length is a layout
observation, not logical data completeness. Journals/WAL can also be needed for
database state. See the primary [SQLite file format](https://www.sqlite.org/fileformat.html#in_header_database_size)
and [integrity-check documentation](https://www.sqlite.org/pragma.html#pragma_integrity_check).
Those conditions are checked on private frozen copies. No original SQLite
connection, checkpoint, VACUUM, padding, truncation or manifest Size rewrite is used.

The difference may involve how iOS supplies SQLite snapshots versus filesystem
metadata, but the available evidence does not prove that cause. A matching digest
and successful integrity check do not define Apple's restore Size policy. The
strict reader therefore continues to report `payload_size_mismatch`.

## IsFullBackup=false: disposition

The capture really used a new destination, requested Python `backup(full=True)`,
and completed. The pinned pymobiledevice3 11.33.1 implementation initializes local
status from that argument but omits `Options.ForceFullBackup` in its outbound
Backup message. The reviewed libimobiledevice full request explicitly supplies
that option. The adapter fix applies to future requests only; it was not part of
this capture. See [NATIVE_CAPTURE](NATIVE_CAPTURE.md) for pinned source links and
the existing generated wire tests.

Consequently, Python's `full=True` argument is not evidence that this capture
sent the wire option. We preserve the returned false flag. The omission is a
concrete request discrepancy; it does not by itself prove missing files or the
precise reason iOS returned the flag. All manifest-referenced files being present
establishes manifest coverage, not completeness against the live device. No device
recovery has been demonstrated. We will use the current capture for local research
and do not restart it just to obtain a different flag.

## Safety copy and storage decision

The SSD is HFS+ with ownership disabled. A live read-only metadata query confirms
that a volume UUID exists now, but the old catalog never recorded one; do not
retroactively claim a UUID match. A metadata-only permission change is insufficient
protection on this volume. No ownership/mount/immutable flags are changed.

A second folder or read-only image on this same physical SSD could reduce some
accidental-write risk but cannot provide an independent physical failure domain.
We did not spend another 137 GB on a copy that would be mislabeled independent.
The user confirms no second drive; the internal Mac has insufficient free space.

When suitable separate storage exists, copy the **existing** preserved attempt to
a fresh nonexisting destination (including capture metadata, journal and retention),
without hardlinks or deleting/reusing any attempt. Require enough measured free
space plus headroom, bind actual storage identity privately, create the destination
catalog and independently read it, compare recorded content, and verify actual
protection under that filesystem's semantics. Source and destination hashes alone
do not prove independent storage/protection. This is a future copy plan, not a new
phone-backup instruction or permission to format a drive.

Until then the preserved capture can serve offline research, but the independent
safety-copy and recovery gates stay open. A user instruction to reuse the capture
does not make it a demonstrated recovery backup.

## Android evidence available now

The preserved archive was independently reverified and was unchanged before/after
the fresh interpretation. It contains 121 raw messages, 48 chats, 589 identities,
59 alias records, 19 media metadata rows and zero membership records. The two
saved human observations both still match their exact snapshot, with no direction
conflicts. No interactive review command was run through agent tools.

The rebuilt ledger accounts for 15 scoped direct texts (13 incoming peer fallbacks,
two outgoing owner roles), 105 unsupported records and one sentinel candidate.
Only two texts have human observations; the other 13 use the scoped shape rule.
All 15 have a unique candidate phone alias in their LID sessions. Sixty-six system
records, four call records and 35 structured/unreviewed records remain outside
this text profile. No global message-code/sender rules or owner identity are
promoted. There are zero group message examples; media rows do not establish
attachment availability. Group, positive-star, reply and advanced native cases
therefore cannot be validated from this data. The production Android is untouched.

## Destination evidence available now

Fresh hashes and structural inspection of the existing private ChatStorage and
LID references agree with their saved bindings; ChatStorage integrity is `ok`.
The input remains a companion snapshot of the user's daily phone. Active regular
account selection remains unconfirmed, same-account binding is absent, and primary
mode is unverified. The native observer explicitly preserves those false flags.

Do not change the caller's `device_role` argument to manufacture primary evidence.
No registration, unlinking, update, encryption change or phone service was needed
for these checks. Exact-build primary semantic/allocation rules still precede a
writer. A disposable controlled device is still needed for recovery and later
restore experiments. The current daily phone is not that device.

## Concrete continuation

Keep the current capture and source archive; do not make another phone backup to
advance this checklist. Preserve the private audit receipts and their hashes.
Continue host-side profile/fixture work only where it answers an unmet question;
do not repeat companion structural scans to claim missing primary/UI evidence.
Controlled groups/modern Android cases need a separately agreed safe test-account
network procedure. Primary-mode evidence and an independent safety copy require
resources not currently present. No converter, injection, restore, merge or cleanup
was implemented or authorized by this session.

## Validation and receipts

There are 23 new generated tests over 484 existing tests: **507 pass** and
dependency consistency passes. The package was reinstalled locally. Cases cover
corruption/unavailable extensions versus integrity success, foreign-key violations,
header validity, digest absence/mismatch, remounted device numbers, source/control
mutation, symlinks, nested outputs and resource limits. Source/catalog preservation
and private permissions are checked. Fixtures supply no production schemas or
native message meanings.

Private audit, per-payload, source replay, baseline and scope receipts are indexed
in the ignored local handoff. Both targeted workers ended normally. No backup or
audit worker remains to poll/restart. Strict reader and historical bindings were
unchanged; neither phone was contacted by these local checks.
