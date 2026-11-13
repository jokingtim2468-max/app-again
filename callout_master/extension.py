"""Chrome extension support (the extension/ folder): pairing, the feed of coins that need action,
alert sounds, and the zip the app hands out for loading the extension.

The extension only reads this feed and shows alerts. It never trades, signs or touches keys.

Feed rules
- BUY: a call that is still open, is not a wallet-bought (MY BAG) coin, and that you have not taken.
- SELL: a call the bot closed (take profit, trail, stop, dev sold, time up, sellers) for a coin you
  took, shown for SELL_WINDOW_S after the close. It disappears when a watched wallet no longer holds
  the coin (after it was seen held), or when you press "I already sold".
- "I didn't take this trade" hides a coin for calls made before that press; a later call shows again.
- wallet_gain_usd is the dollar profit on that coin from your trades (journal rows), never the
  coin's percentage move. It is null for coins you did not take.
"""
from __future__ import annotations

import base64
import binascii
import io
import json
import secrets
import sqlite3
import sys
import threading
import time
import zipfile
from pathlib import Path

SOUND_SLOTS = ("buy", "sell", "vip")
SOUND_MAX_BYTES = 1_000_000
SOUND_KINDS = {"mp3": "audio/mpeg", "wav": "audio/wav", "ogg": "audio/ogg"}
SELL_STATUSES = ("tp", "trail", "sl", "dev", "expired", "safety", "sellers")
SELL_WINDOW_S = 24 * 3600
LIVE_S = 30          # the extension counts as running when it polled the feed this recently
OPEN_TTL_S = 60      # an "open on Axiom" request the extension never picked up is dropped after this
SHIP_SKIP_DIRS = ("tests", "__pycache__", "node_modules")
SHIP_SKIP_FILES = ("package.json",)
ZIP_ROOT = "callout-master-extension"

SCHEMA = """
CREATE TABLE IF NOT EXISTS ext_marks (
    mint TEXT, kind TEXT,        -- dismissed (not taken) | sold (you sold it) | held (seen in a watched wallet)
    t REAL,
    PRIMARY KEY (mint, kind)
);
"""


# ---- pairing ----
def pairing_token(data_dir: Path, reset: bool = False) -> str:
    """The code the extension options page needs once. Kept in data_dir/extension.json across restarts."""
    path = Path(data_dir) / "extension.json"
    if not reset:
        try:
            token = json.loads(path.read_text(encoding="utf-8")).get("token")
            if isinstance(token, str) and len(token) >= 20:
                return token
        except (OSError, ValueError, AttributeError):
            pass
    token = secrets.token_urlsafe(18)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"token": token}), encoding="utf-8")
    return token


class ExtStore:
    """Dismissed / sold / held marks per coin, kept in the app's callouts.db. Also the queue of
    "open on Axiom" requests the extension picks up from the feed (kept in memory: they are short-lived)."""

    def __init__(self, path: Path | str):
        self.db = sqlite3.connect(str(path), check_same_thread=False, timeout=10)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        self.opens: list[dict] = []
        with self.lock:
            self.db.executescript(SCHEMA)

    def queue_open(self, mint: str, url: str, now: float | None = None) -> str:
        """Asks the extension to open (or reuse) the Axiom tab for this coin on its next feed poll."""
        item = {"id": secrets.token_hex(6), "mint": mint, "url": url, "t": now or time.time()}
        with self.lock:
            self.opens.append(item)
        return item["id"]

    def pending_opens(self, now: float | None = None) -> list[dict]:
        """Open requests not yet acknowledged. The feed returns them until the extension acks them."""
        cutoff = (now or time.time()) - OPEN_TTL_S
        with self.lock:
            self.opens = [o for o in self.opens if o["t"] >= cutoff]
            return [{"id": o["id"], "mint": o["mint"], "url": o["url"]} for o in self.opens]

    def ack_opens(self, ids) -> None:
        done = {str(i) for i in (ids or []) if isinstance(i, str)}
        with self.lock:
            self.opens = [o for o in self.opens if o["id"] not in done]

    def mark(self, mint: str, kind: str, now: float | None = None) -> None:
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO ext_marks (mint, kind, t) VALUES (?,?,?)",
                            (mint, kind, now or time.time()))
            self.db.commit()

    def marks(self) -> dict[str, dict[str, float]]:
        out: dict[str, dict[str, float]] = {}
        with self.lock:
            for r in self.db.execute("SELECT mint, kind, t FROM ext_marks"):
                out.setdefault(r["mint"], {})[r["kind"]] = r["t"]
        return out


