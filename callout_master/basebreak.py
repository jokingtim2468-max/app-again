"""BASE BREAK: long-hold swing setup on 4-hour charts (weeks to months).

The pattern: a coin survives its launch, then trades sideways for a week or more in a range
whose dips bottom higher and higher, on volume that never dies. When a 4-hour candle closes
above the top of that range on a burst of volume, buy. Hold while the structure holds: sell a
quarter at 3x and a quarter at 10x, let the rest ride a wide trailing stop, and get out if price
closes back below the base. After an exit the coin can set up again and be bought again.

The rules were written down before testing (see docs/), from the shape of the setup, and are
NOT fitted to any one coin. Candles: [t, open, high, low, close, volume_usd], 4 hours each,
oldest first.
"""
from __future__ import annotations

from dataclasses import dataclass, field

DAY = 6  # 4-hour candles per day


@dataclass
class BaseRules:
    min_age_days: float = 5          # survived launch
    base_days: float = 7             # the sideways range we look back over
    max_range: float = 3.5           # base high / base low (wider = not a base)
    range_on_closes: bool = False    # measure the range on 4h closes instead of wicks (less spike noise)
    min_mcap: float = 100_000
    max_mcap: float = 10_000_000
    min_turnover_pct: float = 0.5    # avg 4h volume >= this % of market cap (alive, not faked)
    vol_burst: float = 3.0           # breakout candle volume vs the base's average
    # exits
    trims: list = field(default_factory=lambda: [(200.0, 0.25), (900.0, 0.25)])  # +200% = 3x, +900% = 10x
    hard_stop_pct: float = -45       # never lose more than this on one buy
    trail_drop_pct: float = 40       # rest rides a trailing stop off the highest close
    max_hold_days: float = 90


def base_of(candles: list[list[float]], i: int, r: BaseRules) -> dict | None:
    """The base before candle i (not including it), or None if there isn't a valid one."""
    n = int(r.base_days * DAY)
    if i < max(n, int(r.min_age_days * DAY)):
        return None
    base = candles[i - n: i]
    lo, hi = min(c[3] for c in base), max(c[2] for c in base)
    lo_i, hi_i = (4, 4) if r.range_on_closes else (3, 2)
    rlo, rhi = min(c[lo_i] for c in base), max(c[hi_i] for c in base)
    if lo <= 0 or rlo <= 0 or rhi / rlo > r.max_range:
        return None
    third = n // 3
    if min(c[lo_i] for c in base[-third:]) <= min(c[lo_i] for c in base[:third]):
        return None  # dips are not bottoming higher
    return {"low": rlo, "high": rhi, "top_close": max(c[4] for c in base),
            "avg_vol": sum(c[5] for c in base) / n}


def entry_signal(candles: list[list[float]], i: int, supply: float, r: BaseRules) -> tuple[bool, str]:
    b = base_of(candles, i, r)
    if not b:
        return False, "no base"
    c = candles[i]
    mcap = c[4] * supply
    if not r.min_mcap <= mcap <= r.max_mcap:
        return False, f"market cap ${mcap:,.0f} out of range"
    if b["avg_vol"] < mcap * r.min_turnover_pct / 100:
        return False, "base volume too thin"
    if c[4] <= b["top_close"]:
        return False, "no breakout"
    if c[5] < r.vol_burst * b["avg_vol"]:
        return False, "breakout without volume"
    return True, (f"base break: {r.base_days:.0f}-day range ({b['high'] / b['low']:.1f}x wide, higher lows) "
                  f"broken on {c[5] / b['avg_vol']:.1f}x volume, MC ${mcap:,.0f}")


@dataclass
class Hold:
    entry: float
    opened: int
    base_low: float
    left: float = 1.0
    trims: int = 0
    top_close: float = 0.0


