"""Market data: DexScreener (prices, volume, new/boosted tokens) and RugCheck (Solana risk)."""
from __future__ import annotations

import json
import urllib.error
import urllib.request

DEX = "https://api.dexscreener.com"
RUGCHECK = "https://api.rugcheck.xyz/v1"
DISCOVERY_PATHS = ("/token-boosts/latest/v1", "/token-boosts/top/v1", "/token-profiles/latest/v1")


def get_json(url: str, timeout: float = 15):
    req = urllib.request.Request(url, headers={"User-Agent": "callout-master", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def discover(chains: list[str], fetch=get_json) -> dict[tuple[str, str], int]:
    """Tokens getting attention right now -> {(chain, address): boost amount seen}."""
    found: dict[tuple[str, str], int] = {}
    for path in DISCOVERY_PATHS:
        try:
            items = fetch(DEX + path)
        except (urllib.error.URLError, TimeoutError, ValueError):
            continue
        for item in items or []:
            chain, addr = item.get("chainId"), item.get("tokenAddress")
            if chain in chains and addr:
                key = (chain, addr)
                found[key] = max(found.get(key, 0), int(item.get("totalAmount") or 0))
    return found


def fetch_pairs(chain: str, addresses: list[str], fetch=get_json) -> dict[str, dict]:
    """Best (deepest-liquidity) pair per token address. API takes 30 addresses per call."""
    best: dict[str, dict] = {}
    for i in range(0, len(addresses), 30):
        batch = addresses[i : i + 30]
        try:
            pairs = fetch(f"{DEX}/tokens/v1/{chain}/{','.join(batch)}")
        except (urllib.error.URLError, TimeoutError, ValueError):
            continue
        for pair in pairs or []:
            addr = (pair.get("baseToken") or {}).get("address")
            if not addr:
                continue
            liq = (pair.get("liquidity") or {}).get("usd") or 0
            if addr not in best or liq > ((best[addr].get("liquidity") or {}).get("usd") or 0):
                best[addr] = pair
    return best


def rugcheck_summary(address: str, fetch=get_json) -> dict | None:
    """Solana-only risk report. None when unavailable (treated as unknown, not safe)."""
    try:
        return fetch(f"{RUGCHECK}/tokens/{address}/report/summary", timeout=10)
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None


def creator_balance(address: str, fetch=get_json) -> float | None:
    """How many tokens the deployer wallet still holds (Solana). None when unknown."""
    try:
        bal = fetch(f"{RUGCHECK}/tokens/{address}/report", timeout=15).get("creatorBalance")
        return float(bal) if bal is not None else None
    except (urllib.error.URLError, TimeoutError, ValueError, AttributeError):
        return None
