"""Learn which calls to skip, from the bot's own closed calls.

Each closed call is joined with what the bot saw when it made the call (the "eval" line in the
decision log): score, category, the 1-hour run already made, liquidity, Dex paid. Candidate buy
filters (a higher migration score, skip coins already up a lot in the last hour, a minimum
liquidity, require Dex paid) are tried on the OLDER calls; the best one is adopted only if, on the
NEWER calls it was not chosen on, the calls it would still have made average at least MIN_EDGE
points better than all of them, with at least MIN_KEPT calls left. Otherwise nothing changes.

Filters only ever remove calls; the data cannot show what a skipped coin would have done, so the
bot never loosens itself. Every run is written to reports/learn-*.md; a change is announced and
can be undone (Health / Backtests).
"""
from __future__ import annotations

import itertools
import time
from pathlib import Path

from . import specialists

TRAIN_SHARE = 0.6
MIN_SAMPLES = 20      # closed calls with known conditions before anything is judged
MIN_KEPT = 5          # held-out calls a filter must still make
MIN_EDGE = 5.0        # points of average result it must add on held-out calls

GRID = {"min_score_migrated": [None, 50, 55, 60], "max_c1h": [None, 300, 150, 80],
        "min_liq": [None, 20_000, 30_000], "require_paid": [False, True],
        # trader population over the last hour: buy vs sell transactions (DexScreener), not wallets
        "min_buy_ratio_1h": [None, 1.2, 1.5], "min_buyers_1h": [None, 50, 150]}


def passes(filters: dict, f: dict) -> bool:
    """Would a call with these conditions get through these filters?
    f: category, score, c1h, liq, dex_paid, buyers_1h, sellers_1h. A filter only removes a call when the
    figure it checks is known and fails it; a call with no population figures is never removed by it."""
    if not filters:
        return True
    if filters.get("min_score_migrated") is not None and f.get("category") == "MIGRATED" \
            and (f.get("score") or 0) < filters["min_score_migrated"]:
        return False
    if filters.get("max_c1h") is not None and (f.get("c1h") or 0) > filters["max_c1h"]:
        return False
    if filters.get("min_liq") is not None and (f.get("liq") or 0) < filters["min_liq"]:
        return False
    if filters.get("require_paid") and not f.get("dex_paid"):
        return False
    buys, sells = f.get("buyers_1h"), f.get("sellers_1h")
    if filters.get("min_buy_ratio_1h") is not None and buys is not None and sells is not None \
            and buys + sells > 0 and buys < filters["min_buy_ratio_1h"] * sells:
        return False
    if filters.get("min_buyers_1h") is not None and buys is not None and buys < filters["min_buyers_1h"]:
        return False
    return True


def dataset(calls: list[dict], decision_rows: list[dict]) -> list[dict]:
    """Closed calls with the conditions seen when they were made (calls without a logged read are skipped)."""
    reads: dict[str, list[dict]] = {}
    for r in decision_rows:
        if r.get("kind") == "eval" and r.get("level"):
            reads.setdefault(r["addr"], []).append(r)
    out = []
    for c in calls:
        if c["status"] == "open" or c["category"] in ("MY BAG", "SWING", "CELEB") or c["result_pct"] is None:
            continue
        near = [r for r in reads.get(c["address"], []) if abs(r["t"] - c["called_at"]) <= 180]
        if not near:
            continue
        r = min(near, key=lambda r: abs(r["t"] - c["called_at"]))
        out.append({"t": c["called_at"], "symbol": c["symbol"], "result": c["result_pct"], "category": c["category"],
                    "score": c["score"], "c1h": r.get("c1h"), "liq": r.get("liq"),
                    "buyers_1h": r.get("buyers_1h"), "sellers_1h": r.get("sellers_1h"),
                    "votes": r.get("votes"), "vote_adj": r.get("vote_adj"),
                    "dex_paid": any("Dex paid" in x for x in r.get("reasons") or [])})
    return sorted(out, key=lambda x: x["t"])


def _avg(xs):
    return sum(xs) / len(xs) if xs else 0.0


def judge(rows: list[dict], filters: dict) -> dict:
    kept = [x["result"] for x in rows if passes(filters, x)]
    return {"kept": len(kept), "of": len(rows), "avg": round(_avg(kept), 2),
            "win": round(100 * sum(1 for k in kept if k > 0) / len(kept), 1) if kept else 0.0}


def describe(f: dict) -> str:
    parts = []
    if f.get("min_score_migrated") is not None:
        parts.append(f"migration calls need score {f['min_score_migrated']}+")
    if f.get("max_c1h") is not None:
        parts.append(f"skip coins already up more than {f['max_c1h']}% in the last hour")
    if f.get("min_liq") is not None:
        parts.append(f"liquidity at least ${f['min_liq']:,.0f}")
    if f.get("require_paid"):
        parts.append("Dex paid only")
    if f.get("min_buy_ratio_1h") is not None:
        parts.append(f"buy transactions at least {f['min_buy_ratio_1h']:g}x the sell transactions over 1h")
    if f.get("min_buyers_1h") is not None:
        parts.append(f"at least {f['min_buyers_1h']} buy transactions in the last hour")
    return "; ".join(parts) or "no extra filters"