# ---- feed ----
def axiom_link(template: str | None, pair: str | None, mint: str) -> str:
    """The trade link for a coin: the app's terminal_url template with the pair (or mint) filled in."""
    return (template or "https://axiom.trade/meme/{pair}").replace("{pair}", pair or mint).replace("{address}", mint)


def open_url(monitor, mint: str) -> str:
    """The Axiom link the "Open" buttons use for a coin the bot called (its pair when we know it)."""
    row = monitor.tracker.db.execute(
        "SELECT pair FROM callouts WHERE address=? ORDER BY id DESC LIMIT 1", (mint,)).fetchone()
    url = axiom_link(monitor.cfg.terminal_url, row[0] if row else None, mint)
    return url if url.startswith("https://") else axiom_link(None, row[0] if row else None, mint)


def _wallet_gain(trades: list[dict], price: float | None) -> float | None:
    """Dollar profit on one coin from your trades: realised on closed trades, marked to market on open ones."""
    if not trades:
        return None
    total = 0.0
    for t in trades:
        if t.get("pnl_usd") is not None:
            total += t["pnl_usd"]
        elif price and t.get("entry_price") and t.get("size_usd"):
            total += t["size_usd"] * (price / t["entry_price"] - 1) - (t.get("fees_usd") or 0)
    return round(total, 2)


def _track_holdings(store: ExtStore, marks: dict, held: dict[str, float], mints, now: float) -> None:
    """Keeps the 'held' and 'sold' marks of the coins you took in step with your watched wallets.
    Seen held and later at zero = you sold it, so its sell alert goes away for good. A later buy
    (held after the sale) starts the cycle again."""
    for mint in mints:
        kinds = marks.setdefault(mint, {})
        amount = held.get(mint, 0)
        if amount > 0 and kinds.get("held", 0) < kinds.get("sold", 0):
            store.mark(mint, "held", now)
            kinds["held"] = now
        elif amount <= 0 and kinds.get("held", 0) > kinds.get("sold", 0):
            store.mark(mint, "sold", now)
            kinds["sold"] = now
        elif amount > 0 and "held" not in kinds:
            store.mark(mint, "held", now)
            kinds["held"] = now


def feed(monitor, store: ExtStore, now: float | None = None) -> dict:
    """The coins that need a click right now: BUY calls not yet taken, SELL signals on coins you took."""
    now = now or time.time()
    taken = set(monitor.journal.taken_ids())
    trades: dict[str, list[dict]] = {}
    for t in monitor.journal.trades():
        trades.setdefault(t["address"], []).append(t)
    held = None
    if monitor.wallet_held is not None:       # None = no wallet scan yet, so nothing to learn from
        held = {}
        for wallet_holdings in monitor.wallet_held.values():
            for mint, amount in wallet_holdings.items():
                held[mint] = held.get(mint, 0) + amount
    marks = store.marks()
    if held is not None:
        _track_holdings(store, marks, held, trades.keys(), now)

    statuses = ",".join("?" * len(SELL_STATUSES))
    rows = monitor.tracker.db.execute(
        "SELECT * FROM callouts WHERE (status='open' AND category!='MY BAG') "
        f"OR (status IN ({statuses}) AND closed_at>=?) ORDER BY called_at DESC LIMIT 400",
        (*SELL_STATUSES, now - SELL_WINDOW_S)).fetchall()

    buys, sells = [], []
    for r in rows:
        c = dict(r)
        mint = c["address"]
        is_taken = c["id"] in taken
        if c["status"] == "open":
            if is_taken:
                continue  # already acted on
            side, at = "BUY", c["called_at"]
        else:
            if not is_taken:
                continue  # a sell only matters for a coin you hold
            side, at = "SELL", c["closed_at"]
        m = marks.get(mint, {})
        if any(m.get(k, 0) >= at for k in ("dismissed", "sold")):
            continue  # dismissed or sold after this call was made
        chain_pair = monitor.last_pair.get(mint)
        pair = (chain_pair[1] if chain_pair else None) or {}
        price = float(pair.get("priceUsd") or 0) or None
        item = {
            "id": c["id"], "mint": mint, "side": side, "at": at,
            "symbol": c["symbol"] or "?", "name": (pair.get("baseToken") or {}).get("name") or c["symbol"] or "",
            "icon": monitor.card_meta(pair)["image"] if pair else "",
            "mcap": float(pair.get("marketCap") or pair.get("fdv") or 0) or None,
            "risky": bool(c["risky"]),
            "axiom": axiom_link(monitor.cfg.terminal_url, c["pair"], mint),
            "wallet_gain_usd": _wallet_gain(trades.get(mint, []), price) if is_taken else None,
            "reason": "" if side == "BUY" else c["status"],
        }
        (buys if side == "BUY" else sells).append(item)
    items = sells + buys   # sells first: they are the urgent ones
    return {"items": items, "count": len(items), "at": now, "open": store.pending_opens(now),
            "wallets_watched": len(monitor.cfg.wallets), "holdings_known": held is not None}