def step_exit(h: Hold, candle: list[float], i: int, r: BaseRules) -> list[tuple[float, float, str]]:
    """Exits on this candle: [(share of the original buy, price, why)]. Stops are checked first
    (pessimistic); a gap down fills at the open."""
    _, o, hi, lo, c, _ = candle
    stop = h.entry * (1 + r.hard_stop_pct / 100)
    if h.trims:
        stop = max(stop, h.entry)                       # after the first sale, never give back the entry
    trail = h.top_close * (1 - r.trail_drop_pct / 100) if h.top_close >= h.entry * 2 else 0
    floor = max(stop, trail)
    if lo <= floor:
        return [(h.left, min(o, floor), "trailing stop" if trail >= stop else
                 ("break-even stop" if h.trims else "hard stop"))]
    if c < h.base_low and not h.trims:
        return [(h.left, c, "closed back below the base")]
    out, left = [], h.left
    for n, (gain, share) in enumerate(r.trims):
        if n < h.trims:
            continue
        target = h.entry * (1 + gain / 100)
        if hi >= target and left > 1e-9:
            take = min(share, left)
            out.append((take, max(o, target), f"sold {share * 100:.0f}% at {1 + gain / 100:.0f}x"))
            left -= take
    if left > 1e-9 and i - h.opened >= r.max_hold_days * DAY:
        out.append((left, c, "max hold reached"))
    return out


def simulate(candles: list[list[float]], supply: float, liq_now: float, price_now: float,
             r: BaseRules | None = None, stake: float = 25.0, fee_pct: float = 1.0) -> list[dict]:
    """Every BASE BREAK trade on one coin with a fixed stake per buy. Buys fill at the NEXT
    candle's open. Fees on both sides; price impact from the pool's depth at the time."""
    r = r or BaseRules()

    def impact(usd: float, price: float) -> float:          # constant-product pool, half each side
        depth = max(liq_now * price / price_now, 1000.0) / 2 if price_now > 0 else 500.0
        return usd / (depth + usd)

    trades, h, pending, i = [], None, None, 0
    while i < len(candles):
        c = candles[i]
        if pending is not None and h is None:
            px = c[1] * (1 + impact(stake, c[1])) / (1 - fee_pct / 100)  # buy fee: fewer tokens per dollar
            h = Hold(entry=px, opened=i, base_low=pending["low"], top_close=px)
            trades.append({"opened": c[0], "entry": px, "entry_mcap": c[1] * supply, "why": pending["why"],
                           "cost": stake, "got": 0.0, "exits": []})
            pending = None
        if h:
            for share, price, why in step_exit(h, c, i, r):
                usd = stake * share * price / h.entry
                usd *= (1 - impact(usd, price)) * (1 - fee_pct / 100)
                trades[-1]["got"] += usd
                trades[-1]["exits"].append({"t": c[0], "share": share, "x": round(price / h.entry, 2), "why": why})
                h.left -= share
                if why.startswith("sold"):
                    h.trims += 1
            h.top_close = max(h.top_close, c[4])
            if h.left <= 1e-9:
                trades[-1]["closed"] = c[0]
                h = None
        elif pending is None and i + 1 < len(candles):
            ok, why = entry_signal(candles, i, supply, r)
            if ok:
                pending = {"low": base_of(candles, i, r)["low"], "why": why}
        i += 1
    if h:  # still holding: value at the last close, after selling costs
        last = candles[-1][4]
        usd = stake * h.left * last / h.entry
        trades[-1]["got"] += usd * (1 - impact(usd, last)) * (1 - fee_pct / 100)
        trades[-1]["open_at_end"] = True
    for t in trades:
        t["got"] = round(t["got"], 2)
        t["pnl"] = round(t["got"] - t["cost"], 2)
        t["multiple"] = round(t["got"] / t["cost"], 2)
    return trades


