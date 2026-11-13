"""Replay lab: the bot's CURRENT decision and sell rules, re-run over its recorded decision logs.

Read-only. Nothing here changes a setting, a call or a paper position.

Entries: each logged "eval" read (what the bot saw when it scored a coin) is decided again with today's
settings: the specialist weights are applied to the logged votes, plus the logged bonuses and penalties,
then the call line, the migration rule and the learned buy filters (learn.passes). A read with no logged
votes (logged before the specialists) keeps its logged score and is counted as "replayed as logged".
Cooldown and the recall-score rule are the live ones.

Exits: the trade is run through the bot's own Tracker on the recorded price path - the 10-second "pos"
rows of that coin, or the 30-minute "price" rows when the coin had no 10-second path (it was never a
live call). The path is read strictly in time order, starting at the decision and stopping at the close,
so no row later than the decision is ever read for it.

Dollars: $25 stake (capped by pool liquidity as in live sizing), filled with the paper account's own fill
functions: platform fee and transaction fee per side, and pool price impact.

Solo books: the same replay, once per voting specialist, taking a coin when that specialist's own vote
clears the call line (the safety veto still applies, as it does live).

Run it from the command line:  python -m callout_master.replaylab <data_dir> [--days 14]
The app also runs it once after each update and announces how it compares with the last run.
"""
from __future__ import annotations

import argparse
import bisect
import dataclasses
import json
import sqlite3
import time
from collections import Counter
from pathlib import Path

from . import alerts, decisions, specialists
from .config import Config
from .learn import passes
from .paper import buy_fill, sell_fill
from .signals import Evaluation
from .tracker import Tracker

STAKE_USD = 25.0          # the replay and the solo books trade this stake (capped by pool liquidity)
DAYS = 14
MATCH_S = 180             # a replayed call and a real call are the same one if on the same coin this close
EXCLUDED = ("MY BAG", "SWING", "CELEB")   # other books with their own rules; not part of the fast-call replay
LAST_JSON = "replay_last.json"
SOURCE_LABEL = {"10s": "10-second", "30min": "30-minute (coarse)"}


def _num(x, default: float = 0.0) -> float:
    try:
        return float(x) if x is not None else default
    except (TypeError, ValueError):
        return default


# ---------------- entries ----------------
def decision(row: dict, cfg: Config) -> dict:
    """What today's settings do with one logged read. Uses only that row's own fields (no other time)."""
    cat, rej = row.get("cat") or "", row.get("rejected") or ""
    votes = row.get("votes") if cfg.specialists_on else None
    if votes and row.get("vote_adj") is not None:
        base = specialists.combine(votes, cfg.specialist_weights) or 0.0
        score = max(0.0, min(100.0, round(base + float(row["vote_adj"]), 1)))
        exact = True
    else:
        score, exact = _num(row.get("score")), False
    risky = "HIGH RISK" in (row.get("level") or "") or row.get("safety") == "risk"
    level = Evaluation(score=score, rejected=rej, risky=risky, category=cat).level(cfg)
    fresh = _fresh(row, cfg)
    if not level and fresh and not rej and score >= cfg.migration_min_score:
        level = "HIGH RISK MIGRATION" if risky else "MIGRATION"
    filtered = False
    if level and cfg.entry_filters:
        seen = {"category": cat, "score": score, "c1h": row.get("c1h"), "liq": row.get("liq"),
                "dex_paid": any("Dex paid" in x for x in row.get("reasons") or []),
                "buyers_1h": row.get("buyers_1h"), "sellers_1h": row.get("sellers_1h")}
        if not passes(cfg.entry_filters, seen):
            level, filtered = "", True
    return {"level": level, "score": score, "exact": exact, "filtered": filtered, "fresh": fresh, "risky": risky}


def _fresh(row: dict, cfg: Config) -> bool:
    return (row.get("cat") or "") == "MIGRATED" and _num(row.get("age_h"), 1e9) * 60 <= cfg.migration_window_minutes


def _line(row: dict, cfg: Config) -> float:
    return cfg.migration_min_score if _fresh(row, cfg) else cfg.callout_score