def dismiss(store: ExtStore, mint: str) -> None:
    store.mark(_mint(mint), "dismissed")


def sold(store: ExtStore, mint: str) -> None:
    store.mark(_mint(mint), "sold")


def _mint(value) -> str:
    mint = str(value or "").strip()
    if not 32 <= len(mint) <= 44 or not mint.isalnum():
        raise ValueError("that does not look like a coin address")
    return mint


# ---- sounds ----
def _looks_like(kind: str, raw: bytes) -> bool:
    if kind == "mp3":
        return raw[:3] == b"ID3" or raw[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")
    if kind == "wav":
        return raw[:4] == b"RIFF" and raw[8:12] == b"WAVE"
    return raw[:4] == b"OggS"


def save_sound(data_dir: Path, slot, name, data) -> dict:
    """Store an uploaded alert sound for a slot. data is base64 (a data: URL prefix is allowed)."""
    slot = str(slot or "")
    if slot not in SOUND_SLOTS:
        raise ValueError("the sound slot must be buy, sell or vip")
    kind = Path(str(name or "")).suffix.lower().lstrip(".")
    if kind not in SOUND_KINDS:
        raise ValueError("sounds must be an mp3, wav or ogg file")
    text = str(data or "")
    if text.startswith("data:") and "," in text:
        text = text.split(",", 1)[1]
    try:
        raw = base64.b64decode(text, validate=True)
    except (binascii.Error, ValueError):
        raise ValueError("the sound file did not arrive intact, try again")
    if not raw:
        raise ValueError("that sound file is empty")
    if len(raw) > SOUND_MAX_BYTES:
        raise ValueError("sound files must be 1 MB or smaller")
    if not _looks_like(kind, raw):
        raise ValueError(f"that file is not a real {kind} sound")
    folder = Path(data_dir) / "sounds"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob(f"{slot}.*"):
        old.unlink()
    (folder / f"{slot}.{kind}").write_bytes(raw)
    return sound_info(data_dir, slot)


def sound_info(data_dir: Path, slot: str) -> dict:
    found = sound_path(data_dir, slot)
    if found is None:
        return {"slot": slot, "set": False}
    path, ctype = found
    return {"slot": slot, "set": True, "file": path.name, "type": ctype, "bytes": path.stat().st_size,
            "url": f"/api/sounds/{slot}"}


def list_sounds(data_dir: Path) -> list[dict]:
    return [sound_info(data_dir, slot) for slot in SOUND_SLOTS]


def sound_path(data_dir: Path, slot: str) -> tuple[Path, str] | None:
    if slot not in SOUND_SLOTS:
        return None
    for kind, ctype in SOUND_KINDS.items():
        path = Path(data_dir) / "sounds" / f"{slot}.{kind}"
        if path.is_file():
            return path, ctype
    return None


# ---- download ----
def extension_dir() -> Path | None:
    """The extension folder: the source tree, or the one installed beside the engine."""
    candidates = [Path(__file__).resolve().parent.parent / "extension"]
    if getattr(sys, "frozen", False):
        engine = Path(sys.executable).resolve().parent
        candidates += [engine.parent / "extension", engine / "extension"]
    for folder in candidates:
        if (folder / "manifest.json").is_file():
            return folder
    return None


def extension_zip(folder: Path) -> bytes:
    """A zip of the extension folder: unzip it, then chrome://extensions -> Load unpacked on the folder."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(Path(folder).rglob("*")):
            rel = f.relative_to(folder)
            if not f.is_file() or set(rel.parts[:-1]) & set(SHIP_SKIP_DIRS) or rel.parts[0] in SHIP_SKIP_DIRS:
                continue
            if rel.name in SHIP_SKIP_FILES:
                continue
            z.write(f, rel.as_posix())   # files at the top: Windows "Extract All" already makes the folder
    return buf.getvalue()


def folder_info(folder: Path | None) -> dict:
    if folder is None:
        return {"path": None, "found": False}
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    return {"path": str(folder), "found": True, "version": manifest.get("version", ""), "name": manifest.get("name", "")}
