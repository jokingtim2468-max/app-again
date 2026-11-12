"""Backtest the swing bot on real chart history in a simulated trading account.

    python -m callout_master backtest            # fetch charts (cached) and simulate
    python -m callout_master backtest --refresh  # fetch fresh charts

The account works like a phone trading app (FOMO-style): $1,000 start, a fee on every buy and
sell, price impact from the pool's size, and the bot buys at the NEXT candle's open after a
signal. All coins share one account and one clock, so the bot can only use money it has.

Coins come from GeckoTerminal: trending pools, the busiest pools and newer launchpad pools, plus
a name search for topical coins. Whether a coin was a "gem" is decided by its own chart (a 10x
from its first candle to its best), never by hand.
"""
from __future__ import annotations

import json
import time
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path

from .sources import DEX, get_json
from .swing import CANDLE_S, Position, SwingRules, entry_signal, step_exit

GECKO = "https://api.geckoterminal.com/api/v2/networks/solana"
GEM_MULTIPLE = 10


# ---------------- data ----------------
class Fetcher:
    """GeckoTerminal allows ~30 calls a minute: space calls out and cache everything on disk."""

    def __init__(self, folder: Path, refresh: bool = False, gap_s: float = 2.2):
        self.folder, self.refresh, self.gap, self.last = folder, refresh, gap_s, 0.0
        folder.mkdir(parents=True, exist_ok=True)

    def get(self, url: str, name: str):
        path = self.folder / name
        if path.exists() and not self.refresh:
            return json.loads(path.read_text())
        for attempt in range(4):
            time.sleep(max(0, self.last + self.gap - time.time()))
            self.last = time.time()
            try:
                data = get_json(url, timeout=25)
                path.write_text(json.dumps(data))
                return data
            except Exception:
                time.sleep(10 * (attempt + 1))  # rate limited: back off
        return None


def pool_list(f: Fetcher) -> list[dict]:
    """Candidate pools: (address, name, token, fdv, price, liquidity, source)."""
    sources = [("trending", f"{GECKO}/trending_pools?page={p}") for p in (1, 2, 3)]
    sources += [("busiest", f"{GECKO}/pools?sort=h24_volume_usd_desc&page={p}") for p in (1, 2)]
    sources += [("launchpad", f"{GECKO}/dexes/pumpswap/pools?sort=h24_tx_count_desc&page={p}") for p in (1, 2, 3, 4)]
    seen, out = set(), []
    for tag, url in sources:
        data = f.get(url, "list_" + "".join(ch for ch in url.split("solana/")[1] if ch.isalnum()) + ".json")
        for p in (data or {}).get("data") or []:
            a, rel = p["attributes"], p["relationships"]
            base = rel["base_token"]["data"]["id"].split("_", 1)[1]
            quote = rel["quote_token"]["data"]["id"].split("_", 1)[1]
            if base in seen or base in STABLE_OR_MAJOR or quote not in STABLE_OR_MAJOR:
                continue
            seen.add(base)
            out.append({"pool": a["address"], "name": a["name"], "token": base, "source": tag,
                        "fdv": float(a.get("fdv_usd") or 0), "price": float(a.get("base_token_price_usd") or 0),
                        "liq": float(a.get("reserve_in_usd") or 0), "created": a.get("pool_created_at")})
    return out


def search_pools(f: Fetcher, queries: list[str]) -> list[dict]:
    """Topical coins by name (DexScreener search), e.g. a coin from today's news."""
    out = []
    for q in queries:
        data = f.get(f"{DEX}/latest/dex/search?q={urllib.parse.quote(q)}", f"search_{q}.json")
        pairs = [p for p in (data or {}).get("pairs") or [] if p.get("chainId") == "solana"
                 and (p.get("quoteToken") or {}).get("address") in STABLE_OR_MAJOR]
        pairs.sort(key=lambda p: (p.get("liquidity") or {}).get("usd") or 0, reverse=True)
        for p in pairs[:3]:
            out.append({"pool": p["pairAddress"], "name": f"{p['baseToken']['symbol']} / {p['quoteToken']['symbol']}",
                        "token": p["baseToken"]["address"], "source": f"search:{q}",
                        "fdv": float(p.get("fdv") or 0), "price": float(p.get("priceUsd") or 0),
                        "liq": float((p.get("liquidity") or {}).get("usd") or 0), "created": None})
    return out


STABLE_OR_MAJOR = {"So11111111111111111111111111111111111111112",          # SOL
                   "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",          # USDC
                   "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"}          # USDT


def candles(f: Fetcher, pool: str) -> list[list[float]]:
    data = f.get(f"{GECKO}/pools/{pool}/ohlcv/minute?aggregate=15&limit=1000&currency=usd", f"ohlcv_{pool}.json")
    rows = (((data or {}).get("data") or {}).get("attributes") or {}).get("ohlcv_list") or []
    return sorted(([float(x) for x in r] for r in rows), key=lambda r: r[0])


