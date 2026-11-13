"""Logs, health, suggestions and the "report for Claude".

- Everything worth knowing is logged to <data dir>/logs/engine.log (rotating: 5 files of 2 MB).
- Every trading decision is logged to <data dir>/logs/decisions-YYYY-MM-DD.jsonl (decisions.py).
- The last problems are also kept in memory, grouped, for the Health window.
- suggest() reads the app's own results and proposes setting changes, each with the numbers
  behind it. Nothing changes until you press Apply.
- build_report() writes a ready-to-paste prompt for Claude Code: what broke, how the signals and
  the paper account are doing, the settings (secrets blanked), and the suggestions. A copy is
  saved every day to <data dir>/reports/.
"""
from __future__ import annotations

import logging
import logging.handlers
import time
import traceback
from collections import OrderedDict
from dataclasses import asdict
from pathlib import Path

from . import __version__

log = logging.getLogger("callout")
MIN_SAMPLE = 15          # closed signals a group needs before the app suggests anything about it
SECRET_KEYS = ("token", "webhook", "secret", "bearer", "password", "key")


class Recorder(logging.Handler):
    """Keeps the last warnings/errors in memory, grouped by message, for the Health window."""

    def __init__(self, keep: int = 60):
        super().__init__(level=logging.WARNING)
        self.keep = keep
        self.problems: OrderedDict[str, dict] = OrderedDict()

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = record.getMessage()
            key = f"{record.name}|{msg[:160]}"
            item = self.problems.pop(key, None) or {"first": record.created, "count": 0, "source": record.name,
                                                    "level": record.levelname, "message": msg[:500], "trace": ""}
            item["count"] += 1
            item["last"] = record.created
            if record.exc_info:
                item["trace"] = "".join(traceback.format_exception(*record.exc_info))[-3000:]
            self.problems[key] = item
            while len(self.problems) > self.keep:
                self.problems.popitem(last=False)
        except Exception:  # logging must never take the app down
            pass

    def recent(self, since: float = 0) -> list[dict]:
        return sorted((p for p in self.problems.values() if p["last"] >= since), key=lambda p: -p["last"])


RECORDER = Recorder()


def setup_logging(data_dir: Path) -> Path:
    """Log to <data dir>/logs/engine.log and to the in-memory recorder. Returns the log folder."""
    folder = data_dir / "logs"
    folder.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger("callout")
    if not any(isinstance(h, logging.handlers.RotatingFileHandler) for h in root.handlers):
        fh = logging.handlers.RotatingFileHandler(folder / "engine.log", maxBytes=2_000_000, backupCount=4,
                                                  encoding="utf-8")
        fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s"))
        root.addHandler(fh)
    if RECORDER not in root.handlers:
        root.addHandler(RECORDER)
    root.setLevel(logging.INFO)
    return folder


def safe_url(url: str) -> str:
    """Scheme + host + path only: query strings often carry API keys."""
    return url.split("?", 1)[0].split("#", 1)[0]


def redact(cfg) -> dict:
    out = {}
    for k, v in asdict(cfg).items():
        if any(s in k for s in SECRET_KEYS) and k != "x_min_mentions":
            out[k] = "[set]" if v else "[empty]"
        elif k == "wallets":
            out[k] = [f"{w[:4]}…{w[-4:]}" for w in v]
        elif k in ("solana_rpc", "watcher_rpc_ws"):   # a provider URL carries the key: host only
            out[k] = safe_url(v).split("//", 1)[-1].split("/", 1)[0]
        else:
            out[k] = v
    return out


# ---------------- suggestions ----------------
LIQ_SUGGEST_MAX = 150_000   # never suggest a liquidity floor above this: past it almost no meme coin qualifies
def _avg(rows) -> float:
    return sum(r["result_pct"] for r in rows) / len(rows) if rows else 0.0


