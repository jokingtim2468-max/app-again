"""Paper sims: unlimited paper books that run beside the live bot.

Each sim sees every coin the bot scores (calls and near-misses alike), decides with the live settings
plus its own overrides (Config.paper_sims), and exits with the same Tracker code using its own
overrides. Fills, fees and price impact are the same as the live paper account. Each sim keeps its
own SQLite file (data/sims/simN.db), so no sim can touch the live callouts. Sims never change the
live settings; they are evidence for the auto-improve learners to read.

Sims use prices and rug data the scan already fetched: no network calls of their own.
"""
from __future__ import annotations

import dataclasses
from pathlib import Path

from . import alerts, signals
from .config import Config
from .learn import passes
from .paper import PaperAccount, mode_summary
from .tracker import CATEGORY_EXIT_KEYS, Tracker

SETTING_NAMES = {f.name for f in dataclasses.fields(Config)}


def sim_config(cfg: Config, overrides: dict) -> Config:
    """The live settings with one sim's overrides on top, and an unlimited paper balance. A key that
    Config does not have is an error: a sim must never silently do nothing."""
    bad = sorted(k for k in overrides if k not in SETTING_NAMES or k == "paper_sims")
    if bad:
        raise ValueError("paper sim overrides with unknown settings: " + ", ".join(bad))
    extra = dict(overrides)
    if any(k in CATEGORY_EXIT_KEYS for k in extra) and "exit_by_category" not in extra:
        extra["exit_by_category"] = {}     # the sim's own sell settings apply to every call, not the learned per-type ones
    return dataclasses.replace(cfg, paper_unlimited=True, **extra)


def _positions(paper: PaperAccount) -> list[dict]:
    """Positions with the same P&L fields PaperAccount.report() gives them."""
    with paper.lock:
        rows = [dict(r) for r in paper.db.execute("SELECT * FROM paper_positions")]
    for p in rows:
        value = p["qty"] * (p["last_price"] or 0)
        p["pnl_usd"] = round(p["proceeds_usd"] + value - p["cost_usd"], 2)
    return rows


class SimBook:
    """One sim. A bad override (a key Config does not have) leaves the book broken: it is shown with the
    error and never trades, so one typo in config.json cannot stop the live bot."""

    def __init__(self, index: int, spec: dict, cfg: Config, path: Path):
        self.name = str(spec.get("name") or f"Sim {index + 1}")
        self.overrides = dict(spec.get("overrides") or {}) if isinstance(spec, dict) else {}
        self.only = str(spec.get("only") or "") if isinstance(spec, dict) else ""   # trades only calls of this category
        self.error = ""
        self.cfg: Config | None = None
        try:
            self.cfg = sim_config(cfg, self.overrides)
        except (ValueError, TypeError) as exc:
            self.error = str(exc)
            return
        self.tracker = Tracker(path)
        self.paper = PaperAccount(path, cfg.paper_start_usd)
        self._view_key, self._view = None, None   # this book's summary row, rebuilt only when its data changed


