"""Morning summary: what happened yesterday, in one card at the top of Bot Calls.

Built from the same numbers the app already keeps (no new state):
- yesterday's realised paper profit on the unlimited book, overall and by call type,
- the best and worst call closed yesterday,
- the best of the ten sims (all time, from the sims view),
- what the learners changed in the last 24 hours (decisions log, learners only).

`build` feeds GET /api/summary and the once-a-day phone message (Monitor._morning_push).
"""
from __future__ import annotations

import sqlite3
import time

from . import decisions

LEARN_KINDS = ("learn", "learn_exits", "learn_misses", "learn_weights", "learn_mood", "check", "coinmodel")
MORNING_HOUR = 6          # the card and the phone message wait until this local hour


def yesterday_window(now: float) -> tuple[float, float]:
    """[start, end) of yesterday in local time: local midnight yesterday to local midnight today."""
    lt = time.localtime(now)
    today = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))
    yesterday = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday - 1, 0, 0, 0, 0, 0, -1))
    return yesterday, today


def _pnl(p: dict) -> float:
    value = p["qty"] * (p["last_price"] or 0)
    return round(p["proceeds_usd"] + value - p["cost_usd"], 2)


def yesterday_paper(paper, categories: dict, start: float, end: float) -> dict:
    """Unlimited-book trades closed in [start, end): the realised profit and its split by call type."""
    with paper.lock:
        rows = [dict(r) for r in paper.db.execute("SELECT * FROM paper_positions")]
    closed = []
    for p in rows:
        if (p.get("mode") or "limited") != "unlimited" or p["qty"] > 1e-12 or not p["closed_at"]:
            continue
        if not start <= p["closed_at"] < end:
            continue
        p["pnl_usd"] = _pnl(p)
        p["category"] = categories.get(p["signal_id"]) or "OTHER"
        p["pnl_pct"] = round(100 * p["pnl_usd"] / p["cost_usd"], 1) if p["cost_usd"] else None
        closed.append(p)
    by_type: dict[str, dict] = {}
    for p in closed:
        g = by_type.setdefault(p["category"], {"trades": 0, "profit_usd": 0.0, "wins": 0})
        g["trades"] += 1
        g["profit_usd"] = round(g["profit_usd"] + p["pnl_usd"], 2)
        g["wins"] += p["pnl_usd"] > 0
    best = max(closed, key=lambda p: p["pnl_usd"], default=None)
    worst = min(closed, key=lambda p: p["pnl_usd"], default=None)

    def call(p):
        return None if p is None else {"symbol": p["symbol"], "category": p["category"], "address": p["address"],
                                       "pnl_usd": p["pnl_usd"], "pnl_pct": p["pnl_pct"]}
    return {"trades": len(closed), "wins": sum(p["pnl_usd"] > 0 for p in closed),
            "profit_usd": round(sum(p["pnl_usd"] for p in closed), 2), "by_type": by_type,
            "best_call": call(best), "worst_call": call(worst)}


def best_sim(sims_view: list[dict]) -> dict | None:
    """The top sim by profit (the view is already ranked). None when no sim has traded."""
    for row in sims_view or []:
        if row.get("profit_usd") is not None and row.get("trades"):
            return {"name": row["name"], "index": row.get("index"), "profit_usd": row["profit_usd"],
                    "trades": row["trades"], "win_rate_pct": row.get("win_rate_pct")}
    return None


def _brief(value) -> str:
    if isinstance(value, dict):
        parts = [f"{k} {round(v, 2) if isinstance(v, float) else v}" for k, v in list(value.items())[:4]]
        return ", ".join(parts) + (" ..." if len(value) > 4 else "")
    if isinstance(value, (list, tuple)):
        return f"{len(value)} change{'s' if len(value) != 1 else ''}"
    return "" if value is None else str(value)


def learner_changes(rows: list[dict], since: float) -> list[dict]:
    """Learner decisions in the last 24h that actually changed something (adopted, or a check that moved)."""
    out = []
    for r in rows:
        if r.get("kind") not in LEARN_KINDS or (r.get("t") or 0) < since:
            continue
        kind = r["kind"]
        if kind == "check":
            if not r.get("changed"):
                continue
            verb = "kept" if r.get("ok") else "rolled back"
            text = f"Backtest after training: changes {verb} (before {_brief(r.get('before'))}, after {_brief(r.get('after'))})"
        elif not r.get("adopted"):
            continue
        elif kind == "learn":
            text = f"Which calls: new buy filters ({_brief(r.get('filters'))}) on {r.get('samples') or '?'} closed calls"
        elif kind == "learn_exits":
            text = f"When to sell: exit rules changed ({_brief(r.get('exits'))})"
        elif kind == "learn_misses":
            text = f"Missed coins: thresholds changed ({_brief(r.get('changes'))})"
        elif kind == "learn_weights":
            text = f"Specialist weights changed ({_brief(r.get('weights'))})"
        elif kind == "learn_mood":
            text = f"Market mood offsets changed ({_brief(r.get('offsets'))})"
        else:  # coinmodel
            text = f"Coin model adopted, buy threshold {r.get('threshold')}"
        out.append({"kind": kind, "text": text, "t": r.get("t")})
    return sorted(out, key=lambda c: c["t"] or 0, reverse=True)


