"""SQLite record of every callout and how it played out (paper trade).

Each callout is "entered" at the alert price and closed at the first of: take-profit hit,
stop-loss hit, the dev selling, or the tracking window expiring. stats() is the honest answer
to "do these callouts make money?" - split by coin type and by rug-risk - so check it before
risking anything real.
"""
from __future__ import annotations

import dataclasses
import sqlite3
import time
from pathlib import Path

from .config import Config


_LADDERS: dict[tuple, list] = {}


def trim_ladder(cfg: Config) -> list[tuple[float, float]]:
    """[(gain %, share of the original position)] from cfg.trims like ["20:50", "50:25"]. Cached by its inputs
    (the same few ladders come back on every price tick)."""
    key = tuple(str(x) for x in (cfg.trims or []))
    if key not in _LADDERS:
        if len(_LADDERS) > 256:
            _LADDERS.clear()
        _LADDERS[key] = _trim_ladder(key)
    return list(_LADDERS[key])   # a copy: callers may keep or change their own list


def _trim_ladder(items: tuple) -> list[tuple[float, float]]:
    steps = []
    for item in items:
        try:
            gain, sell = (float(x) for x in str(item).split(":"))
        except ValueError:
            continue
        if gain > 0 and 0 < sell <= 100:
            steps.append((gain, sell / 100))
    steps.sort()
    total, out = 0.0, []
    for gain, share in steps:  # never more than the whole position
        share = min(share, 1 - total)
        if share > 0:
            out.append((gain, share))
            total += share
    return out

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
    remaining REAL DEFAULT 1,        -- share of the position still held after trims
    realized_pct REAL DEFAULT 0,     -- % gain already banked by trims (weighted by share sold)
    trims INTEGER DEFAULT 0,         -- trim steps done
    peak_price REAL, last_price REAL,
    status TEXT DEFAULT 'open',      -- open | tp | trail | sl | dev | expired | you
    result_pct REAL, closed_at REAL
);
CREATE INDEX IF NOT EXISTS idx_callouts_token ON callouts(chain, address, called_at);
"""


def tune(con: sqlite3.Connection) -> sqlite3.Connection:
    """Speed settings for every SQLite file the bot writes: WAL (readers never block the writer) and
    synchronous=NORMAL (safe against a crash of the app; at worst the last commit is lost on power cut)."""
    try:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA synchronous=NORMAL")
    except sqlite3.DatabaseError:
        pass
    return con



def sellers_outnumber(cfg: Config, pop: dict | None, pct: float) -> bool:
    """True when the call is in profit and the 5-minute sell transactions exceed the buy transactions by
    cfg.exit_on_sellers_ratio. Unknown population (None, or no trades) never triggers a sell."""
    ratio = getattr(cfg, "exit_on_sellers_ratio", None)
    if not ratio or not pop or pct <= 0:
        return False
    buys, sells = pop.get("buyers_5m"), pop.get("sellers_5m")
    if buys is None or sells is None or buys + sells <= 0:
        return False
    return sells > ratio * buys


# The sell settings that can differ per call type (learn.run_exits learns them per category).
CATEGORY_EXIT_KEYS = ("lock_after_pct", "lock_share", "trail_drop_pct", "stop_loss_pct", "exit_on_sellers_ratio")


def exits_for(cfg, category: str):
    """cfg with this call category's own sell settings on top; cfg itself when the category has none."""
    own = (getattr(cfg, "exit_by_category", None) or {}).get(category)
    if not own:
        return cfg
    return dataclasses.replace(cfg, **{k: v for k, v in own.items() if k in CATEGORY_EXIT_KEYS})


