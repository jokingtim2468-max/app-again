"""Auto-improve: backtest the swing rules on fresh charts and adopt a better set when it proves
itself on data it was not chosen on.

How a run works (once a day, in the background, or on demand from Health):
1. Download fresh 15-minute charts (trending, busiest and launchpad pools; slowly, so the live
   scanner keeps its share of GeckoTerminal's rate limit).
2. Split time: the first TRAIN_SHARE of the period picks, the rest only judges.
3. Try the current rules and a set of variations (entry: breakout distance, volume burst, max 4h
   gain; exits: first sale, stop, trailing stop) in the same $100 account at $25 a trade, with
   fees and price impact, buying at the next candle's open.
4. The best on the early part is then run on the later part. It is adopted only if there it
   beats the current rules by MIN_EDGE_PCT points of return, makes at least MIN_TRADES trades and
   does not draw down much deeper. Otherwise nothing changes.
5. Every run is written to reports/autotune-*.md; an adopted change is announced in the app with
   its numbers and can be undone with one click (the previous values are kept).

The user asked for automatic improvement (2026-11-12); the held-out check is what keeps it from
tuning itself onto noise.
"""
from __future__ import annotations

import dataclasses
import itertools
import json
import random
import time
from pathlib import Path

from . import backtest, swing
from .config import Config

TRAIN_SHARE = 0.6
MIN_EDGE_PCT = 2.0         # held-out return must beat the current rules by this many points
MIN_TRADES = 5             # ...on at least this many held-out trades
MAX_EXTRA_DRAWDOWN = 10.0  # ...without a drawdown this many points deeper
CANDIDATES = 40            # variations tried per run (plus the current rules)

ENTRY_KEYS = ("breakout_within_pct", "vol_ratio", "max_4h_gain_pct")


def rules_from_cfg(cfg: Config) -> swing.SwingRules:
    """The swing rules the live app uses: defaults, plus tuned entry values, plus the exits from
    Settings. Live scanning and every backtest go through here, so they cannot drift apart."""
    from .tracker import trim_ladder
    entry = {k: v for k, v in (cfg.swing_entry or {}).items() if k in ENTRY_KEYS}
    trims = trim_ladder(dataclasses.replace(cfg, trims=cfg.swing_trims))
    return swing.SwingRules(**entry, trims=trims or swing.SwingRules().trims, stop_pct=cfg.swing_stop_loss_pct,
                            trail_arm_pct=cfg.swing_trail_arm_pct, trail_drop_pct=cfg.swing_trail_drop_pct,
                            max_hold_h=cfg.swing_track_hours)


def apply_rules(cfg: Config, r: swing.SwingRules) -> dict:
    """Write rules back into the config. Returns the previous values (for undo)."""
    prev = {"swing_entry": dict(cfg.swing_entry or {}), "swing_trims": list(cfg.swing_trims),
            "swing_stop_loss_pct": cfg.swing_stop_loss_pct, "swing_trail_drop_pct": cfg.swing_trail_drop_pct}
    cfg.swing_entry = {k: getattr(r, k) for k in ENTRY_KEYS}
    cfg.swing_trims = [f"{g:g}:{s * 100:g}" for g, s in r.trims]
    cfg.swing_stop_loss_pct = r.stop_pct
    cfg.swing_trail_drop_pct = r.trail_drop_pct
    return prev


def variations(base: swing.SwingRules, n: int, seed: int) -> list[swing.SwingRules]:
    grid = {"breakout_within_pct": [5, 10, 15], "vol_ratio": [1.3, 1.5, 2.0], "max_4h_gain_pct": [100, 150, 250],
            "first_trim": [100, 150, 200], "stop_pct": [-25, -30, -40], "trail_drop_pct": [25, 30, 40]}
    combos = list(itertools.product(*grid.values()))
    random.Random(seed).shuffle(combos)
    out = []
    for vals in combos[:n]:
        v = dict(zip(grid, vals))
        first = v.pop("first_trim")
        trims = [(first, base.trims[0][1] if base.trims else 0.5)] + [t for t in base.trims[1:] if t[0] > first]
        out.append(dataclasses.replace(base, trims=trims, **v))
    return out


def window(coins: list[dict], start: float, end: float) -> list[dict]:
    """The coins cut to [start, end); coins with too little history in the window are dropped."""
    out = []
    for c in coins:
        cs = [x for x in c["candles"] if start <= x[0] < end]
        if len(cs) >= 48:
            out.append({**c, "candles": cs})
    return out