def build(monitor, now: float | None = None) -> dict:
    now = now or time.time()
    start, end = yesterday_window(now)
    try:
        categories = {r[0]: r[1] for r in monitor.tracker.db.execute("SELECT id, category FROM callouts")}
    except sqlite3.OperationalError:
        categories = {}
    paper = yesterday_paper(monitor.paper, categories, start, end)
    rows = decisions.load(monitor.data_dir / "logs", days=2, kinds=LEARN_KINDS)
    return {"generated_at": now, "day": time.strftime("%Y-%m-%d", time.localtime(start)),
            "window": {"start": start, "end": end}, "paper": paper,
            "best_sim": best_sim(getattr(getattr(monitor, "sims", None), "view", [])),
            "learners": learner_changes(rows, now - 86400),
            "week": week_review(monitor, now)}


WEEK = 7 * 86400


def _book_profit(books: list[dict]) -> dict:
    """Keep-or-cut input: any book with trades and a negative profit is a cut."""
    return {"books": books, "cut": [b for b in books if b["trades"] and b["profit_usd"] < 0]}


def week_review(monitor, now: float) -> dict:
    """The 7-day numbers for the Bot Calls strip, and the Monday keep-or-cut check.

    Bot paper profit: the unlimited paper book over the last 7 days. Wallet profit: your linked
    wallets' P&L over the same 7 days. Keep-or-cut: every sim and every specialist book (each one
    alone) with its 7-day profit; only books that lost money are listed as cuts."""
    start = now - WEEK
    bot = yesterday_paper(monitor.paper, {}, start, now + 1)
    wallet = (monitor.book.report(now).get("periods") or {}).get("d7") or {}
    sims = []
    for book in getattr(getattr(monitor, "sims", None), "working", lambda: [])():
        p = yesterday_paper(book.paper, {}, start, now + 1)
        sims.append({"name": book.name, "trades": p["trades"], "profit_usd": p["profit_usd"]})
    solo = []
    for name, book in getattr(getattr(monitor, "solo", None), "books", {}).items():
        rows = [r for r in book.rows() if r["closed"] and start <= (r["decided_at"] or 0) < now + 1]
        solo.append({"name": name, "trades": len(rows), "profit_usd": round(sum(r["pnl_usd"] for r in rows), 2)})
    keep = {"sims": _book_profit(sims), "specialists": _book_profit(solo)}
    monday = time.localtime(now).tm_wday == 0
    return {"days": 7, "bot_profit_usd": bot["profit_usd"], "bot_trades": bot["trades"],
            "wallet_profit_usd": wallet.get("pnl_usd"), "keep_or_cut": keep, "monday": monday,
            "keep_or_cut_line": keep_or_cut_line(keep) if monday else None}


def keep_or_cut_line(keep: dict) -> str:
    """One line for Mondays: which sims and specialist books lost money over the last 7 days."""
    cuts = keep["sims"]["cut"] + keep["specialists"]["cut"]
    if not cuts:
        return "Keep or cut (7 days): every sim and specialist book is at or above zero. Keep them all."
    names = ", ".join(f"{c['name']} ({c['profit_usd']:+,.2f} USD)" for c in cuts[:8])
    return f"Keep or cut (7 days): cut or review {len(cuts)} book(s) with a loss: {names}."


def phone_text(s: dict) -> str:
    """The once-a-day message. Plain text, names the real numbers, no filler."""
    p = s["paper"]
    head = f"Morning - {s['day']}: paper profit {p['profit_usd']:+,.2f} USD on {p['trades']} closed call(s)"
    if p["trades"]:
        head += f" ({p['wins']} won)"
    lines = [head + " (unlimited book, realised)."]
    for name, g in sorted(p["by_type"].items()):
        lines.append(f"  {name}: {g['trades']} closed, {g['profit_usd']:+,.2f} USD")
    if p["best_call"]:
        b, w = p["best_call"], p["worst_call"]
        lines.append(f"Best ${b['symbol']} {b['pnl_usd']:+,.2f} USD | worst ${w['symbol']} {w['pnl_usd']:+,.2f} USD")
    if s["best_sim"]:
        bs = s["best_sim"]
        lines.append(f"Best of the ten sims: {bs['name']} {bs['profit_usd']:+,.2f} USD over {bs['trades']} trades")
    if (s.get("week") or {}).get("keep_or_cut_line"):
        lines.append(s["week"]["keep_or_cut_line"])
    if s["learners"]:
        lines.append("Learners, last 24h:")
        lines += [f"  - {c['text']}" for c in s["learners"][:6]]
    else:
        lines.append("Learners, last 24h: no changes adopted.")
    return "\n".join(lines)
