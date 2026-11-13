"""Wallet P&L: what your wallets are worth over time, and how much you made each day, week,
month and overall.

Every few minutes the app values your wallets: SOL plus every coin held, at market price.
Profit for a period = value now - value at the start of the period - money you added
(deposits) + money you took out (withdrawals). Moving SOL in or out is not profit, so those
moves are recorded as flows: jumps that look like one are suggested for you to confirm, and
you can add them by hand.
"""
from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS wallet_snapshots (
    t REAL PRIMARY KEY,
    sol REAL,              -- SOL held across your wallets
    sol_price REAL,        -- USD per SOL
    tokens_usd REAL,       -- every other coin held, at market price
    total_usd REAL,
    mints TEXT             -- coins held, comma separated (to tell trades from deposits)
);
CREATE TABLE IF NOT EXISTS wallet_flows (
    id INTEGER PRIMARY KEY,
    t REAL,
    amount_usd REAL,       -- + deposit, - withdrawal
    note TEXT DEFAULT '',
    status TEXT DEFAULT 'confirmed'   -- confirmed | suggested | dismissed
);
"""

MIN_TOKEN_LIQ_USD = 500  # coins with less pool liquidity than this are valued at 0 (airdropped spam)


def period_starts(now: float) -> dict[str, float]:
    """Local midnight today, Monday this week, the 1st of this month."""
    lt = time.localtime(now)
    day = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))
    return {"today": day, "week": day - lt.tm_wday * 86400,
            "month": time.mktime((lt.tm_year, lt.tm_mon, 1, 0, 0, 0, 0, 0, -1))}


class WalletBook:
    def __init__(self, path: Path | str):
        self.db = sqlite3.connect(str(path), check_same_thread=False, timeout=10)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        with self.lock:
            self.db.executescript(SCHEMA)

    # ---- recording ----
    def record(self, t: float, sol: float, sol_price: float, tokens_usd: float, mints: set[str]) -> dict | None:
        """Store a snapshot. Returns a suggested deposit/withdrawal if the move looks like one."""
        total = sol * sol_price + tokens_usd
        with self.lock:
            prev = self.db.execute("SELECT * FROM wallet_snapshots ORDER BY t DESC LIMIT 1").fetchone()
            self.db.execute("INSERT OR REPLACE INTO wallet_snapshots VALUES (?,?,?,?,?,?)",
                            (t, sol, sol_price, tokens_usd, total, ",".join(sorted(mints))))
            suggestion = None
            if prev is not None:
                # SOL moved but the same coins are held and their value barely moved: not a trade.
                d_sol = (sol - prev["sol"]) * sol_price
                d_tok = tokens_usd - prev["tokens_usd"]
                same_coins = prev["mints"] == ",".join(sorted(mints))
                if same_coins and abs(d_sol) >= max(5.0, 0.02 * prev["total_usd"]) and abs(d_tok) < 0.25 * abs(d_sol):
                    cur = self.db.execute(
                        "INSERT INTO wallet_flows (t, amount_usd, note, status) VALUES (?,?,?, 'suggested')",
                        (t, round(d_sol, 2), "deposit?" if d_sol > 0 else "withdrawal?"))
                    suggestion = {"id": cur.lastrowid, "amount_usd": round(d_sol, 2)}
            self.db.commit()
        return suggestion

    def add_flow(self, amount_usd: float, note: str = "", t: float | None = None) -> int:
        amount_usd = float(amount_usd)
        if amount_usd == 0:
            raise ValueError("amount can't be 0")
        with self.lock:
            cur = self.db.execute("INSERT INTO wallet_flows (t, amount_usd, note) VALUES (?,?,?)",
                                  (t or time.time(), amount_usd, str(note)[:200]))
            self.db.commit()
            return cur.lastrowid

    def set_flow(self, flow_id: int, status: str) -> None:
        if status not in ("confirmed", "dismissed", "deleted"):
            raise ValueError("bad status")
        with self.lock:
            if status == "deleted":
                self.db.execute("DELETE FROM wallet_flows WHERE id=?", (int(flow_id),))
            else:
                self.db.execute("UPDATE wallet_flows SET status=? WHERE id=?", (status, int(flow_id)))
            self.db.commit()

    def pending(self) -> int:
        """Balance moves waiting for you to say whether they were deposits."""
        with self.lock:
            return self.db.execute("SELECT COUNT(*) FROM wallet_flows WHERE status='suggested'").fetchone()[0]

    # ---- reading ----
    def _value_at(self, rows: list, t: float) -> float | None:
        """Wallet value at time t: last snapshot at or before t, else the first one after."""
        before = [r for r in rows if r["t"] <= t]
        if before:
            return before[-1]["total_usd"]
        return rows[0]["total_usd"] if rows else None

    def report(self, now: float | None = None, days: int = 30) -> dict:
        now = now or time.time()
        with self.lock:
            rows = self.db.execute("SELECT * FROM wallet_snapshots ORDER BY t").fetchall()
            flows = [dict(r) for r in self.db.execute("SELECT * FROM wallet_flows ORDER BY t DESC")]
        out = {"flows": flows, "periods": {}, "days": [], "curve": [], "now": None}
        if not rows:
            return out
        confirmed = [f for f in flows if f["status"] == "confirmed"]
        current = rows[-1]["total_usd"]
        first_t = rows[0]["t"]
        out["now"] = {"total_usd": round(current, 2), "sol": rows[-1]["sol"], "sol_price": rows[-1]["sol_price"],
                      "tokens_usd": round(rows[-1]["tokens_usd"], 2), "at": rows[-1]["t"], "since": first_t}

        def pnl(start: float, end: float = now) -> dict:
            start = max(start, first_t)
            begin, finish = self._value_at(rows, start), self._value_at(rows, end)
            # Only flows the snapshots have caught up with: a deposit recorded a minute ago is not
            # in the latest balance yet, and counting it would show a fake loss until the next one.
            end = min(end, rows[-1]["t"])
            added = sum(f["amount_usd"] for f in confirmed if start < f["t"] <= end)
            made = finish - begin - added
            base = begin + sum(f["amount_usd"] for f in confirmed if start < f["t"] <= end and f["amount_usd"] > 0)
            return {"pnl_usd": round(made, 2), "pnl_pct": round(100 * made / base, 2) if base > 0 else None,
                    "start_usd": round(begin, 2), "flows_usd": round(added, 2), "since": start}

        for name, start in period_starts(now).items():
            out["periods"][name] = pnl(start)
        out["periods"]["all"] = pnl(first_t)
        out["periods"]["d7"] = pnl(now - 7 * 86400)   # rolling 7 days, for the Bot Calls strip

        today = period_starts(now)["today"]
        for i in range(days - 1, -1, -1):
            day_start = today - i * 86400
            if day_start + 86400 <= first_t:
                continue
            p = pnl(day_start, min(day_start + 86400, now))
            out["days"].append({"day": time.strftime("%b %d", time.localtime(day_start)), "pnl_usd": p["pnl_usd"]})

        # balance curve, thinned to ~300 points
        step = max(1, len(rows) // 300)
        out["curve"] = [{"t": r["t"], "total_usd": round(r["total_usd"], 2)} for r in rows[::step]]
        if out["curve"][-1]["t"] != rows[-1]["t"]:
            out["curve"].append({"t": rows[-1]["t"], "total_usd": round(current, 2)})
        return out