def run(calls: list[dict], decision_rows: list[dict], current: dict, folder: Path | None = None,
        now: float | None = None) -> dict:
    """One learning run. Returns {adopted, filters, report, ...}. Never changes anything itself."""
    now = now or time.time()
    rows = dataset(calls, decision_rows)
    if len(rows) < MIN_SAMPLES:
        text = (f"# Learn run {time.strftime('%Y-%m-%d %H:%M', time.localtime(now))}\n\n"
                f"Only {len(rows)} closed calls have a logged read so far; learning starts at {MIN_SAMPLES}.")
        _save(folder, now, text)
        return {"adopted": False, "report": text, "samples": len(rows)}
    cut = int(len(rows) * TRAIN_SHARE)
    train, test = rows[:cut], rows[cut:]
    tried = []
    for vals in itertools.product(*GRID.values()):
        f = {k: v for k, v in zip(GRID, vals) if v not in (None, False)}
        s = judge(train, f)
        if s["kept"] >= max(MIN_KEPT, int(0.25 * len(train))):
            tried.append((f, s))
    base_train, base_test = judge(train, {}), judge(test, {})
    cur_test = judge(test, current or {})
    best, best_train = max(tried, key=lambda x: (x[1]["avg"], x[1]["kept"])) if tried else ({}, base_train)
    best_test = judge(test, best)
    adopted = (best != (current or {}) and best_test["kept"] >= MIN_KEPT
               and best_test["avg"] >= max(base_test["avg"], cur_test["avg"]) + MIN_EDGE)
    lines = [f"# Learn run {time.strftime('%Y-%m-%d %H:%M', time.localtime(now))}", "",
             f"{len(rows)} closed calls with the conditions logged when they were made. Picked on the older "
             f"{len(train)}, judged on the newer {len(test)}.", "",
             f"All calls: older {base_train['avg']:+.1f}% avg ({base_train['win']:.0f}% won), "
             f"newer {base_test['avg']:+.1f}% avg ({base_test['win']:.0f}% won).",
             f"Current filters ({describe(current or {})}): newer {cur_test['avg']:+.1f}% avg on {cur_test['kept']} calls.", "",
             f"Best filter on the older calls: {describe(best)}",
             f"  older: kept {best_train['kept']}/{best_train['of']}, {best_train['avg']:+.1f}% avg, {best_train['win']:.0f}% won",
             f"  newer: kept {best_test['kept']}/{best_test['of']}, {best_test['avg']:+.1f}% avg, {best_test['win']:.0f}% won", ""]
    if adopted:
        lines.append(f"ADOPTED: on calls it was not chosen on it beat the rest by "
                     f"{best_test['avg'] - max(base_test['avg'], cur_test['avg']):.1f} points. Undo in Health if you disagree.")
    else:
        lines.append(f"Kept the current filters: the best one did not add {MIN_EDGE:g}+ points on {MIN_KEPT}+ newer calls.")
    text = "\n".join(lines)
    _save(folder, now, text)
    return {"adopted": adopted, "filters": best, "report": text, "best_test": best_test,
            "current_test": cur_test, "all_test": base_test, "samples": len(rows), "describe": describe(best)}


def _save(folder: Path | None, now: float, text: str, kind: str = "learn") -> None:
    if not folder:
        return
    try:
        (folder / "reports").mkdir(parents=True, exist_ok=True)
        stamp = '%Y-%m-%d %H%M' if kind == "check" else '%Y-%m-%d'
        (folder / "reports" / f"{kind}-{time.strftime(stamp, time.localtime(now))}.md").write_text(text, encoding="utf-8")
    except OSError:
        pass


# ---------------- learning when to sell, from real recorded price paths ----------------
EXIT_GRID = {"lock_after_pct": [25, 40, 60], "lock_share": [0.4, 0.5, 0.65], "trail_drop_pct": [20, 25, 35],
             "stop_loss_pct": [-20, -25, -30],
             "exit_on_sellers_ratio": [None, 2.0, 3.0]}   # sell when 5m sellers outnumber buyers this much, in profit
EXIT_MIN_TRADES = 12      # closed calls with a recorded path before exits are judged
EXIT_MIN_EDGE = 3.0       # points of average result a new set must add on newer trades
EXIT_KEYS = tuple(EXIT_GRID)


