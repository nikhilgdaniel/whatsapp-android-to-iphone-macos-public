# Android incremental archives: authenticated inventory only

Updated 2026-10-20, engine `8909045` / 0.0.19. This is a research reader, not
incremental restore/merge support. It does not change the standalone SQLite
`decrypt` command or the full-file-only Android `pull` selector.

## Native observation and limits

After the user reported entering the self-chat cases, USB confirmed the same
authorized Android 16 / WhatsApp 2.26.40.76 build, Airplane mode on and Wi-Fi off.
The accessible full crypt15 is still the original stable 119,655-byte file, with
the pre-case hash. Re-pulling/decrypting it cannot establish the new cases.

A bounded metadata scan found three recognized full candidates and nine named
incremental files: seven crypt14 and two crypt15. Two incremental modification
times are newer than the full crypt15's time. This is relative filesystem metadata,
not proof they were created for these test cases. No pre-case incremental catalog
exists. The two crypt15 files total 11,120 encrypted bytes and were copied into a
new private research run with stable before/after remote metadata, matching
remote/local hashes and final 0400 files. All existing data remains untouched.

The user reports the on-device backup step ran but the displayed backup date did
not update. Neither that date nor relative incremental timestamps prove success,
failure, cloud completion or test-message presence. Do not request repeated Back up
taps, delete the original full backup to force regeneration, or enable internet.
Individual positive star/reply UI observations still need corroboration.

