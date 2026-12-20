# Plan: fresh iPhone backup on the external SSD

Updated 2026-10-18. The user explicitly authorized a fresh full USB backup to the external SSD and confirmed DND, Mac power and stable connections. **Do not delete anything.** The non-disposable reference iPhone is a linked WhatsApp device and must never be an experimental restore target.

## Current evidence

- The user reports deleting the old interrupted backup themselves. We did not delete it. Earlier macOS folder-access failures are resolved after their app-access change; SSD reads and new-folder creation work.
- SSD: external case-sensitive Journaled HFS+, about 1,557 GiB free. The phone reports about 46.8 GiB used; host internal free space about 22.1 GiB. Ownership enforcement on the volume is disabled, so Unix mode bits alone are not immutable backup protection.
- Existing USB trust validated without autopair: iPhone18,1 / iOS 26.6.2 / regular WhatsApp 26.40.77 build 1088046803. Preserve companion registration and exact app build.
- Current backup encryption could not be established from the read-only flag; unknown is not false. Capture preserves device-controlled encryption. The current reader rejects encrypted backups.
- First fresh capture stopped after 27 seconds with a generic device-link exception. Only initial Info/Status metadata and an empty Manifest.plist existed; no Manifest.db. Its deletion guard did not trigger. Second fresh capture with safe diagnostics stopped after 28 seconds with device error 208, fixed hint `device_locked`; retained intact. The initial status plist said finished despite failure: it is not completion evidence.
- The user then unlocked the phone; the third attempt reached 99.999% but stopped at 6,573 seconds when the no-overwrite move guard triggered. It is no longer running. All output is retained. Read-only investigation found staged manifests and root payloads, all referenced files present, and unresolved SQLite Size discrepancies. See [INTERRUPTED_CAPTURE](INTERRUPTED_CAPTURE.md) for evidence and the next gate; do not rerun this helper unchanged.

## Guarded research helper

`scripts/start_fresh_iphone_backup.py` uses installed pymobiledevice3 11.33.1 with existing USB trust only. It creates an exclusive new parent plus `data/`, uses full backup, disables filtering/unpacking/manifest patching, preserves encryption, and keeps a single-worker lock. Launch under `caffeinate -ims` using the virtual environment interpreter, without resolving its symlink to the system Python.

Private preflight/launch files bind the intended device; no device identifier or password is passed in command arguments. Raw warnings and device descriptions are suppressed. Events contain only fixed stages, numeric progress/error codes and fixed error hints. Each attempt retains an append-only event journal and exclusive final result. All remain private and ignored. Device error classification uses fixed hints and does not echo its description.

The original strict guard refused deletion and all overwriting moves/copies. Version 0.0.10 replaces its host move/copy/remove handlers with the [preservation adapter](FINALIZATION.md): previous objects are relocated into retention before exact publication; no unlink or recursive deletion. Unexpected filter cleanup is still refused. Upstream path resolution confines protocol paths to the newly allocated data tree. No existing SSD attempt is reused. The new adapter journals validated protocol operations before acknowledgement and stops on errors. It cannot reopen an existing attempt or mutate the stopped capture. Missing-path deletion acknowledgements are no-ops.

A heartbeat means only that the worker remains active. `transport_completed_requires_verification` is not independent backup verification and never sets restore readiness. Keep all incomplete attempts; there is no automatic cleanup or restore. The helper is not yet a public `wamigrate backup` capture command or a complete backup manager.

Synthetic validation: 283 full-suite tests pass, including 42 filesystem-operation, seven scripted-protocol and six new budget cases for fresh allocation, neighboring-file retention, deletion refusal (file/directory/symlink), absent-path no-op, move/copy overwrite refusal, unexpected cleanup refusal, exclusive report writes and private error diagnostics. Future failures retain warning counts and a private blocked-move mapping; the failed native attempt did not retain that mapping. These do not establish native backup completeness or recovery.

## Recommended sequence

### 1. Attach only the SSD and identify the existing attempt

Keep the iPhone disconnected while preparing the destination. Inspect the SSD mount, filesystem, free space, ownership and the candidate backup's small metadata files read-only. Avoid exposing phone identifiers from backup directory names. Confirm that no previous backup worker is still writing before any destination changes.

Identify the backup format and the prior capture method if available. Do not repeatedly recurse through every payload or dump raw logs to diagnose progress. Never read process arguments that could contain a password into tool output.

### 2. Preserve the partial copy and choose a new empty destination

Leave the interrupted backup intact. Prefer a separate new parent folder on the same SSD, for example:

```text
<SSD>/WhatsAppMigrator/iPhoneBackups/
    <existing-interrupted-attempt>/  # retain untouched; incomplete
    attempt-<date-time>/             # new, empty destination
```

These are layout examples, not detected paths or permission to rename existing folders. Confirm the actual destination before writing. Do not delete the partial copy, reuse its per-device folder, merge its contents into the new attempt, or reformat the SSD. A same-volume rename to label it incomplete is optional later; preserving it in place needs no rename or bulk copy.

Confirm space for the retained partial data, a new full backup and operational headroom. Use the phone's used storage as an initial sizing input, not an exact backup-size promise. Check internal temporary-space needs as well as SSD capacity. A new folder avoids incremental state reuse; it does not guarantee a shorter backup.

### 3. Preserve encryption and the phone's account state

Read the actual backup-encryption setting once the phone is connected. Keep existing encryption. Do not disable it, reset its password, re-register WhatsApp or change iCloud settings to accommodate our reader.

For an everyday-phone safety backup, encrypted capture is preferable because it can retain additional sensitive categories such as Health data and saved passwords. Any enablement/password entry is manual, with the user's password kept outside chat, argv, environment and logs. Apple notes that enabling encryption can immediately start a backup and replace prior backups, so prepare and isolate the intended destination before any such setting change. [Apple encrypted-backup guidance](https://support.apple.com/en-us/108353).

If the backup is encrypted, preserve it and implement/validate the encrypted reader separately before chat-store inspection. This is a software compatibility task, not a reason to weaken the backup.

### 4. Run one full capture in a quiet window

After the SSD destination and storage plan are reviewed, reconnect the iPhone with a stable USB data connection, power the Mac and avoid moving/disconnecting the cables. The user enables Do Not Disturb as planned. Do not assume Focus prevents every interruption or disable calling/account services automatically. Prevent host sleep for the backup's duration and retain ordinary device security.

Use exactly one capture worker, with full backup explicitly selected and the new destination. Keep the existing encryption setting, select the intended phone explicitly and capture sanitized progress/completion evidence. No restore, filtering, manifest pruning, automatic unpacking, debug secret logging or cloud fallback.

Installed-tool implementation evidence:

- `idevicebackup2 --help` documents `backup --full DIRECTORY`.
- pymobiledevice3 11.33.1 `Mobilebackup2Service.backup(full=True, backup_directory=...)` creates its per-device subdirectory under the supplied parent. Filtering, manifest patching and unpacking are separate options and must remain off.

Choose the exact invocation after checking the real device/destination/tool. A full attempt on the everyday phone needs its own concrete capture plan; this document is not a runnable command or restore authorization. Apple's normal Finder backup procedure is documented [here](https://support.apple.com/en-us/108796); its backup-location/management guidance is [here](https://support.apple.com/en-us/108809). Direct-to-SSD command-line capture is a separate tool path, not a native Finder folder-picker feature.

### 5. Treat interruptions as incomplete, then verify completion

If a call, cable event or service error stops capture, retain its output as another incomplete attempt. Stop and diagnose the failure stage before repeatedly restarting; a long run is not by itself evidence of a hang. Do not run parallel retry workers or automatically reuse an old folder.

Require the capture transport's clean completion evidence AND independent metadata/manifest/payload checks. A status plist alone is not sufficient: installed pymobiledevice3 11.33.1's `backup` method writes an initial `SnapshotState: finished` before entering the transfer loop. That observed implementation detail makes it especially unsafe to classify the interrupted copy as complete from that flag.

For an unencrypted completed copy, run the hardened read-only reader and retain its aggregate report. For an encrypted copy, validate password/keybag/manifest/payload handling with the encrypted codec before claiming independent verification. Check source/target binding and completion, not just folder existence, payload counts or command exit 0. This is backup verification, not proof of migration or rollback.

### 6. Protect the completed original and continue read-only schema research

Create an independent checksum catalog, verify it, protect the completed backup from accidental writes and retain an independently protected local copy when capacity permits. Do not label rollback proven without its separate disposable-device drill. Never use the everyday phone for that drill.

Only then inspect the actual active WhatsApp store, companion-mode layout and LID sessions on an independent working copy. Preserve committed WAL state. No original backup or real WhatsApp database is modified.

## Immediate next action

The new preservation-adapter capture finished successfully; no backup worker is running. Initial read-only inspection completed, but it is not yet a verified safety copy. Follow [NATIVE_CAPTURE](NATIVE_CAPTURE.md) for Size/digest policy, checksum catalog, IsFullBackup-flag meaning and active-account selection. Do not restart, mutate, delete or manually promote any attempt. No restore is authorized.
