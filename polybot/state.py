"""SQLite state. A turn is tradeable only if its decision was locked BEFORE entry
time by a running process. After restart, unlocked past/in-progress turns are SKIPPED (Rule 3)."""
from __future__ import annotations
import sqlite3, time

SCHEMA = """
CREATE TABLE IF NOT EXISTS turns(
  turn_start INTEGER PRIMARY KEY, side INTEGER, locked_at REAL, status TEXT);
CREATE TABLE IF NOT EXISTS trades(
  id INTEGER PRIMARY KEY AUTOINCREMENT, turn_start INTEGER, mode TEXT, side INTEGER,
  ask REAL, stake REAL, shares REAL, won INTEGER, pnl REAL, ts REAL);
"""


class Store:
    def __init__(self, path: str):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.executescript(SCHEMA)

    def lock(self, turn_start: int, side: int, now: float | None = None) -> bool:
        now = time.time() if now is None else now
        if now >= turn_start:  # too late: never reconstruct
            self.db.execute("INSERT OR IGNORE INTO turns VALUES(?,?,?,?)", (turn_start, side, now, "SKIPPED"))
            self.db.commit()
            return False
        self.db.execute("INSERT OR IGNORE INTO turns VALUES(?,?,?,?)", (turn_start, side, now, "LOCKED"))
        self.db.commit()
        return self.status(turn_start) == "LOCKED"

    def status(self, turn_start: int) -> str | None:
        r = self.db.execute("SELECT status FROM turns WHERE turn_start=?", (turn_start,)).fetchone()
        return r[0] if r else None

    def record_trade(self, **t) -> None:
        self.db.execute("INSERT INTO trades(turn_start,mode,side,ask,stake,shares,won,pnl,ts) VALUES(?,?,?,?,?,?,?,?,?)",
                        (t["turn_start"], t["mode"], t["side"], t["ask"], t["stake"], t["shares"],
                         t.get("won"), t.get("pnl"), time.time()))
        self.db.commit()

    def trades(self, limit: int = 200) -> list[dict]:
        cur = self.db.execute("SELECT * FROM trades ORDER BY id DESC LIMIT ?", (limit,))
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


def open_trades(store: "Store") -> list[dict]:
    cur = store.db.execute("SELECT * FROM trades WHERE pnl IS NULL")
    cols = [c[0] for c in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def settle(store: "Store", trade_id: int, won: bool, pnl: float) -> None:
    store.db.execute("UPDATE trades SET won=?, pnl=? WHERE id=?", (int(won), pnl, trade_id))
    store.db.commit()
