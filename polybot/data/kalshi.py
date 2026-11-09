"""Kalshi public market data (no key). Series KXBTC15M = 'BTC price up in next 15 mins?'.

VERIFIED from /series/KXBTC15M and market rules_primary (2026-11-09):
  Yes iff avg(BRTI, 60s before close) >= avg(BRTI, 60s before open). Close-vs-open, NOT a window TWAP.
  fee_type 'quadratic', fee_multiplier 1.
NOT VERIFIED: fee constant 0.07 and per-order cent round-up (from Kalshi's published fee schedule).
The book lists bids only; ask(Yes) = 1 - best No bid, ask(No) = 1 - best Yes bid.
"""
from __future__ import annotations
import math
from datetime import datetime
import httpx

API = "https://api.elections.kalshi.com/trade-api/v2"
SERIES = "KXBTC15M"
FEE_RATE = 0.07


def _get(path: str, **params) -> dict:
    import time
    for attempt in range(3):
        r = httpx.get(f"{API}{path}", params=params, timeout=15, headers={"User-Agent": "polybot"})
        if r.status_code == 429 and attempt < 2:
            time.sleep(1.5 * (attempt + 1)); continue
        r.raise_for_status()
        return r.json()


def market_for_open(open_ts: int) -> dict | None:
    """The KXBTC15M market whose window opens at open_ts (unix)."""
    close = open_ts + 900
    for m in _get("/markets", series_ticker=SERIES, min_close_ts=close - 1, max_close_ts=close + 1,
                  limit=5).get("markets", []):
        if int(datetime.fromisoformat(m["open_time"].replace("Z", "+00:00")).timestamp()) == open_ts:
            return m
    return None


def market(ticker: str) -> dict:
    return _get(f"/markets/{ticker}")["market"]


def asks(ticker: str) -> dict[str, list[tuple[float, float]]]:
    """Ask ladders for 'up' (Yes) and 'down' (No), derived from opposite-side bids, best first."""
    ob = _get(f"/markets/{ticker}/orderbook").get("orderbook_fp", {})
    yes_bids = [(float(p), float(s)) for p, s in ob.get("yes_dollars") or []]
    no_bids = [(float(p), float(s)) for p, s in ob.get("no_dollars") or []]
    up = sorted((round(1 - p, 4), s) for p, s in no_bids)
    down = sorted((round(1 - p, 4), s) for p, s in yes_bids)
    return {"up": up, "down": down}


def fee(contracts: float, price: float, rate: float = FEE_RATE) -> float:
    """Kalshi quadratic taker fee, rounded up to the cent per order."""
    return math.ceil(rate * contracts * price * (1 - price) * 100 - 1e-9) / 100


def result(m: dict) -> bool | None:
    """True if Up (Yes) won, None if unsettled."""
    r = (m.get("result") or "").lower()
    return {"yes": True, "no": False}.get(r)
