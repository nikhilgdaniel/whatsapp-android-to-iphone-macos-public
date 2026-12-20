# Preservation-aware backup finalization

Updated 2026-10-18 (Asia/Kolkata). Implemented in 0.0.10 after the [interrupted-capture investigation](INTERRUPTED_CAPTURE.md). PR #12 is merged at `15b812f`; current work is `fix/preserving-backup-finalization`. This implements host protocol operations, not a repair or completion of the stopped backup.

## Behavior and scope

The strict 0.0.9 guard stopped whenever a move destination existed. `CaptureOperations` now supports the protocol's move/copy/remove semantics while retaining replaced or removed objects outside the protocol tree. It has one entry point: exclusive allocation of a **new** attempt. Existing directories are refused; there is no reopen, resume, cleanup, old-backup promotion, restore or journal-replay API. The stopped native capture is unchanged.

```text
new-attempt/
  data/                      # Only this subtree is visible to DeviceLink
    <private-device-id>/
  retained/
    00000001/
      previous-00000000       # Original object retained before replacement/removal
      incoming               # A partial copy can remain here after interruption
  journal/
    operations.private.jsonl # Private paths, ordered intents and host outcomes
  capture-plan.json
  capture-events.jsonl       # Fixed aggregate stages only
  capture-result.json
```

Retention and journals are sensitive local backup data, not disposable logs. No existing object is unlinked or recursively removed by this adapter. A protocol removal relocates the object into retention. A replacement first retains the previous destination, then publishes the new object at the exact requested path. Directories are replaced as objects rather than accidentally nested by `shutil.move`. Ordered move chains are applied in message order.

Copies are constructed at an exclusive private staging path before the previous target is retained. A failed copy leaves the source, original target and partial staging file intact. Partial operations are never rolled back automatically. Any host-operation failure poisons the session and prevents further data operations. An exclusive, unique retention name and kernel no-replace rename prevent a new destination from being silently clobbered.

## Boundaries and durability

- In-memory session exists only after this process creates a new attempt. Root/data/retention/journal identities and journal metadata are checked; a replaced directory or changed journal stops the session.
- Protocol paths must be canonical relative paths beneath the privately bound device directory. Absolute/traversal paths, root removal, different-device paths and ancestor/descendant conflicts are refused. Exact repeated paths remain allowed for ordered move chains.
- Directory descriptors anchor traversal; components and descendants are opened without following symlinks. Hardlinked regular files, special files, foreign ownership and filesystem crossings are refused. Tree visits and copies have entry/time limits.
- The host records and fsyncs operation/retention/publication intents, synchronizes affected files/directories, then records host completion before sending a protocol success response. Failed host work sends no success acknowledgement. Journal or filesystem failures retain outputs and stop the session.
- macOS uses `renameatx_np` with the SDK's `RENAME_EXCL` flag; Linux has a `renameat2(RENAME_NOREPLACE)` implementation where available. Unsupported kernels/filesystems fail; there is no overwrite-rename fallback. Only the current macOS host and connected HFS+ SSD have been exercised here.
- Private journals include device paths and remain local. Aggregate events/results contain counts, fixed reasons and numeric errno only. No raw journal, backup, device identity or warning body belongs in GitHub.

The SDK constant/function were checked in the installed Command Line Tools `sys/stdio.h`; generated tests exercise the actual kernel operation. No full Xcode/IPA or new dependency is required for this change.

These protections assume one capture process owns its new workspace; they are not an isolation boundary against arbitrary malicious code running as the same Mac user. Host retention covers the overridden **move/copy/remove handlers**. The pinned library still writes the incoming upload stream and initial metadata; this is not a journal of every overwritten stream chunk or every historical Status.plist version. Existing SSD attempts stay protected by exclusive fresh allocation. Encrypted-volume and full safety-copy requirements remain separate.

## Capture integration

The research helper now creates `CaptureOperations` and supplies `PreservingDeviceLink` only during its scoped pymobiledevice3 backup call. Existing trust is required; the trusted client identifier must match the private preflight device. Full backup remains enabled; filtering, manifest patching and automatic unpacking remain disabled. Encryption/account settings remain unchanged. The original strict guard remains a regression control and supplies sanitized peer-error handling and filter-cleanup refusal.

A successful host journal is **not** a successful phone handshake. A later device error, lost connection or journal-close failure keeps the result incomplete/unverified. No code writes a fake `SnapshotState=finished`. Only the actual transport can produce its completion result, and even that result keeps conversion/restore readiness false pending independent verification.

The old used-space estimate was too low. Launch budgeting now uses twice the greatest of reported data capacity, used bytes and optional previously observed payload length, plus 10 GiB headroom. Missing/nonfinite capacity evidence is refused. This is a conservative start check, not a guaranteed maximum or a retention-growth reservation; runtime disk errors still stop with partial files retained.

## Executed validation

Full suite: **283 passed**; dependency consistency and whitespace checks pass. Version 0.0.10 was installed locally and its CLI version checked. New cases: 42 filesystem-operation tests, seven scripted protocol tests and six storage-budget tests (55 additions over 228).

Generated cases cover manifest placeholders, file/directory replacement including nonempty targets, empty directories, ordered chains/swaps, exact copy layout, independent copy inodes, retained protocol removals, absent/empty requests, traversal/links/hardlinks/special files, changed bindings/journals, closed sessions, tree budgets, source changes during copy, disk-full and journal failures before/after retention, races at publication and failure after preservation. Protocol tests require durable host completion before acknowledgement and verify that a device error or connection loss after host work is still failure.

A separate **generated-data canary on the actual external case-sensitive HFS+ SSD** passed three host operations and retained three prior objects. It confirmed exact directory replacement, manifest-placeholder retention, copying, retained removal and the kernel's refusal to replace an existing destination. Its files/result/journal are retained in their own newly allocated test folder; its private path is in the ignored local inventory. No real backup was opened or modified and no phone service was contacted by that canary.

This is host-filesystem and simulated-protocol evidence. Subsequent native validation **completed** from engine `f627f17`: 7,843 seconds, zero warnings, 1,055 journaled host operations and two retained objects. Independent initial inspection found finished metadata and all 134,421 referenced files present. Size/active-account/full-safety verification remains open; see [NATIVE_CAPTURE](NATIVE_CAPTURE.md). No recovery or migration is claimed.

## Native validation completed; next verification work

The worker has ended successfully and initial inspection is complete. Do not launch a parallel retry or alter the original. Follow [NATIVE_CAPTURE](NATIVE_CAPTURE.md) for checksum, Size-policy, full-flag and active-account questions.

A new native capture can establish transport/finalization behavior; it does not waive the 421 SQLite Size discrepancies or active-account ambiguity found in the old attempt. These remain verification-policy work. Preserve payload bytes, validate recorded digests/SQLite coherence with an evidenced policy, create and independently verify a full checksum catalog, and protect the safety copy before any migration work. Do not edit Size fields or pad/truncate payloads to make checks pass.
