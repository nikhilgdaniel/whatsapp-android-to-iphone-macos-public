# Research checkpoints and decision record

This is a sanitized continuation log. Append evidence and decisions; do not include real content, identities, secrets or full private reports. Original dated audit files stay historical. The current resumable state lives in [HANDOFF](HANDOFF.md), the remaining sequence in [ROADMAP](ROADMAP.md), and acceptance cases in [TEST_PLAN](TEST_PLAN.md).

## 2026-10-17 — host audit and source proof of concept

- Audited ten requested repositories and the kwvg/watoi fork at pinned commits. No cloned migration/setup/restore script, EXE or APK executed. Findings: [RESEARCH](RESEARCH.md).
- Built own Python CLI and isolated environment; implemented doctor, read-only stable source extraction and authenticated crypt15 decryption.
- Discovered a fail-open upstream wa-crypt-tools 0.1.0 decrypt path with generated tests. Kept reviewed header/key handling behind our own mandatory AES-GCM verification; no permissive decrypt call.
- Native Android 16 / WhatsApp 2.26.40.76 snapshot: stable copy, authentication and SQLite integrity passed; 121 raw messages, 48 chats, 19 media metadata rows. The user completed key setup and local backup preparation offline. Google backup remained queued; phone stays offline.
- Decision: source success is not conversion/restore evidence. Keep real files/key local and do not register the destination account. See [MILESTONE_1_RESULTS](MILESTONE_1_RESULTS.md).

## 2026-10-17 — inspection, conservative planner and archive

- Inspect discovered actual schema/identity/reference shapes, including zero senders, LID aliases/device variants and a sentinel candidate. No real groups found.
- Dry-run accounted for all 121 rows: 0 supported, 18 unsupported, 102 unresolved, 1 sentinel candidate. No unresolved row discarded.
- Source archive v1 retains exact bytes and lossless core projections; independent verifier checks payloads/links/dispositions against source. Native archive passes: 121 messages / 48 chats / 589 identities / 59 aliases / 19 media records / 0 memberships.
- PR #5 (private research record) merged as `f196f4a943c9fdc940f9af8c2f0f37fdf80abb9e`. Overlapping prior merge history resolved without discarding content. Suite at that checkpoint: 117 tests.
- Decision: version semantic interpretation separately; preserve archive v1 and conservative verification contract. The archive is not an iPhone safety backup.

## 2026-10-17 — source-bound type/sender evidence

- Implemented body-free `semantics` and private human-operated `review-text`. Native automated review is forbidden because that command displays contents; saved observations can be replayed without displaying bodies.
- Structural result: all 66 code-7/system-companion rows carry `from_me=1`. All 18 unique explicit incoming direct senders equal their source chat peers. Template/media/call-log codes remain evidence, not a global type map.
- User matched one incoming and one outgoing code-0 zero-sender text in the offline UI. Exact-source replay: two text/direction matches, zero conflicts; `corroborated_on_this_snapshot` only. No self identity or global rule promoted.
- Existing archive independently reverified. Suite: 140 tests; dependency check passed. PR #6 (private research record) merged as `89707d19526dda482f40c61ac76aec54a2e433b4`.
- Decision: inspect record category before interpreting direction; current iOS migration remains wholly untested. Next is source interpretation profile/self-account evidence. Details: [SEMANTIC_EVIDENCE](SEMANTIC_EVIDENCE.md).

## 2026-10-17 — durable multi-agent handoff documentation

- User requested the complete plan/testing work on GitHub so Claude or another agent can continue without the conversation.
- Added HANDOFF, ROADMAP, TEST_PLAN and this log, plus a root CLAUDE.md entry point and navigation from existing docs. Added a protected ignored local artifact inventory for the original Mac. No real chats or credentials uploaded.
- The work is documentation; it adds no converter/backup/restore feature and grants no additional device-operation authorization. Tests planned in TEST_PLAN are explicitly distinguished from the existing 140 passing automated cases.
- Documentation validation passed: 91 local links resolve, 121 unique corpus/acceptance IDs have complete sequences, private inventory paths/permissions were checked, Git ignore rules protect it, and diff whitespace checks pass. No engine code/dependencies changed; the last executed suite remains 140 passing tests. Current next task remains R3 / I01–I08; phone offline, self identity unresolved, iPhone baseline absent.

## 2026-10-17 — interpretation profile v1 (Claude)