# ---------------- simulated account ----------------
@dataclass
class Account:
    """A FOMO-style app account: fee per side (gas included), price impact from pool size."""
    cash: float = 1000.0
    fee_pct: float = 1.0
    risk_pct: float = 2.0          # a stop-loss costs this much of the account
    max_position_pct: float = 25.0
    max_liq_pct: float = 1.0
    max_open: int = 6
    fixed_usd: float = 0.0         # > 0: every buy is this size (still capped by pool depth and cash)
    fills: list = field(default_factory=list)

    def size(self, equity: float, stop_pct: float, liq: float) -> float:
        if self.fixed_usd > 0:
            return max(0.0, min(self.fixed_usd, liq * self.max_liq_pct / 100, self.cash))
        return max(0.0, min(equity * self.risk_pct / 100 / (abs(stop_pct) / 100), equity * self.max_position_pct / 100,
                            liq * self.max_liq_pct / 100, self.cash))

    def buy(self, usd: float, price: float, liq: float) -> tuple[float, float]:
        fee = usd * self.fee_pct / 100
        q = max(liq / 2, 1.0)
        spend = usd - fee
        qty = spend / (price * (1 + spend / q))
        self.cash -= usd
        return qty, fee

    def sell(self, qty: float, price: float, liq: float) -> tuple[float, float]:
        value, q = qty * price, max(liq / 2, 1.0)
        out = value * q / (q + value)
        fee = out * self.fee_pct / 100
        self.cash += out - fee
        return out - fee, fee


def run(coins: list[dict], rules: SwingRules | None = None, account: Account | None = None) -> dict:
    """Simulate every coin on one shared clock and one account."""
    rules, acct = rules or SwingRules(), account or Account()
    start = acct.cash
    times = sorted({c[0] for coin in coins for c in coin["candles"]})
    index = [{c[0]: i for i, c in enumerate(coin["candles"])} for coin in coins]
    caches = [{} for _ in coins]
    open_pos: dict[int, Position] = {}
    pending: dict[int, str] = {}            # coin -> reason, buy at next candle open
    last_exit: dict[int, int] = {}
    trades, curve, peak, max_dd = [], [], start, 0.0

    def liq_at(n: int, price: float) -> float:
        coin = coins[n]  # pools scale with price: today's depth x (price then / price now)
        return max(coin["liq"] * price / coin["price"], 1000.0) if coin["price"] > 0 else 1000.0

    for t in times:
        for n, coin in enumerate(coins):
            i = index[n].get(t)
            if i is None:
                continue
            c = coin["candles"][i]
            if n in pending:                 # fill yesterday's signal at this open
                reason = pending.pop(n)
                equity = acct.cash + sum(p.qty * coins[m]["candles"][index[m].get(t, 0)][4] if t in index[m] else p.qty * p.high
                                         for m, p in open_pos.items())
                liq = liq_at(n, c[1])
                usd = acct.size(equity, rules.stop_pct, liq)
                if usd >= 5 and len(open_pos) < acct.max_open:
                    qty, fee = acct.buy(usd, c[1], liq)
                    open_pos[n] = Position(entry=c[1], opened=i, cost_usd=usd, qty=qty, high=c[1])
                    trades.append({"coin": coin["symbol"], "gem": coin["gem"], "opened": t, "entry": c[1], "cost": usd,
                                   "why": reason, "exits": [], "fees": fee})
            pos = open_pos.get(n)
            if pos:
                trade = next(tr for tr in reversed(trades) if tr["coin"] == coin["symbol"] and "closed" not in tr)
                for share, price, why in step_exit(pos, c, i, rules):
                    qty = pos.qty * min(1.0, share / pos.left) if pos.left > 0 else 0
                    got, fee = acct.sell(qty, price, liq_at(n, price))
                    pos.qty -= qty
                    pos.left -= share
                    pos.proceeds += got
                    trade["fees"] += fee
                    trade["exits"].append({"t": t, "price": price, "share": round(share, 3), "why": why})
                    if why.startswith("trim"):
                        pos.trims += 1
                if pos.left <= 1e-9 or pos.qty <= 1e-12:
                    trade.update(closed=t, pnl=round(pos.proceeds - pos.cost_usd, 2),
                                 pnl_pct=round(100 * (pos.proceeds / pos.cost_usd - 1), 1),
                                 held_h=round((t - trade["opened"]) / 3600, 1))
                    del open_pos[n]
                    last_exit[n] = i
                else:
                    pos.high = max(pos.high, c[4])
            elif n not in pending and i + 1 < len(coin["candles"]) and \
                    i - last_exit.get(n, -10 ** 9) >= rules.reentry_wait_h * 4:
                ok, why = entry_signal(coin["candles"], i, coin["supply"], rules, caches[n])
                if ok:
                    pending[n] = why
        held = 0.0
        for m, p in open_pos.items():
            j = index[m].get(t)
            held += p.qty * (coins[m]["candles"][j][4] if j is not None else p.high)
        equity = acct.cash + held
        peak = max(peak, equity)
        max_dd = max(max_dd, 1 - equity / peak)
        curve.append((t, round(equity, 2)))

    for m, p in open_pos.items():  # still holding at the end: mark at the last price
        trade = next(tr for tr in reversed(trades) if tr["coin"] == coins[m]["symbol"] and "closed" not in tr)
        last = coins[m]["candles"][-1][4]
        value = p.proceeds + p.qty * last
        trade.update(open_at_end=True, pnl=round(value - p.cost_usd, 2), pnl_pct=round(100 * (value / p.cost_usd - 1), 1),
                     held_h=round((coins[m]["candles"][-1][0] - trade["opened"]) / 3600, 1))
    final = curve[-1][1] if curve else start
    done = [tr for tr in trades if "pnl" in tr]
    wins = [tr for tr in done if tr["pnl"] > 0]
    return {"start": start, "final": final, "return_pct": round(100 * (final / start - 1), 1),
            "max_drawdown_pct": round(100 * max_dd, 1), "trades": trades, "curve": curve,
            "win_rate_pct": round(100 * len(wins) / len(done), 1) if done else None,
            "fees": round(sum(tr["fees"] for tr in trades), 2),
            "days": round((times[-1] - times[0]) / 86400, 1) if times else 0}