The reviewed pinned upstream [ZIP recognition logic](https://github.com/ElDavoo/wa-crypt-tools/blob/b16a805a394b8e243334f286dcf30f262e60db4f/src/wa_crypt_tools/lib/utils.py)
recognizes ZIP plaintext, including zlib-compressed ZIP, for incremental/multi-file
backups. This supports a format hypothesis, not proof of these native payloads or
a delta-application recipe. The clone's current commit matches the original
recorded audit pin; no dependency/clone upgrade or upstream script was run.

## Local command

```sh
.venv/bin/wamigrate inspect-incremental PATH_TO_FIRST_CRYPT15 PATH_TO_SECOND_CRYPT15
```

Use the specific already-copied inputs recorded privately on this Mac. No phone
connection is needed for this command. It accepts one to eight distinct local
inputs, prompts once for the matching exported key in the human's Terminal, and
never accepts the key directly on the command line. The existing optional private
key-file mechanism is also available. Never retrieve a key from chat history or
send it to an agent. The human has now completed native authentication for both
copied files; the following checkpoint records that result.

Successful inputs each receive a new private `incremental-inspect-*` run containing:

- `archive.zip`: authenticated plaintext, permissions 0400; extremely sensitive.
- `inventory.private.json`: private member names, lengths, hashes and SQLite-header
  candidates; never paste/upload it.
- `provenance.private.json`: encrypted/archive hash and source binding.
- `migration-report.json`: aggregate report without member names/content/identities.

The human may share the fixed CLI summary. Reports never state that a message,
case, complete database or applicable delta has been verified. SQLite magic only
counts a header candidate; it is not a successful SQLite integrity check.

## Authentication and archive boundary

Reuse only the reviewed header/key derivation and our own mandatory AES-GCM passes.
The complete first pass authenticates while discarding plaintext. Only after that
does a new private run/plaintext file exist. The second pass authenticates again,
with bounded raw-ZIP/zlib streaming, source signature/hash rechecks and no overwrite.
Upstream's permissive decrypt method is never called. Partial outputs after a
failure stay protected and explicitly failed; existing inputs/runs are retained.

Before ZipFile allocates its central-directory objects, validate bounded end-record
counts/size and the supported single-disk/non-ZIP64 layout. Refuse traversal,
absolute/backslash/drive-style paths, NUL/truncated or duplicated names, links/
special members, encrypted ZIP members and unsupported compression. Read each
ordinary member fully to check declared length and CRC, with total expanded-byte
and deadline budgets. Never extract members, execute files, open member databases,
apply changes or modify the original source. No ZIP file is a selectable conversion
profile.

Defaults: 64 MiB encrypted input, 256 MiB decoded ZIP, 512 MiB expanded members,
1,000 entries, 8 MiB central directory, 120 seconds. Unsupported layouts stop
without guessing. Direct engine limits remain finite and capped. CLI batch failure
retains any previously completed per-input runs; it is not an atomic group or a
merged incremental chain.

## Validation and next task

**541 tests pass**, including 34 new incremental cases. Dependency consistency
passes; 0.0.19 is installed. A separate installed-CLI smoke on generated encrypted
data passed, with no native key. Tests cover compressed/raw ZIP and both trailers,
wrong keys before plaintext allocation, recomputed-checksum tampering, member CRC,
unsafe paths/symlinks/duplicates, directory bounds, source mutation, input/output/
expanded/time limits, no upstream decrypt call, batch retention, private permissions
and content/secret-free output. Standalone decrypt rejection of archives remains
covered. Two older version assertions were updated only for the version bump.

Native authentication has completed, as recorded below. Test-message records,
positive star/quote fields and incremental applicability remain unverified. No
rules, source archive, phone or iPhone safety gates are promoted. Keep the test
phone offline.

## Native authenticated checkpoint — 2026-10-20

The human ran the installed command and reported success for **10** and **14**
members. Both owned/private receipts were then inspected locally; archive and
encrypted-source hashes match their saved provenance. No key was read from chat,
requested again or used by the agent for these native reads.

| Native archive | Expanded ZIP member bytes | JSON members | Binary members | Binary bytes |
| --- | ---: | ---: | ---: | ---: |
| First user-selected run | 10,097 | 9 | 1 | 335 |
| Second user-selected run | 31,960 | 13 | 1 | 8,415 |

Each has `header.json` with the four structural sections `header`,
`added_messages`, `deleted_messages` and `entities`. Other JSON files contain
sequence information, source-table row dictionaries and deletion-ID lists. Some
row dictionaries match column labels in the actual preserved Android schema;
this does not prove how to apply them. There are no standalone SQLite members.
Native names, row keys/values and actual dates remain private.

`added_messages` explicitly labels its stream `protobuf`. One bounded varint-
length frame with syntactically valid protobuf wire fields can consume each
binary stream. Raw single-message and 32-bit-length probes did not match. This is
a framing candidate, not a decoded message schema or a count of user messages.
Numeric header count candidates 122 and 123 are observations, not independently
parsed message totals or reconciliation with the original 121 rows.

No K01/K03/K13/K12 marker occurs in decoded JSON string values or as literal ASCII
bytes in the binary streams. This is a negative string/byte search, **not proof
that no encoded message could contain them**. Binary protobuf semantics were not
interpreted. No marker, star or quoted-reply case is marked accepted.

The header's numeric date fields fit a Unix-millisecond candidate and fall before
the 2026-10-20 reported case day. They are over 24 hours behind the contemporaneous
phone clock; the phone and Mac clocks agree within five minutes. These facts
suggest older snapshots rather than newly captured test cases. The field's exact
epoch/meaning has not been independently corroborated in the app. Do not call the
manual backup failed or the UI date a cloud/local timestamp merely from this.

For a separate public format reference, our authenticated adapter also inspected
the upstream sanitized incremental fixture at the original pinned revision,
using **its public test key**, not the user's key. It independently exhibits the
same header section names and JSON table/deletion conventions. Its plaintext was
sanitized by upstream, so it supplies structural context only. No upstream setup,
converter or restore script was executed. Keep this public fixture run separate
from the two native runs; selecting the latest generic run would now be wrong.

## Next evidence, without an apply attempt

**Current source result:** human authentication of the distinct full now passes.
It contains 127 messages / 48 chats; three photo-example candidates and the
positive star are present, but no quote row. Emoji remains prefix-matched. Exact
comparison retains all 121 original message rows unchanged. See
[ANDROID_SELF_CHAT_RESULTS](ANDROID_SELF_CHAT_RESULTS.md) for the coordinated
post-reply capture plan. Protobuf decoding/apply remains unimplemented and is not
needed to inspect that full. The acquisition checkpoints below are historical.

Later 2026-10-20 update: a photo corroborates three self-chat items and a positive
star; the user reports the quoted reply completed afterward. Proposed WAMIG labels
were not used, invalidating their use as searches for the actual examples. Private
actual-literal/prefix searches were also negative without decoded semantics; no
absence proof. A distinct 125,338-byte full crypt15 is now preserved with stable
hashes. The original full is unchanged, and current incremental ciphertexts match
the earlier ones despite rotation. Human authentication/decryption of the distinct
full is next; do not decrypt the same incrementals again or request another backup
tap. The reply may postdate that snapshot. See [HANDOFF](HANDOFF.md); source-bound
case acceptance remains false.

The earlier research sequence below applies only where questions persist;
per-case preparation is now reported complete, not source-bound acceptance.

1. Obtain the human's per-case UI confirmation: four exact self-chat items, K13
   star and K12 quote of K01. General "sent" attestation is not both indicators.
2. Diagnose why the selected accessible full/incremental artifacts do not yet
   establish a current snapshot. No repeated Back up taps, original deletion,
   registration, encryption changes or internet-enablement workaround.
3. If protobuf decoding is pursued, establish actual framing/field/schema and
   chain/base identity on copies, with independent fixtures. JSON table names or
   a plausible message count do not authorize delta application or rebuilding the
   source. No original archive/database is modified.

The current [official backup guidance](https://faq.whatsapp.com/481135090640375/?cms_platform=android&locale=es_LA)
describes Google backup and internet prerequisites; it does not establish an
offline force-full mechanism for this build. Its generic troubleshooting actions
must not be applied as a cloud/account/reinstall workaround here. Our observed
initial offline crypt15 generation remains a single experiment, not a guaranteed
fresh-backup procedure. Source acquisition under the stated no-root/local-only
constraints remains a concrete research question.
