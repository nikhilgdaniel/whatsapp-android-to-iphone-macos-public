# From an Android backup to three rows in an iPhone database

[README](../README.md) · [Official transfer guide](MOVE_TO_IOS.md) · [Test results](TESTING.md) · [Research log](RESEARCH_LOG.md)

The question behind this project was whether a Mac could move WhatsApp history
to an already configured iPhone while keeping the chats local and preserving
what was already on the phone. The closest we got was a **verified copy of a
database** containing three additional texts. We have yet to see those texts
in WhatsApp on an iPhone.

## Why the first run inserted zero rows

We started with a [test Android backup](MILESTONE_1_RESULTS.md) and a separate
iPhone running WhatsApp as a linked companion. The two phones did **not** form
a verified same-account pair. That made the iPhone database useful for studying
how WhatsApp stores messages, but unsuitable for an actual transfer.

| Step | What happened | What we learned |
| --- | --- | --- |
| Read the Android source | Three authenticated snapshots contained **121 → 127 → 128** message rows. | These were successive views of the same test phone. Adding their counts would double-count history. |
| Check message direction | A person matched one incoming and one outgoing text in the Android app. Both observations held on the later snapshot. | We could reuse the observations because the original rows and their surrounding records were unchanged. |
| Account for every row | Of 128 rows, the first interpretation rule classified **19** as text. It left **108** unsupported and **1** as a possible internal marker. | A readable database contains more than ordinary chat messages. A quoted reply, for example, needs special handling. |
| Try automatic matching | **0** rows inserted. Sixteen texts had no matching chat. The other three were too recent to prepend. | The converter only adds messages older than a chat's existing history. It cannot safely infer a missing conversation. |
| Supply one explicit mapping | A researcher mapped three outgoing test texts to an existing empty chat in a scratch copy. **3** rows inserted. **14,052** existing messages verified unchanged. | This exercised the writer on a real layout. The mapping did not establish the account owner's identity or prove automatic matching. |
| Package the result | A **25.5 MB** candidate with three payload files passed a separate read by the backup inspector. | The candidate was built from a companion store and should never be restored. No device received it. |

Read the [observation checks](OBSERVATION_REBIND.md), [converter experiment](CONVERTER_V0.md)
and [candidate inspection](BACKUP_BUILDER.md) for the methods and limitations.

## What an interrupted backup taught us

One [backup attempt](INTERRUPTED_CAPTURE.md) reached **99.999265%** and then
stopped. The Mac refused a move onto an existing destination. The exact
object involved was never identified. We changed the
[finalization process](FINALIZATION.md) so each new attempt keeps replaced
objects in a separate private folder before accepting their replacements.

A later capture completed. The Mac catalogued **134,430 files** across **136.9 GB**
and read them again independently. After the SSD reconnected, its operating
system device number changed. A [separate check](BACKUP_REMOUNT.md) confirmed
the contents still matched without silently changing the original record.

The [follow-up audit](CURRENT_BACKUP_DECISION.md) found **421** files whose
sizes disagreed with the manifest. All 421 matched the previously recorded
hashes. All 14 affected regular WhatsApp databases passed SQLite integrity and
declared foreign-key checks. Those checks tell us which bytes were preserved.
They leave open whether a full recovery would work.

## How much work happened before publication?

The public repository began with a clean source snapshot to keep personal
metadata and private research artifacts out of the public Git history.
The following counts come from the private project's Git graph, pull requests,
GitHub Actions and [repository activity](https://docs.github.com/en/rest/repos/repos#list-repository-activities).
They are a maintainer report as of **20 December 2026**. The public repository's
Insights page counts its own activity separately.

| Private project metric | Oct 17–20 testing | Dec 20 publication work | Total |
| --- | ---: | ---: | ---: |
| GitHub activities classified as `push` | 14 | 1 | **15** |
| Branch creations, including the initial branch | 42 | 1 | **43** |
| Pull requests opened | 42 | 1 | **43** |
| Pull requests merged | 42 | 0 | **42** |
| Distinct commits across branches | 113 | 2 | **115** |
| Non-merge commits | 69 | 2 | **71** |
| Merge commits | 44 | 0 | **44** |
| Successful CI runs | 16 | 2 | **18** |
| Cancelled CI runs | 1 | 0 | **1** |

**How many times did we push?** GitHub recorded **14 push events during
testing**, then **one more** during publication work. A first push that creates
a branch can appear as a branch creation. A single push can carry multiple
commits. The activity feed cannot reconstruct the exact number of times
someone ran `git push` in a terminal.

<details>
<summary>Daily breakdown and counting method</summary>

| Date (UTC, 2026) | Push events | Branch creations | PR merges |
| --- | ---: | ---: | ---: |
| Oct 17 | 7 | 13 | 13 |
| Oct 18 | 3 | 7 | 6 |
| Oct 19 | 0 | 6 | 6 |
| Oct 20 | 4 | 16 | 17 |
| Dec 20 | 1 | 1 | 0 |

We counted GitHub's `push`, `branch_creation` and `pr_merge` activities separately
and cross-checked them using individual activity filters. There were zero
`force_push` events. We counted distinct commits reachable from the recorded
post-event revisions with Git's `rev-list --count --stdin`, then checked the
total against all 43 branch tips. A shared ancestor counts once. At the
cutoff, 108 commits were reachable from the private default branch alone.
Merge commits include branch synchronization as well as PR merges. CI totals
count workflow runs since automation was added, excluding public CI.

</details>

## How the test suite grew

Each row shows the total passing suite at that checkpoint. The tests use
generated fixtures. They exercise useful failures without needing someone's
chat history, passcode or phone.

| Passing tests | What changed |
| ---: | --- |
| [15](TESTING.md) | The first diagnostic checks handled missing tools, unauthorized devices and redacted reports. |
| [283](FINALIZATION.md) | A new capture could preserve previous files through replacements and interruptions. |
| [734](SOURCE_PREVIEW.md) | A preview joined messages and relationships only from the same verified source. |
| [784](CONVERTER_V0.md) | The scratch writer checked ordering, identity ambiguity and changes to existing messages. |
| [795](BACKUP_BUILDER.md) | The candidate builder checked the manifest and the selected store together. |
| [831](RESTORE.md) | Preflight rejected unrelated files and detected changes made during confirmation. |
| 833 | The final October build included a correction to sent-message metadata for the target account. |
| [848](https://github.com/nikhilgdaniel/whatsapp-android-to-iphone-macos-public/actions/runs/50587523179) | The public snapshot added 15 privacy and verification-guide tests. |

The [test plan](TEST_PLAN.md) separately lists **24 controlled examples** and
**97 acceptance cases**. These describe the evidence we want. They are not
additional passing tests.

## What would count as a successful transfer?

1. Establish an independent recovery copy before any account change. Then
   confirm a primary test account on the exact iPhone build and resolve
   self-chat identity without guessing.
2. With separate approval for the device experiment, check a small controlled
   sample in WhatsApp itself. Verify sender, timestamp, ordering and existing
   history after reopening the app.
3. Demonstrate recovery, check unrelated device data and reproduce the result
   independently before attempting larger histories, groups or media.

The [roadmap](ROADMAP.md) tracks these dependencies. The maintainer's
[successful Move to iOS report](MOVE_TO_IOS.md) used the official app workflow.
It answers a different question and does not establish that this Mac tool
can restore chats without a reset.