- Base `6efa25d` (main after PR #7); branch `feat/source-interpretation-v1`; R3, I01–I08.
- Added `wamigrate interpret` and `database/interpretation.py`: explicit profile pinned to the native schema fingerprint, category-before-direction dispatch, a private ledger separate from archive v1, and a read-back check against a fresh derivation.
- Decision: outgoing direct text uses an `account_owner_role` instead of a self identity. `from_me` is the protocol's sent-by-this-account flag, so no self JID needs to be guessed. Self evidence is deferred to groups, mentions and same-account checks.
- Decision: the profile's reviewed metadata companions are exactly those present on the two observed samples. Any other companion blocks interpretation.
- Tests: `.venv/bin/python -m pytest -q` → 155 passed; `pip check` clean. Rule mutations were caught by the new tests.
- Native (L2 + scoped L3): 121/121 accounted; 15 interpreted (2 observed + 13 by scoped rule), 105 unsupported, 0 unresolved, 1 sentinel. All interpreted rows are in LID sessions with a unique phone alias. Archive byte-identical and reverified. No phone contact.
- Phone/account/network changes: none. Next: offline iOS backup reader (R5) and a read-only iPhone baseline plan with the user (R4); see HANDOFF.

## 2026-10-17 — read-only iOS backup reader (Claude)

- Base `45512a1` (main after PR #8); branch `feat/ios-backup-reader`; R5 (first part), B01/B05/B06 at L1.
- Added `wamigrate backup inspect` and `backup/reader.py`. It checks plists, Manifest.db through the frozen-snapshot inspector, file-ID derivation, MBFile UID decoding, mode/flag agreement and payload coverage/sizes. It discovers WhatsApp stores and sidecars and applies the observed `active-account` preference profile, which stays unconfirmed for this build. Encrypted backups are refused.
- Privacy: allowlisted metadata only; no device identifiers, paths, file IDs or account directory names in reports.
- Tests: 182 passed (27 new; generated backups via `tests/backup_fixture.py`); rule mutations caught.
- User constraint recorded: the user's iPhone is their everyday phone, with WhatsApp as a linked device. Read-only steps only; never a restore target. The user has an old WhatsApp iCloud chat backup on the same Apple ID.
- Phone/account/network changes: none. Next: with approval, a local backup of the iPhone and `backup inspect` on it; then read-only ChatStorage profiling (LID sessions).

## 2026-10-17 — backup reader privacy and filesystem-change hardening (Codex)

- Base `d0c6050` (main after PR #9); branch `fix/backup-reader-privacy-and-stability`; R5, U02 and B08 generated coverage.
- Review reproduced two gaps with synthetic backups: arbitrary companion filenames could appear in reports; same-size payload changes and Info.plist changes escaped the initial metadata-only check. Ten new regressions failed before the fix.
- Fixed companion output to known names plus unknown counts, and domain output to fixed group/app/other labels. No raw unfamiliar basename/domain is reported. Backup report schema is 2; CLI 0.0.9.
- Added private bounded before/after filesystem metadata catalogs for the backup root, metadata and shard entries. Device/inode/mode/owner/link-count/size/mtime/ctime changes fail without publishing a report. Anchored payload directory access refuses shard links, and report work paths within the backup are rejected.
- Limits are explicit: the metadata catalog is neither payload checksum verification nor an atomic/immutable safety snapshot; encrypted backups still refused, all readiness flags false.
- Tests: 202 passed, including 47 backup-reader cases (20 new); dependency check clean. New cases cover privacy, mutation/refusal, report aliasing, shard links and catalog limits. Installed CLI 0.0.9 passed a generated account-store/report-privacy check; 76 local documentation links resolve and whitespace checks pass. The user first reported no local backup; later clarified that an interrupted SSD copy exists but no completed copy has been verified.
- Phone/account/network changes: none. No real iPhone backup read. Next: establish existing local backup availability/encryption, then the read-only native baseline plan with the user. Never use the everyday linked iPhone as a restore target or disable its backup encryption for this reader.

## 2026-10-17 — external SSD fresh-backup plan

- User clarified an everyday-iPhone backup on the external SSD stopped around an incoming call and resuming has been slow. SSD and iPhone are disconnected; user plans Do Not Disturb next time. Prior tool/path and interruption cause remain unconfirmed.
- Added [IPHONE_BACKUP_RESTART](IPHONE_BACKUP_RESTART.md): attach SSD first, inspect metadata/capacity, preserve partial output in place, prepare a separate empty full-backup parent, preserve encryption, then review the concrete capture plan. No backup/folder move/deletion/setting change performed.
- Read installed tool help/API only. idevicebackup2 supports full backup to an explicit destination. pymobiledevice3 11.33.1 writes an initial finished snapshot state before transfer; require transport completion plus independent checks, never that flag alone.
- Read-only normal USB doctor found no phones and about 21.7 GiB free internally. The ordinary Finder MobileSync backup path was absent. No mounted SSD was confirmed. No native backup contents were read.
- Next action: connect only the SSD for read-only destination/capacity identification. Do not auto-resume the interrupted attempt, weaken encryption or use the daily phone as a restore target.

## 2026-10-17 — SSD attached; macOS folder access pending

- User connected the SSD only. Read-only disk metadata reports external, case-sensitive Journaled HFS+, writable, about 1,548 GiB free of 1,863 GiB. No SSD file changed.
- Both elevated read-only enumeration and a narrow turn-scoped read grant still return macOS EPERM (`Operation not permitted`) for the volume root. This is not an empty SSD or evidence the backup is missing. No backup candidate path/metadata/content was inspected, and no fresh destination was created.
- User asked to check macOS app Files & Folders/removable-volume access. Do not change filesystem permissions, reformat, delete partial data or silently broaden app access. Keep the iPhone disconnected until the destination is identified/prepared.
- Private discovery reports remain ignored under work; Git contains only sanitized aggregate observations. No app source change or additional migration test is implied.

## 2026-10-17 — authorized fresh full-backup capture with no deletion

- Base main `1be66ea`, continuing PR #11 branch `docs/ssd-access-checkpoint`; CLI remains 0.0.9. User granted app access, reports deleting the old partial copy themselves, explicitly authorized fresh backup, and prohibits all deletion. SSD access now works. DND/power/USB readiness confirmed.
- Read-only existing-trust USB metadata: iPhone18,1, iOS 26.6.2, regular WhatsApp 26.40.77 build 1088046803; about 46.8 GiB phone storage used and 1,557 GiB SSD free. Backup encryption flag unavailable: preserve current setting, never infer false.
- Added guarded research helper and 12 generated guard/diagnostic tests. Full suite: 214 passed; dependency check clean. No synthetic test claims recovery compatibility. No public capture command yet.
- One launcher environment error stopped before folder creation; corrected by keeping the virtual environment executable path. First actual capture stopped at 27 seconds with generic device error; metadata only, no Manifest.db. Second isolated attempt exposed error 208 with fixed hint `device_locked` after 28 seconds. Both retained, deletion guard not triggered. User unlocked the phone; third isolated attempt is receiving backup data (0.66% at 72 seconds), outcome pending.
- Fixed progress/error aggregates only; no raw paths/identifiers/device descriptions in output. Full capture, existing trust only, no filters/manifest patching/unpack, exclusive destination/result, single-worker lock, deletion/move-copy overwrite refusal, partial retention, current encryption unchanged.
- Status.plist initially said finished while transfer failed: reconfirms it cannot establish completeness. No verified safety backup/native WhatsApp schema or restore readiness. No source database, WhatsApp account, encryption setting or existing SSD file changed by us. Capture uses the phone's ordinary backup service.
- Next: monitor current worker; preserve failures; independently verify completed output before read-only native-schema work. Private destinations and process references remain in ignored local inventory.

## 2026-10-18 — interrupted finalization investigation, no retry or repair

- Base `69b3a7b` (PR #11 merged), branch `fix/interrupted-backup-audit`; CLI remains 0.0.9. User authorized investigation after third capture stopped at 99.999% / 6,573 seconds with the move-overwrite guard. Capture is no longer running. All existing SSD data and stopped attempts retained unchanged.
- Read installed/pinned transport code: guard rejects pre-existing destinations, while reference finalization supports replacement. Exact blocked request was not retained; do not assert a particular path or replay a guessed message. No normal capture success yet. Added private move-map retention for future failures and warning-count retention; strict guard remains incompatible with some finalization operations.
- Added read-only interrupted-staging audit; 12 generated cases plus two additional capture diagnostic cases. Full suite: 228 passed; dependency consistency and whitespace checks pass. Independent checks inspect frozen temporary copies, never modify original databases.
- Native manifest in Snapshot, payloads at root: integrity ok, zero declared-FK violations, 180,619 rows (134,413 file, 46,171 directory, 35 symlink). All referenced files present; no malformed IDs/MBFile/mode records observed. 421 files have Size discrepancies: all SQLite, 25 in WhatsApp domains, including two ChatStorage candidates. Both candidates pass SQLite integrity with no declared-FK violations. All 21 available discrepancy digests match; 400 absent. No full payload checksum verification. Actual referenced lengths total about 127.2 GiB, greater than earlier used-storage estimate; sizing probe needs investigation.
- A first research prototype assumed Snapshot payloads and falsely reported them absent; retained private report is superseded by the root-layout reconciliation. Tests now cover both wholly-root and wholly-Snapshot layouts and refuse mixed cases. Backup Size differences are not proof of corruption; earlier primary iOSbackup/MVT reports support a hypothesis, not a compatibility waiver. No bytes or manifests padded/truncated/edited.
- Two root ChatStorage candidates in different WhatsApp-related domains; no selecting active-account preference. Preserve ambiguity. Current capture explicitly unencrypted; settings unchanged. Added [INTERRUPTED_CAPTURE](INTERRUPTED_CAPTURE.md) with full evidence, references, limits and concrete prerequisites.
- No phone service contacted, backup restarted, existing SSD file changed, restore or account/encryption setting changed during this investigation. Next: preservation-aware finalization on generated fixtures, then evidenced Size policy and storage sizing, before another isolated capture. Readable interrupted stores are research inputs, not a verified safety copy.

## 2026-10-18 — preservation-aware host finalization, user-authorized PR #12 merge

- Explicit instruction: merge PR #12 and start the finalization fix. Merged exact head `d4476fd` into main at `15b812f` without deleting its branch. Work branch `fix/preserving-backup-finalization`; package 0.0.10.
- Added fresh-only CaptureOperations: private durable intents, bounded descriptor-anchored validation, kernel no-replace rename, retention-before-replacement/removal, exact directory publication, staged copies and failure poisoning. No old-run reopen, unlink, rmdir, overwrite-rename fallback, cleanup, journal replay or restore. Capture helper supplies the adapter only for a newly created attempt and matches the trusted client binding; settings remain unchanged.
- Host journal completion precedes status success; device failure/lost connection after host success remains failure. Close failures cannot publish a clean completion state. Incoming-stream/initial-metadata writes still belong to pinned library, not a complete per-version upload journal. Host retention and independent full-backup verification are distinct.
- Launch budget uses twice max(data capacity, used bytes, optional prior payload length) plus 10 GiB; missing/nonfinite capacity evidence fails. This addresses the observed used-space underestimate as a start-budget proxy, not a proven maximum or full storage-probe fix.
- Full suite: 283 passed, 55 additions (42 operation, seven protocol, six budget). Includes journal failures before/after retention, disk-full copy, publication race, source change, invalid links/paths, binding/journal replacement and empty request accounting. Dependency consistency and whitespace checks pass; 0.0.10 installed/version checked.
- Generated canary on real external case-sensitive HFS+ SSD: three host operations, three retained objects; placeholder/directory replacement, copy, retained removal and kernel exclusive-rename rejection passed. Canary files/journal/result retained; private path in local inventory. No real backup opened/changed, no iPhone service contacted, no native capture launched at this checkpoint. Stopped capture remains untouched.
- Next: refresh native preflight/current quiet-window readiness for one new capture. Native finalization, SQLite Size policy, full checksum safety catalog and active-account evidence remain open; no verified safety backup, recovery or migration claim. See [FINALIZATION](FINALIZATION.md).

## 2026-10-20 — combined source preview (0.0.23, Claude)

- Took over the previous agent's uncommitted `database/source_preview.py` and CLI wiring on branch
  `feat/combined-source-preview` (base `aa5bc96`, main after PR #33). Reviewed it against the archive and
  adapter formats and kept its design. Added 19 tests, the version bump, docs and the native run.
- Mutation checks: same-source, change-guard, archive-verification and unexpected-file checks were
  covered. The one-to-one join check was not reachable by existing tests, so a test with verification
  bypassed was added and now catches drift.
- Two iOS tests hard-coded `'0.0.22'`; they now compare against `wamigrate.__version__`.
- Tests: 734 passed; `pip check` clean. Native: the installed CLI ran on the 128-row archive and adapter
  in under a second. Counts 128/48/591/59/20/0, dispositions 0/18/109/1, 1 raw-one star, 1 quote
  with one same-chat candidate. Both inputs byte-identical afterwards.
- No phone/SSD/key/network/backup action. Next: see HANDOFF. A primary-mode test iPhone is the real
  blocker for R6/R7.

## 2026-10-20 — observation rebinding and CI (0.0.24, Claude)

- PR #35 (merged): GitHub Actions runs `pip check` and the full suite on every PR and on pushes to `main`; the first hosted run passed. The project moved to `~/Developer/whatsapp-migrator` because iCloud Desktop & Documents sync covered the old `~/Documents` location, including `work/`. The user is purging the iCloud copies.
- Added `rebind-observations` (branch `feat/observation-rebind`) and observation `evidence_schema` 2 with mandatory `derived_from` provenance. A rebind requires the original replay on its own snapshot, the same schema and a different target. Each observed message, its chat, session and sender identities, and every `message_row_id` companion row must be identical (lossless digests), and the result must replay independently on the target. Interpretation records `human_observation_derivation`.
- Native: the 121-row observations rebound to the 128-row snapshot with `corroborated_on_this_snapshot` on both; all inputs byte-identical. Interpretation v1 on the 128-row archive: 19 interpreted (13 in / 6 out; 2 observed, 17 scoped rule), 108 unsupported (quoted reply included), 0 unresolved, 1 sentinel; archive byte-identical.
- Finding: 3 interpreted outgoing texts are in one LID chat with no phone alias, consistent with the self-chat. Profile v1 cannot tell a self-chat from a normal direct chat.
- Tests: 749 passed (15 new); rule mutations caught. No phone/SSD/key/network action.

## 2026-10-20 — encrypted backup codec (0.0.25, Claude)

- Branch `feat/encrypted-backup-codec`, stacked on `feat/observation-rebind` with PR base `main`. Added `backup/encrypted.py`:
  - a bounded TLV keybag parser and PBKDF2-SHA256-then-SHA1 password derivation (iteration bound 50M)
  - RFC 3394 class-key unwrap that fails closed on a wrong password
  - ManifestKey/Manifest.db AES-CBC decryption to a private temp file
  - per-file key/class agreement and PKCS7 payload decryption
- Wired into `backup inspect` with `--password-prompt` / `--password-file`. Only the WhatsApp preferences and store headers are decrypted, in memory.
- Fixed in both paths: no store is selected when preferences exist but are unreadable.
- Tests: 764 passed (15 new; independent test-side encoder; rule mutations caught).
- Native: the read-only `backup inspect` re-run on the real unencrypted capture took 36 s, with the same result as 0.0.11 (blocked only by the 421 known Size discrepancies; root regular store selected but unconfirmed; 1 Business store excluded). No real encrypted backup is available, so B04 native L2 is pending.
- No phone action. The capture was only read.

## 2026-10-20 — direction change and converter v0 (0.0.26, Claude)

- User decision: no spare iPhone; Move to iOS stalls. The non-disposable reference iPhone becomes the experiment target with safeguards, starting with the test account (AGENTS.md).
- Native read-only aggregates of the companion store (WhatsApp 26.40.77):
  - 18 tables, root entities only, no triggers, WAL header;
  - last-message pointers and back-pointers always agree (722/722);
  - ZSORT unique per chat, consecutive and often negative for synced history; counters exceed the highest sort;
  - dates are Cocoa seconds;
  - `ZPUSHNAME` and `ZLASTMESSAGETEXT` are protobuf records. Minimal incoming metadata is `{4:0}`; minimal outgoing metadata is an account constant (1,343/1,344).
- Added `convert-text`: scratch-only, prepend-only into existing chats, no chat-field changes, with an independent verifier (other tables and pre-existing rows byte-identical).
- Tests: 784 passed (20 new; mutations caught).
- Native dry run on a copy of the companion store: 19 interpreted, 0 added without a map (3 not older than history, 16 no chat); with a private map to an empty chat, 3 added and verified. Inputs byte-identical. No phone action.
- Next: Stage 2 backup builder (replace the store in a backup copy and update the manifest record; WhatsApp-only partial backup), then the Stage 3 device test with the test account.

## 2026-10-20 — Stage 2 backup builder (0.0.27, Claude)

- Added `backup extract-store` (the reader's own selection, private hash-bound copy, integrity check) and `backup build-candidate`:
  - checks that the conversion was made from the extracted store and that the backup is unchanged;
  - builds a WhatsApp-only backup with byte-identical plists, a manifest holding only the store's directory records, a Size-updated store record and empty WAL/SHM records;
  - an independent reader inspection must pass.
- Mutation testing found two untested gates (Size rewrite, candidate inspection); tests added; all caught. 795 tests pass.
- Native dry run on the real capture: extracted store identical to the earlier reference; its manifest Size was stale (one of the 421). Convert added 3 texts via the private map. Candidate: 3 files / 25.5 MB, inspection consistent; source metadata byte-identical. No restore.
- Open for Stage 3: partial-restore behaviour on iOS 26, acceptance of a single-domain manifest, WAL handling on the device, app visibility.

## 2026-10-20 — guarded restore (0.0.28, Claude)

- Added `restore-candidate`:
  - a dry run by default;
  - checks: exactly one trusted iPhone, UDID equal to the candidate's, iOS and WhatsApp build unchanged, Find My off, device encryption not on, candidate inspected and hash-bound;
  - the safety backup must be the same device, finished, after the candidate's source, within 24 h and readable;
  - `--execute` plus an interactive typed phrase, then a full re-check;
  - the transport `idevicebackup2 restore --skip-apps`, run once with no retry, logged privately.
- Tests: 814 passed (19 new; every guard's mutation caught). Native dry run refused with no iPhone connected; no transport.
- Next: Stage 3 per RESTORE.md, with the user's go-ahead per step.

## Append future sessions using this template

```text
Date/timezone:
Base / resulting commit or PR:
Roadmap phase and test IDs:
What changed:
Tests actually run (command, result, scope):
Native evidence actually observed (level, exact tuple, sanitized aggregates):
Private artifact references (local inventory only):
Decisions / rejected assumptions / unresolved questions:
Phone/account/network state changes (if any):
Next concrete task and prerequisites:
```

## 2026-10-18 — native validation capture launched after readiness confirmation

- User confirmed the iPhone connected/unlocked, DND, Mac power and stable USB after host validation. Fresh existing-trust preflight matched iPhone18,1 / iOS 26.6.2 / WhatsApp 26.40.77 build 1088046803; about 1,428 GiB SSD free. Encryption flag still unknown; no setting changed.
- New full capture launched from engine commit `f627f17` / 0.0.10 into a new exclusive SSD destination, using the preservation adapter and host-sleep prevention. Prior attempts untouched. Worker active; transport completion pending. Private worker/binding/destination in ignored inventory. Do not run parallel retries or treat heartbeat as file-transfer proof.
- Implementation and handoff published as PR #13, not merged automatically. Size-policy/active-account/safety verification remains pending even if transport later completes.

## 2026-10-18 — native transfer/finalization completed; initial verification blocked

- PR #13 merged at `066f403`; running engine `f627f17` / 0.0.10 completed after 7,843 seconds, exit 0, zero warnings, no journal-close failure. Existing attempts untouched. Worker 93711 ended normally. No real-device restore or account/encryption change.
- Private journal aggregates: 1,055 host-operation intents/completions (1,053 move, two retained removal), 134,423 moves, two retained objects, zero failed host operations, one closed session. Final root metadata regular/present; Snapshot absent. Status finished/new, IsFullBackup=false despite full=True request; preserve and investigate the meaning rather than editing flags or inferring completeness. Manifest unencrypted.
- Independent read-only reader pass took 31 seconds: manifest integrity ok, 180,633 rows (134,421 files, 46,177 directories, 35 symlinks), all referenced regular files present, zero orphans/ID/MBFile/mode problems. Reader blocked by 421 Size differences and two unresolved active-store candidates. Full payload checksum verification not performed. Old-capture digest/integrity results do not automatically apply to new files.
- Added [NATIVE_CAPTURE](NATIVE_CAPTURE.md) and refreshed handoff/finalization/restart/roadmap. No implementation change; existing 283-test result retained, no redundant test run. Next: source-bound Size/digest policy, full checksum catalog/safety protection, full-flag interpretation and active-store evidence. No verified safety backup, recovery or migration claim.

## 2026-10-18 — whole-capture preservation and edition-scoped reader

- Base main/PR #14: `0c18aec`; branch `feat/backup-verification-evidence`, package 0.0.11. No new capture, phone service, registration/encryption change, restore, original DB edit or deletion.
- Added private whole-tree SHA-256/SHA-1 catalog creation and independent re-read, with source metadata/root binding, anchored no-follow reads, limits, partial-run retention and fixed aggregate reports. Catalog core committed `ec4aae9` before the native worker; public commands are `backup catalog create/verify`. See [BACKUP_CATALOG](BACKUP_CATALOG.md).
- Native completed-capture manifest evidence separates a regular shared root store and a Business shared root store; both bundles occur in Applications. The old combined count was not evidence of two regular accounts. Reader schema 3 scopes regular selection, counts known Business exclusions and blocks unknown store scope without skipping payload checks. Exact regular active-account preference/profile remains unconfirmed.
- Read installed pymobiledevice3 11.33.1 and pinned upstream code: local `full=True` omitted the wire `Options.ForceFullBackup` used by libimobiledevice --full. Adapter now sends the option for future requests with generated wire regressions. No native validation of the corrected request and no retroactive full-backup claim or metadata rewrite; returned IsFullBackup=false remains preserved.
- Full generated suite: **306 passed** (23 additions over 283); dependency consistency and diff checks pass. Reinstalled CLI 0.0.11 and checked catalog help/version. Local documentation links resolve.
- Native whole-tree checksum worker is running its creation pass, with a separate independent read automatically afterward. Creation/verification are not yet complete. Private worker/binding locations remain in the ignored inventory. Current-capture Size/store worker subsequently ended normally: 421/421 differing files have SQLite headers, all 21 available MBFile digests match and 400 have no digest; both standalone ChatStorage integrity checks pass with no captured WAL/SHM. Scoped reader now blocks only Size, while account selection remains unconfirmed. These new checks do not reuse the interrupted attempt's evidence or waive Size. Protection/independent safety copy, Size policy, active-account/native-schema evidence and disposable recovery remain open.


## 2026-10-19 — completed checksum reads and companion-only Core Data research

- PR #15 merged at `4e790c7`; continued on `feat/companion-store-research`, package 0.0.12. User explicitly reconfirmed: only a companion-mode reference iPhone is available; production Android has never been extracted. The 121-row Android snapshot is disposable test data, not an established same-account migration pair with this iPhone. Updated project boundaries/handoff.
- Observed saved catalog creation and independent read success: 134,430 files / 1,573 directories / 136,850,567,056 bytes. Worker 71099 ended. After reconnecting SSD, its OS device number changed; root inode and other selected-store signature fields match. Kept old catalog/binding unchanged. This exposed the transient-device-number limitation; no new full-tree verification was claimed or started.
- A strict reference-copy metadata check initially refused that remount difference and retained its empty private run. A separate read-only research extraction explicitly recorded the difference, checked the selected regular payload against saved SHA-256 and independently hashed a new local read-only reference copy. It is not a full backup/working candidate or remount safety waiver.
- Added our `ios-inspect` observer: frozen read-only SQLite, fixed aggregate Core Data/key/entity diagnostics, model-hash counts, candidate joins/reverse pointers, bounded codes and JID namespace buckets. Role is caller-declared; even primary stays reference-only with all readiness flags false. Unknown schema names/UUIDs/row identities/bodies remain outside output. No schema generator or writer.
- Native separate reference: 18 ordinary tables / 15 entity-model hash entries; 14,052 raw message rows / 782 sessions. Seven candidate relationships have no unmatched non-NULL rows or join multiplication; two positive resolved reverse-pointer checks have zero mismatches. LID/phone/group shapes occur, without verified identity equivalence or group semantics. Details [IOS_RESEARCH](IOS_RESEARCH.md).
- Validation: 320 generated tests pass, dependency consistency passes; focused 14-case observer suite passes, installed 0.0.12 command ran on the same hash-bound private reference. Device probe observed unchanged iPhone/app tuple; Android was not detected and was not needed for this local step.
- No deletion, real source DB/SSD alteration, registration/unlinking/encryption change, new backup, primary baseline, actual Android-to-iPhone transfer or restore. Next safe research: role-bound LID/session/member and model observations; remount/Size policies and independent protected safety copy remain open. Primary/restore tests need a separate controlled iPhone, currently unavailable.

- Published observer commit `e24e1d0` in PR #16 (private research record), attached to this chat, open/unmerged. Private research locations remain in the ignored inventory.


## 2026-10-19 — explicit LID candidates and group-context partitions

- Began on the existing open PR #16 branch. Package 0.0.13/report schema 2 extends `ios-inspect` with optional `--lid-database` and two own-code research modules.
- Discovered the regular root's LID.sqlite sibling through the saved manifest; verified manifest/payload/local-copy hashes against the completed catalog and retained a new read-only local reference. No nonempty sidecar entry was accepted. Private schema: 8 ordinary tables, one observed ordinary identifier/phone field shape (11,378 rows); no arbitrary schema names, JIDs or phone values exported.
- The explicit field profile has 4,564 distinct pairs and 6,814 NULL phones, no duplicate pairs or LID-to-several-phone candidates; 42 phone candidates have multiple LIDs. Only 4,471 pairs pass a strict two-sided topology check, still without verified equivalence. No name-based/first-match/numeric/domain-stripping identity merge. Reference coverage distinguishes known-without-phone, unseen and conflicting candidates.
- Group-context native aggregate: 6,280 messages, 5,165 positive member links in the same session, 1,115 NULL, no other sentinel/unresolved/wrong-session/duplicate-target cases. From JID equals session contact in 5,361 rows and linked member in 138; no universal sender-field rule promoted. NULL-member rows span several raw types. Current/removed/admin meanings and human sender UI remain unverified. Details [IOS_IDENTITY_CONTEXT](IOS_IDENTITY_CONTEXT.md).
- Both inputs use frozen read-only inspection; the LID source is rechecked after ChatStorage analysis. Missing/ambiguous shapes, aliases and mutation/limits have generated regressions. Reports stay reference-only even with declared primary; cross-capture/account/identity/migration flags remain false.
- Validation: full suite 338 passed; dependencies consistent; focused 18 new tests pass; installed 0.0.13 combined native command passed, both hashes match private reference provenance. Real Android remains untouched; Android input is disposable-test data and iPhone data is companion-only. No new backup, deletion, phone/account/encryption change, real DB edit, conversion or restore. Next: Core Data hierarchy/allocation and type/context diagnostics, controlled/private review before semantics, separate primary test iPhone before device experiments.

- Context engine was first committed as `aef1479`. A final state check found PR #16 concurrently merged at `e6d1f02` with the older head `c444e94`; the new commits were not in that merge. Restored the merged PR's original description to avoid attributing unmerged code to it. Preserved the old feature branch, created `feat/lid-group-context-research` from merged main and carried only the new context commits forward (`3a477ce`, source/test-equivalent to `aef1479`). A separate follow-up PR holds 0.0.13; no merge was performed by this session. Private copies, hashes, pairing index and reports stay outside Git.


## 2026-10-19 — hierarchy, joint context and conversion evidence contract

- Started clean from merged PR #17/main `20909bf` on `feat/coredata-contract-research`. Engine/test commit `71f30dc`, package 0.0.14/report schema 3 adds our bounded `ios_coredata.py` and `ios_matrix.py`; no upstream migration scripts or new phone services were run.
- Hierarchy diagnostics retain malformed/duplicate/missing/cyclic metadata as observations, include unfamiliar ordinary entity tables and compare candidate root counters across descendant keys. They neither allocate keys nor treat child counters as independent allocators. Native companion reference: 15 valid roots, no nonroots or unresolved hierarchy, 13 roots with observed keys/compared counters, zero counters below those keys. No native inheritance case or safe allocation rule established.
- Joint type/direction/session/member matrix reconciles 14,052 messages into 81 cells without multiplying duplicate targets. The 335 group-shaped raw-direction-0/NULL-member rows comprise raw type 6 (143; 143 From=session) and raw type 10 (192; 191 From=session). Meanings remain unverified, not incoming/system classifications. No message text read or UI attestation added.
- Added [CONVERSION_CONTRACT v1](CONVERSION_CONTRACT.md): source/target roles, exact-build evidence, identities, canonical provenance/dispositions, CC01–CC12 gates, future scratch transaction/reconciliation and separate backup/device acceptance. Specification only; no candidate/writer/restore enabled. Daily companion iPhone and unrelated test Android cannot constitute a conversion pair.
- Validation: full suite **363 passed** (25 new generated hierarchy/context negative cases); dependency consistency passes. Reinstalled 0.0.14 CLI ran on existing local hash-bound ChatStorage/LID copies; both hashes match private preparation provenance before/after. Private reports and paths recorded only in ignored local inventory. Source bytes/mtime, privacy, denied text reads and false readiness have generated regressions.
- No deletion, SSD/source database changes, new extraction/decryption/backup, phone/account/network change, conversion, injection or restore. Existing incomplete attempts preserved. Backup Size/full-flag/remount/protected safety/recovery gates remain open.
- Next safe task: bounded timestamp/storage-type and required-attribute/null/relationship observations within known cells, then a native sampling plan before semantic rules. Primary baseline, same-account binding and device acceptance still require separate controlled hardware; none available today.


## 2026-10-19 — timestamp/field/order diagnostics and structural receipt

- PR #18 merged at `02beff0`. Started clean on `feat/ios-field-ordering-evidence`, engine/test commit `e51baf7`, package 0.0.15/report schema 4. Implemented our own fixed-field/null/storage audit, three numeric timestamp-window hypotheses, ordering/pointer/tie diagnostics and `ios-native-structure-v1` receipt; shared existing context expressions without changing their meanings. No converter or semantic profile selection enabled.
- Native companion reference: all 14,052 message dates finite/positive and within the reference-2001 candidate window, 1,763 fractional; neither Unix candidate window matches. Sent dates have 9,857 NULL rows; 719 session dates finite, 716 fit the reference-2001 window. No epoch/unit assigned. Fifteen message/seven session allowlisted fields are present, none declared NOT NULL; empirical presence is not requiredness. Raw type-0 peer rows frequently have media relationships, so non-NULL media does not classify attachments.
- Last pointers: 782 sessions, 60 NULL and 722 unique same-session targets; 678 at all-category numeric maximum, 44 below, 180 at tied maxima. Date ties: 800 groups/2,463 rows/324 sessions. Numeric ZSORT order has 11,506 adjacent date increases, 1,660 equalities, 164 decreases. No ordering/repair/sender rule inferred; native category/UI evidence still absent. [IOS_FIELD_ORDERING](IOS_FIELD_ORDERING.md) records the full scope and controlled sampling questions.
- A preliminary direct `mode=ro` schema lookup created a zero-byte WAL and 32,768-byte SHM on the old local reference. Frozen inspection correctly refused it. Database hash remained equal to saved provenance; all old files retained without deletion/checkpoint. A new private 0400 byte-identical reference was allocated only after checking the known source hash and empty/absent WAL/journal; this is not a general sidecar or safety bypass. Private provenance/inventory records the new reference. Future schema work uses the existing frozen-copy inspector. No phone/SSD data changed.
- Validation: full suite **401 passed**, 38 new generated cases including sidecar prevention/refusal, dependency consistency passes. Initial focused test expected NUMERIC affinity for an arbitrary type containing TEXT; corrected expectation to SQLite's TEXT affinity. Reinstalled CLI ran on new reference/unchanged LID copy with both hashes/mtimes matching before/after. Profile source/schema binding agrees; all role/build/semantic/writer/restore authority remains false. No new human attestation.
- No deletion, original SSD/source DB editing, new extraction/decryption/backup, account/network/encryption change, candidate/injection/restore. Real Android unextracted; only companion-mode reference iPhone exists. Backup Size/full-flag/remount/protected-safety/recovery gates remain open.
- Next safe task: parent-message/media topology by known context, with explicit missing/duplicate/self/cycle/wrong-session handling and no reply/attachment semantic inference. Primary baseline/account binding and controlled native UI questions still need a separate agreed test device/corpus.


## 2026-10-19 — complete local parent/media questions; prepare controlled-device handoff

- User requested work through step 7 (expansion) and explicitly reconfirmed only the companion-mode reference iPhone is available. Steps requiring controlled primary baseline, semantic mapping, candidate/device restore and expansion cannot be completed. PR #19 was already merged at `7412223`; started clean on `feat/ios-parent-media-topology` from main, engine/test commit `729b112`, package 0.0.16/report schema 5.
- Added bounded typed graph diagnostics without string/numeric coercion or row multiplication. Parent self/cycle members/tails, duplicate/missing keys, cross/invalid session references and bipartite media reciprocity/shared/conflicting edges are explicit. Positive session reference equality is structural, not ownership proof. IDs stay private in memory; no text or paths read for topology. Resource limits: 250,000 combined rows/1,024 contexts.
- Installed native CLI on existing companion reference: 14,052 messages/81 contexts; 13,917 NULL parents and 135 same-session candidates, no cycles. Media: 1,276 NULL forward links, 12,776 reciprocal pairs in each direction, no shared targets or other states. Both input hashes/mtimes match private provenance, no reference sidecars created. These are not 135 verified replies or 12,776 available attachment files.
- Full suite **432 passed**, including 31 new generated topology cases; dependencies consistent. A 20,000-node synthetic chain exercises iterative traversal only, not migration capacity. Existing version assertion updated for 0.0.16/report schema 5. No native/UI semantic promotion or new human attestation.
- Prepared K01–K24 synthetic recipe pack and [CONTROLLED_DEVICE_PLAN](CONTROLLED_DEVICE_PLAN.md): case seeds/private oracles, account/backup/network prerequisites, 5–10-text writer requirements, disposable recovery/visibility proof, then staged group/media/scale expansion. Every native case remains planned/not executed; media assets listed but not generated/captured. Existing structural receipt v1 remains unchanged.
- No deletion, SSD/original source DB editing, fresh extraction/decryption/backup, phone/account/network/encryption change, primary baseline, candidate, conversion or restore. All old references/sidecars/SSD attempts retained; private reports/paths only in ignored inventory. Safety Size/full-flag/remount/protected-copy/recovery blockers remain open.
- Local relationship checkpoint is complete for the stated questions. Next meaningful gate: separate controlled primary iPhone and native/UI mappings. Continue independent host work if useful, but do not replace missing primary evidence with companion-based conversion or label planned group/media tests as passed.


## 2026-10-19 — compare saved catalog contents without weakening source binding

- User asked to continue. Primary hardware remains unavailable, so chose independent host-side backup work. PR #20 remained open at head `c2a86cd`; branch `feat/catalog-content-compare` is stacked on it, engine/test commit `7b69e49`, package 0.0.17. Do not merge/replace the parent implicitly; new PR targets the parent branch until #20 merges.
- Added `backup catalog compare`: verify/freeze two completed private catalog bindings, stream exact path/kind/recorded-size/digest comparison and separate metadata-difference counts. Refuse obvious same-source aliases, malformed shape/paths/signatures/digests/roots/counts, changed inputs and nested output. Budgets: 512 MiB each, catalog entry limit, shared finite deadline. New private comparison/provenance receipts, no input mutation.
- Matching saved records never implies current source bytes: sources may have changed/moved. Current-source, protection, independent failure-domain, full-backup, recovery and restore authority remain false. Original strict `verify_catalog` and historical remount/Size/full-flag gates are unchanged. This is one component of future copy comparison, not a certified safety copy.
- Full suite **467 passed** (35 new cases over 432), dependency consistency passes. Reinstalled 0.0.17 CLI created three generated-only catalogs and matched/differed pairs with exit 0/1; source hashes/mtimes/modes unchanged and receipts 0600. Generated scenario/receipts retained in ignored local inventory. No actual backup pair/SSD/native copy examined or created; last native reference evidence remains 0.0.16.
- No phone/source DB/SSD operation, deletion, new capture, account/network/encryption change, conversion/injection/restore or semantic gate promotion. All old attempts/references/sidecars preserved. Next independent work: current-source remount identity and protected-copy/protection validation design; actual large copy needs measured concrete storage/paths and preservation checks. Device conversion still needs controlled primary hardware/native semantics.


## 2026-10-19 — SSD accessible; explicit native remount content audit launched

- User reports SSD visible again and iPhone connected; authorized continuing next backup step. Read-only host checks found the mounted HFS+ external SSD had sufficient free space and the original completed capture was present. Root inode and all other saved root signature fields match; OS device number differs. Mac on AC power. No phone service needed or used.
- Git state: #20 merged to main `1f0fee1`; #21 merged `27b4ba0` into old feature branch and was not on main. Preserved branches/history, created `feat/remount-catalog-audit` from main and carried comparison commits as `001d47e`/`e39884d` (same source content). No force/reset or merged-PR description rewrite.
- Added separate `catalog audit-remount`, engine `aaab146` / 0.0.18. Require original path/inode and changed OS device number; validate complete saved catalog, anchored current re-read of all bytes, exact digest/path/kind and all other metadata, count reconciliation and evidence recheck. No historical binding edits or default verifier relaxation; stable-volume identity/full safety/protection/recovery/restore false.
- Full suite 484 passed (17 remount cases), dependency check passes. Installed worker smoke: initial newly created work fixture stopped on changed ctime/root mtime with equal digests, retained; stable generated fixture passed with no criteria relaxation. Replay and held-lock refusal passed. Worker uses private revision-bound plan, exclusive start marker, single persistent lock and retained progress/result/failure; no automatic retry/deletion.
- One native worker launched against original completed capture with sleep prevention, engine aaab146/0.0.18, expected 134,430 files / 1,573 directories / 136,850,567,056 bytes, 14,400-second ceiling. **Running, completion pending.** Exact private plan/session/PID/progress in ignored inventory; do not duplicate worker or poll old ended backup sessions. No new capture/copy/restore, phone/account/encryption/network change or source/SSD modification.
- Next: observe this audit's actual result, preserve any failure, then separate Size/full-flag, stable-volume identity, protected independent-copy and recovery evidence. No primary test iPhone or verified semantic writer profile exists; companion-mode reference remains excluded from conversion/restore.


## 2026-10-19 — native remount audit completed and receipt checked

- PR #22 merged main at `0435732`, including carried comparison code and the explicit remount audit. Worker engine remained `aaab146` / 0.0.18 throughout; it completed after **2,154 seconds (35 m 54 s)**, with `remount_content_audit_match`.
- Full current-content result: **134,430 files / 1,573 directories / 136,850,567,056 bytes**. Every saved/current path/kind/hash and all metadata except OS device number match; counts reconcile. Final worker result and separate audit receipt agree. Original catalog/binding hashes were freshly compared with receipt provenance and remain unchanged. No failure record; session17755 ended. Private result/receipt/provenance references appended to ignored local inventory. Do not poll/restart old worker or duplicate full read for status.
- This adds current-content L2 evidence only. Stable volume identity, old strict verifier success, full backup, copy protection, recovery and restore readiness remain false. IsFullBackup=false and 421 SQLite Size differences remain preserved/unresolved. No phone/capture/copy/source mutation or restore. No primary test iPhone available.
- Documentation-only completion checkpoint; prior 484 passing tests/dependency and worker-smoke evidence retained, no redundant test run or new native read. Next: investigate backup Size/full-flag policy and concrete protected independent-copy plan, then controlled recovery/primary-device prerequisites. Never equate checksum preservation with device recovery or migration eligibility.


## 2026-10-19 — reuse existing capture; Size and four-step assessment

- PR #23 merged at de2f4fc. User explicitly chooses the existing backup, with no further phone capture, and confirms only the current SSD. Branch feat/current-backup-assessment preserves merged history.
- Added internal catalog-bound Size audit, engine `84ba4cc`, then fixed error classification/private per-payload ledger in `244806d`. No public restore/writer API and no strict Size waiver. Source/control-file hashes, original non-device metadata, root inode and catalog/binding rechecks; no-follow payload reads, private immutable SQLite snapshots, byte/deadline limits, no raw SQLite error output.
- First native read 82 s; classified read 72 s. All 421 discrepancy payloads/1,718,057,984 bytes match saved SHA-256/SHA-1 and valid page-count lengths. Actual larger 148 / smaller 273. MBFile digests 21 match / 400 absent. Integrity 400 ok, 20 custom-collation failures, one module/tokenizer failure; one integrity-successful database has declared-FK violations. A separate frozen-manifest join bound to ledger+manifest hashes scopes regular 14 and Business 11: all integrity/declared-FK checks pass. All 21 unavailable checks and the FK finding are in other domains. No extension implementation guessed or loaded, no original fields repaired.
- Reconfirmed pinned request discrepancy: pymobiledevice3 full=True did not supply wire ForceFullBackup in this capture. Preserve IsFullBackup=false. Manifest coverage is not live-device completeness; omission does not prove either missing payloads or exact returned-flag cause. Use current capture for offline research, no repeat capture solely for a flag.
- Storage inspection confirms HFS+ ownership disabled; UUID exists now but historical catalog has no UUID. Only current SSD; Mac 21.3 GiB free cannot hold 136.9 GB capture. Four locally recorded attempts comprise 3 stopped / 1 transport-completed, not 4 independent safety copies. No copy/permission/mount/immutable/format changes; independent-copy gate remains unavailable.
- Source archive reverified before/after fresh interpretation; source/observation hashes unchanged.121/121 accounted: 15 scoped texts (13 incoming / 2 outgoing), 105 unsupported, one sentinel. Two saved human observations replay with zero conflicts; 13 texts inferred by scoped rule. Zero native group messages. Production Android untouched; no interactive private review through tools.
- Hash-bound ChatStorage/LID references rechecked and companion observer replayed successfully. Primary/active/same-account flags remain false. Current companion-mode reference cannot become a primary baseline by repeating capture or changing a CLI role. No separate test iPhone; do not register/unlink/restore daily phone.
- 23 new generated tests; full 507 passed, package reinstalled, dependencies consistent. Private receipts/consolidated assessment indexed locally. Both targeted workers ended; no polls/restarts. No phone service, source/SSD content mutation, new phone capture, safety copy, account/network/encryption change, deletion, conversion or restore.
- [CURRENT_BACKUP_DECISION](CURRENT_BACKUP_DECISION.md) records actual execution versus resource blocks. Next: preserve current artifacts; controlled Android cases, independent safety storage and primary test hardware remain dependencies. No backup repetition or invented native semantics to appear to advance.


## 2026-10-19 — connected Android and offline corpus preparation

- PR #24 merged main at ba16ca9; new docs/android-offline-corpus branch. After the user corrected the physical USB connection, one authorized realme test Android was detected: Android 16 / WhatsApp 2.26.40.76, versionCode 264007622. Initial Airplane mode was off; subsequent read-only settings confirmed Airplane on and Wi-Fi off. No agent setting changes.
- User screenshots now show automatic backups Off, mobile backup Off, 64-digit encryption enabled and no visible active backup progress. Keep the distinction between idle UI/scheduling and absence of latent manual jobs or prior uploads. No internet enablement, Google account removal or encryption change.
- Three accessible full backup candidates, one crypt15. Explicitly selected that existing file and made a fresh private pull: 119,655 bytes, stable remote metadata, matching remote/local SHA-256 and byte-identical to original authenticated encrypted input. All originals preserved. This does not prove the live app has no newer rows. No new phone backup, key use, SSD or iPhone operation.
- Prepared Android-only K01/K03/K13/K12 self-chat variants (plain, emoji subset, positive star, reply), with explicit pending/delivery/self-session limitations. Human execution and post-case extraction are pending. This track can collect source evidence without a primary iPhone; it does not satisfy incoming/group/iOS semantics or writer/restore gates. Global 24-case pack remains unexecuted; no new message rule promoted.
- Documentation-only addition; prior 507 tests/dependency evidence retained, no redundant suite run. Links/whitespace checked. Private baseline/discovery bindings indexed locally. Next: human creates four offline cases, records UI observations, then agree one updated local Android encrypted snapshot and inspect actual source relations. No programmatic messaging or real-contact additions.


## 2026-10-20 — unchanged full backup; preserved incrementals and authenticated inspector

- PR #25 merged main b8fa369. User reports test messages entered and on-device backup ran, while displayed date did not update. Individual star/reply observations remain uncorroborated. USB verifies one authorized test Android with unchanged build, Airplane on/Wi-Fi off. Full crypt15 is still original stable 119,655 bytes/hash; no stale-file case claim.
- Bounded filename/metadata research finds three full candidates and nine incremental-named files: seven crypt14, two crypt15. Two incremental mtimes are newer than the full crypt15, but there is no pre-case incremental inventory and no proof of causal generation/case content. Two crypt15 files totaling 11,120 bytes copied privately with stable source metadata and remote/local hashes; all originals retained, no phone backup retry or mutation.
- Reviewed ZIP/zlib-ZIP recognition in wa-crypt-tools at the original pin b16a805a394b8e243334f286dcf30f262e60db4f; current clone matches pin. No upstream execution or dependency upgrade. Existing strict standalone-DB decrypt rejects ZIP, as intended. A new separate command is appropriate; no exception to authentication or invented patch application.
- Engine 8909045 / 0.0.19 adds local inspect-incremental. Mandatory first GCM pass before private disk plaintext, second GCM pass before publication, bounded raw/zlib ZIP, pre-allocation central directory guard, private per-member hash/header inventory and aggregate-only report. No member extraction, SQL opening, delta/chain apply, full DB or case visibility claims. Failures/previous batch results remain retained, no source modification. Hidden key prompt once per batch, key never in reports/argv/env.
- 541 tests pass (34 new), package reinstalled, dependencies consistent and installed generated CLI smoke passes. Existing decrypt contract preserved. Native files remain encrypted: no agent reads/reuses a key from conversation, no private ZIP native inventory or message content processed yet. Human command/key entry is next.
- [ANDROID_INCREMENTALS](ANDROID_INCREMENTALS.md) and handoff record actual scope, supported limits and next evidence. No phone/SSD mutation, new phone backup, deletion, internet/cloud/account/encryption change, recovery/conversion/restore. Original Android and companion iPhone evidence retain their separate roles.


## 2026-10-20 — native ZIP authentication and changeset structure observed

- The human ran installed 0.0.19 locally with the hidden key prompt and reported authenticated 10-/14-member ZIPs. Owned/private archives and reports were bound back to their saved encrypted/archive hashes; both match. No native key was requested again, recovered from chat or used by the agent for these reads.
- First archive: 10,097 expanded bytes, nine JSON members plus 335-byte binary. Second: 31,960 expanded bytes, 13 JSON plus 8,415-byte binary. No standalone SQLite header member. JSON roots are sequence information, table-row dictionaries, deletion-ID lists and header sections header/added_messages/deleted_messages/entities. Native member names/rows/values stay private. Source-schema column-label matches are structural, not application rules.
- Added-message metadata declares protobuf. A bounded exploratory wire probe consumes each stream as one varint-length candidate frame with valid wire syntax; no protobuf message schema or semantic row mapping is established. JSON/byte searches find none of the four marker tokens. Encoded-record absence is not proved. Count candidates 122/123 are not parsed row totals. No deltas applied or source reconstructed.
- Header numeric dates fit Unix-ms candidates before the reported 20 Oct cases and over 24 h behind current phone time; phone/Mac clocks agree within 5 min. These suggest older snapshots without proving exact timestamp semantics or why the manual backup UI date remained unchanged. The agent does not ask repeated backup taps or enable network as a workaround. Current Airplane ON / Wi-Fi OFF verified.
- Our authenticated adapter also inspected the upstream sanitized incremental fixture at the original pin, with its public test key. It corroborates structural names, not native contents. No upstream executable/script ran. This extra public fixture inspection run is explicitly separate from native inputs; never select the latest generic run by glob.
- Official WhatsApp backup guidance was checked as primary documentation. It describes Google/internet backup prerequisites, not a verified offline force-full mechanism for this build. No generic account/network/reinstall troubleshooting adopted. Independent local-only acquisition remains unresolved.
- Docs-only native checkpoint extends open PR #26 on its current branch; engine 8909045 / 0.0.19 unchanged. Prior 541 tests/dependency/generated-smoke evidence retained, no redundant suite run. Private receipts and per-case UI question recorded. No files extracted, DB/phone/SSD original changes, backup retries, account/encryption/network changes, conversion or restore.


## 2026-10-20 — self-chat UI correction and distinct full backup preserved

2026-10-20 UI/acquisition update: a photo shows three self-chat items (plain
text, emoji and a positive star); the user then reports completing the instructed
quoted reply. Actual bodies differ from the proposed WAMIG labels. Earlier
negative WAMIG searches cannot assess these examples. Private actual-literal/
prefix searches were also negative in the old archives, without decoded protobuf
semantics or proof of absence. No source-bound case acceptance.

Read-only USB retry confirms Airplane ON/Wi-Fi OFF. A distinct **125,338-byte full
crypt15** was discovered and preserved with stable source/local hashes; the
original 119,655-byte full remains unchanged. Current incremental copies match
the earlier ciphertext hashes despite filename rotation: do not decrypt them
again. The new full is **not authenticated yet**. Next: human hidden-prompt
decryption of that full, then private actual-case/relationship inspection. The
latest reply may postdate this snapshot. No new backup tap, phone mutation,
network/account change or iPhone operation. Private receipts and correction of
an earlier single-candidate summary are in the ignored local inventory.

An initial read-only inventory attempt failed; its private partial diagnostic is
retained. A bounded retry succeeded. Both current incrementals were copied before
hash comparison identified filename rotation; those redundant copies remain
preserved. Comparing every full candidate then identified the distinct full. No
authentication, SQLite opening or current-message count is claimed. Documentation
only; engine 0.0.19 and prior 541-test result unchanged.

GitHub check confirms PR #26 merged at 2631d5b. This documentation follow-up
branches from that main commit. Diff checks and 218 local document links pass.


## 2026-10-20 — authenticated 127-row snapshot and positive star observation

2026-10-20 authenticated source checkpoint: the human decrypted the distinct full
through the hidden local prompt. Ciphertext/extraction/plaintext hashes bind;
integrity passes with zero declared-FK violations. **127 messages / 48 chats**,
same schema as baseline; all original 121 message rows remain
unchanged across every message column, with six added IDs and none removed. Private matching
finds the three photo examples in one LID chat with raw direction/type/sender
1/0/0; the starred example has raw `starred=1`. Emoji is prefix-matched only.
No instructed reply literal and zero `message_quoted` rows in this snapshot.
The user reports a later reply; no failure or all-case acceptance inferred.

Read-only live checks confirm offline state and unchanged Android/app build;
only the two known full ciphertexts are accessible. No new engine/profile rules,
source changes, key handling, iPhone backup or restore. Next: human verifies a
visible quote on the fourth bubble, then one coordinated offline Android local
backup. Discover stable distinct bytes before requesting another human decrypt;
stop rather than retry taps if nothing new appears. No internet workaround.
Detailed observations/limits: [ANDROID_SELF_CHAT_RESULTS](ANDROID_SELF_CHAT_RESULTS.md).
PR #27 is merged at `35fd59f`; this follow-up starts from that main commit.
Private source bindings and case evidence are in the ignored local inventory.

Read-only shared-inspector callbacks retained private schemas, exact message rows,
diff and case joins, with aggregate-only output. Added raw type counts are 0:4,
7:1 and 62:1; no unverified meaning assigned. Full column equality was checked
for the 121 retained message IDs, not all tables or a generic merge algorithm.
No standalone source edits or source-bound receipt reuse. Tests remain the prior
541 engine tests: this continuation changes documentation only.

Validation for this documentation follow-up: diff checks pass; all 230 local
documentation links resolve. Engine remains 0.0.19, no dependency or code changes.


## 2026-10-20 — quote UI corroborated; post-reply ciphertext preserved

2026-10-20 post-reply capture: the new user photo visibly shows the fourth
self-chat bubble quoting the first, while the positive star remains visible.
The backup photo separately labels Local and the older Last Backup entry. Account
details and exact UI times remain private; neither label proves cloud completion.
USB checks confirm Airplane ON/Wi-Fi OFF and unchanged Android/app build.

The first read-only discovery encountered a changing source and correctly stopped
before promotion. After one delayed retry, a distinct **125,317-byte crypt15** was
copied with stable source/local hashes, preserving both attempts and all earlier
snapshots. Its smaller encrypted size does not predict message counts or missing
records. **Human hidden-prompt decryption is next**; no new key handling, quoted
row, target relationship, integrity result or message total is claimed yet.
Do not request another Back up tap or enable internet. Private UI/capture bindings
are in the ignored local inventory. PR #28 is merged at `2aaf1d7`.

This is documentation only, with no engine/profile changes. Prior 541-test result
remains historical. No source/phone/SSD mutation, database query, new phone backup
request, key recovery, conversion or restore was performed by the agent.


## 2026-10-20 — post-reply source authenticated; native quote target corroborated

2026-10-20 reply checkpoint: the post-reply full authenticated locally and
independent read-only inspection now finds **128 messages / 48 chats**, integrity
ok, zero declared-FK violations and the same schema as both earlier snapshots.
Exactly one message was added to the 127-row source; every previous message row
is unchanged across all columns. All 121 baseline rows also remain unchanged.

All four private self-chat candidates are found in one LID chat. The star remains
set. One quote row attaches to the only new message; quoted key/chat/parent-chat,
direction/sender, timestamp/type/body match the original plain-text target, with
exactly one key/direction/chat candidate. This corroborates one native same-chat
reply and a positive star, not broad type, identity or iOS semantics. Emoji is
still prefix-matched; exact UI Unicode/time comparison remains uncompleted.

Existing archive v1 was created and independently reverified: 128 messages,
48 chats, 591 identities, 59 aliases, 20 media metadata rows, zero memberships.
The full source hash matches the decrypt receipt; quote data stays in the exact
source copy because v1 has no quote projection. Dispositions: 0 supported,
18 unsupported, 109 unresolved, 1 sentinel candidate. No profile/rule promotion.

Next: implement and synthetically test a versioned read-only quote/star observer,
including missing/ambiguous targets, conflicting fields and unsupported scopes,
then replay this source without modifying it. No further phone backup, key entry,
network or iPhone action is needed. [ANDROID_SELF_CHAT_RESULTS](ANDROID_SELF_CHAT_RESULTS.md)
contains evidence and planned tests. PR #29 is merged at `d599615`; this follow-up
starts from that main. Private bindings/archive paths are in the ignored inventory.

Shared frozen-inspector callbacks compared all three sources and preserved private
rows, source diffs and quote checks. Input hashes remain unchanged. No key was
requested again or used by the agent. No USB/network/SSD/iPhone operation was
needed for the local audit/archive. Current handoff/results/controlled-case notes
were consolidated; earlier capture history remains in this append-only log.
Engine 0.0.19 unchanged; prior 541-test result retained. The proposed quote/star
observer tests are planned, not implemented or passed in this continuation.

Documentation validation: diff checks pass; all local links resolve. Current
checkpoint consolidates superseded capture instructions while preserving Git
history, the research log and every private artifact. No engine code changed.


## 2026-10-20 — versioned quote/star observer implemented and natively replayed

- PR #30 merged main at 701d053; feature starts from that base. 0.0.20 adds
  android-quote-star-observer-v1 to semantics report schema 2, keeping human
  evidence schema 1 and all promotion flags false. Raw star buckets never echo
  unknown values. Quote outcomes partition rows; target lookup is exact
  key/direction/parent-chat, capped at two candidates with BINARY collation.
- Required ordinary schemas/unique integer PKs, NULL/type distinction, conflict/
  missing/ambiguous/self/mismatched/out-of-scope cases stay explicit. Only the
  observed outgoing/zero-sender/type-0 same-chat LID field shape is counted as
  consistent, without message eligibility or identity/semantic claims. Bodies
  compare only inside SQLite; no body crosses into the observer's Python code.
- Hard limits: 2M message rows, 100K quotes, 4096-byte nonempty/NUL-free text keys,
  plus shared snapshot/sidecar/integrity/hash/SQL deadline guards. No new indexes,
  source writes, per-row ledger, normalization projection or archive format.
- 66 new generated tests pass; full suite 607 passes and dependencies are clean.
  Installed standard-wheel CLI/API replay confirms 121/127/128 rows, quote counts
  0/0/1 and raw-star-one 0/1/1. Every source hash stays unchanged. The 128-row archive
  independently verifies and all three bundle-file hashes stay unchanged.
- Editable-install CLI smoke initially failed: Python skipped a hidden pth file.
  Clearing only the newly generated path-file flag worked within that invocation
  but did not persist. Standard local wheel installation, already the setup
  script's approach, resolved imports across separate invocations without a
  PYTHONPATH workaround. Private repair/replay receipts and initial artifacts are
  retained; no legacy environment files manually deleted.
- Two iOS tests changed only the package-version assertion. No iOS logic changed.
  No phone/USB/SSD operation or phone-network state change, new backup/key, automated human review,
  source mutation, rule promotion, conversion or restore. Next: private source-
  bound relationship ledger and versioned normalization design, keeping v1 intact.

Final checks: all 290 local documentation links resolve and git diff checks pass.
The body-isolation test also exercises matching BLOB bodies; all 66 observer
cases pass after that assertion extension. Full-suite result remains 607 passed.


## 2026-10-20 — private source relationship-v1 ledger and independent verifier

- PR #31 merged main 9c7db58. 0.0.21 adds relationships create/verify, with fresh
  private bundles containing exact source, message star registry, per-quote typed
  reference/outcome records and at most two candidate witnesses. Existing archive
  v1/source IDs are retained; UUIDs match archive v1 for the identical source hash.
  Changed snapshots get different datasets. Candidates never become semantic or
  migration-approved targets automatically.
- Observer v1 now has a private record sink, deterministic required-reference
  ordering and bounded candidate ordering; all 66 existing aggregate regressions
  pass unchanged. No native ROWID assumption, body selection, identity collapsing
  or full raw quote projection. Unknown columns/bodies remain in exact source.
- Creation reconstructs records before completion; independent verification checks
  owned/private files, hash/size/signatures, engine schema, integrity/FKs, every
  metadata/message/quote/candidate row and complete report. Refreshed checksums
  cannot mask row changes. Unsupported quote layouts fail; missing star states
  remain unavailable. All failed/cancelled new directories and partials retained.
- 50 new generated tests pass; full suite 657 passes and dependencies are clean.
  Installed standard-wheel CLI/API creation and independent verification pass for
  121/127/128 sources: quote/candidate counts 0/0/1 and star-one 0/1/1. All original
  source hashes and all three 128-row archive files remain unchanged after verify.
- CLI native smoke and per-source bundle/replay/archive receipts stay private.
  No phone/USB/SSD/network state change, new backup/key, human review, source edit,
  archive rewrite, semantic/profile promotion, conversion or restore. Two iOS
  version assertions only changed. Next: versioned source-only normalization
  adapter consuming verified evidence with structural-only/unresolved outcomes.

Final documentation validation: git diff checks and all 297 local links pass.
Standard-wheel 0.0.21 command works across invocations; no dependency upgrades.

Published implementation 83d241f in PR #32 on feat/private-source-relationship-ledger.
No merge performed; handoff links the concrete reviewable implementation.


## 2026-10-20 — source-only normalized relationship adapter (0.0.22)

- Added `normalize-relationships create/verify`, explicit format/schema v1 with
  exact nested relationship-v1 input, conservative per-message dispositions/raw
  star payloads, reply evidence and capped candidate witnesses. Every message is
  retained; candidates remain structural-only/unresolved and supported count zero.
- Independent verification freezes inputs/output, replays relationship v1, checks
  exact schema/integrity/FKs, reconstructs every record/disposition and rechecks
  bindings/signatures. Source/ledger/archive formats and semantic profiles unchanged.
  Nested output refused; failures retain saved partials without a completion report.
- 715 tests pass (58 new), dependencies consistent, standard wheel installed.
  API create/independent replay and installed CLI create/verify pass on all three
  sources: 121/127/128 messages, 0/0/1 quote/candidate and 0/1/1 raw-star-one rows.
  Latest disposition counts remain 0 supported / 18 unsupported / 109 unresolved /
  1 sentinel candidate. Original sources/ledgers and independently reverified
  128-row archive remain byte-identical. Private receipts stay in local inventory.
- Early native attempts failed closed on a new copy's ctime/UF_TRACKED transition;
  later separate checks found unchanged content. Flag setter unconfirmed. Retained
  attempts/diagnostics led to scratch-input verification/consumption before saving
  copies; fresh checks pass without relaxing original guards, flag edits or retries.
- No phone/SSD/key/network/account/backup/conversion/restore operation. Next:
  read-only combined source preview joining archive v1 and adapter v1 by exact
  source/dataset, preserving exclusions without semantic/identity promotion.
  Primary iPhone, same-account, self identity, independent safety/recovery and
  conversion/restore gates remain open. See [format/evidence](NORMALIZED_RELATIONSHIPS.md).


## 2026-10-20 — GitHub continuation and restore-preflight review (0.0.29)

- Checked GitHub main directly: PRs #34–#40 merged, latest `2c2aa1c`; Actions
  39411518387 passes 814 tests and dependencies. Local baseline also passes 814.
  Claude already completed the source preview and later conversion/builder/
  restore stages. No duplicate source-preview implementation was published.
- Original local checkout/venv/private work folder became unavailable. Preserved
  the remaining new synthetic test file and obtained a separate fresh GitHub
  checkout/environment. No originals deleted or private data fetched from GitHub.
  The user was asked for the moved project's location; native continuation waits
  for the existing private data/backups. Their loss/deletion is not established.
- Three generated probes on unmodified 0.0.28 reproduced extra unrelated-domain
  acceptance, unknown encryption acceptance and future-dated safety acceptance.
  Scope was a report label plus store hash; actual extra manifest records were
  not rejected. No real device or transport was involved.
- Added actual manifest/disk allowlist validation and bounded streaming hashes
  for every candidate file. Confirmation compares full candidate bindings and
  the displayed summary, not just argv/store hash. Require explicit encryption
  off and normalize timestamps to UTC with a nonnegative safety age.
- 831 tests pass (17 new), dependency consistency passes. Generated cases also
  cover scope/file/link/sidecar mutations and changes during confirmation. No
  native revalidation, USB/SSD action, account change, new backup or restore.
  Safety/recovery, primary/account evidence and explicit device approval remain
  required. See [RESTORE](RESTORE.md); current resumption state is in HANDOFF.


## 2026-12-20 — public verification guide and privacy preparation

- Maintainer reports a successful official Move to iOS run after six-digit
  two-step preparation on Android without manual SMS OTP entry. Added explicit
  Step 2 and machine-readable/AI guidance. PIN/password, authenticator code,
  registration code and Apple's pairing code are not interchangeable. The exact
  registration mechanism was not independently established; no universal OTP
  waiver, authenticator support or Mac restore success is claimed.
- Reviewed current Apple/WhatsApp primary guidance; newer WhatsApp documentation
  includes an in-app cross-platform route. Preserved the October audit as history
  with a dated correction rather than presenting it as current support policy.
- Reviewed current tracked files, reachable blobs and commit email metadata.
  Removed a personal drive label and backup-age detail; generalized personal-use
  wording and replaced realistic device test identifiers with reserved synthetic
  IDs. Preserved licenses, public repository provenance and schema fingerprints.
- Added an offline current/history privacy check with value-free rule counts and
  current-file CI enforcement. Separate generated tests exercise detection and
  the fact that a clean new commit still leaves historical sensitive content.
  Old history contains non-noreply identities and device-like blobs; it is not
  cleared by this commit. Publication requires separate history/metadata review.
- Prepared a history-free sanitized source export for review. No visibility or
  existing-history rewrite, native data deletion, phone, account or restore step.
  Exact privacy findings/export paths remain private in the ignored inventory.


## 2026-12-20 — separate public source distribution

- Owner approved publishing the reviewed snapshot in a new public repository
  while leaving the original research repository private.
- Created a fresh root commit from the sanitized source; no old Git graph,
  branches, reviews, logs, private artifacts or native datasets were imported.
- Adapted public landing/handoff/privacy text and private provenance links for
  standalone readers. Reviewed Python code, fixtures, pins and workflow unchanged.
- Re-ran generated privacy/guidance checks and current plus history checks on
  this new repository before publication. No phone/backup/restore action.

## 2026-12-20 — public project history and test results

- Cross-checked GitHub repository activities against distinct reachable commits,
  pull requests and workflow runs. The October testing period accounts for 14
  push events, 113 commits and 42 merged PRs. Publication work added one push
  event and two commits in the private project. Branch creations are separate.
- [Project history](PROJECT_HISTORY.md) explains the initial refusal to insert
  any texts, the explicit three-row scratch experiment and the remaining
  primary-account and recovery requirements. Linked the public 848-test CI run.
- Public documentation only. No imported private history, raw activity records,
  native data access, account changes or device operations.
