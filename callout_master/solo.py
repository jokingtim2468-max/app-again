"""Solo specialist books: what each voting specialist would earn trading ALONE, live.

A coin is "bought" by specialist S when S's own vote clears the call line (the migration line for a fresh
migration) and the safety check did not veto the coin. Each specialist has its own paper book: its own
SQLite file (data/solo/<name>.db), the bot's own Tracker for the exits, and the same $25 stake, fees and
price impact as the replay lab (replaylab.py). The votes are the ones the scan already computed, so this
makes no network calls of its own. Open solo positions ride the existing price batch, as the paper sims do.

Solo books never change a setting. They are evidence: learn.run_weights can read their summary, and the
Paper tab shows it.
"""
from __future__ import annotations

from pathlib import Path

from . import replaylab, specialists
from .config import Config
from .tracker import Tracker

LABELS = {"order_flow": "Order flow", "chart": "Chart", "crowd": "Crowd", "coinmodel": "Coin model", "smart": "Smart wallets"}
NOTES = {"coinmodel": "no fast-call vote: the coin model votes on swing coins only"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS solo_trades (
    callout_id INTEGER PRIMARY KEY, stake_usd REAL, liq_usd REAL,
    pnl_usd REAL, closed INTEGER DEFAULT 0, closed_at REAL);
CREATE TABLE IF NOT EXISTS solo_legs (callout_id INTEGER, share REAL, pct REAL);
"""


class SoloBook:
    def __init__(self, name: str, path: Path):
        self.name = name
        self.tracker = Tracker(path)
        self.db = self.tracker.db
        self.db.executescript(SCHEMA)
        self.gen = 0                 # bumped on every solo write (with the tracker's gen: the key of rows() caching)
        self._rows_key, self._rows = None, []

    def open_tokens(self) -> list[tuple[str, str]]:
        return self.tracker.open_tokens()

    def open(self, chain: str, addr: str, symbol: str, url: str, score: float, price: float, now: float,
             category: str, risky: bool, liq: float, stake: float) -> None:
        self.tracker.record(chain, addr, symbol, url, score, price, now, category, risky, size_usd=stake)
        row = self.tracker.last_callout(chain, addr)
        self.db.execute("INSERT INTO solo_trades (callout_id, stake_usd, liq_usd) VALUES (?,?,?)",
                        (row["id"], stake, liq))
        self.db.commit()
        self.gen += 1

    def _meta(self, callout_id: int):
        return self.db.execute("SELECT * FROM solo_trades WHERE callout_id=?", (callout_id,)).fetchone()

    def _trims(self, callout_id: int) -> list[tuple[float, float]]:
        return [(r["share"], r["pct"]) for r in self.db.execute(
            "SELECT share, pct FROM solo_legs WHERE callout_id=? ORDER BY rowid", (callout_id,))]

    def settle(self, chain: str, addr: str, price: float | None, pop: dict | None, cfg: Config, now: float) -> None:
        """Feed the latest price: record trims, close what closed, mark what is still open."""
        trims, closed = self.tracker.step(chain, addr, price, cfg, now, pop=pop)
        for tr in trims:
            self.db.execute("INSERT INTO solo_legs (callout_id, share, pct) VALUES (?,?,?)",
                            (tr["row"]["id"], tr["fraction"], tr["pct"]))
        for row in closed:
            meta = self._meta(row["id"])
            legs = replaylab.legs_of(row["entry_price"], self._trims(row["id"]), row, row["last_price"])
            pnl = replaylab.pnl_usd(legs, row["entry_price"], meta["stake_usd"], meta["liq_usd"], cfg, closed=True)
            self.db.execute("UPDATE solo_trades SET pnl_usd=?, closed=1, closed_at=? WHERE callout_id=?",
                            (pnl, now, row["id"]))
        for row in self.db.execute("SELECT * FROM callouts WHERE chain=? AND address=? AND status='open' ORDER BY called_at, id", (chain, addr)).fetchall():
            meta = self._meta(row["id"])
            if meta is None:
                continue
            last = price if price and price > 0 else row["last_price"]
            legs = replaylab.legs_of(row["entry_price"], self._trims(row["id"]), None, last)
            pnl = replaylab.pnl_usd(legs, row["entry_price"], meta["stake_usd"], meta["liq_usd"], cfg, closed=False)
            self.db.execute("UPDATE solo_trades SET pnl_usd=? WHERE callout_id=?", (pnl, row["id"]))
        self.db.commit()
        self.gen += 1

    def rows(self) -> list[dict]:
        key = (self.tracker.gen, self.gen)   # cached until a trade or a price changed
        if key == self._rows_key:
            return self._rows
        self._rows = self._read_rows()
        self._rows_key = key
        return self._rows

    def _read_rows(self) -> list[dict]:
        out = []
        for r in self.db.execute("SELECT s.*, c.category, c.called_at FROM solo_trades s "
                                 "JOIN callouts c ON c.id = s.callout_id"):
            out.append({"closed": bool(r["closed"]), "pnl_usd": r["pnl_usd"] or 0.0, "stake": r["stake_usd"] or 0.0,
                        "category": r["category"], "decided_at": r["closed_at"] or r["called_at"]})
        return out


class SoloBank:
    def __init__(self, cfg: Config, data_dir: Path):
        folder = Path(data_dir) / "solo"
        folder.mkdir(parents=True, exist_ok=True)
        self.books = {name: SoloBook(name, folder / f"{name}.db") for name in specialists.SPECIALISTS}
        self.view: dict = {"specialists": [], "by_name": {}, "stake_usd": replaylab.STAKE_USD}
        self.refresh_view()

    def open_tokens(self) -> set[tuple[str, str]]:
        return {t for book in self.books.values() for t in book.open_tokens()}

    def decide(self, chain: str, addr: str, symbol: str, url: str, ev, snap: dict, fresh: bool,
               cfg: Config, now: float) -> None:
        """Open a solo call for each specialist whose own vote clears the line. ev is the final evaluation of
        this poll (after the RugCheck re-check); a vetoed or rejected coin has no votes and opens nothing."""
        if not ev.votes or ev.rejected:
            return
        line = cfg.migration_min_score if fresh else cfg.callout_score
        if not any(v is not None and v >= line for v in ev.votes.values()):
            return   # no specialist clears the line: nothing to size (the stake is only worked out when needed)
        stake = replaylab.stake_for(cfg, snap["liq"])
        if stake <= 0 or snap["price"] <= 0:
            return
        for name, book in self.books.items():
            vote = ev.votes.get(name)
            if vote is None or vote < line:
                continue
            last = book.tracker.last_callout(chain, addr)
            if not replaylab._may_call((last["called_at"], last["score"]) if last else None, now, vote, cfg):
                continue
            book.open(chain, addr, symbol, url, vote, snap["price"], now, ev.category, ev.risky, snap["liq"], stake)

    def settle(self, chain: str, addr: str, snap: dict | None, cfg: Config, now: float) -> None:
        price = snap["price"] if snap else None
        pop = {"buyers_5m": snap["b5"], "sellers_5m": snap["s5"]} if snap else None
        for book in self.books.values():
            book.settle(chain, addr, price, pop, cfg, now)

    def refresh_view(self) -> None:
        rows = []
        for name in specialists.SPECIALISTS:
            book = self.books[name]
            s = replaylab.summarise(book.rows())
            rows.append({"name": name, "label": LABELS[name], "trades": s["trades"], "open": s["open"],
                         "profit_usd": s["profit_usd"], "staked_usd": s["staked_usd"],
                         "profit_pct_of_staked": s["profit_pct_of_staked"], "win_rate_pct": s["win_rate_pct"],
                         "avg_per_trade_usd": s["avg_per_trade_usd"], "max_drawdown_usd": s["max_drawdown_usd"],
                         "note": NOTES.get(name, "")})
        self.view = {"specialists": rows, "by_name": {r["name"]: r for r in rows},
                     "stake_usd": replaylab.STAKE_USD}
