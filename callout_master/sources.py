"""Market data: DexScreener (prices, volume, new/boosted tokens) and RugCheck (Solana risk)."""
from __future__ import annotations

import json
import threading
import time
import logging
import urllib.error
import urllib.request

log = logging.getLogger("callout.sources")

DEX = "https://api.dexscreener.com"
RUGCHECK = "https://api.rugcheck.xyz/v1"
GECKO = "https://api.geckoterminal.com/api/v2"
GECKO_NETWORKS = {"solana": "solana", "base": "base", "ethereum": "eth", "bsc": "bsc"}  # our chain -> gecko id
# Launchpad bonding-curve venues: tokens here have not graduated to an open pool yet.
BONDING_GECKO_DEXES = {"pump-fun", "meteora-dbc", "raydium-launchlab", "four-meme", "moonshot", "boop-fun"}
DISCOVERY_PATHS = ("/token-boosts/latest/v1", "/token-boosts/top/v1", "/token-profiles/latest/v1")


def _where(url: str) -> str:
    """Host and path for logs: never the query string, which can hold API keys."""
    return url.split("?", 1)[0].split("//", 1)[-1][:120]


# Free APIs share one rate limit for this PC. Calls to these hosts are spaced out across every
# thread, and after a "too many requests" answer the host is left alone for a cool-down instead of
# being hammered (a 2026-11-12 Windows run logged a 429 from GeckoTerminal several times a minute).
HOST_GAP_S = {"api.geckoterminal.com": 2.1, "api.mainnet-beta.solana.com": 0.5}
COOLDOWN_S = {"api.geckoterminal.com": 30.0, "api.mainnet-beta.solana.com": 20.0}
_host_lock = threading.Lock()
_host_next: dict[str, float] = {}    # host -> earliest time the next call may start
_host_quiet: dict[str, float] = {}   # host -> cooling down until


class RateLimited(urllib.error.URLError):
    """The host is cooling down after a 429: the call was not sent."""


def throttle(host: str) -> None:
    """Wait for this host's turn; raise RateLimited while it is cooling down."""
    gap = HOST_GAP_S.get(host)
    if gap is None:
        return
    with _host_lock:
        now = time.time()
        if _host_quiet.get(host, 0) > now:
            raise RateLimited(f"{host} cooling down after a rate limit")
        start = max(now, _host_next.get(host, 0))
        _host_next[host] = start + gap
    if start > now:
        time.sleep(start - now)


def rate_limited(host: str) -> None:
    """Record a 429 from host: pause calls to it for its cool-down."""
    if host in COOLDOWN_S:
        with _host_lock:
            first = _host_quiet.get(host, 0) <= time.time()
            _host_quiet[host] = time.time() + COOLDOWN_S[host]
        if first:
            log.warning("%s is rate-limiting this PC: pausing calls to it for %.0fs", host, COOLDOWN_S[host])


def get_json(url: str, timeout: float = 15, headers: dict | None = None):
    host = _where(url).split("/")[0]
    throttle(host)
    req = urllib.request.Request(
        url, headers={"User-Agent": "callout-master", "Accept": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            rate_limited(host)
        else:
            log.warning("%s answered HTTP %s", host, exc.code)
        raise
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        log.warning("%s failed: %s", _where(url).split("/")[0], getattr(exc, "reason", exc))
        raise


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


PAIR_BATCH = 30        # the most addresses one DexScreener call takes
PAIR_THREADS = 4       # batches of one chain are fetched this many at a time


def _pair_batch(url: str, fetch):
    try:
        return fetch(url)
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None


def fetch_pairs(chain: str, addresses: list[str], fetch=get_json) -> dict[str, dict]:
    """Best (deepest-liquidity) pair per token address. API takes 30 addresses per call. The batches run a few
    at a time; their answers are merged in batch order, so the same pair wins as when they ran one by one."""
    urls = [f"{DEX}/tokens/v1/{chain}/{','.join(addresses[i : i + PAIR_BATCH])}"
            for i in range(0, len(addresses), PAIR_BATCH)]
    if len(urls) > 1:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=min(PAIR_THREADS, len(urls))) as pool:
            answers = list(pool.map(lambda u: _pair_batch(u, fetch), urls))
    else:
        answers = [_pair_batch(u, fetch) for u in urls]
    best: dict[str, dict] = {}
    for pairs in answers:
        if pairs is None:   # a failed batch adds nothing, as before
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


def rugcheck_report(address: str, fetch=get_json) -> dict | None:
    """Full Solana risk report: risks, top holders, insiders, creator. None when unavailable."""
    try:
        return fetch(f"{RUGCHECK}/tokens/{address}/report", timeout=15)
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None


TOKEN_PROGRAMS = ("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA", "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb")


def wallet_tokens(rpc: str, wallet: str, post=None) -> dict[str, float] | None:
    """{mint: amount} for every token the wallet holds (both token programs). None on failure."""
    post = post or _rpc_post
    held: dict[str, float] = {}
    for program in TOKEN_PROGRAMS:
        try:
            res = post(rpc, "getTokenAccountsByOwner", [wallet, {"programId": program}, {"encoding": "jsonParsed"}])
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError):
            return None
        for acct in (res or {}).get("value") or []:
            info = acct["account"]["data"]["parsed"]["info"]
            amount = float(info["tokenAmount"].get("uiAmount") or 0)
            if amount > 0:
                held[info["mint"]] = held.get(info["mint"], 0) + amount
    return held


