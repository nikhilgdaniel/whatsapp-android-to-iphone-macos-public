# Source-only normalized relationship adapter v1

Engine 0.0.22 consumes an independently verified
[relationship-v1 bundle](SOURCE_RELATIONSHIPS.md), preserving its exact bytes and
adapting its records into a separate, versioned source representation. It adds
the existing conservative per-message disposition/reasons without changing any
semantic profile. This is a partial source model; it is not a complete normalized
chat export, a WhatsApp iOS schema or a converter.

```sh
wamigrate normalize-relationships create work/relationships-REPLACE_WITH_RUN_ID
wamigrate normalize-relationships verify work/normalized-relationships-REPLACE_WITH_RUN_ID
```

Input is an existing local relationship bundle, never a phone/live database.
No key, network, new backup, SSD or device action is needed. Existing
`normalize --dry-run`, archive v1, relationship v1 and observer v1 stay unchanged.

## Private bundle

```text
work/normalized-relationships-<random-id>/   0700
    relationship-input/                    0700
        source.sqlite                      0400
        relationships.sqlite               0400
        migration-report.json              0400
    normalized.sqlite                      0400
    migration-report.json                  0600
```

The nested input files are byte-identical copies, not references to mutable
external paths. The complete source preserves message bodies, unknown tables,
unprojected fields and original quote rows. The adapter retains every source
message, including possible sentinels. It does not project every source entity
into new tables: archive v1 remains the existing core entity representation.

The bundle contains sensitive plaintext and identifiers. Keep it in ignored,
owned local storage outside sync services. Neither reports nor checksums provide
anonymization. Default CLI output contains fixed labels/counts and the local run
path; `--json` includes private file hashes/bindings, never message bodies. File
permissions reduce accidental writes; they do not encrypt storage or prove
immutable/independent recovery protection. No deletion command is added.

## Schema and evidence boundaries

Format: `wamigrate-normalized-source-relationships-v1`, schema 1.

- `metadata` binds source/schema hashes, dataset UUID, exact three input files,
  upstream format/observer, writer and conservative disposition profile.
  Semantic verification and candidate approval stay false.
- `source_message` retains the original source row ID and source-scoped UUID,
  conservative disposition/reason list, raw star state and typed raw payload.
  The schema allows unsupported, unresolved and sentinel-candidate dispositions;
  this version cannot store a migration-supported disposition. Raw one is not a
  global semantic rule for starring, and unavailable is distinct from NULL/zero.
- `reply_evidence` carries every verified quote observation without choosing a
  target: ordinal, optional existing child UUID, outcome, structural-only or
  unresolved state, namespace bucket, typed reference projection and mismatches.
- `reply_candidate` carries all stored candidate witnesses unchanged. Composite
  FKs bind each source ID to its UUID. A unique candidate does not become an
  approved target. Ambiguity retains at most two witnesses, not a total count.

UUIDs keep the archive-v1 exact-source namespace. Changing source bytes changes
the dataset; IDs from different snapshots must not be joined by row number.
Ordinals retain the upstream diagnostic ordering contract, not native ROWIDs.
This adapter does not resolve self/peer/group identities, infer epochs/delivery,
import old human observations, flatten unknown types into text or attach media.
It does not merge or rewrite the baseline interpretation profile.

## Creation and independent verification

Creation rejects a work directory inside the supplied bundle, then allocates a
fresh private run. It copies the bounded input into owned temporary storage,
independently verifies relationship-v1 there, and checks original signatures and
hashes. Only verified scratch records are consumed. Exact input copies are then
retained in the fresh run before producing a page-limited normalized database.
The shared frozen inspector supplies conservative dispositions; schema,
integrity, FKs and every generated record are checked before completion. Input
bindings are checked again; the completion report is published last.

The separate verifier validates exact file sets, private ownership, regular
files without symlinks/hard links, sizes and report bounds. It freezes the input
and output into owned temporary storage, independently replays relationship v1,
checks our exact schema/app ID/version, recomputes every message disposition and
compares every stored metadata/message/reply/candidate record. Refreshed hashes
cannot hide altered rows, flags, candidates or input splicing. Original file and
directory signatures/hashes are rechecked. No repair or automatic retry occurs.

All allocated saved runs/partials remain after failure/cancellation, with a
failure marker where possible and no completion report for an unsuccessful
creation. Owned temporary verification snapshots are normally discarded; this
is not secure erasure. Existing user artifacts are never removed or modified.
Checks establish consistency with the retained source, not signed authenticity;
extraction/decrypt receipts remain independent provenance.

Defaults: 4 GiB source, 8 GiB total saved bundle, 60 seconds per SQL analysis.
Maximum bundle is 16 GiB. Report limit is 64 KiB. Upstream limits remain 2M
messages, 100K quotes and capped key projection. Copying/hashing and separate
verification phases are not a single wall-clock deadline. Large-history resource
behavior has not been validated on native data.

## Executed validation — 2026-10-20

**715 tests pass**, including 58 new adapter cases over 657. Cases cover exact
input retention/UUIDs, conservative accounting, missing/duplicate/ambiguous/
out-of-scope replies, raw/unavailable/malformed stars, unknown source rows,
recomputed-checksum tampering, FK-valid wrong candidates, cross-source splicing,
report promotion, file/link/permission limits, quotas, mutation, cancellation,
nested-output refusal, scratch-only replay, fresh runs and CLI privacy.
Two existing iOS tests change only their package-version assertion. Dependency
consistency passes; standard-wheel 0.0.22 is installed.

API creation plus separate independent verification and installed CLI
creation/verification pass on the three already-authenticated sources:

| Source | Messages | Quotes/candidates | Raw star one | Unsupported | Unresolved | Sentinel candidate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | 121 | 0/0 | 0 | 18 | 102 | 1 |
| Before reply | 127 | 0/0 | 1 | 18 | 108 | 1 |
| After reply | 128 | 1/1 | 1 | 18 | 109 | 1 |

Supported count remains zero. The single observed reply stays structural-only.
All original source/relationship files and the independently reverified 128-row
archive remain byte-identical. No phone, SSD, account, encryption, key, network,
conversion or restore operation occurred. Private bindings/receipts are in the
ignored local inventory.

Early native attempts stopped on an input-change guard: diagnostics observed
ctime and `UF_TRACKED` changing from 0 to 64 on a new copy, without content change
on a later separate check. The flag setter was not identified. Those attempts
and diagnostics are retained. Verification/consumption now uses isolated scratch
copies before materializing the saved input, and fresh three-source/installed
checks pass. Original-input guards remain strict; no flag is cleared, signature
field ignored or retry added. A future detected change must still fail closed.

Next: a read-only combined source preview joining independently verified archive
v1 and this adapter by exact source/dataset, with explicit exclusions and no
approved reply targets. This will connect existing core chat/identity/media
metadata to the source relationship evidence without rewriting either format.
Primary-iPhone evidence, self identity, safety/recovery and conversion/restore
remain separate unmet gates.
