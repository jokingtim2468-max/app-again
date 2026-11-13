"""Ed25519 signature check in pure Python (RFC 8032 section 6, the reference algorithm).

Used only to prove that a wallet address signed a one-time message in the wallet-link page, so
the app can store the PUBLIC address. Nothing here ever sees a private key: the page asks the
wallet to sign, and only the signature comes back. Standard library only (hashlib for SHA-512).
"""
from __future__ import annotations

import hashlib

B_BITS = 256
Q = 2 ** 255 - 19                                   # field prime
L = 2 ** 252 + 27742317777372353535851937790883648493  # group order

_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def _expmod(base: int, exp: int, mod: int) -> int:
    if exp == 0:
        return 1
    t = _expmod(base, exp // 2, mod) ** 2 % mod
    if exp & 1:
        t = (t * base) % mod
    return t


def _inv(x: int) -> int:
    return _expmod(x, Q - 2, Q)


D = -121665 * _inv(121666) % Q
SQRT_M1 = _expmod(2, (Q - 1) // 4, Q)


def _xrecover(y: int) -> int:
    xx = (y * y - 1) * _inv(D * y * y + 1)
    x = _expmod(xx, (Q + 3) // 8, Q)
    if (x * x - xx) % Q != 0:
        x = (x * SQRT_M1) % Q
    if x % 2 != 0:
        x = Q - x
    return x


_BY = 4 * _inv(5) % Q
BASE = [_xrecover(_BY) % Q, _BY % Q]


def _edwards(p: list[int], q: list[int]) -> list[int]:
    x1, y1 = p
    x2, y2 = q
    x3 = (x1 * y2 + x2 * y1) * _inv(1 + D * x1 * x2 * y1 * y2)
    y3 = (y1 * y2 + x1 * x2) * _inv(1 - D * x1 * x2 * y1 * y2)
    return [x3 % Q, y3 % Q]


def _scalarmult(p: list[int], e: int) -> list[int]:
    if e == 0:
        return [0, 1]
    q = _scalarmult(p, e // 2)
    q = _edwards(q, q)
    if e & 1:
        q = _edwards(q, p)
    return q


def _encodepoint(p: list[int]) -> bytes:
    x, y = p
    return (y | ((x & 1) << 255)).to_bytes(32, "little")


def _decodepoint(s: bytes) -> list[int]:
    raw = int.from_bytes(s, "little")
    y = raw & ((1 << 255) - 1)
    if y >= Q:
        raise ValueError("point is not canonical")
    x = _xrecover(y)
    if x & 1 != raw >> 255:
        x = Q - x
    p = [x, y]
    if (-x * x + y * y - 1 - D * x * x * y * y) % Q != 0:
        raise ValueError("point is not on the curve")
    return p


def verify(public_key: bytes, message: bytes, signature: bytes) -> bool:
    """True only if signature is a valid Ed25519 signature of message under public_key."""
    if len(signature) != 64 or len(public_key) != 32:
        return False
    try:
        r_point = _decodepoint(signature[:32])
        a_point = _decodepoint(public_key)
    except ValueError:
        return False
    s = int.from_bytes(signature[32:], "little")
    if s >= L:
        return False
    h = int.from_bytes(hashlib.sha512(_encodepoint(r_point) + public_key + message).digest(), "little")
    left = _scalarmult(BASE, s)
    right = _edwards(r_point, _scalarmult(a_point, h))
    return left == right


def b58decode(text: str) -> bytes:
    """Base58 (Bitcoin/Solana alphabet) to bytes. Raises ValueError on a bad character."""
    num = 0
    for ch in text:
        idx = _B58.find(ch)
        if idx < 0:
            raise ValueError("not base58")
        num = num * 58 + idx
    body = num.to_bytes((num.bit_length() + 7) // 8, "big") if num else b""
    pad = len(text) - len(text.lstrip("1"))
    return b"\x00" * pad + body


def b58encode(data: bytes) -> str:
    num = int.from_bytes(data, "big")
    out = ""
    while num:
        num, rem = divmod(num, 58)
        out = _B58[rem] + out
    pad = len(data) - len(data.lstrip(b"\x00"))
    return "1" * pad + out