def _may_call(last: tuple | None, t: float, score: float, cfg: Config) -> bool:
    """The live rule: a coin called within the cooldown is called again only if its score rose enough."""
    if last is None:
        return True
    last_t, last_score = last
    return t - last_t >= cfg.cooldown_minutes * 60 or score >= last_score + cfg.recall_score_jump


def stake_for(cfg: Config, liq: float) -> float:
    """The fixed stake, capped by pool liquidity the way live sizing caps it. 0 = no trade."""
    sized = alerts.position_size(dataclasses.replace(cfg, trade_usd=STAKE_USD), liq or 0.0)
    return float(sized[0]) if sized else 0.0


# ---------------- exits and dollars ----------------
def legs_of(entry: float, trims: list[tuple[float, float]], closed_row, last_price: float) -> list[tuple[float, float]]:
    """(share of the original position, price) for every exit. trims = [(share, gross % at the trim)].
    The last leg takes the rest at the price the Tracker closed on: its own realized_pct gives that price,
    so the dollars agree with the Tracker's accounting. Open trades are marked at last_price."""
    legs = [(share, entry * (1 + pct / 100)) for share, pct in trims]
    rem = 1 - sum(share for share, _ in trims)
    if rem <= 1e-9:
        return legs
    if closed_row is not None:
        pct = (float(closed_row["realized_pct"] or 0) - sum(share * p for share, p in trims)) / rem
    else:
        pct = (last_price / entry - 1) * 100
    legs.append((rem, entry * (1 + pct / 100)))
    return legs


def pnl_usd(legs: list[tuple[float, float]], entry: float, stake: float, liq: float, cfg: Config, closed: bool) -> float:
    """Dollar profit of one trade: the stake bought at the entry (fees and price impact), each leg sold at
    its price (fees and impact again) when closed; an open trade is marked at its last price, as the paper
    account marks its open positions."""
    tokens = buy_fill(stake, entry, liq, cfg)[0]
    cash = 0.0
    for share, price in legs:
        qty = tokens * share
        cash += sell_fill(qty, price, liq, cfg)[0] if closed else qty * price
    return round(cash - stake, 4)


def _exits(tracker: Tracker, n: int, entry_t: float, entry: float, sym: str, score: float, cat: str, risky: bool,
           path: list[tuple], cfg: Config) -> dict:
    """Runs the bot's own Tracker over the path, in time order, and stops at the first close."""
    addr = f"R{n}"
    tracker.record("solana", addr, sym, "", score, entry, now=entry_t, category=cat, risky=risky)
    trims, closed, read_until, last_price = [], None, entry_t, entry
    for when, price, b5, s5 in path:
        read_until, last_price = when, price
        pop = {"buyers_5m": b5, "sellers_5m": s5} if b5 is not None else None
        done_trims, done = tracker.step("solana", addr, price, cfg, now=when, pop=pop)
        trims += [(tr["fraction"], tr["pct"]) for tr in done_trims]
        if done:
            closed = done[0]
            break
    legs = legs_of(entry, trims, closed, last_price)
    return {"legs": legs, "closed": closed is not None, "status": closed["status"] if closed is not None else "open",
            "decided_at": closed["closed_at"] if closed is not None else read_until, "read_until": read_until,
            "tracker_pct": closed["result_pct"] if closed is not None else None}


class _Paths:
    """Recorded price paths by coin, sorted by time, for bisect lookups."""

    def __init__(self, logs: list[dict]):
        pos: dict[str, list] = {}
        coarse: dict[str, list] = {}
        for r in logs:
            if not _num(r.get("price")) > 0:
                continue
            if r.get("kind") == "pos":
                pos.setdefault(r["addr"], []).append((r["t"], r["price"], r.get("buyers_5m"), r.get("sellers_5m")))
            elif r.get("kind") == "price":
                coarse.setdefault(r["addr"], []).append((r["t"], r["price"], None, None))
        self.pos = {a: (sorted(rows), [x[0] for x in sorted(rows)]) for a, rows in pos.items()}
        self.coarse = {a: (sorted(rows), [x[0] for x in sorted(rows)]) for a, rows in coarse.items()}

    def path(self, addr: str, entry_t: float, cfg: Config) -> tuple[list, str]:
        """Points strictly after the decision, up to the end of the hold (plus a minute). The 10-second
        rows are used when there are any; otherwise the 30-minute prices; otherwise nothing."""
        hi = entry_t + cfg.track_hours * 3600 + 60
        for source, index in (("10s", self.pos), ("30min", self.coarse)):
            if addr in index:
                rows, times = index[addr]
                i, j = bisect.bisect_right(times, entry_t), bisect.bisect_right(times, hi)
                if j > i:
                    return rows[i:j], source
        return [], ""


