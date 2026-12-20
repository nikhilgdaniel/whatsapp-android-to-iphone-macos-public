# macOS environment and setup

Checked 2026-10-17. Apple Silicon Mac, macOS 15.7.9, Python 3.14.4. Host setup for the Python research CLI is complete. Full Xcode and IPA tooling are deferred. Phase 0 initially detected no phones; the later authorized test-phone check detected Android 16 and WhatsApp 2.26.40.76. This is not a migration-ready environment certification.

## Installed/available dependencies

| Tool | Version observed | Role |
| --- | --- | --- |
| Homebrew | 6.0.22 | Host package manager |
| Android platform tools | 37.0.1; ADB protocol 1.0.41 | Metadata discovery and later USB copy |
| libimobiledevice | 1.4.0 (Homebrew revision 2) | idevice_id/info/pair/backup2 inspection/reference tools |
| ideviceinstaller | 1.2.0 (Homebrew revision 1) | Installed for independent app-version inspection; doctor uses Python lookup |
| Python | 3.14.4 | Isolated `.venv`; project minimum 3.11 |
| wa-crypt-tools | 0.1.0 from PyPI | Import-tested crypto research dependency; actual test-phone crypt15 header/decryption validated by our authenticated adapter; other formats/builds unvalidated |
| pymobiledevice3 | 11.33.1 from PyPI | Read-only trusted-session lookup; proposed later transport |
| SQLite CLI | Apple 3.43.2 on PATH | Metadata tools; Homebrew SQLite 3.53.4 is also installed |
| SQLite Python module | Recorded by doctor | Use the actual Python SQLite version for parser profiles |
| pytest | 9.1.1 | Isolated tests |
| Xcode | Full app absent; Command Line Tools selected | Needed for watoi/Core Data comparison, not next Android extraction |
| ipatool | Not installed | Optional matching-IPA investigation; no Apple credentials requested |

Homebrew installed libplist, libimobiledevice-glue, libtasn1, libtatsu, libusbmuxd and OpenSSL 4 dependencies, and upgraded ca-certificates/xz as part of resolving packages. The Python environment also contains pyiosbackup 0.2.4, cryptography 50.0.2, javaobj-py3 0.6.1, pycryptodomex 3.24.1 and protobuf 5.27.5, plus transitive pymobiledevice3 dependencies. See [the exact installed-version snapshot](../requirements-macos-arm64-py314.lock) for all pins. It is a version snapshot, not a hash-verified supply-chain lock, and targets this Mac/Python combination.

The audited wa-crypt-tools Git checkout declares 0.2.0 and newer protobuf requirements than PyPI 0.1.0. Do not silently install its HEAD over the stable environment; test an exact commit in a separate venv against the actual-format fixture if stable decryption fails. No upstream crypto command has handled user data here.

## Use the existing environment

From `whatsapp-migrator`:

```sh
source .venv/bin/activate
wamigrate doctor
wamigrate doctor --offline --no-report
wamigrate doctor --json
```

Doctor saves `migration-report.json` by default with mode 0600, redacted UDID/serial and no message bodies. It can replace its own prior report, but refuses symlinks or unrelated existing files. `--report other.json` selects a local destination; `--no-report` skips writing. Use `--include-device-identifiers` only for a private report where serial/UDID are needed. Do not share it or check it into Git. Unknown hardware versions stay unknown.

When more than one device is attached, select explicitly using `--android-serial` and `--iphone-udid`; the doctor does not choose the newest or first ready phone. Obtain identifiers yourself with trusted local device tools. Keep command-line identifiers out of public transcripts. There is no key/password/OTP argument.

The default free-space check is 5 GiB for research. Supply `--workspace /path/to/existing/directory --required-free-gib 120` only after measuring a real budget. Roughly 17 GiB is currently free; that is not enough evidence to authorize full-device snapshots. Use a suitably sized encrypted local external volume if needed.

## Recreate the host setup

Review then run:

```sh
zsh scripts/setup-macos.sh
```

The script installs missing Homebrew ADB/iPhone tools, creates `.venv`, installs pinned versions on arm64/Python 3.14 (or declared extras on other supported Python versions), installs this local package, checks dependencies and runs host-only doctor. It performs no phone operation. The original session's Homebrew run performed its normal cache cleanup; the repeatable setup disables automatic cleanup/update to limit unrelated host changes.

Use a regular package installation for the CLI. On this Mac, Python was observed skipping the editable installation's `.pth` file because it had a hidden file flag, which caused `ModuleNotFoundError: wamigrate`. A regular installation avoids that startup dependency. After editing source, reinstall with `.venv/bin/python -m pip install --no-index --no-build-isolation --no-deps .` before running the installed CLI. Tests continue to read source directly.

Homebrew itself, Xcode and account-dependent IPA downloads are not silently installed. If Xcode becomes necessary, free sufficient disk space, install the full app through Apple's normal user-managed flow, complete license/first-launch setup and select its developer directory. Do not accept licenses or enter Apple credentials on the user's behalf. Xcode must also support the chosen Mac/SDK; it is not required just to use USB MobileBackup2 metadata services.

Modern backup services are reached through normal trust/lockdown USB access. Do not enable Developer Mode, a remote tunnel or jailbreak as a routine prerequisite. Doctor starts no MobileBackup2 service. macOS usbmuxd is provided by the OS; installing a competing daemon is not a setup step.

## Remaining prerequisites

The test Android is now authorized over USB. No iPhone was detected. The offline exported-key crypt15 proof of concept, inspection and private archive have passed on the test Android. A Google upload remains queued; keep the phone offline. Self identity and broader source interpretation remain unresolved. Establish iPhone trust through Finder manually only when a later milestone requires it. Doctor will inspect existing trust without initiating pairing. Leave Find My, account registration and backup encryption unchanged in Phase 0.

The existing protected local source is available for the next versioned interpretation milestone; do not request another key or backup unnecessarily. See [HANDOFF](HANDOFF.md), including the ignored local artifact inventory. Xcode/IPA and iPhone database experiments come later. No iPhone restore is authorized or implemented.
