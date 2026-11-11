"""Polymarket public endpoints: Gamma (market discovery/resolution) + CLOB (books, price history).

Up/Down crypto markets resolve on Chainlink BTC/USD (the market's own rules text states the
source; read it from `description` and verify per market). Slugs follow
'btc-updown-{5m|15m}-{unix_start}' -- verified at runtime via Gamma, not assumed.
"""
from __future__ import annotations
import json
import httpx

GAMMA = "https://gamma-api.polymarket.com"
CLOB = "https://clob.polymarket.com"


def _c() -> httpx.Client:
    return httpx.Client(timeout=15, headers={"User-Agent": "polybot"})


def market_by_slug(slug: str) -> dict | None:
    with _c() as c:
        # Gamma hides closed markets unless asked, so try open first, then closed.
        for extra in ({}, {"closed": "true"}):
            r = c.get(f"{GAMMA}/markets", params={"slug": slug, **extra})
            r.raise_for_status()
            js = r.json()
            if js:
                return js[0]
        return None


def token_ids(market: dict) -> dict[str, str]:
    outcomes = json.loads(market["outcomes"]) if isinstance(market["outcomes"], str) else market["outcomes"]
    toks = json.loads(market["clobTokenIds"]) if isinstance(market["clobTokenIds"], str) else market["clobTokenIds"]
    return {o.lower(): t for o, t in zip(outcomes, toks)}


def book(token_id: str) -> dict:
    with _c() as c:
        r = c.get(f"{CLOB}/book", params={"token_id": token_id})
        r.raise_for_status()
        return r.json()


def best_ask(bk: dict) -> tuple[float, float] | None:
    """(price, size) of the lowest ask; None if book empty."""
    asks = [(float(a["price"]), float(a["size"])) for a in bk.get("asks", [])]
    return min(asks) if asks else None


def fill_cost(bk: dict, usd: float) -> tuple[float, float]:
    """Walk the ask ladder: returns (shares, avg_price) for spending up to `usd`. Never assumes depth."""
    asks = sorted((float(a["price"]), float(a["size"])) for a in bk.get("asks", []))
    shares = spent = 0.0
    for px, sz in asks:
        take = min(sz, (usd - spent) / px)
        if take <= 0:
            break
        shares += take
        spent += take * px
    return shares, (spent / shares if shares else 0.0)


def price_history(token_id: str, start_ts: int, end_ts: int, fidelity: int = 1) -> list[dict]:
    with _c() as c:
        r = c.get(f"{CLOB}/prices-history",
                  params={"market": token_id, "startTs": start_ts, "endTs": end_ts, "fidelity": fidelity})
        r.raise_for_status()
        return r.json().get("history", [])
