"""Smart wallets: followed traders whose EARLY buys went on to double.

An early buy is one made within traders.EARLY_MIN minutes of the pair's creation (recorded by the
trader book). Its outcome is the highest price in the 24 hours after the buy, as a multiple of the
buy price, taken from GeckoTerminal candles (the same source the bot already reads). When the candles
cannot say, the bot's own calls and shadow book (peak / entry for the same coin) are used instead.
A wallet's score is its decayed hit-rate (a buy 30 days old counts half as much as one today). Only
wallets with MIN_EARLY labelled early buys and at least one hit make the list (the top TOP_N).

The list is rebuilt in the daily training run (monitor._smart_step) and saved to smart_wallets.json.
Scoring a coin only asks how many of those wallets bought it lately (recent_buyers). Until a followed
trader has enough early buys there is no list, and the smart specialist votes None.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from . import sources

WIN_MULT = 2.0          # a hit: the coin reached +100% (2x the buy price) within LOOK_H
LOOK_H = 24.0           # how long after the buy the coin has to get there
HALF_LIFE_DAYS = 30.0   # older early buys count less: the weight halves every 30 days
MIN_EARLY = 3           # labelled early buys before a wallet can make the list
TOP_N = 20              # wallets on the list
RECENT_H = 2.0          # a smart wallet bought the coin within this many hours
FILE = "smart_wallets.json"


def peak_multiple(candles: list[list[float]], opened_at: float, entry: float, now: float) -> float | None:
    """Highest candle high in the LOOK_H hours after the buy, as a multiple of the buy price. None while
    the window is still open and below WIN_MULT, or when the candles do not reach the window."""
    if entry <= 0 or not candles:
        return None
    end = opened_at + LOOK_H * 3600
    window = [c for c in candles if opened_at <= c[0] <= end]
    if not window:
        return None
    best = max(c[2] for c in window) / entry
    if best >= WIN_MULT:
        return best                      # a hit is final even while the window is open
    if now < end:
        return None                      # still open
    if candles[-1][0] < end - 3600:
        return None                      # the candles stop before the window ends
    return best


def label_buys(rows: list[dict], now: float, candles=None, books: dict | None = None) -> list[dict]:
    """Early buys with a known outcome: [{wallet, opened_at, hit}]. rows: {wallet, mint, pool, opened_at,
    entry_price}. candles(pool) -> OHLCV rows (default: sources.candles_15m). books: {mint: peak / entry}
    from the bot's own calls and shadow book, used when the candles cannot decide a buy."""
    candles = candles or sources.candles_15m
    cache: dict[str, list] = {}
    out = []
    for r in rows:
        hit = None
        if r.get("pool"):
            if r["pool"] not in cache:
                cache[r["pool"]] = candles(r["pool"])
            best = peak_multiple(cache[r["pool"]], r["opened_at"], r["entry_price"] or 0, now)
            if best is not None:
                hit = best >= WIN_MULT
        if hit is None and books and r["mint"] in books:
            hit = books[r["mint"]] >= WIN_MULT
        if hit is not None:
            out.append({"wallet": r["wallet"], "opened_at": r["opened_at"], "hit": bool(hit)})
    return out


def score(labelled: list[dict], now: float) -> dict:
    """{wallet: {rate, early, hits}} for the top wallets. rate = decayed hit-rate (0-1)."""
    acc: dict[str, list[float]] = {}   # wallet -> [weighted hits, weight, early buys, hits]
    for x in labelled:
        age = max(0.0, now - x["opened_at"])
        w = 0.5 ** (age / (HALF_LIFE_DAYS * 86400))
        a = acc.setdefault(x["wallet"], [0.0, 0.0, 0, 0])
        a[0] += w * x["hit"]
        a[1] += w
        a[2] += 1
        a[3] += int(x["hit"])
    kept = {}
    for wallet, (hit_w, w, n, hits) in acc.items():
        if n >= MIN_EARLY and hits >= 1:
            kept[wallet] = {"rate": round(hit_w / w, 3) if w else 0.0, "early": n, "hits": hits}
    ranked = sorted(kept.items(), key=lambda kv: (-kv[1]["rate"], -kv[1]["early"]))[:TOP_N]
    return dict(ranked)


def build(db, now: float | None = None, books: dict | None = None, candles=None) -> dict:
    """Rebuild the list from the trader book's early buys. Returns the document to save."""
    now = now or time.time()
    rows = [dict(r) for r in db.execute(
        "SELECT wallet, mint, pool, opened_at, entry_price FROM trader_trades WHERE early=1 AND opened_at<=?",
        (now,))]
    labelled = label_buys(rows, now, candles, books)
    return {"built": round(now), "early_buys": len(rows), "labelled": len(labelled), "wallets": score(labelled, now)}


def save(folder: Path, doc: dict) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / FILE).write_text(json.dumps(doc, indent=2), encoding="utf-8")


def load(folder: Path) -> dict:
    try:
        return json.loads((folder / FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def top_wallets(folder: Path) -> list[str]:
    return list((load(folder).get("wallets") or {}).keys())


def recent_buyers(db, mint: str, wallets: list[str], now: float, hours: float = RECENT_H) -> int | None:
    """How many of these wallets bought the coin in the last `hours`. None when there is no list."""
    if not wallets or not mint:
        return None
    marks = ",".join("?" * len(wallets))
    row = db.execute(f"SELECT COUNT(DISTINCT wallet) FROM trader_trades WHERE mint=? AND opened_at>=? "
                     f"AND wallet IN ({marks})", (mint, now - hours * 3600, *wallets)).fetchone()
    return int(row[0] or 0)