# ---------------- backtest on real charts ----------------
def candles_4h(f, pool: str) -> list[list[float]]:
    from .backtest import GECKO
    data = f.get(f"{GECKO}/pools/{pool}/ohlcv/hour?aggregate=4&limit=1000&currency=usd", f"ohlcv4h_{pool}.json")
    rows = (((data or {}).get("data") or {}).get("attributes") or {}).get("ohlcv_list") or []
    return sorted(([float(x) for x in r] for r in rows), key=lambda r: r[0])


def run_backtest(folder, refresh: bool = False, r: BaseRules | None = None, stake: float = 25.0) -> tuple[list, list]:
    """(coins, trades). Coins: every pool the main backtest uses plus more launchpad pages."""
    from pathlib import Path
    from .backtest import GECKO, Fetcher, pool_list, STABLE_OR_MAJOR
    f = Fetcher(Path(folder), refresh)
    pools = pool_list(f)
    seen = {p["token"] for p in pools}
    for page in range(1, 11):
        for sort in ("h24_volume_usd_desc", "h24_tx_count_desc"):
            url = f"{GECKO}/dexes/pumpswap/pools?sort={sort}&page={page}"
            data = f.get(url, f"list_pumpswap_{sort}_{page}.json")
            for p in (data or {}).get("data") or []:
                a, rel = p["attributes"], p["relationships"]
                base = rel["base_token"]["data"]["id"].split("_", 1)[1]
                quote = rel["quote_token"]["data"]["id"].split("_", 1)[1]
                if base in seen or quote not in STABLE_OR_MAJOR:
                    continue
                seen.add(base)
                pools.append({"pool": a["address"], "name": a["name"], "token": base, "source": "pumpswap",
                              "fdv": float(a.get("fdv_usd") or 0), "price": float(a.get("base_token_price_usd") or 0),
                              "liq": float(a.get("reserve_in_usd") or 0)})
    coins, trades = [], []
    for p in pools:
        if p["price"] <= 0 or p["fdv"] <= 0:
            continue
        cs = candles_4h(f, p["pool"])
        if len(cs) < 36:
            continue
        sym = p["name"].split(" / ")[0]
        first, best = cs[0][1] or cs[0][4], max(c[2] for c in cs)
        coins.append({"symbol": sym, "days": round((cs[-1][0] - cs[0][0]) / 86400, 1),
                      "best_x": round(best / first, 1) if first else 0, "now_x": round(cs[-1][4] / first, 2) if first else 0})
        for t in simulate(cs, p["fdv"] / p["price"], p["liq"], p["price"], r, stake):
            trades.append({"symbol": sym, **t})
    return coins, trades


def report(coins: list, trades: list, stake: float = 25.0) -> str:
    import time as _t
    done = [t for t in trades if not t.get("open_at_end")]
    wins = [t for t in trades if t["pnl"] > 0]
    put, got = sum(t["cost"] for t in trades), sum(t["got"] for t in trades)
    lines = [f"BASE BREAK backtest: {len(coins)} coins with 6+ days of 4h history, ${stake:.0f} per buy",
             f"Trades: {len(trades)} ({len(trades) - len(done)} still open, valued at the last price)",
             f"Won: {len(wins)} of {len(trades)} ({100 * len(wins) / len(trades):.0f}%)" if trades else "No trades",
             f"Put in ${put:,.0f} -> got back ${got:,.0f} (net ${got - put:+,.0f}, {100 * (got / put - 1):+.0f}%)" if put else "",
             "", "Every trade:"]
    for t in sorted(trades, key=lambda t: -t["multiple"]):
        ex = "; ".join(f"{e['why']} ({e['x']}x)" for e in t["exits"]) or "holding"
        lines.append(f"  {t['symbol'][:14]:14} bought {_t.strftime('%b %d', _t.gmtime(t['opened']))} at MC "
                     f"${t['entry_mcap'] / 1e3:,.0f}k -> ${t['got']:,.2f} ({t['multiple']}x) | {ex}")
    return "\n".join(lines)
