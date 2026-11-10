"""SQLite record of every callout and how it played out (paper trade).

Each callout is "entered" at the alert price and closed at the first of: take-profit hit,
stop-loss hit, the dev selling, or the tracking window expiring. stats() is the honest answer
to "do these callouts make money?" - split by coin type and by rug-risk - so check it before
risking anything real.
"""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path

from .config import Config

SCHEMA = """
CREATE TABLE IF NOT EXISTS callouts (
    id INTEGER PRIMARY KEY,
    chain TEXT, address TEXT, symbol TEXT, url TEXT,
    called_at REAL, score REAL, entry_price REAL,
    category TEXT DEFAULT '', risky INTEGER DEFAULT 0,
    dev_balance REAL,                -- creator wallet holding at callout time (NULL = unknown)
    creator TEXT,                    -- creator wallet address (Solana), for on-chain dev watching
    pair TEXT,                       -- DEX pair address (what Axiom's coin page URL uses)
    size_usd REAL,                   -- suggested position size at the BUY (NULL = sizing off)
    callers TEXT DEFAULT '',         -- Telegram/X callers that posted it before the BUY, comma separated
    peak_price REAL, last_price REAL,
    status TEXT DEFAULT 'open',      -- open | tp | trail | sl | dev | expired | you
    result_pct REAL, closed_at REAL
);
CREATE INDEX IF NOT EXISTS idx_callouts_token ON callouts(chain, address, called_at);
"""


def _summarise(rows) -> dict:
    done = [r for r in rows if r["status"] != "open"]
    results = sorted(r["result_pct"] for r in done)
    out = {"total": len(rows), "open": len(rows) - len(done), "closed": len(done)}
    for status, name in (("tp", "take_profit"), ("trail", "trailing_stop"), ("sl", "stop_loss"),
                         ("dev", "dev_sold"), ("expired", "time_up"), ("you", "you_sold")):
        out[name] = sum(r["status"] == status for r in done)
    out["win_rate_pct"] = round(100 * sum(x > 0 for x in results) / len(done), 1) if done else None
    out["avg_result_pct"] = round(sum(results) / len(results), 2) if results else None
    out["median_result_pct"] = round(results[len(results) // 2], 2) if results else None
    out["best_peak_pct"] = round(max(((r["peak_price"] / r["entry_price"] - 1) * 100 for r in rows), default=0), 1)
    return out


class Tracker:
    def __init__(self, path: Path | str):
        self.db = sqlite3.connect(str(path), check_same_thread=False)  # one writer: the monitor thread
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        have = {r[1] for r in self.db.execute("PRAGMA table_info(callouts)")}
        for column, kind in (("creator", "TEXT"), ("pair", "TEXT"), ("size_usd", "REAL"),
                             ("callers", "TEXT DEFAULT ''")):  # databases from older versions
            if column not in have:
                self.db.execute(f"ALTER TABLE callouts ADD COLUMN {column} {kind}")

    def last_callout(self, chain: str, address: str):
        return self.db.execute(
            "SELECT * FROM callouts WHERE chain=? AND address=? ORDER BY called_at DESC LIMIT 1", (chain, address)
        ).fetchone()

    def record(self, chain, address, symbol, url, score, price, now=None,
               category="", risky=False, dev_balance=None, creator=None, pair=None,
               size_usd=None, callers=()) -> None:
        self.db.execute(
            "INSERT INTO callouts (chain,address,symbol,url,called_at,score,entry_price,category,risky,"
            "dev_balance,creator,pair,size_usd,callers,peak_price,last_price) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (chain, address, symbol, url, now or time.time(), score, price, category, int(risky),
             dev_balance, creator, pair, size_usd, ",".join(callers), price, price),
        )
        self.db.commit()

    def recent(self, limit: int = 100) -> list[dict]:
        rows = self.db.execute("SELECT * FROM callouts ORDER BY called_at DESC LIMIT ?", (limit,))
        return [dict(r) for r in rows]

    def open_rows(self) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM callouts WHERE status='open'").fetchall()

    def open_tokens(self) -> list[tuple[str, str]]:
        return list({(r["chain"], r["address"]) for r in self.open_rows()})

    def update(self, chain: str, address: str, price: float | None, cfg: Config, now=None,
               dev_sold: bool = False) -> list[sqlite3.Row]:
        """Feed the latest price to open callouts. Returns the ones that just closed."""
        now = now or time.time()
        closed = []
        rows = self.db.execute(
            "SELECT * FROM callouts WHERE chain=? AND address=? AND status='open'", (chain, address)
        ).fetchall()
        for row in rows:
            last = price if price and price > 0 else row["last_price"]
            pct = (last / row["entry_price"] - 1) * 100
            peak_pct = (max(row["peak_price"], last) / row["entry_price"] - 1) * 100
            status = "open"
            if pct >= cfg.take_profit_pct:
                status, pct = "tp", cfg.take_profit_pct
            elif peak_pct >= cfg.trail_arm_pct and last <= max(row["peak_price"], last) * (1 - cfg.trail_drop_pct / 100):
                status = "trail"
            elif pct <= cfg.stop_loss_pct:
                status = "sl"  # keep the real pct: gaps through the stop are real losses
            elif dev_sold:
                status = "dev"
            elif now - row["called_at"] >= cfg.track_hours * 3600:
                status = "expired"
            self.db.execute(
                "UPDATE callouts SET last_price=?, peak_price=MAX(peak_price, ?), status=?, result_pct=?, closed_at=?"
                " WHERE id=?",
                (last, last, status, pct - cfg.round_trip_cost_pct if status != "open" else None,
                 now if status != "open" else None, row["id"]),
            )
            if status != "open":
                closed.append(self.db.execute("SELECT * FROM callouts WHERE id=?", (row["id"],)).fetchone())
        self.db.commit()
        return closed

    def close_bag(self, chain: str, address: str, cfg: Config, now=None) -> list[sqlite3.Row]:
        """You sold a coin from your wallet: close its open MY BAG signal at the last price."""
        now = now or time.time()
        rows = self.db.execute("SELECT * FROM callouts WHERE chain=? AND address=? AND status='open' AND category='MY BAG'",
                               (chain, address)).fetchall()
        for row in rows:
            pct = (row["last_price"] / row["entry_price"] - 1) * 100 - cfg.round_trip_cost_pct
            self.db.execute("UPDATE callouts SET status='you', result_pct=?, closed_at=? WHERE id=?", (pct, now, row["id"]))
        self.db.commit()
        return [self.db.execute("SELECT * FROM callouts WHERE id=?", (r["id"],)).fetchone() for r in rows]

    def closed_since(self, since: float) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM callouts WHERE status!='open' AND closed_at>=? ORDER BY closed_at",
                               (since,)).fetchall()

    def stats(self) -> dict:
        rows = self.db.execute("SELECT * FROM callouts").fetchall()
        out = {"all": _summarise(rows), "by_type": {}, "by_risk": {}}
        for cat in sorted({r["category"] for r in rows}):
            out["by_type"][cat or "?"] = _summarise([r for r in rows if r["category"] == cat])
        callers: dict[str, list] = {}
        for r in rows:
            for c in filter(None, (r["callers"] or "").split(",")):
                callers.setdefault(c, []).append(r)
        out["by_caller"] = {c: _summarise(rs) for c, rs in callers.items()}
        for flag, name in ((0, "clean"), (1, "high_risk")):
            subset = [r for r in rows if r["risky"] == flag]
            if subset:
                out["by_risk"][name] = _summarise(subset)
        return out