def _summarise(rows) -> dict:
    done = [r for r in rows if r["status"] != "open"]
    results = sorted(r["result_pct"] for r in done)
    out = {"total": len(rows), "open": len(rows) - len(done), "closed": len(done)}
    for status, name in (("tp", "take_profit"), ("trail", "trailing_stop"), ("sl", "stop_loss"),
                         ("dev", "dev_sold"), ("expired", "time_up"), ("you", "you_sold"), ("sellers", "sellers_outnumber"),
                         ("safety", "safety_sold")):
        out[name] = sum(r["status"] == status for r in done)
    out["win_rate_pct"] = round(100 * sum(x > 0 for x in results) / len(done), 1) if done else None
    out["avg_result_pct"] = round(sum(results) / len(results), 2) if results else None
    out["median_result_pct"] = round(results[len(results) // 2], 2) if results else None
    out["best_peak_pct"] = round(max(((r["peak_price"] / r["entry_price"] - 1) * 100 for r in rows), default=0), 1)
    return out


INDEXES = """
CREATE INDEX IF NOT EXISTS idx_callouts_status ON callouts(status, closed_at);
CREATE INDEX IF NOT EXISTS idx_callouts_called ON callouts(called_at);
"""


def advance(row, price, ladder, rc, cfg, now, dev_sold=False, pop=None, force_sell=False):
    """ONE set of sell rules: the next state of an open callout after a price. Pure (no database), so the live
    Tracker and the replay lab run exactly the same code. row is any mapping with the callouts columns.
    Returns (updates, new_trims, pct_at_close): updates = the new column values; new_trims = [(share, pct)] of
    trim steps taken now (share of the original position, gain at the trim)."""
    last = price if price and price > 0 else row["last_price"]
    pct = (last / row["entry_price"] - 1) * 100
    peak = max(row["peak_price"], last)
    peak_pct = (peak / row["entry_price"] - 1) * 100
    remaining = row["remaining"] if row["remaining"] is not None else 1.0
    realized = row["realized_pct"] or 0.0
    done = row["trims"] or 0
    new_trims = []
    while ladder and done < len(ladder) and remaining > 1e-9 and pct >= ladder[done][0]:
        share = min(ladder[done][1], remaining)
        realized += share * pct
        remaining -= share
        done += 1
        new_trims.append((share, pct))
    stop = max(rc.stop_loss_pct, 0.0) if done and cfg.breakeven_after_trim else rc.stop_loss_pct
    status = "open"
    if remaining <= 1e-9:
        status = "tp"
    elif not ladder and pct >= cfg.take_profit_pct:
        status, pct = "tp", cfg.take_profit_pct
    elif pct <= stop:
        status = "sl"  # keep the real pct: gaps through the stop are real losses
    elif peak_pct >= getattr(rc, "lock_after_pct", 1e9) and pct <= peak_pct * getattr(rc, "lock_share", 0):
        status = "trail"  # profit lock: a big winner never gives back more than half its gain
    elif peak_pct >= cfg.trail_arm_pct and last <= peak * (1 - rc.trail_drop_pct / 100):
        status = "trail"
    elif dev_sold:
        status = "dev"
    elif force_sell:
        status = "safety"
    elif sellers_outnumber(rc, pop, pct):
        status = "sellers"   # in profit and the sellers have taken over: take the rest
    elif now - row["called_at"] >= cfg.track_hours * 3600:
        status = "expired"
    result = None
    if status != "open":
        realized += remaining * pct
        remaining = 0.0
        result = realized - cfg.round_trip_cost_pct
    updates = {"last_price": last, "peak_price": peak, "status": status, "result_pct": result,
               "closed_at": now if status != "open" else None, "remaining": remaining,
               "realized_pct": realized, "trims": done}
    return updates, new_trims


class Tracker:
    def __init__(self, path: Path | str):
        self.db = tune(sqlite3.connect(str(path), check_same_thread=False))  # one writer: the monitor thread
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        have = {r[1] for r in self.db.execute("PRAGMA table_info(callouts)")}
        for column, kind in (("creator", "TEXT"), ("pair", "TEXT"), ("size_usd", "REAL"),
                             ("callers", "TEXT DEFAULT ''"), ("remaining", "REAL DEFAULT 1"),
                             ("realized_pct", "REAL DEFAULT 0"), ("trims", "INTEGER DEFAULT 0"),
                             ("focus", "INTEGER DEFAULT 1")):  # databases from older versions
            if column not in have:
                self.db.execute(f"ALTER TABLE callouts ADD COLUMN {column} {kind}")
        self.db.executescript(INDEXES)
        self.gen = 0            # bumped on every write: lets callers cache stats() and summaries
        self._stats_gen = None
        self._stats = None

    def last_callout(self, chain: str, address: str):
        return self.db.execute(
            "SELECT * FROM callouts WHERE chain=? AND address=? ORDER BY called_at DESC, id DESC LIMIT 1", (chain, address)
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
        self.gen += 1

    def recent(self, limit: int = 100) -> list[dict]:
        rows = self.db.execute("SELECT * FROM callouts ORDER BY called_at DESC, id LIMIT ?", (limit,))
        return [dict(r) for r in rows]

    def open_rows(self) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM callouts WHERE status='open'").fetchall()

    def open_tokens(self) -> list[tuple[str, str]]:
        return list({(r["chain"], r["address"]) for r in self.open_rows()})

    def update(self, chain: str, address: str, price: float | None, cfg: Config, now=None,
               dev_sold: bool = False) -> list[sqlite3.Row]:
        """Feed the latest price to open callouts. Returns the ones that just closed."""
        return self.step(chain, address, price, cfg, now, dev_sold)[1]

    def step(self, chain: str, address: str, price: float | None, cfg: Config, now=None,
             dev_sold: bool = False, pop: dict | None = None,
             force_sell: bool = False) -> tuple[list[dict], list[sqlite3.Row]]:
        """Feed the latest price to open callouts. Returns (trims done now, callouts closed now).
        A trim is {"row", "fraction" (of the original position), "pct" (gain at the trim)}.
        pop = {"buyers_5m", "sellers_5m"} transaction counts now, for the sellers-outnumber exit (optional).
        force_sell = the safety check found rug signs since the call: the rest is sold (status "safety")."""
        now = now or time.time()
        trims_out, closed = [], []
        ladder = trim_ladder(cfg)
        rules = {}   # category -> that call type's sell settings (one copy of cfg per category per step)
        rows = self.db.execute(
            "SELECT * FROM callouts WHERE chain=? AND address=? AND status='open' ORDER BY called_at, id", (chain, address)
        ).fetchall()
        for row in rows:
            cat = row["category"]
            if cat not in rules:
                rules[cat] = exits_for(cfg, cat)
            updates, new_trims = advance(row, price, ladder, rules[cat], cfg, now, dev_sold, pop, force_sell)
            self.db.execute(
                "UPDATE callouts SET last_price=?, peak_price=?, status=?, result_pct=?, closed_at=?, remaining=?,"
                " realized_pct=?, trims=? WHERE id=?",
                (updates["last_price"], updates["peak_price"], updates["status"], updates["result_pct"],
                 updates["closed_at"], updates["remaining"], updates["realized_pct"], updates["trims"], row["id"]),
            )
            if new_trims or updates["status"] != "open":
                fresh = self.db.execute("SELECT * FROM callouts WHERE id=?", (row["id"],)).fetchone()
                trims_out += [{"row": fresh, "fraction": share, "pct": at} for share, at in new_trims]
                if updates["status"] != "open":
                    closed.append(fresh)
        self.db.commit()
        if rows:
            self.gen += 1
        return trims_out, closed

    def close_bag(self, chain: str, address: str, cfg: Config, now=None) -> list[sqlite3.Row]:
        """You sold a coin from your wallet: close its open MY BAG signal at the last price."""
        now = now or time.time()
        rows = self.db.execute("SELECT * FROM callouts WHERE chain=? AND address=? AND status='open' AND category='MY BAG'",
                               (chain, address)).fetchall()
        for row in rows:
            rem = row["remaining"] if row["remaining"] is not None else 1.0
            pct = (row["realized_pct"] or 0) + rem * (row["last_price"] / row["entry_price"] - 1) * 100 - cfg.round_trip_cost_pct
            self.db.execute("UPDATE callouts SET status='you', result_pct=?, closed_at=?, remaining=0 WHERE id=?",
                            (pct, now, row["id"]))
        self.db.commit()
        if rows:
            self.gen += 1
        return [self.db.execute("SELECT * FROM callouts WHERE id=?", (r["id"],)).fetchone() for r in rows]

    def closed_since(self, since: float) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM callouts WHERE status!='open' AND closed_at>=? ORDER BY closed_at, id",
                               (since,)).fetchall()

    def stats(self) -> dict:
        """Summary of every callout. Cached until the next write (self.gen), so a poll that changed nothing
        does not reread the whole table. Treat the result as read-only."""
        if self._stats is not None and self._stats_gen == self.gen:
            return self._stats
        self._stats = self._compute_stats()
        self._stats_gen = self.gen
        return self._stats

    def _compute_stats(self) -> dict:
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