def suggest(cfg, rows: list, paper: dict | None = None) -> list[dict]:
    """Setting changes the app's own results argue for. rows = closed signals (callouts rows)."""
    out = []
    signals = [r for r in rows if r["status"] != "open" and r["category"] not in ("MY BAG", "PRE-MIGRATION")]

    dismissed = cfg.dismissed_suggestions or []

    def add(sid, title, why, change):
        # A dismissed suggestion stays dismissed for that setting, whatever value it would propose next
        # (before 0.45.4 each Dismiss/Apply produced the next step up, forever).
        if any(d == sid or d.startswith(sid + ":") for d in dismissed):
            return
        sid = sid + ":" + ",".join(f"{k}={v}" for k, v in change.items())
        out.append({"id": sid, "title": title, "why": why, "change": change})

    # The callout score only decides regular calls: migration calls use migration_min_score, and
    # whale / swing calls have their own rules, so judge it on regular calls alone.
    regular = [r for r in signals if r["category"] not in ("MIGRATED", "CELEB", "SWING")]
    if len(regular) >= MIN_SAMPLE + 5 and _avg(regular) < 0 and cfg.callout_score < 90:
        new = min(90, cfg.callout_score + 5)
        add("callout_score", f"Raise the callout score from {cfg.callout_score:g} to {new:g}",
            f"{len(regular)} regular closed signals average {_avg(regular):+.1f}% after costs. Asking for a "
            f"stronger setup means fewer, better signals.", {"callout_score": new})

    migrated = [r for r in signals if r["category"] == "MIGRATED"]
    others = [r for r in signals if r["category"] != "MIGRATED"]
    if len(migrated) >= MIN_SAMPLE and _avg(migrated) < 0 and _avg(migrated) < _avg(others) - 5 and cfg.migration_min_score < 80:
        new = min(80, cfg.migration_min_score + 10)
        add("migration_min_score", f"Raise the fresh-migration score from {cfg.migration_min_score:g} to {new:g}",
            f"Migrated coins average {_avg(migrated):+.1f}% over {len(migrated)} signals, worse than the rest "
            f"({_avg(others):+.1f}%).", {"migration_min_score": new})

    stops = [r for r in signals if r["status"] == "sl"]
    if len(stops) >= 10 and _avg(stops) < cfg.stop_loss_pct - 15 and cfg.min_liquidity_usd < LIQ_SUGGEST_MAX:
        new = min(LIQ_SUGGEST_MAX, round(cfg.min_liquidity_usd * 1.5 / 1000) * 1000)
        add("min_liquidity_usd", f"Raise minimum liquidity from ${cfg.min_liquidity_usd:,.0f} to ${new:,.0f}",
            f"Stop-losses are set at {cfg.stop_loss_pct:g}% but {len(stops)} stopped signals averaged "
            f"{_avg(stops):+.1f}%: prices gap straight through the stop, which happens most in thin pools.",
            {"min_liquidity_usd": new})

    expired = [r for r in signals if r["status"] == "expired"]
    if len(expired) >= 10 and _avg(expired) < 0 and cfg.track_hours > 0.25:
        new = max(0.25, round(cfg.track_hours * 0.75 * 4) / 4)
        add("track_hours", f"Shorten the max hold from {cfg.track_hours * 60:g} to {new * 60:g} minutes",
            f"{len(expired)} signals that ran out of time averaged {_avg(expired):+.1f}%: if a coin hasn't moved "
            f"by then it tends to fade.", {"track_hours": new})

    risky = [r for r in signals if r["risky"]]
    clean = [r for r in signals if not r["risky"]]
    if len(risky) >= 10 and len(clean) >= 10 and _avg(risky) < _avg(clean) - 15 and cfg.rug_mode != "reject":
        add("rug_mode", "Stop calling coins RugCheck marks dangerous",
            f"HIGH RISK signals average {_avg(risky):+.1f}% ({len(risky)}) against {_avg(clean):+.1f}% for the "
            f"rest ({len(clean)}).", {"rug_mode": "reject"})

    by_caller: dict[str, list] = {}
    for r in signals:
        for c in filter(None, (r["callers"] or "").split(",")):
            by_caller.setdefault(c, []).append(r)
    for caller, rs in by_caller.items():
        name = caller.removeprefix("tg:")
        if caller.startswith("tg:") and len(rs) >= 10 and _avg(rs) < -10 and name in cfg.tg_channels:
            add("drop_" + name, f"Stop following the Telegram channel {name}",
                f"Its {len(rs)} coins average {_avg(rs):+.1f}% after costs.",
                {"tg_channels": [c for c in cfg.tg_channels if c != name]})

    if paper and paper.get("stats"):
        buys = [f for f in paper.get("fills", []) if f["side"] == "buy" and f.get("alert_price")]
        move = paper["stats"].get("avg_reaction_move_pct") or 0
        if len(buys) >= 10 and move > 5 and cfg.pumped_5m_pct > 50:
            new = max(50, cfg.pumped_5m_pct - 30)
            add("pumped_5m_pct", f"Mark down coins already up {new:g}%+ in 5 minutes (now {cfg.pumped_5m_pct:g}%)",
                f"In paper trading the price rose {move:+.1f}% on average between the BUY and the fill: signals "
                f"arrive while the coin is already running.", {"pumped_5m_pct": new})
    return out


# ---------------- the report ----------------
def _table(rows: list[tuple]) -> str:
    if not rows:
        return "_none yet_\n"
    head, *body = rows
    lines = ["| " + " | ".join(map(str, head)) + " |", "|" + "---|" * len(head)]
    lines += ["| " + " | ".join(map(str, r)) + " |" for r in body]
    return "\n".join(lines) + "\n"