WSOL = "So11111111111111111111111111111111111111112"


def sol_balance(rpc: str, wallet: str, post=None) -> float | None:
    """SOL in a wallet. None on failure."""
    try:
        return (post or _rpc_post)(rpc, "getBalance", [wallet])["value"] / 1e9
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, TypeError):
        return None


def _rpc_post(url: str, method: str, params: list):
    host = _where(url).split("/")[0]
    throttle(host)
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json", "User-Agent": "callout-master"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            rate_limited(host)
        else:
            log.warning("Solana RPC %s (%s) failed: HTTP %s", host, method, exc.code)
        raise
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        log.warning("Solana RPC %s (%s) failed: %s", host, method, getattr(exc, "reason", exc))
        raise
    if "error" in data:
        log.warning("Solana RPC %s refused %s: %s", _where(url).split("/")[0], method, data["error"].get("message"))
        raise ValueError(data["error"].get("message", "rpc error"))
    return data["result"]


def gecko_trending(fetch=get_json) -> list[dict]:
    """Solana pools trending on GeckoTerminal: [{pool, token}]."""
    try:
        data = fetch(f"{GECKO}/networks/solana/trending_pools?page=1").get("data") or []
    except (urllib.error.URLError, TimeoutError, ValueError, AttributeError):
        return []
    out = []
    for p in data:
        token = (((p.get("relationships") or {}).get("base_token") or {}).get("data") or {}).get("id", "")
        out.append({"pool": (p.get("attributes") or {}).get("address", ""), "token": token.partition("_")[2]})
    return [o for o in out if o["pool"] and o["token"]]


def candles_15m(pool: str, fetch=get_json, minutes: int = 15) -> list[list[float]]:
    """Up to 1000 candles of `minutes` (1, 5 or 15) [t, open, high, low, close, volume_usd], oldest first."""
    try:
        data = fetch(f"{GECKO}/networks/solana/pools/{pool}/ohlcv/minute?aggregate={minutes}&limit=1000&currency=usd")
    except (urllib.error.URLError, TimeoutError, ValueError):
        return []
    rows = (((data or {}).get("data") or {}).get("attributes") or {}).get("ohlcv_list") or []
    return sorted(([float(x) for x in r] for r in rows), key=lambda r: r[0])


def candles_4h(pool: str, fetch=get_json) -> list[list[float]]:
    """Up to 1000 4-hour candles [t, open, high, low, close, volume_usd], oldest first: the coin model's
    chart, the same URL basebreak.candles_4h trains on. Fetched fresh (never from the chart cache)."""
    try:
        data = fetch(f"{GECKO}/networks/solana/pools/{pool}/ohlcv/hour?aggregate=4&limit=1000&currency=usd")
    except (urllib.error.URLError, TimeoutError, ValueError):
        return []
    rows = (((data or {}).get("data") or {}).get("attributes") or {}).get("ohlcv_list") or []
    return sorted(([float(x) for x in r] for r in rows), key=lambda r: r[0])


def creator_info(address: str, fetch=get_json) -> tuple[str | None, float | None]:
    """(deployer wallet, tokens it still holds) for a Solana token. Nones when unknown."""
    try:
        report = fetch(f"{RUGCHECK}/tokens/{address}/report", timeout=15)
        bal = report.get("creatorBalance")
        return report.get("creator") or None, (float(bal) if bal is not None else None)
    except (urllib.error.URLError, TimeoutError, ValueError, AttributeError):
        return None, None


def creator_balance(address: str, fetch=get_json) -> float | None:
    """How many tokens the deployer wallet still holds (Solana). None when unknown."""
    return creator_info(address, fetch)[1]


# Where hot coins show up after launch, without anyone paying for a boost. One is asked per
# GeckoTerminal tick, in turn, to stay under its rate limit.
MOVER_LISTS = [
    ("solana", "trending_pools?duration=5m&page=1"),
    ("solana", "trending_pools?duration=1h&page=1"),
    ("solana", "dexes/pumpswap/pools?sort=h24_volume_usd_desc&page=1"),
    ("solana", "trending_pools?duration=6h&page=1"),
    ("solana", "trending_pools?duration=1h&page=2"),
    ("solana", "dexes/raydium/pools?sort=h24_volume_usd_desc&page=1"),
    ("base", "trending_pools?duration=1h&page=1"),
    ("bsc", "trending_pools?duration=1h&page=1"),
    ("ethereum", "trending_pools?duration=1h&page=1"),
]