class SimBank:
    def __init__(self, cfg: Config, data_dir: Path):
        folder = data_dir / "sims"
        folder.mkdir(parents=True, exist_ok=True)
        self.books = [SimBook(i, spec, cfg, folder / f"sim{i + 1}.db") for i, spec in enumerate(cfg.paper_sims or [])]
        self.view: list[dict] = []     # latest summary, replaced whole each poll (the web server reads it)
        self.refresh_view()

    def working(self) -> list[SimBook]:
        return [b for b in self.books if not b.error]

    def prepare(self, cfg: Config) -> None:
        """Rebuild each sim's settings from the live ones (they follow every settings change)."""
        for book in self.working():
            book.cfg = sim_config(cfg, book.overrides)

    def open_tokens(self) -> set[tuple[str, str]]:
        return {t for book in self.working() for t in book.tracker.open_tokens()}

    def decide(self, chain: str, addr: str, pair: dict, snap: dict, live_ev, *, fresh: bool, rug: dict | None,
               prev: dict | None, mentions: int, was_bonding: bool, launch: bool, now: float, tag: str = "") -> None:
        """Each sim decides on this coin with its own settings. live_ev is the live bot's evaluation,
        reused by any sim that has no overrides. tag = the category traction.py gives this coin (INU, SESSION)."""
        symbol = (pair.get("baseToken") or {}).get("symbol", "?")
        memo: dict = {}   # one coin, one poll: the books with their own settings share the parts that do not depend on them
        for book in self.working():
            cfg = book.cfg
            if book.overrides:
                ev = signals.evaluate(pair, prev, rug, cfg, was_bonding, mentions, memo=memo)
                if launch and ev.category == "BONDING":
                    ev.category = "LAUNCH"
            else:
                ev = live_ev
            if tag:
                ev.category = tag
            if book.only and ev.category != book.only:
                continue
            level = ev.level(cfg) or ("MIGRATION" if fresh and not ev.rejected and ev.score >= cfg.migration_min_score else "")
            if level and cfg.entry_filters:
                seen = {"category": ev.category, "score": ev.score, "c1h": snap["c1h"], "liq": snap["liq"],
                        "dex_paid": snap["dex_paid"], "buyers_1h": snap["b1h"], "sellers_1h": snap["s1h"]}
                if not passes(cfg.entry_filters, seen):
                    level = ""
            if not level or snap["price"] <= 0:
                continue
            last = book.tracker.last_callout(chain, addr)
            if last and now - last["called_at"] < cfg.cooldown_minutes * 60:
                continue
            sized = alerts.position_size(cfg, snap["liq"])
            book.tracker.record(chain, addr, symbol, pair.get("url", ""), ev.score, snap["price"], now, ev.category,
                                ev.risky, None, None, pair.get("pairAddress"), sized and sized[0], [])
            book.paper.on_buy(book.tracker.last_callout(chain, addr), cfg, now)

    def settle(self, chain: str, addr: str, snap: dict | None, now: float) -> None:
        """Feed the latest price to each sim's open position: trims, exits, paper orders."""
        price = snap["price"] if snap else None
        pop = {"buyers_5m": snap["b5"], "sellers_5m": snap["s5"]} if snap else None
        for book in self.working():
            trims, closed = book.tracker.step(chain, addr, price, book.cfg, now, pop=pop)
            for trim in trims:
                book.paper.on_trim(trim["row"], trim["fraction"], book.cfg, now)
            for row in closed:
                book.paper.on_close(row, alerts.SELL_REASONS.get(row["status"], row["status"]), book.cfg, now)

    def pay(self, quotes: dict, now: float) -> None:
        """Fill the sims' paper orders that are due, at the prices the scan just fetched."""
        for book in self.working():
            size = _sizer(book.cfg)
            book.paper.process(now, quotes, book.cfg, size)
            held = {addr for _, addr in book.tracker.open_tokens()}
            book.paper.mark({a: q for a, q in quotes.items() if a in held})

    def summary(self) -> list[dict]:
        rows = []
        for i, book in enumerate(self.books):
            if book.error:
                rows.append({"name": book.name, "overrides": book.overrides, "index": i + 1, "error": book.error,
                             "profit_usd": None})
                continue
            key = (book.tracker.gen, book.paper.gen)   # the book's data changes only through these two
            if key != book._view_key:
                cats = {r[0]: r[1] for r in book.tracker.db.execute("SELECT id, category FROM callouts")}
                s = mode_summary(_positions(book.paper), cats, "unlimited")
                book._view = {
                    "name": book.name, "overrides": book.overrides, "index": i + 1,
                    "trades": s["trades"], "open": s["open_trades"], "profit_usd": s["profit_usd"],
                    "profit_pct_of_staked": s["profit_pct_of_staked"], "staked_usd": s["staked_usd"],
                    "win_rate_pct": s["win_rate_pct"], "avg_per_trade_usd": s["avg_per_trade_usd"],
                    "best_usd": s["best_usd"], "worst_usd": s["worst_usd"],
                    "peak_money_usd": s["peak_capital_usd"], "max_drawdown_usd": s["max_drawdown_usd"],
                    "max_drawdown_pct": s["max_drawdown_pct"],
                }
                book._view_key = key
            rows.append(dict(book._view))
        rows.sort(key=lambda r: (r["profit_usd"] is not None, r["profit_usd"] or 0), reverse=True)
        for rank, row in enumerate(rows, 1):
            row["rank"] = rank
        return rows

    def refresh_view(self) -> None:
        self.view = self.summary()


def _sizer(cfg: Config):
    def size(equity: float, liq: float) -> float:
        sized = alerts.position_size(dataclasses.replace(cfg, bankroll_usd=equity), liq)
        return sized[0] if sized else 0.0
    return size
