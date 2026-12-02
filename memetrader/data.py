"""Data collection from free public APIs.

- DexScreener: find the most liquid pool per coin + paid promotion ("boosts").
- GeckoTerminal: hourly OHLCV history + recent whale trades (>= $X USD).
- X/Twitter: recent-search tweet counts, only if X_BEARER_TOKEN is set (paid API).
"""
import json, os, time, urllib.request, urllib.parse
import pandas as pd
from .log import get_logger

log = get_logger()
DEFAULT_COINS = ["BONK", "WIF", "POPCAT", "MEW", "BOME", "FARTCOIN", "PNUT", "GOAT",
                 "MOODENG", "SPX", "PENGU", "TRUMP", "GIGA", "RETARDIO", "CHILLGUY", "AI16Z", "MOTHER", "WEN", "MYRO", "MICHI", "PONKE", "SLERF",
                 "PEPE", "FLOKI", "BRETT", "MOG", "TURBO", "NEIRO", "DOGE", "SHIB"]
GT_NET = {"solana": "solana", "ethereum": "eth", "base": "base", "bsc": "bsc"}
UA = {"User-Agent": "memetrader/0.1", "Accept": "application/json"}


def _get(url, headers=None, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={**UA, **(headers or {})})
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read())
        except Exception as e:  # rate limits are common on free tiers
            wait = 2 ** i * 3
            log.warning("GET failed (%s) %s; retry in %ss", e, url[:90], wait)
            time.sleep(wait)
    return None


def find_pool(symbol):
    j = _get("https://api.dexscreener.com/latest/dex/search?q=" + urllib.parse.quote(symbol))
    pairs = [p for p in (j or {}).get("pairs", []) or []
             if p.get("baseToken", {}).get("symbol", "").upper() == symbol.upper()
             and p.get("chainId") in GT_NET]
    if not pairs:
        return None
    return [_pool(symbol, p) for p in sorted(pairs, key=lambda p: -((p.get("liquidity") or {}).get("usd") or 0))[:4]
            if ((p.get("liquidity") or {}).get("usd") or 0) > 50_000]


def _pool(symbol, p):
    return {"symbol": symbol, "chain": p["chainId"], "pool": p["pairAddress"],
            "token": p["baseToken"]["address"], "liquidity_usd": (p.get("liquidity") or {}).get("usd") or 0}


def ohlcv(chain, pool, bars=2000, timeframe="hour"):
    out, before = [], None
    while len(out) < bars:
        q = f"?limit=1000&currency=usd" + (f"&before_timestamp={before}" if before else "")
        j = _get(f"https://api.geckoterminal.com/api/v2/networks/{GT_NET[chain]}/pools/{pool}/ohlcv/{timeframe}{q}")
        rows = (((j or {}).get("data") or {}).get("attributes") or {}).get("ohlcv_list") or []
        if not rows:
            break
        out += rows; before = min(r[0] for r in rows)
        time.sleep(2.2)  # free tier ~30 req/min
        if len(rows) < 1000:
            break
    df = pd.DataFrame(out, columns=["ts", "open", "high", "low", "close", "volume"])
    return df.drop_duplicates("ts").sort_values("ts").reset_index(drop=True)


def whale_trades(chain, pool, min_usd=5000):
    j = _get(f"https://api.geckoterminal.com/api/v2/networks/{GT_NET[chain]}/pools/{pool}/trades"
             f"?trade_volume_in_usd_greater_than={min_usd}")
    rows = [{"ts": pd.Timestamp(t["attributes"]["block_timestamp"]).timestamp(),
             "kind": t["attributes"]["kind"], "usd": float(t["attributes"]["volume_in_usd"]),
             "wallet": t["attributes"]["tx_from_address"]} for t in (j or {}).get("data", [])]
    return pd.DataFrame(rows)


def boosts():
    """DexScreener paid promotions (token boosts) — a direct 'coin is being promoted' signal."""
    j = _get("https://api.dexscreener.com/token-boosts/latest/v1") or []
    return pd.DataFrame([{"token": b.get("tokenAddress"), "chain": b.get("chainId"),
                          "amount": b.get("totalAmount", 0), "ts": time.time()} for b in j])


def tweet_counts(symbol):
    tok = os.environ.get("X_BEARER_TOKEN")
    if not tok:
        return None
    q = urllib.parse.quote(f"${symbol} -is:retweet")
    j = _get(f"https://api.x.com/2/tweets/counts/recent?query={q}&granularity=hour",
             headers={"Authorization": f"Bearer {tok}"})
    if not j or "data" not in j:
        return None
    return pd.DataFrame([{"ts": pd.Timestamp(d["start"]).timestamp(), "tweets": d["tweet_count"]} for d in j["data"]])


def fetch_all(coins=DEFAULT_COINS, out="data", bars=2000):
    os.makedirs(out, exist_ok=True)
    meta = []
    for s in coins:
        best = (None, [])
        for p in find_pool(s) or []:  # try the top liquid pools, keep the one with the longest history
            d = ohlcv(p["chain"], p["pool"], bars)
            if len(d) > len(best[1]): best = (p, d)
            if len(d) >= bars - 5: break
        p, df = best
        if p is None:
            log.warning("no pool for %s", s); continue
        if len(df) < 300:
            log.warning("%s: only %d bars, skipped", s, len(df)); continue
        tw = tweet_counts(s)
        if tw is not None:
            df = df.merge(tw, on="ts", how="left")
        df.to_csv(f"{out}/{s}.csv", index=False)
        wt = whale_trades(p["chain"], p["pool"])
        if len(wt):
            wt.to_csv(f"{out}/{s}_whales.csv", index=False)
        p["bars"] = len(df); meta.append(p)
        log.info("fetched %s %s bars=%d liq=$%.0f whales=%d", s, p["chain"], len(df), p["liquidity_usd"], len(wt))
    b = boosts()
    if len(b):
        b.to_csv(f"{out}/boosts_{int(time.time())}.csv", index=False)
    json.dump(meta, open(f"{out}/meta.json", "w"), indent=1)
    return meta


def load(out="data"):
    meta = json.load(open(f"{out}/meta.json"))
    return {m["symbol"]: (pd.read_csv(f"{out}/{m['symbol']}.csv"), m) for m in meta}
