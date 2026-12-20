# Research sources

Audited 2026-10-17. Ten requested repositories plus the kwvg/watoi fork actually used by the newer recipe were cloned with full Git history into `upstream/`. These checkouts are ignored by the new repository. No upstream setup, conversion, backup or restore scripts were executed. EXE/APK binaries in Mobitrix were not run or installed.

`evidence/repositories.json` records full commit IDs, recent history, repository metadata and up to 20 recently updated public issues/PRs per project. This is a bounded sample, not an exhaustive issue review. `critical-issues.json` contains selected public reports; `wamove-pr1.json` contains the inspected open PR metadata and patches. Claims in these files remain unverified. `phase0-doctor.json` records this Mac's actual check, with no connected phones and no raw device identifiers.

To recreate the checkouts, use the HTTPS repository names and `directory` values in `repositories.json`, then check out each recorded `head`. `scripts/research_snapshot.py` refreshes metadata for existing clones with explicit network access. It does not update the clones or run their code. Do not replace the dated evidence without updating the audit conclusions.

See [RESEARCH](../docs/RESEARCH.md) for source-specific findings and pinned code links.