def _group_rows(stats: dict) -> list[tuple]:
    rows = [("group", "signals", "closed", "win %", "avg %", "TP", "trail", "stop", "dev", "time up")]
    groups = [("all", stats["all"])] + [(k, v) for k, v in stats.get("by_type", {}).items()] \
        + [(k, v) for k, v in stats.get("by_risk", {}).items()]
    for name, s in groups:
        rows.append((name, s["total"], s["closed"], s["win_rate_pct"], s["avg_result_pct"], s["take_profit"],
                     s["trailing_stop"], s["stop_loss"], s["dev_sold"], s["time_up"]))
    return rows


def build_report(monitor, now: float | None = None) -> str:
    now = now or time.time()
    cfg = monitor.cfg
    stats = monitor.tracker.stats()
    paper = monitor.paper.report(now)
    rows = monitor.tracker.db.execute("SELECT * FROM callouts").fetchall()
    tips = suggest(cfg, rows, paper)
    problems = RECORDER.recent(now - 7 * 86400)
    h = monitor.health
    out = [
        "# Callout Master report",
        "",
        "_Paste this into Claude Code with the `jokingtim2468-max/app-again` repository open._",
        "",
        "**Request:** Read the problems and results below. Find the causes in the code and fix them, "
        "add tests that reproduce each problem, check the suggestions against the data and change defaults "
        "if they hold up, then release a new version. Don't make changes that raise risk to my money "
        "without saying so.",
        "",
        f"- Version {__version__}, mode **{cfg.mode}**, report made {time.strftime('%Y-%m-%d %H:%M', time.localtime(now))}",
        f"- Engine up {(now - h['started']) / 3600:.1f} h, {h['polls']} scans, last scan took {h['last_poll_s']:.1f} s, "
        f"{h['poll_failures']} scans failed, watching {len(monitor.watch)} coins",
        "",
        "## Problems (last 7 days)",
        "",
    ]
    if not problems:
        out.append("_none recorded_\n")
    for p in problems[:25]:
        out.append(f"- **{p['count']}×** `{p['source']}` {p['level']}: {p['message']} "
                   f"(first {time.strftime('%m-%d %H:%M', time.localtime(p['first']))}, "
                   f"last {time.strftime('%m-%d %H:%M', time.localtime(p['last']))})")
        if p["trace"]:
            out += ["", "```", p["trace"].rstrip(), "```"]
    out += ["", "## Signal results (after costs)", "", _table(_group_rows(stats))]
    callers = [("caller", "closed", "win %", "avg %")] + [
        (k, v["closed"], v["win_rate_pct"], v["avg_result_pct"]) for k, v in stats.get("by_caller", {}).items() if v["closed"]]
    out += ["### Callers", "", _table(callers if len(callers) > 1 else [])]
    stops = [r for r in rows if r["status"] == "sl"]
    if stops:
        out.append(f"Stop-loss set at {cfg.stop_loss_pct:g}%, stopped signals actually averaged {_avg(stops):+.1f}% "
                   f"(worst {min(r['result_pct'] for r in stops):+.1f}%).\n")
    ps = paper["stats"]
    out += ["## Paper account", "",
            f"- Started with ${paper['start_usd']:,.2f}, now ${paper['equity_usd']:,.2f} "
            f"(cash ${paper['cash_usd']:,.2f}, {len(paper['open'])} open, {len(paper['pending'])} orders waiting)",
            "- Profit: " + ", ".join(f"{k} {v['pnl_usd']:+,.2f} USD" for k, v in paper["periods"].items()),
            f"- {ps['trades']} closed trades, win rate {ps['win_rate_pct']}%, fees paid ${ps['fees_usd']:,.2f}, "
            f"price moved {ps['avg_reaction_move_pct']:+.2f}% on average during the buy delay",
            ""]
    skipped = [o for o in monitor.paper.db.execute("SELECT reason FROM paper_orders WHERE status='skipped'")]
    if skipped:
        out.append(f"- {len(skipped)} paper orders skipped, e.g. \"{skipped[-1][0]}\"\n")
    out += ["## Suggestions the app made from its own results", ""]
    out += [f"- **{t['title']}** — {t['why']} (change: `{t['change']}`)" for t in tips] or ["_none yet: "
            f"each needs at least {MIN_SAMPLE} closed signals in its group_"]
    try:
        from . import decisions
        rows = decisions.load(monitor.data_dir / "logs", days=7)
        if rows:
            out += ["", "## Decision log, last 7 days (full detail in logs/decisions-*.jsonl)", "", "```",
                    decisions.summary(rows), "```"]
    except Exception:
        log.exception("decision summary failed")
    out += ["", "## Settings (secrets blanked)", "", "```json"]
    import json
    out += [json.dumps(redact(cfg), indent=1), "```", ""]
    return "\n".join(out)


def save_report(monitor, now: float | None = None) -> Path:
    now = now or time.time()
    folder = monitor.data_dir / "reports"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"report-{time.strftime('%Y-%m-%d', time.localtime(now))}.md"
    path.write_text(build_report(monitor, now), encoding="utf-8")
    for old in sorted(folder.glob("report-*.md"))[:-30]:  # keep a month
        old.unlink()
    return path