# ---------------- summaries ----------------
def summarise(trades: list[dict]) -> dict:
    """Profit, win rate, average, drawdown and categories for trades: each has closed, pnl_usd, stake,
    category and decided_at. Open trades count at their last price, as the paper account shows them."""
    closed = [x for x in trades if x["closed"]]
    profit = sum(x["pnl_usd"] for x in trades)
    staked = sum(x["stake"] for x in trades)
    wins = sum(1 for x in closed if x["pnl_usd"] > 0)
    cum = high = drawdown = 0.0
    for x in sorted(closed, key=lambda x: x["decided_at"]):
        cum += x["pnl_usd"]
        high = max(high, cum)
        drawdown = max(drawdown, high - cum)
    cats: dict[str, dict] = {}
    for x in trades:
        g = cats.setdefault(x["category"] or "OTHER", {"trades": 0, "profit_usd": 0.0, "won": 0, "closed": 0})
        g["profit_usd"] += x["pnl_usd"]
        if x["closed"]:
            g["closed"] += 1
            g["trades"] += 1
            g["won"] += 1 if x["pnl_usd"] > 0 else 0
    for g in cats.values():
        g["profit_usd"] = round(g["profit_usd"], 2)
        g["win_rate_pct"] = round(100 * g["won"] / g["closed"], 1) if g["closed"] else None
        del g["won"], g["closed"]
    return {
        "trades": len(closed), "open": len(trades) - len(closed), "profit_usd": round(profit, 2),
        "realized_usd": round(sum(x["pnl_usd"] for x in closed), 2),
        "open_mark_usd": round(profit - sum(x["pnl_usd"] for x in closed), 2),
        "staked_usd": round(staked, 2),
        "profit_pct_of_staked": round(100 * profit / staked, 2) if staked else None,
        "win_rate_pct": round(100 * wins / len(closed), 1) if closed else None,
        "avg_per_trade_usd": round(sum(x["pnl_usd"] for x in closed) / len(closed), 2) if closed else None,
        "max_drawdown_usd": round(drawdown, 2), "by_category": cats,
    }


def _shadow_context(data_dir: Path, since: float) -> dict:
    path = data_dir / "shadow.db"
    if not path.exists():
        return {"closed": 0, "avg_pct": None}
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        rows = con.execute("SELECT result_pct FROM callouts WHERE status!='open' AND closed_at>=? "
                           "AND category NOT IN ('MY BAG','SWING','CELEB') AND result_pct IS NOT NULL", (since,)).fetchall()
        con.close()
    except sqlite3.Error:
        return {"closed": 0, "avg_pct": None}
    return {"closed": len(rows), "avg_pct": round(sum(r[0] for r in rows) / len(rows), 2) if rows else None}


def _actual(data_dir: Path, since: float, now: float) -> list[dict]:
    """The real fast calls in the window, with the paper account's real dollars where it has them."""
    path = data_dir / "callouts.db"
    if not path.exists():
        return []
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        con.row_factory = sqlite3.Row
        calls = [dict(r) for r in con.execute(
            "SELECT * FROM callouts WHERE called_at>=? AND called_at<=? AND category NOT IN ('MY BAG','SWING','CELEB')",
            (since, now))]
        try:
            pp = {r["signal_id"]: dict(r) for r in con.execute("SELECT * FROM paper_positions")}
        except sqlite3.Error:
            pp = {}
        con.close()
    except sqlite3.Error:
        return []
    out = []
    for c in calls:
        p = pp.get(c["id"])
        pnl = None
        stake = 0.0
        if p is not None:
            pnl = round(p["proceeds_usd"] + p["qty"] * (p["last_price"] or 0) - p["cost_usd"], 4)
            stake = p["cost_usd"]
        out.append({"id": c["id"], "addr": c["address"], "t": c["called_at"], "sym": c["symbol"],
                    "category": c["category"], "closed": c["status"] != "open", "decided_at": c["closed_at"] or c["called_at"],
                    "pnl_usd": pnl, "stake": stake, "recorded_pct": c["result_pct"], "status": c["status"]})
    return out


