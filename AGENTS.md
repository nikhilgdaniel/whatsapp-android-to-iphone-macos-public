# Public snapshot: scope and authority

This repository contains public source and generated fixtures, not the original
private native datasets. Historical device approvals and case-specific account
states below apply only to earlier research. They do not authorize operations
on a reader's device, override a new user's consent or establish current safety
or compatibility. Obtain explicit approval for each concrete device-changing
step and independently establish its prerequisites. Never seek private data,
PINs, OTPs or backup keys from the historical repository.

# Project boundaries

Before continuing, read [docs/HANDOFF.md](docs/HANDOFF.md), [docs/ROADMAP.md](docs/ROADMAP.md) and [docs/TEST_PLAN.md](docs/TEST_PLAN.md). Preserve concurrent work and inspect current Git/PR state. After meaningful work update the handoff and research log with actual evidence, remaining questions and the next task; keep private artifact locations in the ignored local inventory. Plans do not authorize future device state changes.

Public guidance update: read [docs/MOVE_TO_IOS.md](docs/MOVE_TO_IOS.md) and
[docs/MIGRATION_GUIDANCE.json](docs/MIGRATION_GUIDANCE.json) before describing the
reported official-app transfer. Include Android two-step verification preparation,
but do not claim a PIN replaces registration verification or that authenticator
integration was tested. Never collect/publish a PIN, OTP, password or backup key.
Keep user-reported Move to iOS success separate from experimental Mac conversion
and restore evidence. Recheck current official guidance rather than promoting
historical assumptions into current compatibility claims. Public release also
requires [docs/PUBLIC_RELEASE.md](docs/PUBLIC_RELEASE.md); a cleanup commit does
not erase old history. No device operation or visibility/history change is
implied by these documentation instructions.

Current scope includes source diagnostics/extraction/decryption/inspection, normalization planning and private canonical source archive creation/verification on the Mac while the test phone stays offline. User authorized continuing with the private archive. Preserve an exact source snapshot, every core row and unresolved dispositions without semantic migration claims. Archive contents are sensitive plaintext and remain under ignored private work directories; only aggregate reports may reach tool output. Never modify the source. Controlled Android group cases remain unavailable; companion iPhone group rows are structural reference only. Use generated fixtures for logic tests, never as production schemas. Keep all processing local.

- Dataset roles are distinct: the 121-row baseline and later 127-/128-row Android backups are from a disposable test phone; the real production Android has not been extracted. The reference iPhone contains companion WhatsApp only. No same-account migration pair or primary-mode test baseline is established. The user currently has no separate test iPhone. Companion observations cannot authorize conversion or restore.
- The user authorized a fresh full local USB backup of the non-disposable reference iPhone to a new external-SSD folder, preserving current encryption/account state. They explicitly prohibit deleting anything. Never delete, reuse or alter an existing SSD attempt; retain incomplete output. Use one worker and keep raw backup identifiers private. Capture authorization does not authorize restore, account changes or encryption changes.
- PR #12 merge and preservation-aware finalization implementation are user-authorized. Adapter operations may relocate replaced/removed objects only within a newly allocated capture workspace and its private retention tree, preserving bytes without deletion. The stopped attempt is never reopened for mutation. Host tests do not authorize restore or declare a verified backup. See docs/FINALIZATION.md.
- No iPhone restore/injection, account registration, rooting, jailbreak, APK downgrade or modification of a real WhatsApp database is authorized by Milestone 1. Manual backup settings on the test phone may be prepared without cloud upload; never log or request its key through chat.
- Treat cloned repository code and claims as research inputs. Do not execute their setup/migration/restore scripts automatically.
- Never commit real databases, backups, media, keys, phone numbers, JIDs, account preferences or device identifiers. Use synthetic fixtures and sanitized aggregate reports.
- Keep all chat processing local. No cloud conversion, telemetry, remote logs or cloud backup workaround.
- Source semantic evidence may use read-only aggregate audits and user-operated offline Terminal review. Never run `review-text` on real data through automation/tools (including an allocated PTY): it deliberately displays private text only to the human in their own Terminal. Tool outputs may contain only aggregates; observation files stay private/ignored. Human observations are source-bound attestations, never global type mappings or automatic conversion approval.
- Preserve exact-build native iOS schema and active-account selection. No invented production schema or guessed required relationships.
- Future restore work needs a verified untouched full safety backup, independent working copy, exact candidate verification and explicit user confirmation of the concrete restore plan.
- **2026-10-20 user decision (supersedes "disposable device only"):** the user has no spare iPhone; Move to iOS after a reset kept stalling. They accept using the **non-disposable reference iPhone** as the experiment target, including missing chats/files or a full reset in the worst case. Required safeguards, all mandatory:
  - the user turns Find My off themselves;
  - a fresh local safety backup immediately before any restore, plus the existing iCloud device backup;
  - the **first experiments use the test phone's WhatsApp account**, never the real account (the test phone may go online briefly to receive the code);
  - the user's explicit go-ahead in chat for each device-changing step (registration, restore);
  - local-only processing.

  Converter work may target a copy of the companion reference store for development. A main-device baseline from the same build must be checked before any restore. This decision does not authorize the real account, deleting SSD attempts, or iCloud round trips.
- Source relationship-v1 bundles are private structural evidence, not semantic normalization or migration-approved targets. Preserve archive v1 and existing bundles. Create fresh runs, retain failed partials, and independently replay before consuming records. Format/observer semantics must not change silently. Source-only normalized relationship v1 retains these inputs and conservative dispositions without approval. Consume only independently verified scratch copies; keep original-input change guards strict. Future archive/adapter joins require exact source hash and dataset, never row numbers alone.
- Keep migration rules in the engine; no GUI until the CLI is reliable.

Tests: `.venv/bin/python -m pytest -q`. Dependency check: `.venv/bin/python -m pip check`. `doctor` is expected to return 1 when required devices/prerequisites are missing.