def load_coins(f: Fetcher, extra_queries: list[str]) -> list[dict]:
    coins = []
    for p in pool_list(f) + search_pools(f, extra_queries):
        if p["price"] <= 0 or p["fdv"] <= 0:
            continue
        cs = candles(f, p["pool"])
        if len(cs) < 48:
            continue
        first, best = cs[0][1] or cs[0][4], max(c[2] for c in cs)
        coins.append({"symbol": p["name"].split(" / ")[0], "pool": p["pool"], "token": p["token"], "source": p["source"],
                      "candles": cs, "supply": p["fdv"] / p["price"], "price": p["price"], "liq": p["liq"],
                      "best_multiple": round(best / first, 1) if first > 0 else 0,
                      "gem": first > 0 and best / first >= GEM_MULTIPLE})
    return coins


def report(res: dict, coins: list[dict]) -> str:
    tr = res["trades"]
    lines = [f"# Swing bot backtest", "",
             f"{len(coins)} coins ({sum(c['gem'] for c in coins)} gems that went {GEM_MULTIPLE}x+ at some point), "
             f"{res['days']} days of 15-minute candles.", "",
             f"- Start ${res['start']:,.2f} → end ${res['final']:,.2f} (**{res['return_pct']:+.1f}%**)",
             f"- {len(tr)} trades, win rate {res['win_rate_pct']}%, fees ${res['fees']:,.2f}, "
             f"worst drop from a high {res['max_drawdown_pct']}%", ""]
    for label, group in (("Gems", [t for t in tr if t["gem"]]), ("Normal coins", [t for t in tr if not t["gem"]])):
        if group:
            lines.append(f"- {label}: {len(group)} trades, {sum(t['pnl'] for t in group):+,.2f} USD")
    lines += ["", "| coin | gem | bought | held | result | exits | why it bought |", "|---|---|---|---|---|---|---|"]
    for t in sorted(tr, key=lambda t: t["opened"]):
        ex = "; ".join(f"{e['why']} ({e['share'] * 100:.0f}%)" for e in t["exits"]) or "still holding"
        lines.append(f"| {t['coin']} | {'yes' if t['gem'] else ''} | {time.strftime('%m-%d %H:%M', time.gmtime(t['opened']))} UTC "
                     f"| {t['held_h']}h | {t['pnl']:+,.2f} ({t['pnl_pct']:+.0f}%) | {ex} | {t['why']} |")
    skipped = [c for c in coins if c["gem"] and not any(t["coin"] == c["symbol"] for t in tr)]
    if skipped:
        lines += ["", "Gems the bot never bought: " + ", ".join(f"{c['symbol']} ({c['best_multiple']}x)" for c in skipped)]
    return "\n".join(lines)


def main(folder: Path, refresh: bool = False, queries: list[str] | None = None) -> tuple[dict, list[dict], str]:
    f = Fetcher(folder / "charts", refresh)
    coins = load_coins(f, queries or ["gta6", "gta vi", "cat"])
    res = run(coins)
    text = report(res, coins)
    (folder / "backtest-report.md").write_text(text, encoding="utf-8")
    (folder / "backtest-result.json").write_text(json.dumps({**res, "coins": [
        {k: v for k, v in c.items() if k != "candles"} for c in coins]}, default=str), encoding="utf-8")
    return res, coins, text