def score(coins, rules) -> dict:
    res = backtest.run(coins, rules, backtest.Account(cash=100.0, fixed_usd=25.0))
    done = [t for t in res["trades"] if "pnl" in t]
    return {"return_pct": res["return_pct"], "trades": len(done), "dd": res["max_drawdown_pct"],
            "win": res["win_rate_pct"]}


def describe(r: swing.SwingRules) -> str:
    return (f"buy within {r.breakout_within_pct:g}% of the 24h high on {r.vol_ratio:g}x volume, skip if up "
            f">{r.max_4h_gain_pct:g}% in 4h; first sale at {1 + r.trims[0][0] / 100:g}x, stop {r.stop_pct:g}%, "
            f"trailing {r.trail_drop_pct:g}%")


def run(cfg: Config, folder: Path, coins: list[dict] | None = None, now: float | None = None) -> dict:
    """One auto-improve run. Returns {adopted, report, current, best, ...}; changes cfg only if adopted."""
    now = now or time.time()
    if coins is None:
        f = backtest.Fetcher(folder / "charts", refresh=True, gap_s=4.0)
        coins = backtest.load_coins(f, [])
    times = sorted({x[0] for c in coins for x in c["candles"]})
    if len(times) < 200:
        return {"adopted": False, "report": "Not enough chart history downloaded to test anything.", "coins": len(coins)}
    cut = times[int(len(times) * TRAIN_SHARE)]
    train, test = window(coins, times[0], cut), window(coins, cut, times[-1] + 1)
    current = rules_from_cfg(cfg)
    tried = [(current, score(train, current))]
    for r in variations(current, CANDIDATES, seed=int(now // 86400)):
        tried.append((r, score(train, r)))
    eligible = [(r, s) for r, s in tried if s["trades"] >= MIN_TRADES]
    best, best_train = max(eligible or tried, key=lambda x: x[1]["return_pct"])
    cur_test, best_test = score(test, current), score(test, best)
    adopted = (best is not current and best_test["trades"] >= MIN_TRADES
               and best_test["return_pct"] >= cur_test["return_pct"] + MIN_EDGE_PCT
               and best_test["dd"] <= cur_test["dd"] + MAX_EXTRA_DRAWDOWN)
    day = lambda t: time.strftime("%b %d %H:%M", time.gmtime(t))
    lines = [f"# Auto-improve run {time.strftime('%Y-%m-%d %H:%M', time.localtime(now))}", "",
             f"{len(coins)} coins. Picked on {day(times[0])} - {day(cut)} ({len(train)} coins), "
             f"judged on {day(cut)} - {day(times[-1])} ({len(test)} coins). $100 account, $25 a trade, fees included.", "",
             f"Current rules: {describe(current)}",
             f"  picking period: {tried[0][1]['return_pct']:+.1f}% on {tried[0][1]['trades']} trades",
             f"  judging period: {cur_test['return_pct']:+.1f}% on {cur_test['trades']} trades, worst drop {cur_test['dd']:.0f}%", "",
             f"Best of {len(tried) - 1} variations on the picking period: {describe(best)}",
             f"  picking period: {best_train['return_pct']:+.1f}% on {best_train['trades']} trades",
             f"  judging period: {best_test['return_pct']:+.1f}% on {best_test['trades']} trades, worst drop {best_test['dd']:.0f}%", ""]
    prev = None
    if adopted:
        prev = apply_rules(cfg, best)
        lines.append(f"ADOPTED: it beat the current rules by {best_test['return_pct'] - cur_test['return_pct']:.1f} points "
                     "on data it was not chosen on. Undo in Health if you disagree.")
    elif best is current:
        lines.append("Kept the current rules: no variation did better even on the picking period.")
    else:
        lines.append(f"Kept the current rules: the best variation did not beat them by {MIN_EDGE_PCT:g}+ points on "
                     f"{MIN_TRADES}+ trades in the judging period (likely luck on the picking period).")
    text = "\n".join(lines)
    try:
        (folder / "reports").mkdir(parents=True, exist_ok=True)
        (folder / "reports" / f"autotune-{time.strftime('%Y-%m-%d', time.localtime(now))}.md").write_text(text, encoding="utf-8")
    except OSError:
        pass
    return {"adopted": adopted, "report": text, "prev": prev, "at": now, "coins": len(coins),
            "current_test": cur_test, "best_test": best_test, "best": describe(best)}
