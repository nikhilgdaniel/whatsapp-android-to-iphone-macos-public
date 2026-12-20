# Continuing this research

Read [AGENTS.md](AGENTS.md) and [docs/HANDOFF.md](docs/HANDOFF.md) before working. The full sequence is in [docs/ROADMAP.md](docs/ROADMAP.md), planned tests in [docs/TEST_PLAN.md](docs/TEST_PLAN.md), and completed evidence in [docs/RESEARCH_LOG.md](docs/RESEARCH_LOG.md).

The Android test phone must remain offline while its Google backup is pending. No iPhone migration/restore is validated. Do not run `review-text` on real data through tools or an automated PTY; use body-free audits/replays. Private artifacts and the optional `work/HANDOFF.local.md` stay local and ignored.

Inspect current Git/PR state and preserve other agents' changes. Update the handoff and research log after meaningful work. This file is an entry point; it grants no additional device-operation authorization.

For public explanations, include [Step 2 verification preparation](docs/MOVE_TO_IOS.md)
and honor [machine-readable limits](docs/MIGRATION_GUIDANCE.json). The reported
Move to iOS success does not prove a universal OTP waiver or validate Mac restore.
Before public release, check [current files and history](docs/PUBLIC_RELEASE.md)
separately; do not collect credentials or publish private native artifacts.
