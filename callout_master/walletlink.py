"""Link a Phantom or Jupiter wallet to the app without a website or a private key.

The /connect page (served on 127.0.0.1 only) asks the wallet the user picked (Phantom or Jupiter,
both browser extensions) to sign one harmless message that carries a one-time nonce from this
module. The server checks the Ed25519 signature against the address and then stores ONLY the
public address and the wallet kind. Only one wallet is linked at a time: linking another one
replaces it. A nonce works once, expires after five minutes, and only ever comes from the local page.
"""
from __future__ import annotations

import secrets
import threading
import time

from . import ed25519

NONCE_SECONDS = 300
MAX_PENDING = 20
MESSAGE = "Callout Master wallet link: {nonce}"
KINDS = ("phantom", "jupiter")
DEFAULT_KIND = "phantom"   # a link saved before the kind existed is a Phantom link


def kind_of(stored: str | None) -> str:
    """The kind of the linked wallet. A missing or unknown stored kind reads as Phantom."""
    return stored if stored in KINDS else DEFAULT_KIND


def check_kind(kind: object) -> str:
    """The kind the page sent, or ValueError. Checked before a nonce is spent."""
    if kind not in KINDS:
        raise ValueError("unknown wallet kind - choose Phantom or Jupiter")
    return str(kind)


def is_local(client_ip: str) -> bool:
    """The link page and its endpoints answer only to this computer."""
    return client_ip == "127.0.0.1"


class NonceStore:
    def __init__(self) -> None:
        self._pending: dict[str, float] = {}   # nonce -> expires at
        self._lock = threading.Lock()

    def issue(self, now: float | None = None) -> str:
        now = time.time() if now is None else now
        nonce = secrets.token_urlsafe(16)
        with self._lock:
            self._pending = {n: t for n, t in self._pending.items() if t > now}
            while len(self._pending) >= MAX_PENDING:          # drop the oldest; the page asks again
                self._pending.pop(min(self._pending, key=self._pending.get))
            self._pending[nonce] = now + NONCE_SECONDS
        return nonce

    def consume(self, nonce: str, now: float | None = None) -> bool:
        """True once per issued nonce, and only before it expires. Always removes it."""
        now = time.time() if now is None else now
        with self._lock:
            expires = self._pending.pop(str(nonce), None)
        return expires is not None and now <= expires


def message_for(nonce: str) -> bytes:
    return MESSAGE.format(nonce=nonce).encode("utf-8")


def verify_link(address: str, signature_b58: str, nonce: str, store: NonceStore,
                now: float | None = None) -> str:
    """Returns the canonical public address when the signature is genuine. Raises ValueError."""
    try:
        key = ed25519.b58decode(str(address).strip())
        sig = ed25519.b58decode(str(signature_b58).strip())
    except ValueError:
        raise ValueError("that is not a wallet address")
    if len(key) != 32 or len(sig) != 64:
        raise ValueError("that is not a wallet address")
    if not store.consume(str(nonce), now):
        raise ValueError("this link expired or was already used - press Connect again")
    if not ed25519.verify(key, message_for(str(nonce)), sig):
        raise ValueError("the wallet's signature did not match - nothing was linked")
    return ed25519.b58encode(key)


def add_address(wallets: list[str], address: str) -> list[str]:
    """The wallet list with address added once (order kept)."""
    out = list(wallets)
    if address not in out:
        out.append(address)
    return out


def remove_address(wallets: list[str], address: str) -> list[str]:
    return [w for w in wallets if w.split(":")[-1] != address and w != address]


def only_linked(address: str) -> list[str]:
    """One linked wallet at a time: linking replaces whatever was linked before."""
    return [address]
