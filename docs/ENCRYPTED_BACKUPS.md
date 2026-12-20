# Encrypted iPhone backups (0.0.25)

`wamigrate backup inspect` can now read **encrypted** local iPhone backups (Finder's "Encrypt local backup"), read-only. Without the password it still reports metadata only, with the blocker `encrypted_backup_password_not_provided`.

```sh
wamigrate backup inspect BACKUP_DIR --password-prompt          # hidden local prompt
wamigrate backup inspect BACKUP_DIR --password-file PATH        # owned 0600 file, no hard links
```

The password is the **iPhone backup password** you set in Finder. It is not your Apple Account password and not the WhatsApp key. It is never echoed, logged, saved or put in a report, and there is no command-line password argument.

## Format implemented

This follows the iOS 10.2+ format documented by public backup research (iphone-dataprotection, iphone_backup_decrypt).

| Step | What happens |
| --- | --- |
| Keybag | `Manifest.plist` `BackupKeyBag`, parsed as a bounded TLV structure (4-byte tag, 4-byte big-endian length): attributes first, then one class key per `UUID` with CLAS/WRAP/KTYP/WPKY. Duplicate classes or attributes, truncation and oversize input are refused |
| Password key | `PBKDF2-SHA1(PBKDF2-SHA256(password, DPSL, DPIC), SALT, ITER)`, 32 bytes. Both iteration counts are bounded (≤ 50,000,000) before any work starts. Older keybags without DPSL/DPIC are refused as unsupported |
| Class keys | Each passcode-wrapped class key is unwrapped with RFC 3394 AES key unwrap. **A wrong password fails the unwrap integrity check, so nothing is decrypted and no report is written** |
| Manifest.db | `ManifestKey` = 4-byte little-endian class + wrapped key, then AES-256-CBC with a zero IV. The plaintext must start with the SQLite header. It is written only into a private 0600 temporary file, read through the normal frozen-snapshot inspector, and deleted afterwards |
| Files | Each MBFile's `EncryptionKey` (NS.data = 4-byte class + wrapped key) must agree with its `ProtectionClass`. Payloads are AES-256-CBC, zero IV, PKCS7, so the expected on-disk length is the recorded size rounded up to the next full block |

Only the files the reader actually needs are decrypted, in memory: WhatsApp's shared preferences (to find the active account, after fully verifying padding and size) and the first block of each `ChatStorage.sqlite` (to check the SQLite header). Nothing decrypted is written into the backup or the project.

New blockers for encrypted backups: `encryption_key_missing`, `encryption_key_class_mismatch` and `protection_class_key_unavailable`. The report adds an `encryption` block: keybag version and type, number of class keys and how many were unlocked, the manifest's protection class, the derivation method and iteration counts. Keys and passwords are never included (`password_or_keys_included: false`).

## Also fixed (both encrypted and unencrypted)

If WhatsApp's preferences file exists but **cannot be read**, the reader now selects **no** chat database (`preferences_unreadable`). Before, it fell back to "single candidate" while also raising a blocker. Unreadable preferences may name another account, so guessing is unsafe.

## Tests and limits

15 cases in `tests/test_encrypted_backup.py` use real generated encrypted backups. To avoid testing the code against itself, the test-side encoder (`tests/ios_crypto_fixture.py`) is independent of the product code:
- RFC 3394 key wrap is hand-written and checked against the RFC's own test vector;
- AES comes from PyCryptodome, while the reader uses the `cryptography` package.

They cover:
- decryption matching the unencrypted twin (same WhatsApp discovery and manifest counts)
- a wrong password
- no password
- padded-length checks
- a corrupted store header and corrupted preferences padding
- ManifestKey and keybag tampering
- Manifest.db corruption
- key-class disagreement
- keybag parser bounds, the iteration bound, payload round trips at 0/1/15/16/17/4096 bytes, and unwrap edge cases
- password-file permissions and the terminal requirement
- the CLI without leaks

Deliberately breaking the padding, class-agreement, magic-check, iteration-bound and unreadable-preference rules each fails the suite.

**No real encrypted backup has been read yet.** The user's capture is unencrypted. The format comes from public research and matches it in generated tests, but native L2 evidence for B04 still needs an encrypted backup from a real device.