def paths(calls: list[dict], decision_rows: list[dict], max_points: int = 400) -> list[dict]:
    """Closed fast calls with their recorded price path (decision-log 'pos' lines, every ~10s). Each point is
    (time, price, buyers_5m, sellers_5m); the trader counts are None on lines logged before they existed."""
    by_addr: dict[str, list[tuple]] = {}
    for r in decision_rows:
        if r.get("kind") == "pos" and r.get("price"):
            by_addr.setdefault(r["addr"], []).append((r["t"], r["price"], r.get("buyers_5m"), r.get("sellers_5m")))
    out = []
    for c in calls:
        if c["status"] == "open" or c["category"] in ("MY BAG", "SWING", "CELEB") or not c.get("closed_at"):
            continue
        pts = [p for p in by_addr.get(c["address"], []) if c["called_at"] <= p[0] <= c["closed_at"] + 6 * 3600]
        if len(pts) < 20:
            continue
        step = max(1, len(pts) // max_points)
        out.append({"t": c["called_at"], "symbol": c["symbol"], "entry": c["entry_price"], "path": pts[::step],
                    "actual": c["result_pct"], "peak": max(p[1] for p in pts) / c["entry_price"] * 100 - 100,
                    "category": c.get("category") or ""})
    return sorted(out, key=lambda x: x["t"])


def _kernel(entry: float, called_at: float, path: list, rc, ladder: list, cfg, round_cost: float,
            expire_s: float, take_pct: float, trail_arm: float) -> tuple[float | None, float, float, float, float]:
    """The sell rules of tracker.advance run on one recorded path, inlined for speed (the exit search runs it
    hundreds of thousands of times). Same arithmetic, same order, same results: PerfTests pins it to advance.
    Returns (result % if the call closed on the path, else None, realized, remaining, last price)."""
    lock_after = getattr(rc, "lock_after_pct", 1e9)
    lock_share = getattr(rc, "lock_share", 0)
    stop_base = rc.stop_loss_pct
    breakeven = cfg.breakeven_after_trim
    drop_mult = 1 - rc.trail_drop_pct / 100
    ratio = getattr(rc, "exit_on_sellers_ratio", None)
    last_price, peak, remaining, realized, done = entry, entry, 1.0, 0.0, 0
    n_ladder = len(ladder)
    for point in path:
        when, price = point[0], point[1]
        last = price if price and price > 0 else last_price
        pct = (last / entry - 1) * 100
        peak = max(peak, last)
        peak_pct = (peak / entry - 1) * 100
        while n_ladder and done < n_ladder and remaining > 1e-9 and pct >= ladder[done][0]:
            share = min(ladder[done][1], remaining)
            realized += share * pct
            remaining -= share
            done += 1
        stop = max(stop_base, 0.0) if done and breakeven else stop_base
        if remaining <= 1e-9:
            status = "tp"
        elif not n_ladder and pct >= take_pct:
            status, pct = "tp", take_pct
        elif pct <= stop:
            status = "sl"
        elif peak_pct >= lock_after and pct <= peak_pct * lock_share:
            status = "trail"
        elif peak_pct >= trail_arm and last <= peak * drop_mult:
            status = "trail"
        elif ratio and len(point) > 3 and point[2] is not None and point[3] is not None \
                and pct > 0 and point[2] + point[3] > 0 and point[3] > ratio * point[2]:
            status = "sellers"
        elif when - called_at >= expire_s:
            status = "expired"
        else:
            status = "open"
        last_price = last
        if status != "open":
            realized += remaining * pct
            remaining = 0.0
            return realized - round_cost, realized, remaining, last, peak
    return None, realized, remaining, last_price, peak


def replay(trades: list[dict], cfg, category: str | None = None) -> list[float]:
    """Result % of each trade if sold by cfg's rules: the bot's own sell rules (the same arithmetic as
    tracker.advance, which the live Tracker runs) applied to the recorded path. Each trade is recorded as its call
    category (trade["category"], or `category` when given), so that category's own sell settings from
    cfg.exit_by_category apply, the same as live."""
    from .tracker import exits_for, trim_ladder
    ladder = trim_ladder(cfg)
    take_pct, trail_arm = cfg.take_profit_pct, cfg.trail_arm_pct
    round_cost, expire_s = cfg.round_trip_cost_pct, cfg.track_hours * 3600
    rules: dict[str, object] = {}
    results = []
    for tr in trades:
        cat = category if category is not None else (tr.get("category") or "")
        if cat not in rules:
            rules[cat] = exits_for(cfg, cat)
        entry = tr["entry"]
        res, realized, remaining, last, _ = _kernel(entry, tr["t"], tr["path"], rules[cat], ladder, cfg, round_cost,
                                                    expire_s, take_pct, trail_arm)
        if res is None:   # path ended with the call still open: mark it at the last price
            last_p = tr["path"][-1][1]
            res = realized + remaining * (last_p / entry * 100 - 100) - round_cost
        results.append(res)
    return results


# The call types the sell rules are learned for. Any other category sells by the global rules.
EXIT_CATEGORIES = ("LAUNCH", "MIGRATED", "NEW PAIR")


def _exit_search(trades: list[dict], cfg, current: dict, category: str | None) -> dict:
    """Older/newer search over the sell-setting grid for one group of trades. current = the settings in force
    for these trades. category None: the global settings; otherwise the settings of that call type."""
    import dataclasses
    cut = int(len(trades) * TRAIN_SHARE)
    train, test = trades[:cut], trades[cut:]

    memo: dict = {}   # (older/newer, settings) -> results: the same settings are replayed once

    def sim(rows: list[dict], settings: dict) -> list[float]:
        key = (rows is train, tuple(settings[k] for k in EXIT_KEYS))
        if key not in memo:
            if category is None:
                memo[key] = replay(rows, dataclasses.replace(cfg, **settings))
            else:
                own = {**(cfg.exit_by_category or {}), category: settings}
                memo[key] = replay(rows, dataclasses.replace(cfg, exit_by_category=own), category)
        return memo[key]

    tried = []
    for vals in itertools.product(*EXIT_GRID.values()):
        cand = dict(zip(EXIT_KEYS, vals))
        tried.append((cand, _avg(sim(train, cand))))
    best, best_train = max(tried, key=lambda x: x[1])
    cur_test, best_test = sim(test, current), sim(test, best)
    adopted = best != current and _avg(best_test) >= _avg(cur_test) + EXIT_MIN_EDGE
    return {"best": best, "best_train": best_train, "cur_train": _avg(sim(train, current)),
            "cur_test": cur_test, "best_test": best_test, "adopted": adopted,
            "n_train": len(train), "n_test": len(test)}


def run_exits(calls: list[dict], decision_rows: list[dict], cfg, folder: Path | None = None,
              now: float | None = None) -> dict:
    """Pick sell settings on older trades' real paths; adopt only if they win on newer ones. Two passes:
    the global settings (on trades whose call type has no settings of its own), then each call type in
    EXIT_CATEGORIES with at least EXIT_MIN_TRADES trades. A call type's set is adopted only if it beats the
    settings that type sells by now (its own, else the global ones) on its newer trades."""
    from .tracker import exits_for
    now = now or time.time()
    trades = paths(calls, decision_rows)
    head = f"# Sell-rule learn run {time.strftime('%Y-%m-%d %H:%M', time.localtime(now))}\n\n"
    if len(trades) < EXIT_MIN_TRADES:
        text = head + (f"Only {len(trades)} closed calls have a recorded price path so far (recorded every 10s "
                       f"since 0.31); sell rules are learned from {EXIT_MIN_TRADES}.")
        _save(folder, now, text, "sell")
        return {"adopted": False, "report": text, "samples": len(trades), "category_changes": {},
                "exit_by_category": None}
    cat_of = {c["called_at"]: c.get("category", "") for c in calls}
    for tr in trades:
        tr["category"] = cat_of.get(tr["t"], "")
    own = dict(cfg.exit_by_category or {})
    current = {k: getattr(cfg, k) for k in EXIT_KEYS}
    lines = [head.rstrip(), "",
             f"{len(trades)} closed calls with their real price path. Same selling code as live, costs included.", ""]
    glob = [t for t in trades if t["category"] not in own]
    adopted, best, s = False, None, None
    if len(glob) >= EXIT_MIN_TRADES:
        s = _exit_search(glob, cfg, current, None)
        best, adopted = s["best"], s["adopted"]
        lines += [f"Global sell rules, on the {len(glob)} trades that use them. Picked on the older {s['n_train']}, "
                  f"judged on the newer {s['n_test']}.", "",
                  "Biggest give-backs (best gain on the way vs what was banked):"]
        gave_back = sorted(trades, key=lambda x: x["actual"] - x["peak"])[:5]
        lines += [f"  {x['symbol'][:14]:14} peak {x['peak']:+.0f}% -> banked {x['actual']:+.0f}%" for x in gave_back]
        lines += ["", f"Current sell rules ({_desc_exits(current)}): older {s['cur_train']:+.1f}% avg, newer {_avg(s['cur_test']):+.1f}% avg",
                  f"Best on the older trades ({_desc_exits(best)}): older {s['best_train']:+.1f}% avg, newer {_avg(s['best_test']):+.1f}% avg", ""]
        if adopted:
            lines.append(f"ADOPTED: +{_avg(s['best_test']) - _avg(s['cur_test']):.1f} points a trade on trades it was not chosen on. "
                         "Undo in Health if you disagree.")
        else:
            lines.append(f"Kept the current sell rules: the best set did not add {EXIT_MIN_EDGE:g}+ points on newer trades.")
        lines.append("")
    else:
        lines += [f"Global sell rules: only {len(glob)} trades use them so far; they are learned from {EXIT_MIN_TRADES}.", ""]
    category_changes, cat_lines = {}, []
    for cat in EXIT_CATEGORIES:
        ct = [t for t in trades if t["category"] == cat]
        if len(ct) < EXIT_MIN_TRADES:
            cat_lines.append(f"  {cat}: {len(ct)} closed trades with a path; learned from {EXIT_MIN_TRADES}.")
            continue
        cur = {k: getattr(exits_for(cfg, cat), k) for k in EXIT_KEYS}
        cs = _exit_search(ct, cfg, cur, cat)
        cat_lines.append(f"  {cat} ({len(ct)} trades). Now ({_desc_exits(cur)}): newer {_avg(cs['cur_test']):+.1f}% avg. "
                         f"Best on the older trades ({_desc_exits(cs['best'])}): newer {_avg(cs['best_test']):+.1f}% avg"
                         + ("  ADOPTED." if cs["adopted"] else "  Kept the current rules."))
        if cs["adopted"]:
            category_changes[cat] = {"exits": cs["best"], "prev": cur, "describe": _desc_exits(cs["best"]),
                                     "best_test": round(_avg(cs["best_test"]), 2),
                                     "current_test": round(_avg(cs["cur_test"]), 2)}
    if cat_lines:
        lines += ["Per call type (picked on the older trades, judged on the newer):"] + cat_lines + [""]
    new_own = None
    if category_changes:
        new_own = {**own, **{cat: c["exits"] for cat, c in category_changes.items()}}
    text = "\n".join(lines)
    _save(folder, now, text, "sell")
    return {"adopted": adopted, "exits": best, "prev": current, "report": text, "samples": len(trades),
            "best_test": round(_avg(s["best_test"]), 2) if s else None,
            "current_test": round(_avg(s["cur_test"]), 2) if s else None,
            "describe": _desc_exits(best) if best else "", "category_changes": category_changes,
            "exit_by_category": new_own, "prev_exit_by_category": own}

def _desc_exits(e: dict) -> str:
    text = (f"lock {e['lock_share']:.0%} of the best gain once up {e['lock_after_pct']:g}%, "
            f"trail {e['trail_drop_pct']:g}%, stop {e['stop_loss_pct']:g}%")
    if e.get("exit_on_sellers_ratio"):
        text += f", sell when 5m sellers pass {e['exit_on_sellers_ratio']:g}x the buyers"
    return text


# ---------------- learning from misses: the shadow book ----------------
SHADOW_BAND = 10          # coins scoring this close under the call line are shadow-traded
SHADOW_MIN = 10           # closed shadow trades of a kind before it can change anything
SHADOW_EDGE = 5.0         # they must beat the real calls by this many points a trade
FLOORS = {"migration_min_score": 35, "callout_score": 55}


def shadow_kind(ev_score: float, category: str, fresh_migration: bool, cfg) -> str | None:
    """'near' if this uncalled coin is close enough under the call line to shadow-trade."""
    line = cfg.migration_min_score if fresh_migration else cfg.callout_score
    return "near" if line - SHADOW_BAND <= ev_score < line else None


def run_shadow(real: list[dict], shadow: list[dict], cfg, folder: Path | None = None,
               now: float | None = None, days: float = 14) -> dict:
    """Compare the last `days` of shadow trades (calls the bot did NOT make) with its real calls.
    Shadow trades are a forward test - made live, without knowing how the coin would end - so a
    kind that keeps beating the real calls is evidence the bot is too strict there."""
    now = now or time.time()
    since = now - days * 86400
    closed = lambda rows: [r for r in rows if r["status"] != "open" and r["result_pct"] is not None
                           and (r.get("closed_at") or 0) >= since and r["category"] not in ("MY BAG", "SWING", "CELEB")]
    real_c, shadow_c = closed(real), closed(shadow)
    real_avg = _avg([r["result_pct"] for r in real_c])
    groups = {"near:MIGRATED": ("migration_min_score", -5), "near:OTHER": ("callout_score", -5), "filtered": ("entry_filters", None)}
    lines = [f"# Missed-coin learn run {time.strftime('%Y-%m-%d %H:%M', time.localtime(now))}", "",
             f"Real calls closed in the last {days:g} days: {len(real_c)}, {real_avg:+.1f}% avg.",
             "Shadow trades (coins the bot did not call, traded on paper the same way, without alerts):"]
    changes, prev = {}, {}
    for key, (setting, step) in groups.items():
        kind, _, cat = key.partition(":")
        rows = [r for r in shadow_c if r["callers"] == "shadow:" + kind
                and (not cat or (r["category"] == "MIGRATED") == (cat == "MIGRATED"))]
        avg = _avg([r["result_pct"] for r in rows])
        verdict = "not enough yet"
        if len(rows) >= SHADOW_MIN and real_c:
            if avg >= real_avg + SHADOW_EDGE:
                if setting == "entry_filters" and cfg.entry_filters:
                    prev[setting], changes[setting] = dict(cfg.entry_filters), {}
                    verdict = "they beat the real calls: the learned buy filter is removed"
                elif setting != "entry_filters":
                    cur = getattr(cfg, setting)
                    new = max(FLOORS[setting], cur + step)
                    if new < cur:
                        prev[setting], changes[setting] = cur, new
                        verdict = f"they beat the real calls: {setting} {cur:g} -> {new:g}"
                    else:
                        verdict = f"they beat the real calls, but {setting} is already at its floor ({cur:g})"
            else:
                verdict = "not better than the real calls: no change"
        label = {"near:MIGRATED": "near-miss migrations", "near:OTHER": "near-miss regular coins",
                 "filtered": "coins a learned filter stopped"}[key]
        lines.append(f"  {label}: {len(rows)} closed, {avg:+.1f}% avg - {verdict}")
    lines.append("")
    lines.append("ADOPTED: " + ", ".join(f"{k} -> {v}" for k, v in changes.items()) + ". Undo in Health."
                 if changes else "No change.")
    text = "\n".join(lines)
    _save(folder, now, text, "misses")
    return {"adopted": bool(changes), "changes": changes, "prev": prev, "report": text}


# ---------------- learning the specialist weights from logged votes ----------------
WEIGHT_STEPS = (0.5, 1.0, 2.0)   # each specialist's weight is tried at these values


def _line(category: str, cfg) -> float:
    """The call line a call of this category had to pass (the fresh-migration line for MIGRATED)."""
    return cfg.migration_min_score if category == "MIGRATED" else cfg.callout_score


def _norm(w: dict) -> dict:
    """Weights scaled to average 1 (the vote average does not change when they are scaled)."""
    total = sum(w.values())
    if total <= 0:
        return {k: 1.0 for k in w}
    return {k: round(v * len(w) / total, 3) for k, v in w.items()}


def _kept_score(row: dict, weights: dict) -> float | None:
    """The call score this call would have had under these weights: the vote under them plus the
    bonuses and penalties that were logged with it. None when no specialist could be measured."""
    vote = specialists.combine(row["votes"], weights)
    return None if vote is None else vote + (row.get("vote_adj") or 0.0)


def _vote_passes(row: dict, cfg) -> bool:
    """With the specialists on, does this call still reach its call line under cfg's weights? Calls
    with no logged votes (logged before the specialists) are not judged by this."""
    if not cfg.specialists_on or not row.get("votes"):
        return True
    score = _kept_score(row, cfg.specialist_weights)
    return score is None or score >= _line(row["category"], cfg)


def weight_rows(calls: list[dict], decision_rows: list[dict]) -> list[dict]:
    """Closed calls that have their logged specialist votes (the rows the weights can be judged on)."""
    return [x for x in dataset(calls, decision_rows) if x.get("votes") and x.get("vote_adj") is not None]


def judge_weights(rows: list[dict], weights: dict, cfg) -> dict:
    kept = []
    for x in rows:
        score = _kept_score(x, weights)
        if score is not None and score >= _line(x["category"], cfg):
            kept.append(x["result"])
    return {"kept": len(kept), "of": len(rows), "avg": round(_avg(kept), 2),
            "win": round(100 * sum(1 for k in kept if k > 0) / len(kept), 1) if kept else 0.0}


def describe_weights(w: dict) -> str:
    parts = [f"{k.replace('_', ' ')} x{v:g}" for k, v in w.items() if abs(v - 1.0) > 1e-6]
    return ", ".join(parts) or "equal weights"


def run_weights(calls: list[dict], decision_rows: list[dict], cfg, folder: Path | None = None,
                now: float | None = None, solo: dict | None = None) -> dict:
    """Try weight sets for the specialists on the OLDER closed calls, judged on the NEWER ones, the same
    way run() judges buy filters. Adopted only if it beats the current weights by MIN_EDGE on newer calls
    with at least MIN_KEPT left. Weights can only drop calls (a call that was not made cannot be added)."""
    now = now or time.time()
    head = f"# Specialist-weights learn run {time.strftime('%Y-%m-%d %H:%M', time.localtime(now))}\n\n"
    rows = weight_rows(calls, decision_rows)
    if len(rows) < MIN_SAMPLES:
        text = head + (f"Only {len(rows)} closed calls have logged specialist votes so far; "
                       f"weights are learned from {MIN_SAMPLES}.")
        _save(folder, now, text, "weights")
        return {"adopted": False, "report": text, "samples": len(rows)}
    cut = int(len(rows) * TRAIN_SHARE)
    train, test = rows[:cut], rows[cut:]
    current = {k: float(cfg.specialist_weights.get(k, 1.0)) for k in specialists.SPECIALISTS}
    tried = []
    for vals in itertools.product(WEIGHT_STEPS, repeat=len(specialists.SPECIALISTS)):
        cand = dict(zip(specialists.SPECIALISTS, vals))
        st = judge_weights(train, cand, cfg)
        if st["kept"] >= max(MIN_KEPT, int(0.25 * len(train))):
            tried.append((cand, st))
    all_test = _avg([x["result"] for x in test])
    cur_test = judge_weights(test, current, cfg)
    if tried:
        best, best_train = max(tried, key=lambda x: (x[1]["avg"], x[1]["kept"]))
    else:
        best, best_train = current, judge_weights(train, current, cfg)
    best_test = judge_weights(test, best, cfg)
    adopted = (_norm(best) != _norm(current) and best_test["kept"] >= MIN_KEPT
               and best_test["avg"] >= max(all_test, cur_test["avg"]) + MIN_EDGE)
    lines = [head.rstrip(), "",
             f"{len(rows)} closed calls with logged specialist votes. Picked on the older {len(train)}, judged on "
             f"the newer {len(test)}.", "",
             f"All calls: newer {all_test:+.1f}% avg.",
             f"Current weights ({describe_weights(current)}): newer {cur_test['avg']:+.1f}% avg on {cur_test['kept']} calls.",
             f"Best weights on the older calls ({describe_weights(_norm(best))}):",
             f"  older: kept {best_train['kept']}/{best_train['of']}, {best_train['avg']:+.1f}% avg, {best_train['win']:.0f}% won",
             f"  newer: kept {best_test['kept']}/{best_test['of']}, {best_test['avg']:+.1f}% avg, {best_test['win']:.0f}% won", ""]
    if solo:   # the live solo books: each specialist alone. Information only, the adoption rule below is unchanged.
        lines.append("Solo specialists, live books (information only, not used for the decision below):")
        for name, v in solo.items():
            if v.get("trades"):
                avg = v.get("avg_per_trade_usd") or 0.0
                won = v.get("win_rate_pct")
                lines.append(f"  {name}: {v['trades']} closed, {avg:+.2f} $ a trade, "
                             f"{'n/a' if won is None else f'{won:.0f}%'} won")
        if not any(v.get("trades") for v in solo.values()):
            lines.append("  none closed yet")
        lines.append("")
    if adopted:
        lines.append(f"ADOPTED: on calls it was not chosen on it beat the current weights by "
                     f"{best_test['avg'] - cur_test['avg']:.1f} points. Undo in Health if you disagree.")
    else:
        lines.append(f"Kept the current weights: the best set did not add {MIN_EDGE:g}+ points on {MIN_KEPT}+ newer calls.")
    text = "\n".join(lines)
    _save(folder, now, text, "weights")
    return {"adopted": adopted, "weights": _norm(best) if adopted else None, "prev": current,
            "report": text, "best_test": best_test, "current_test": cur_test, "all_test": {"avg": all_test},
            "samples": len(rows), "describe": describe_weights(_norm(best)), "solo": solo or {}}


# ---------------- learning the call line per market mood ----------------
MOOD_STEPS = (0, 5, 10)                       # points added to a call's line in one mood band
MOOD_BANDS = ("risk-on", "normal", "risk-off")   # mood.py labels


def mood_rows(calls: list[dict], decision_rows: list[dict]) -> list[dict]:
    """Closed calls with the market mood logged when they were made (eval lines carry 'mood' from 0.39)."""
    reads: dict[str, list[dict]] = {}
    for r in decision_rows:
        if r.get("kind") == "eval" and r.get("level") and r.get("mood"):
            reads.setdefault(r["addr"], []).append(r)
    out = []
    for c in calls:
        if c["status"] == "open" or c["category"] in ("MY BAG", "SWING", "CELEB") or c["result_pct"] is None:
            continue
        near = [r for r in reads.get(c["address"], []) if abs(r["t"] - c["called_at"]) <= 180]
        if not near:
            continue
        r = min(near, key=lambda r: abs(r["t"] - c["called_at"]))
        out.append({"t": c["called_at"], "result": c["result_pct"], "category": c["category"],
                    "score": c["score"], "mood": r["mood"]})
    return sorted(out, key=lambda x: x["t"])


def judge_mood(rows: list[dict], offsets: dict, cfg) -> dict:
    """The calls that still reach their line when each mood band adds its offset to the line."""
    kept = [x["result"] for x in rows if x["score"] >= _line(x["category"], cfg) + offsets.get(x["mood"], 0)]
    return {"kept": len(kept), "of": len(rows), "avg": round(_avg(kept), 2),
            "win": round(100 * sum(1 for k in kept if k > 0) / len(kept), 1) if kept else 0.0}


def _nonzero(d: dict) -> dict:
    return {k: v for k, v in d.items() if v}


def describe_mood(offsets: dict) -> str:
    parts = [f"{band} calls need {v:g} points more to be called" for band, v in offsets.items() if v]
    return "; ".join(parts) or "no mood change"


def run_mood(calls: list[dict], decision_rows: list[dict], cfg, folder: Path | None = None,
             now: float | None = None) -> dict:
    """Try a call-line offset per market-mood band on the OLDER calls made in that mood, judged on the NEWER
    ones the same way run() judges filters. Offsets only raise the line, so they can only drop calls. Adopted
    only if it beats the current offsets by MIN_EDGE on newer calls with at least MIN_KEPT left."""
    now = now or time.time()
    head = f"# Mood learn run {time.strftime('%Y-%m-%d %H:%M', time.localtime(now))}\n\n"
    rows = mood_rows(calls, decision_rows)
    if len(rows) < MIN_SAMPLES:
        text = head + (f"Only {len(rows)} closed calls have the market mood logged so far; "
                       f"mood offsets are learned from {MIN_SAMPLES}.")
        _save(folder, now, text, "mood")
        return {"adopted": False, "report": text, "samples": len(rows)}
    cut = int(len(rows) * TRAIN_SHARE)
    train, test = rows[:cut], rows[cut:]
    current = {b: int((cfg.mood_offsets or {}).get(b, 0) or 0) for b in MOOD_BANDS}
    tried = []
    for vals in itertools.product(MOOD_STEPS, repeat=len(MOOD_BANDS)):
        cand = dict(zip(MOOD_BANDS, vals))
        st = judge_mood(train, cand, cfg)
        if st["kept"] >= max(MIN_KEPT, int(0.25 * len(train))):
            tried.append((cand, st))
    all_test = _avg([x["result"] for x in test])
    cur_test = judge_mood(test, current, cfg)
    if tried:
        best, best_train = max(tried, key=lambda x: (x[1]["avg"], x[1]["kept"]))
    else:
        best, best_train = current, judge_mood(train, current, cfg)
    best_test = judge_mood(test, best, cfg)
    adopted = (_nonzero(best) != _nonzero(current) and best_test["kept"] >= MIN_KEPT
               and best_test["avg"] >= max(all_test, cur_test["avg"]) + MIN_EDGE)
    counts = ", ".join(f"{b} {sum(1 for x in rows if x['mood'] == b)}" for b in MOOD_BANDS)
    lines = [head.rstrip(), "",
             f"{len(rows)} closed calls with the market mood logged ({counts}). Picked on the older {len(train)}, "
             f"judged on the newer {len(test)}.", "",
             f"All calls: newer {all_test:+.1f}% avg.",
             f"Current offsets ({describe_mood(current)}): newer {cur_test['avg']:+.1f}% avg on {cur_test['kept']} calls.",
             f"Best offsets on the older calls ({describe_mood(best)}):",
             f"  older: kept {best_train['kept']}/{best_train['of']}, {best_train['avg']:+.1f}% avg, {best_train['win']:.0f}% won",
             f"  newer: kept {best_test['kept']}/{best_test['of']}, {best_test['avg']:+.1f}% avg, {best_test['win']:.0f}% won", ""]
    if adopted:
        lines.append(f"ADOPTED: on calls it was not chosen on it beat the current offsets by "
                     f"{best_test['avg'] - cur_test['avg']:.1f} points. Undo in Health if you disagree.")
    else:
        lines.append(f"Kept the current offsets: the best set did not add {MIN_EDGE:g}+ points on {MIN_KEPT}+ newer calls.")
    text = "\n".join(lines)
    _save(folder, now, text, "mood")
    return {"adopted": adopted, "offsets": _nonzero(best) if adopted else None, "prev": dict(cfg.mood_offsets or {}),
            "report": text, "best_test": best_test, "current_test": cur_test, "all_test": {"avg": all_test},
            "samples": len(rows), "describe": describe_mood(best)}


# ---------------- backtest after every training ----------------
VERIFY_SHARE = 0.4        # the newest share of closed calls the whole bot is re-tested on
VERIFY_MIN = 8            # newest calls needed before a check can overrule the learners


def _mood_passes(row: dict, cfg) -> bool:
    """Does the call still clear its line with the mood offset of the band it was made in (row["mood"])?"""
    score = row.get("score")
    if score is None:
        return True
    return score >= _line(row["category"], cfg) + (cfg.mood_offsets or {}).get(row.get("mood"), 0)


def _bot_results(rows: list[dict], path_by_t: dict, cfg) -> list[float]:
    """Result of each call the bot would make with cfg: its buy filters, specialist weights and mood offsets
    decide which calls are made, its sell rules (per call type too) are replayed on the real price path (the
    recorded result if there is no path)."""
    out = []
    for r in rows:
        if not passes(cfg.entry_filters or {}, r) or not _vote_passes(r, cfg) or not _mood_passes(r, cfg):
            continue
        tr = path_by_t.get(r["t"])
        out.append(replay([tr], cfg)[0] if tr else r["result"])
    return out


def verify(calls: list[dict], decision_rows: list[dict], old_cfg, new_cfg, folder: Path | None = None,
           now: float | None = None) -> dict:
    """Backtest the whole bot after a training run: the settings before vs after, on the newest closed
    calls, with the same filter and selling code as live and costs included. ok=False means the
    combination of changes did worse together and should be rolled back."""
    now = now or time.time()
    rows = dataset(calls, decision_rows)
    mood_at = {m["t"]: m["mood"] for m in mood_rows(calls, decision_rows)}
    for r in rows:
        r["mood"] = mood_at.get(r["t"])          # the market mood band the call was made in (mood offsets)
    path_by_t = {p["t"]: p for p in paths(calls, decision_rows)}
    newest = rows[int(len(rows) * (1 - VERIFY_SHARE)):] if rows else []
    old_r, new_r = _bot_results(newest, path_by_t, old_cfg), _bot_results(newest, path_by_t, new_cfg)
    all_r = _bot_results(rows, path_by_t, new_cfg)
    changed = sorted(k for k in set(vars(old_cfg)) if getattr(old_cfg, k) != getattr(new_cfg, k)
                     and k != "autotune_prev" and not k.startswith("swing_")
                     and not k.startswith("coinmodel_"))   # swing rules and the coin model have their own chart backtests
    total = lambda xs: round(sum(xs), 1)
    ok = True
    # status: "unchanged" (nothing to check), "skipped" (too few newest calls to judge), "passed" or "failed"
    status = "unchanged" if not changed else "skipped"
    if changed and len(newest) >= VERIFY_MIN:
        ok = total(new_r) >= total(old_r) and (not new_r or _avg(new_r) >= _avg(old_r) - 1.0)
        status = "passed" if ok else "failed"
    lines = [f"# Backtest after training {time.strftime('%Y-%m-%d %H:%M', time.localtime(now))}", "",
             f"Whole bot re-tested on the newest {len(newest)} of {len(rows)} closed calls "
             f"({sum(1 for r in newest if r['t'] in path_by_t)} with a recorded price path). "
             "Same buy filters and selling code as live, costs included.", "",
             "Changed this run: " + (", ".join(changed) if changed else "nothing"), "",
             f"Before training: {len(old_r)} calls, {_avg(old_r):+.1f}% avg, {total(old_r):+.1f} pts total",
             f"After training:  {len(new_r)} calls, {_avg(new_r):+.1f}% avg, {total(new_r):+.1f} pts total",
             f"Current settings on all {len(rows)} calls: {len(all_r)} made, {_avg(all_r):+.1f}% avg", ""]
    if not changed:
        lines.append("Nothing to check: no learner changed a setting.")
    elif len(newest) < VERIFY_MIN:
        lines.append(f"Too few newest calls ({len(newest)}) to overrule the learners; their own held-out tests stand.")
    elif ok:
        lines.append("PASSED: the new settings together did at least as well as the old ones. Kept.")
    else:
        lines.append("FAILED: the new settings together did worse on the newest calls. ROLLED BACK to the old ones.")
    text = "\n".join(lines)
    _save(folder, now, text, "check")
    score = {"t": now, "calls": len(all_r), "avg": round(_avg(all_r), 2), "newest_avg": round(_avg(new_r), 2),
             "changed": changed, "ok": ok}
    if folder:
        try:
            import json
            (folder / "reports").mkdir(parents=True, exist_ok=True)
            with open(folder / "reports" / "scores.jsonl", "a", encoding="utf-8") as fh:
                fh.write(json.dumps(score) + "\n")
        except OSError:
            pass
    return {"ok": ok, "status": status, "changed": changed, "report": text, "before": round(_avg(old_r), 2),
            "after": round(_avg(new_r), 2), "before_total": total(old_r), "after_total": total(new_r),
            "samples": len(newest)}