def _diff(bot: list[dict], actual: list[dict]) -> dict:
    """Replayed calls against the real ones: same coin, called within MATCH_S of each other."""
    used: set[int] = set()
    matched_r, matched_a, only_r = [], [], []
    for tr in sorted(bot, key=lambda x: x["t"]):
        hit = next((i for i, a in enumerate(actual) if i not in used and a["addr"] == tr["addr"]
                    and abs(a["t"] - tr["t"]) <= MATCH_S), None)
        if hit is None:
            only_r.append(tr)
        else:
            used.add(hit)
            matched_r.append(tr)
            matched_a.append(actual[hit])
    only_a = [a for i, a in enumerate(actual) if i not in used]
    usd = lambda xs: round(sum(x["pnl_usd"] or 0 for x in xs), 2)
    return {"matched": len(matched_r), "matched_replay_usd": usd(matched_r), "matched_real_usd": usd(matched_a),
            "replay_only": len(only_r), "replay_only_usd": usd(only_r),
            "real_only": len(only_a), "real_only_usd": usd(only_a),
            "real_without_paper_fill": sum(1 for a in actual if a["pnl_usd"] is None)}


# ---------------- the run ----------------
def run(data_dir: Path, cfg: Config, days: float = DAYS, now: float | None = None, write: bool = False,
        version: str = "") -> dict:
    """Replay the last `days` of decisions with today's settings. Returns the summary and the report text."""
    data_dir, now = Path(data_dir), now or time.time()
    since = now - days * 86400
    logs = [r for r in decisions.load(data_dir / "logs", days=decisions.KEEP_DAYS + 1) if r.get("t", 0) <= now]
    paths = _Paths(logs)
    evals = sorted((r for r in logs if r.get("kind") == "eval" and _num(r.get("price")) > 0 and r.get("t", 0) >= since
                    and (r.get("cat") or "") not in EXCLUDED), key=lambda r: (r["t"], r["addr"]))
    tracker = Tracker(":memory:")
    counts = Counter()
    bot: list[dict] = []
    solo: dict[str, list[dict]] = {name: [] for name in specialists.SPECIALISTS}
    last_bot: dict[str, tuple] = {}
    last_solo: dict[str, dict[str, tuple]] = {name: {} for name in specialists.SPECIALISTS}
    seen: list[dict] = []
    n = 0

    def open_trade(r: dict, score: float, cat: str, risky: bool, cfg_: Config, book: str) -> dict | None:
        nonlocal n
        liq, entry = _num(r.get("liq")), _num(r.get("price"))
        stake = stake_for(cfg_, liq)
        if stake <= 0:
            counts[f"{book}:no_stake"] += 1
            return None
        path, source = paths.path(r["addr"], r["t"], cfg_)
        if not path:
            counts[f"{book}:no_path"] += 1
            return None
        n += 1
        ex = _exits(tracker, n, r["t"], entry, r.get("sym") or "?", score, cat, risky, path, cfg_)
        pnl = pnl_usd(ex["legs"], entry, stake, liq, cfg_, ex["closed"])
        counts[f"{book}:paths_{source}"] += 1
        return {"t": r["t"], "addr": r["addr"], "sym": r.get("sym") or "?", "category": cat, "book": book,
                "score": score, "stake": stake, "pnl_usd": pnl, "pct": round(100 * pnl / stake, 2),
                "closed": ex["closed"], "status": ex["status"], "decided_at": ex["decided_at"],
                "read_until": ex["read_until"], "path": source, "tracker_pct": ex["tracker_pct"]}

    for r in evals:
        d = decision(r, cfg)
        counts["evals"] += 1
        counts["exact" if d["exact"] else "as_logged"] += 1
        seen.append({"t": r["t"], "addr": r["addr"], "sym": r.get("sym"), "score": d["score"],
                     "level": d["level"], "exact": d["exact"], "filtered": d["filtered"]})
        cat = r.get("cat") or ""
        if d["level"] and _may_call(last_bot.get(r["addr"]), r["t"], d["score"], cfg):
            trade = open_trade(r, d["score"], cat, d["risky"], cfg, "bot")
            if trade is not None:
                bot.append(trade)
                last_bot[r["addr"]] = (r["t"], d["score"])
        if r.get("rejected") or not r.get("votes"):
            continue
        for name in specialists.SPECIALISTS:
            vote = (r["votes"] or {}).get(name)
            if vote is None or vote < _line(r, cfg):
                continue
            if not _may_call(last_solo[name].get(r["addr"]), r["t"], vote, cfg):
                continue
            trade = open_trade(r, vote, cat, d["risky"], cfg, name)
            if trade is not None:
                solo[name].append(trade)
                last_solo[name][r["addr"]] = (r["t"], vote)

    tracker.db.close()
    actual = _actual(data_dir, since, now)
    shadow = _shadow_context(data_dir, since)
    out = {"days": days, "at": now, "version": version, "replay": summarise(bot),
           "solo": {name: summarise(rows) for name, rows in solo.items()},
           "actual": summarise([a for a in actual if a["pnl_usd"] is not None]),
           "diff": _diff(bot, actual), "counts": dict(counts), "shadow": shadow,
           "decisions": seen, "trades": bot, "solo_trades": solo}
    out["report"] = _report(out, now)
    if write:
        out["path"] = str(_write(data_dir, now, out["report"]) or "")
    return out


