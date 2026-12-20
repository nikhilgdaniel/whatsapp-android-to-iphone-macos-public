"""Independent test-side encoder for encrypted iOS backups.

Deliberately not shared with the product code: AES key wrap is a hand-written RFC 3394 implementation
(checked against the RFC's own test vector), and AES itself comes from PyCryptodome rather than the
`cryptography` package the reader uses.
"""
from __future__ import annotations

import hashlib
import os

from Cryptodome.Cipher import AES

IV_3394 = bytes.fromhex("A6A6A6A6A6A6A6A6")


def rfc3394_wrap(kek: bytes, key: bytes) -> bytes:
    ecb = AES.new(kek, AES.MODE_ECB)
    n = len(key) // 8
    a, r = IV_3394, [key[i * 8:(i + 1) * 8] for i in range(n)]
    for j in range(6):
        for i in range(n):
            b = ecb.encrypt(a + r[i])
            t = (n * j + i + 1).to_bytes(8, "big")
            a = bytes(x ^ y for x, y in zip(b[:8], t))
            r[i] = b[8:]
    return a + b"".join(r)


def cbc_encrypt(key: bytes, data: bytes, *, pad: bool) -> bytes:
    if pad:
        n = 16 - len(data) % 16
        data += bytes([n]) * n
    return AES.new(key, AES.MODE_CBC, iv=bytes(16)).encrypt(data)


def tlv(tag: bytes, value) -> bytes:
    if isinstance(value, int):
        value = value.to_bytes(4, "big")
    return tag + len(value).to_bytes(4, "big") + value


class Keys:
    """A backup keybag with known password, small iteration counts and classes 1..11."""

    def __init__(self, password: bytes, *, dpic: int = 10, iterations: int = 10):
        self.salt, self.dp_salt = os.urandom(20), os.urandom(20)
        self.dpic, self.iterations = dpic, iterations
        first = hashlib.pbkdf2_hmac("sha256", password, self.dp_salt, dpic, 32)
        self.password_key = hashlib.pbkdf2_hmac("sha1", first, self.salt, iterations, 32)
        self.class_keys = {n: os.urandom(32) for n in range(1, 12)}

    def keybag(self) -> bytes:
        out = b"".join([tlv(b"VERS", 4), tlv(b"TYPE", 1), tlv(b"UUID", os.urandom(16)), tlv(b"HMCK", os.urandom(40)),
                        tlv(b"WRAP", 0), tlv(b"SALT", self.salt), tlv(b"ITER", self.iterations),
                        tlv(b"DPWT", 1), tlv(b"DPIC", self.dpic), tlv(b"DPSL", self.dp_salt)])
        for number, key in self.class_keys.items():
            out += b"".join([tlv(b"UUID", os.urandom(16)), tlv(b"CLAS", number), tlv(b"WRAP", 3),
                             tlv(b"KTYP", 0), tlv(b"WPKY", rfc3394_wrap(self.password_key, key))])
        return out

    def wrapped(self, protection: int, key: bytes) -> bytes:
        return protection.to_bytes(4, "little") + rfc3394_wrap(self.class_keys[protection], key)
