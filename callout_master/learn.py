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
                    "actual": c["result_pct"], "peak": max(p[1] for p in pts) / c["entry_price"] * 100 - 100})
    return sorted(out, key=lambda x: x["t"])


def replay(trades: list[dict], cfg) -> list[float]:
    """Result % of each trade if sold by cfg's rules: runs the bot's own Tracker on the path."""
    from .tracker import Tracker
    t = Tracker(":memory:")
    results = []
    for k, tr in enumerate(trades):
        addr = f"R{k}"
        t.record("solana", addr, tr["symbol"], "", 0, tr["entry"], now=tr["t"])
        res = None
        for point in tr["path"]:
            when, price = point[0], point[1]
            pop = {"buyers_5m": point[2], "sellers_5m": point[3]} if len(point) > 3 else None
            _, closed = t.step("solana", addr, price, cfg, now=when, pop=pop)
            if closed:
                res = closed[0]["result_pct"]
                break
        if res is None:   # path ended with the call still open: mark it at the last price
            row = t.db.execute("SELECT * FROM callouts WHERE address=?", (addr,)).fetchone()
            last = tr["path"][-1][1]
            res = (row["realized_pct"] or 0) + row["remaining"] * (last / tr["entry"] * 100 - 100) - cfg.round_trip_cost_pct
        results.append(res)
    return results


def run_exits(calls: list[dict], decision_rows: list[dict], cfg, folder: Path | None = None,
              now: float | None = None) -> dict:
    """Pick sell settings on older trades' real paths; adopt only if they win on newer ones."""
    import dataclasses
    now = now or time.time()
    trades = paths(calls, decision_rows)
    head = f"# Sell-rule learn run {time.strftime('%Y-%m-%d %H:%M', time.localtime(now))}\n\n"
    if len(trades) < EXIT_MIN_TRADES:
        text = head + (f"Only {len(trades)} closed calls have a recorded price path so far (recorded every 10s "
                       f"since 0.31); sell rules are learned from {EXIT_MIN_TRADES}.")
        _save(folder, now, text, "sell")
        return {"adopted": False, "report": text, "samples": len(trades)}
    cut = int(len(trades) * TRAIN_SHARE)
    train, test = trades[:cut], trades[cut:]
    current = {k: getattr(cfg, k) for k in EXIT_KEYS}
    tried = []
    for vals in itertools.product(*EXIT_GRID.values()):
        cand = dict(zip(EXIT_KEYS, vals))
        tried.append((cand, _avg(replay(train, dataclasses.replace(cfg, **cand)))))
    best, best_train = max(tried, key=lambda x: x[1])
    cur_train = _avg(replay(train, cfg))
    cur_test, best_test = replay(test, cfg), replay(test, dataclasses.replace(cfg, **best))
    adopted = best != current and _avg(best_test) >= _avg(cur_test) + EXIT_MIN_EDGE
    gave_back = sorted(trades, key=lambda x: x["actual"] - x["peak"])[:5]
    lines = [head.rstrip(), "",
             f"{len(trades)} closed calls with their real price path. Picked on the older {len(train)}, judged on "
             f"the newer {len(test)}. Same selling code as live, costs included.", "",
             "Biggest give-backs (best gain on the way vs what was banked):"]
    lines += [f"  {x['symbol'][:14]:14} peak {x['peak']:+.0f}% -> banked {x['actual']:+.0f}%" for x in gave_back]
    lines += ["", f"Current sell rules ({_desc_exits(current)}): older {cur_train:+.1f}% avg, newer {_avg(cur_test):+.1f}% avg",
              f"Best on the older trades ({_desc_exits(best)}): older {best_train:+.1f}% avg, newer {_avg(best_test):+.1f}% avg", ""]
    if adopted:
        lines.append(f"ADOPTED: +{_avg(best_test) - _avg(cur_test):.1f} points a trade on trades it was not chosen on. "
                     "Undo in Health if you disagree.")
    else:
        lines.append(f"Kept the current sell rules: the best set did not add {EXIT_MIN_EDGE:g}+ points on newer trades.")
    text = "\n".join(lines)
    _save(folder, now, text, "sell")
    return {"adopted": adopted, "exits": best, "prev": current, "report": text, "samples": len(trades),
            "best_test": round(_avg(best_test), 2), "current_test": round(_avg(cur_test), 2), "describe": _desc_exits(best)}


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


# ---------------- backtest after every training ----------------
VERIFY_SHARE = 0.4        # the newest share of closed calls the whole bot is re-tested on
VERIFY_MIN = 8            # newest calls needed before a check can overrule the learners


def _bot_results(rows: list[dict], path_by_t: dict, cfg) -> list[float]:
    """Result of each call the bot would make with cfg: its buy filters decide which calls are made,
    its sell rules are replayed on the real price path (the recorded result if there is no path)."""
    out = []
    for r in rows:
        if not passes(cfg.entry_filters or {}, r):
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
    path_by_t = {p["t"]: p for p in paths(calls, decision_rows)}
    newest = rows[int(len(rows) * (1 - VERIFY_SHARE)):] if rows else []
    old_r, new_r = _bot_results(newest, path_by_t, old_cfg), _bot_results(newest, path_by_t, new_cfg)
    all_r = _bot_results(rows, path_by_t, new_cfg)
    changed = sorted(k for k in set(vars(old_cfg)) if getattr(old_cfg, k) != getattr(new_cfg, k)
                     and k != "autotune_prev" and not k.startswith("swing_")
                     and not k.startswith("coinmodel_"))   # swing rules and the coin model have their own chart backtests
    total = lambda xs: round(sum(xs), 1)
    ok = True
    if changed and len(newest) >= VERIFY_MIN:
        ok = total(new_r) >= total(old_r) and (not new_r or _avg(new_r) >= _avg(old_r) - 1.0)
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
    return {"ok": ok, "changed": changed, "report": text, "before": round(_avg(old_r), 2),
            "after": round(_avg(new_r), 2), "before_total": total(old_r), "after_total": total(new_r),
            "samples": len(newest)}