def _word(n: int, word: str) -> str:
    return word if n == 1 else word + "s"


def _pct(x) -> str:
    return "n/a" if x is None else f"{x:+.1f}%"


def _report(out: dict, now: float) -> str:
    r, a, d, c = out["replay"], out["actual"], out["diff"], out["counts"]
    ev = c.get("evals", 0)
    exact = c.get("exact", 0)
    lines = [f"# Replay lab {time.strftime('%Y-%m-%d %H:%M', time.localtime(now))}", "",
             f"Current settings and sell rules, re-run over the last {out['days']:g} days of logged decisions "
             f"({ev} scored {_word(ev, 'read')}). ${STAKE_USD:g} stake, paper fees (platform fee and transaction fee per side) "
             "and pool price impact. Read-only: nothing was changed.", "",
             "## The bot, replayed",
             f"{r['trades']} closed {_word(r['trades'], 'call')}, {r['open']} still open at the end of the path "
             f"(marked at the last price, not sold).",
             f"Profit ${r['profit_usd']:+,.2f} ({_pct(r['profit_pct_of_staked'])} of ${r['staked_usd']:,.0f} staked): "
             f"${r['realized_usd']:+,.2f} sold, ${r['open_mark_usd']:+,.2f} still open at the mark. "
             f"Win rate {r['win_rate_pct'] if r['win_rate_pct'] is not None else 'n/a'}%, "
             f"avg ${r['avg_per_trade_usd'] if r['avg_per_trade_usd'] is not None else 0:+.2f} a trade, "
             f"max drawdown ${r['max_drawdown_usd']:,.2f}.", ""]
    for cat, g in sorted(r["by_category"].items()):
        lines.append(f"- {cat}: {g['trades']} closed, ${g['profit_usd']:+,.2f}, win rate "
                     f"{g['win_rate_pct'] if g['win_rate_pct'] is not None else 'n/a'}%")
    lines += ["", "## The real calls, as they happened (paper account dollars)",
              f"{a['trades']} closed real calls with paper fills, ${a['profit_usd']:+,.2f} "
              f"({_pct(a['profit_pct_of_staked'])} of ${a['staked_usd']:,.0f} staked), win rate "
              f"{a['win_rate_pct'] if a['win_rate_pct'] is not None else 'n/a'}%.", "",
              "## Difference, replay against real",
              f"Same coin, called within {MATCH_S // 60} minutes of each other: {d['matched']} both "
              f"(replay ${d['matched_replay_usd']:+,.2f}, real ${d['matched_real_usd']:+,.2f}).",
              f"Replay only: {d['replay_only']} (${d['replay_only_usd']:+,.2f}). "
              f"Real only: {d['real_only']} (${d['real_only_usd']:+,.2f}), "
              f"{d['real_without_paper_fill']} of them without paper fills.", "",
              "## Each specialist alone (replayed)"]
    for name, s in out["solo"].items():
        if name == "coinmodel":
            lines.append(f"- {name}: no fast-call vote (the coin model votes on swing coins only)")
            continue
        lines.append(f"- {name}: {s['trades']} closed, ${s['profit_usd']:+,.2f}, win rate "
                     f"{s['win_rate_pct'] if s['win_rate_pct'] is not None else 'n/a'}%, "
                     f"avg ${s['avg_per_trade_usd'] if s['avg_per_trade_usd'] is not None else 0:+.2f} a trade")
    sh = out["shadow"]
    lines += ["", "## How much was replayed exactly",
              f"- Reads: {exact} of {ev} replayed exactly (scores recomputed from the logged specialist votes with "
              f"today's weights). {c.get('as_logged', 0)} had no logged votes and were replayed as logged.",
              f"- Exits: {c.get('bot:paths_10s', 0)} calls on 10-second price paths, {c.get('bot:paths_30min', 0)} on "
              f"30-minute prices (coarse), {c.get('bot:no_path', 0)} with no price path (left out).",
              f"- Shadow book, real and in the same window: {sh['closed']} closed, avg "
              f"{_pct(sh['avg_pct'])}.",
              "", "Not replayed (taken as logged): hard safety filters and vetoes, the bonus and penalty part of each "
              "score, the loss-guard pause, one-coin-at-a-time focus, dev-sell and safety-sell exits, and the "
              "20-second reaction delay (fills are at the decision price). Reads are logged only when a coin's "
              "verdict changes, so a coin is judged at those moments only."]
    return "\n".join(lines) + "\n"