def movers(index: int, chains: list[str], fetch=get_json) -> tuple[str, list[str]]:
    """Token addresses on mover list number `index` (wraps around): (chain, [addresses])."""
    lists = [m for m in MOVER_LISTS if m[0] in chains]
    if not lists:
        return "", []
    chain, path = lists[index % len(lists)]
    try:
        data = fetch(f"{GECKO}/networks/{GECKO_NETWORKS[chain]}/{path}").get("data") or []
    except (urllib.error.URLError, TimeoutError, ValueError, AttributeError):
        return chain, []
    out = []
    for pool in data:
        token = ((((pool.get("relationships") or {}).get("base_token") or {}).get("data") or {}).get("id") or "")
        if token.partition("_")[2]:
            out.append(token.partition("_")[2])
    return chain, out


# Pages of the new-pools list read per chain. Solana carries every pump.fun launch, so two pages
# (40 pools) are read per tick rather than one: a busy minute is not cut off at the first 20.
NEW_POOL_PAGES = {"solana": 2}


def new_pools(chain: str, fetch=get_json) -> list[dict]:
    """Pools created in the last few minutes on a chain: [{address, dex, bonding}]. When GeckoTerminal
    sends the 5-minute trade counts, buys5 / sells5 are added (a pump.fun curve coin's first buyers)."""
    net = GECKO_NETWORKS.get(chain)
    if not net:
        return []
    out, seen = [], set()
    for page in range(1, NEW_POOL_PAGES.get(chain, 1) + 1):
        try:
            data = fetch(f"{GECKO}/networks/{net}/new_pools?page={page}").get("data") or []
        except (urllib.error.URLError, TimeoutError, ValueError, AttributeError):
            break
        for pool in data:
            rel = pool.get("relationships") or {}
            token = (((rel.get("base_token") or {}).get("data") or {}).get("id") or "").partition("_")[2]
            dex = ((rel.get("dex") or {}).get("data") or {}).get("id") or ""
            if not token or token in seen:
                continue
            seen.add(token)
            item = {"address": token, "dex": dex, "bonding": dex in BONDING_GECKO_DEXES}
            m5 = (((pool.get("attributes") or {}).get("transactions") or {}).get("m5") or {})
            if isinstance(m5, dict) and "buys" in m5:
                try:
                    item["buys5"], item["sells5"] = int(m5.get("buys") or 0), int(m5.get("sells") or 0)
                except (TypeError, ValueError):
                    pass
            out.append(item)
    return out


def bonding_pools(fetch=get_json) -> list[dict]:
    """Most-traded pump.fun tokens still on the bonding curve (candidates to migrate)."""
    try:
        data = fetch(f"{GECKO}/networks/solana/dexes/pump-fun/pools?sort=h24_volume_usd_desc&page=1").get("data") or []
    except (urllib.error.URLError, TimeoutError, ValueError, AttributeError):
        return []
    out = []
    for pool in data:
        a, rel = pool.get("attributes") or {}, pool.get("relationships") or {}
        token = (((rel.get("base_token") or {}).get("data") or {}).get("id") or "").partition("_")[2]
        tx = (a.get("transactions") or {}).get("h1") or {}
        try:
            out.append({
                "address": token, "pool": a.get("address") or "",
                "symbol": (a.get("name") or "?").split(" / ")[0],
                "price_native": float(a.get("base_token_price_native_currency") or 0),
                "price_usd": float(a.get("base_token_price_usd") or 0),
                "mcap": float(a.get("fdv_usd") or 0),
                "v1h": float((a.get("volume_usd") or {}).get("h1") or 0),
                "buys1h": int(tx.get("buys") or 0), "sells1h": int(tx.get("sells") or 0),
            })
        except (TypeError, ValueError):
            continue
    return [p for p in out if p["address"] and p["price_native"] > 0]


def resolve_chain(address: str, fetch=get_json) -> str | None:
    """Which chain an address trades on (used for 0x addresses seen in tweets)."""
    try:
        pairs = fetch(f"{DEX}/latest/dex/search?q={address}").get("pairs") or []
    except (urllib.error.URLError, TimeoutError, ValueError, AttributeError):
        return None
    pairs = [p for p in pairs if ((p.get("baseToken") or {}).get("address") or "").lower() == address.lower()]
    pairs.sort(key=lambda p: (p.get("liquidity") or {}).get("usd") or 0, reverse=True)
    return pairs[0].get("chainId") if pairs else None
