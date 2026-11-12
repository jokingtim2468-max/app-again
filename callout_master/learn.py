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
        "min_liq": [None, 20_000, 30_000], "require_paid": [False, True]}


def passes(filters: dict, f: dict) -> bool:
    """Would a call with these conditions get through these filters? f: category, score, c1h, liq, dex_paid."""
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


def _save(folder: Path | None, now: float, text: str) -> None:
    if not folder:
        return
    try:
        (folder / "reports").mkdir(parents=True, exist_ok=True)
        (folder / "reports" / f"learn-{time.strftime('%Y-%m-%d', time.localtime(now))}.md").write_text(text, encoding="utf-8")
    except OSError:
        pass