def _write(data_dir: Path, now: float, text: str) -> Path | None:
    try:
        folder = data_dir / "reports"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"replay-{time.strftime('%Y-%m-%d %H%M', time.localtime(now))}.md"
        path.write_text(text, encoding="utf-8")
        return path
    except OSError:
        return None


# ---------------- once after an update ----------------
def on_new_version(data_dir: Path, cfg: Config, version: str, days: float = DAYS,
                   now: float | None = None) -> str | None:
    """First start on a new version: replay with this version's code, compare with the stored summary of the
    previous version's replay, store this one. Returns the announcement, or None when this version already ran."""
    data_dir, now = Path(data_dir), now or time.time()
    path = data_dir / "reports" / LAST_JSON
    prev = _read_json(path)
    if prev and prev.get("version") == version:
        return None
    res = run(data_dir, cfg, days, now, write=True, version=version)
    pct = res["replay"]["profit_pct_of_staked"]
    stored = {"version": version, "at": now, "days": days, "profit_pct": pct,
              "profit_usd": res["replay"]["profit_usd"], "trades": res["replay"]["trades"]}
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(stored, indent=2), encoding="utf-8")
    except OSError:
        pass
    now_txt = _pct(pct) if pct is not None else "no trades"
    if prev is None and not res["replay"]["trades"]:
        return None    # a fresh install with no history yet: nothing worth announcing
    if prev is None or prev.get("profit_pct") is None:
        return f"🧪 REPLAY (new version): {now_txt} on the last {days:g} days (no earlier replay to compare with yet)"
    return (f"🧪 REPLAY (new version): {now_txt} vs {_pct(prev['profit_pct'])} before on the last {days:g} days")


def _read_json(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m callout_master.replaylab")
    p.add_argument("data_dir", type=Path)
    p.add_argument("--days", type=float, default=DAYS)
    args = p.parse_args(argv)
    cfg = Config.load(args.data_dir)
    res = run(args.data_dir, cfg, args.days, write=True)
    print(res["report"])
    print(f"Written to {res.get('path') or '(not written)'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
