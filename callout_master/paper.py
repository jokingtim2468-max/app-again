"""Paper trading: a pretend account that does exactly what the signals say.

Every BUY signal becomes a buy, every TRIM a partial sell, every SELL NOW a full sell. Each one
waits a human reaction delay first (seeing the alert, opening Axiom, clicking), then fills at the
price at that moment, not the alert price. Fills pay:
- price impact from the pool's size (constant-product: a big order in a small pool fills worse),
- the trading-platform fee (about 1% a side), and
- a network/priority fee per transaction.
Sizes follow the same risk rules as the BUY alerts, applied to the paper account's own balance.

Unlimited mode (Config.paper_unlimited): the balance is not a limit. Every trade is taken at the
fixed stake (sized from the start balance, so it does not shrink as P&L moves), still capped by pool
liquidity, and the cash line may go negative. Each trade stores the mode it was opened in, so the
report can show each mode's numbers separately; rows from before the switch count as 'limited'.
"""
from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path

from .config import Config
from .pnl import period_starts
from .tracker import tune

SCHEMA = """
CREATE TABLE IF NOT EXISTS paper_account (key TEXT PRIMARY KEY, value REAL);
CREATE TABLE IF NOT EXISTS paper_orders (
    id INTEGER PRIMARY KEY, signal_id INTEGER, chain TEXT, address TEXT, symbol TEXT,
    side TEXT,                 -- buy | sell
    share REAL,                -- sell: share of the ORIGINAL position (1 = everything left)
    reason TEXT, created_at REAL, due_at REAL,
    status TEXT DEFAULT 'pending'   -- pending | filled | skipped
);
CREATE TABLE IF NOT EXISTS paper_positions (
    signal_id INTEGER PRIMARY KEY, chain TEXT, address TEXT, symbol TEXT,
    qty REAL, original_qty REAL, cost_usd REAL, proceeds_usd REAL DEFAULT 0,
    opened_at REAL, closed_at REAL, last_price REAL, liq_usd REAL
);
CREATE TABLE IF NOT EXISTS paper_fills (
    id INTEGER PRIMARY KEY, t REAL, signal_id INTEGER, symbol TEXT, side TEXT, reason TEXT,
    qty REAL, price REAL, alert_price REAL, usd REAL, fees_usd REAL, impact_pct REAL
);
CREATE TABLE IF NOT EXISTS paper_snapshots (t REAL PRIMARY KEY, equity REAL);
CREATE INDEX IF NOT EXISTS idx_paper_positions_addr ON paper_positions(address);
CREATE INDEX IF NOT EXISTS idx_paper_orders_status ON paper_orders(status, due_at);
"""


def buy_fill(usd: float, price: float, liq_usd: float, cfg: Config) -> tuple[float, float, float]:
    """(tokens received, fees in USD, price impact %) for spending `usd`."""
    fee = usd * cfg.paper_fee_pct / 100 + cfg.paper_tx_fee_usd
    spend = max(usd - fee, 0.0)
    quote = max(liq_usd / 2, 1.0)                 # USD side of the pool
    impact = spend / quote                        # average price is (1 + impact) x the quote
    return spend / (price * (1 + impact)), fee, impact * 100


def sell_fill(qty: float, price: float, liq_usd: float, cfg: Config) -> tuple[float, float, float]:
    """(USD received, fees in USD, price impact %) for selling `qty` tokens."""
    value = qty * price
    quote = max(liq_usd / 2, 1.0)
    out = value * quote / (quote + value)
    fee = out * cfg.paper_fee_pct / 100 + cfg.paper_tx_fee_usd
    return max(out - fee, 0.0), fee, (1 - out / value) * 100 if value else 0.0


def _figures(positions: list[dict]) -> dict:
    """Core numbers for a group of trades. Trades = closed ones; open ones count at their last price."""
    closed = [p for p in positions if p["qty"] <= 1e-12 and p["closed_at"]]
    open_ = [p for p in positions if p["qty"] > 1e-12]
    realized = sum(p["pnl_usd"] for p in closed)
    open_pnl = sum(p["pnl_usd"] for p in open_)
    staked = sum(p["cost_usd"] for p in positions)
    wins = sum(1 for p in closed if p["pnl_usd"] > 0)
    profit = realized + open_pnl
    return {
        "trades": len(closed), "open_trades": len(open_),
        "profit_usd": round(profit, 2), "realized_usd": round(realized, 2), "open_pnl_usd": round(open_pnl, 2),
        "staked_usd": round(staked, 2),
        "profit_pct_of_staked": round(100 * profit / staked, 2) if staked else None,
        "win_rate_pct": round(100 * wins / len(closed), 1) if closed else None,
        "avg_per_trade_usd": round(realized / len(closed), 2) if closed else None,
    }


def mode_summary(positions: list[dict], categories: dict, mode: str) -> dict:
    """Results of the trades opened in one sizing mode ('unlimited' or 'limited').
    positions: paper_positions rows with pnl_usd filled in. categories: {signal_id: category}."""
    trades = [p for p in positions if (p.get("mode") or "limited") == mode]
    out = _figures(trades)
    closed = [p for p in trades if p["qty"] <= 1e-12 and p["closed_at"]]
    # Money needed: a stake is tied up from its buy until its last sell (or now, if still open)
    events = []
    for p in trades:
        events.append((p["opened_at"], 1, p["cost_usd"]))
        if p["qty"] <= 1e-12 and p["closed_at"]:
            events.append((p["closed_at"], 0, -p["cost_usd"]))
    running = peak_capital = 0.0
    for _, _, delta in sorted(events, key=lambda e: (e[0], e[1])):   # a sell frees money before a buy at the same time
        running += delta
        peak_capital = max(peak_capital, running)
    # Drawdown of cumulative realized P&L, closed trades in the order they closed
    cum = high = drawdown = 0.0
    for p in sorted(closed, key=lambda p: p["closed_at"]):
        cum += p["pnl_usd"]
        high = max(high, cum)
        drawdown = max(drawdown, high - cum)
    pnls = [p["pnl_usd"] for p in closed]
    out.update({
        "best_usd": round(max(pnls), 2) if pnls else None,
        "worst_usd": round(min(pnls), 2) if pnls else None,
        "peak_capital_usd": round(peak_capital, 2),
        "max_drawdown_usd": round(drawdown, 2),
        "max_drawdown_pct": round(100 * drawdown / peak_capital, 2) if peak_capital else None,
        "first_trade_at": min((p["opened_at"] for p in trades), default=None),
        "by_category": {},
    })
    groups: dict[str, list[dict]] = {}
    for p in trades:
        groups.setdefault(categories.get(p["signal_id"]) or "OTHER", []).append(p)
    out["by_category"] = {name: _figures(group) for name, group in sorted(groups.items())}
    return out


class PaperAccount:
    def __init__(self, path: Path | str, start_usd: float):
        self.db = tune(sqlite3.connect(str(path), check_same_thread=False, timeout=10))
        self.db.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        self.gen = 0   # bumped on every commit: lets callers cache what they read from this account
        with self.lock:
            self.db.executescript(SCHEMA)
            for table in ("paper_positions", "paper_fills"):   # older databases: trades before the mode flag
                cols = {row[1] for row in self.db.execute(f"PRAGMA table_info({table})")}
                if "mode" not in cols:
                    self.db.execute(f"ALTER TABLE {table} ADD COLUMN mode TEXT DEFAULT 'limited'")
            self.db.commit()
            if self._get("cash") is None:
                self._reset(start_usd, time.time())

    # ---- account ----
    def _get(self, key):
        row = self.db.execute("SELECT value FROM paper_account WHERE key=?", (key,)).fetchone()
        return row[0] if row else None

    def _set(self, key, value):
        self.db.execute("INSERT OR REPLACE INTO paper_account VALUES (?,?)", (key, value))

    def _reset(self, start_usd: float, now: float):
        for table in ("paper_orders", "paper_positions", "paper_fills", "paper_snapshots"):
            self.db.execute(f"DELETE FROM {table}")
        self._set("cash", float(start_usd))
        self._set("start", float(start_usd))
        self._set("started_at", now)
        self.db.execute("INSERT INTO paper_snapshots VALUES (?,?)", (now, float(start_usd)))
        self.db.commit()
        self.gen += 1

    def reset(self, start_usd: float, now: float | None = None) -> None:
        if not float(start_usd) > 0:
            raise ValueError("starting balance must be above 0")
        with self.lock:
            self._reset(start_usd, now or time.time())

    def equity(self) -> float:
        with self.lock:
            held = self.db.execute("SELECT COALESCE(SUM(qty*last_price),0) FROM paper_positions WHERE qty>0").fetchone()[0]
            return self._get("cash") + held

    # ---- following the signals ----
    def _order(self, sig, side: str, share: float, reason: str, delay: float, now: float) -> None:
        self.db.execute(
            "INSERT INTO paper_orders (signal_id,chain,address,symbol,side,share,reason,created_at,due_at)"
            " VALUES (?,?,?,?,?,?,?,?,?)",
            (sig["id"], sig["chain"], sig["address"], sig["symbol"], side, share, reason, now, now + delay))
        self.db.commit()
        self.gen += 1

    def on_buy(self, sig, cfg: Config, now: float, mult: float = 1.0) -> None:
        """mult scales the normal size (celebrity coins trade at half size). Stored in `share`."""
        with self.lock:
            self._order(sig, "buy", mult, "CELEB signal" if mult != 1.0 else "BUY signal", cfg.paper_buy_delay_s, now)

    def on_trim(self, sig, share: float, cfg: Config, now: float) -> None:
        with self.lock:
            self._order(sig, "sell", share, f"TRIM {share * 100:g}%", cfg.paper_sell_delay_s, now)

    def on_close(self, sig, reason: str, cfg: Config, now: float) -> None:
        with self.lock:
            self._order(sig, "sell", 1.0, reason, cfg.paper_sell_delay_s, now)

    def next_due(self) -> float | None:
        with self.lock:
            return self.db.execute("SELECT MIN(due_at) FROM paper_orders WHERE status='pending'").fetchone()[0]

    def due_tokens(self, now: float) -> list[tuple[str, str]]:
        with self.lock:
            rows = self.db.execute("SELECT DISTINCT chain, address FROM paper_orders WHERE status='pending' AND due_at<=?",
                                   (now,)).fetchall()
        return [(r["chain"], r["address"]) for r in rows]

    def process(self, now: float, quotes: dict, cfg: Config, size_usd) -> list[str]:
        """Fill orders that are due. quotes = {address: (price, liquidity_usd)} at this moment.
        size_usd(equity, liq) gives the buy size. Returns a line per fill or skip."""
        out = []
        with self.lock:
            orders = self.db.execute("SELECT * FROM paper_orders WHERE status='pending' AND due_at<=? ORDER BY due_at, id",
                                     (now,)).fetchall()
            for o in orders:
                quote = quotes.get(o["address"])
                pos = self.db.execute("SELECT * FROM paper_positions WHERE signal_id=?", (o["signal_id"],)).fetchone()
                if not quote:
                    if now - o["due_at"] < 300:
                        continue  # no price this moment: try again on the next check
                    if o["side"] == "buy" or pos is None:
                        self._skip(o, "no price for 5 minutes")
                        out.append(f"📝 Paper: skipped buying ${o['symbol']} - no price")
                        continue
                    quote = (pos["last_price"], pos["liq_usd"])  # sell at the last price seen
                price, liq = quote
                if o["side"] == "buy":
                    out.append(self._buy(o, price, liq, cfg, size_usd, now))
                elif pos is None or pos["qty"] <= 0:
                    self._skip(o, "nothing held")
                else:
                    out.append(self._sell(o, pos, price, liq, cfg, now))
            self.db.commit()
            self.gen += 1
        return [line for line in out if line]

    def _skip(self, o, why: str) -> None:
        self.db.execute("UPDATE paper_orders SET status='skipped', reason=reason || ' - ' || ? WHERE id=?", (why, o["id"]))

    def _alert_price(self, o) -> float | None:
        row = self.db.execute("SELECT entry_price FROM callouts WHERE id=?", (o["signal_id"],)).fetchone()
        return row[0] if row else None

    def _buy(self, o, price, liq, cfg, size_usd, now) -> str:
        unlimited = bool(cfg.paper_unlimited)
        mode = "unlimited" if unlimited else "limited"
        cash = self._get("cash")
        held = self.db.execute("SELECT COALESCE(SUM(qty*last_price),0) FROM paper_positions WHERE qty>0").fetchone()[0]
        if unlimited:   # the stake is fixed by the start balance, not by what is left; only the pool caps it
            usd = size_usd(self._get("start"), liq) * (o["share"] or 1.0)
            if usd < 1:
                self._skip(o, "no stake for this pool")
                return f"📝 Paper: skipped ${o['symbol']} - pool too small for a stake"
        else:
            usd = min(size_usd(cash + held, liq) * (o["share"] or 1.0), cash)
            if usd < 1:
                self._skip(o, "not enough paper cash")
                return f"📝 Paper: skipped ${o['symbol']} - not enough cash (${cash:,.2f})"
        qty, fee, impact = buy_fill(usd, price, liq, cfg)
        self._set("cash", cash - usd)
        self.db.execute(
            "INSERT OR REPLACE INTO paper_positions (signal_id,chain,address,symbol,qty,original_qty,cost_usd,opened_at,"
            "last_price,liq_usd,mode) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (o["signal_id"], o["chain"], o["address"], o["symbol"], qty, qty, usd, now, price, liq, mode))
        alert = self._alert_price(o)
        self.db.execute(
            "INSERT INTO paper_fills (t,signal_id,symbol,side,reason,qty,price,alert_price,usd,fees_usd,impact_pct,mode)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (now, o["signal_id"], o["symbol"], "buy", o["reason"], qty, price, alert, usd, fee, impact, mode))
        self.db.execute("UPDATE paper_orders SET status='filled' WHERE id=?", (o["id"],))
        moved = f", {((price / alert) - 1) * 100:+.1f}% from the alert price while you reacted" if alert else ""
        return f"📝 Paper BUY ${o['symbol']}: ${usd:,.2f} at ${price:.6g}{moved} (fees ${fee:.2f}, impact {impact:.1f}%)"

    def _sell(self, o, pos, price, liq, cfg, now) -> str:
        qty = pos["qty"] if o["share"] >= 1 else min(pos["qty"], pos["original_qty"] * o["share"])
        usd, fee, impact = sell_fill(qty, price, liq, cfg)
        left = pos["qty"] - qty
        self._set("cash", self._get("cash") + usd)
        self.db.execute("UPDATE paper_positions SET qty=?, proceeds_usd=proceeds_usd+?, last_price=?, liq_usd=?,"
                        " closed_at=? WHERE signal_id=?",
                        (left if left > 1e-12 else 0, usd, price, liq, now if left <= 1e-12 else None, o["signal_id"]))
        self.db.execute(
            "INSERT INTO paper_fills (t,signal_id,symbol,side,reason,qty,price,alert_price,usd,fees_usd,impact_pct,mode)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (now, o["signal_id"], o["symbol"], "sell", o["reason"], qty, price, None, usd, fee, impact, pos["mode"]))
        self.db.execute("UPDATE paper_orders SET status='filled' WHERE id=?", (o["id"],))
        done = "" if left > 1e-12 else f" - closed {(pos['proceeds_usd'] + usd) - pos['cost_usd']:+,.2f} USD"
        return f"📝 Paper SELL ${o['symbol']} ({o['reason']}): got ${usd:,.2f} at ${price:.6g}{done}"

    def mark(self, quotes: dict) -> None:
        """Update open positions' prices so the balance is current."""
        with self.lock:
            for addr, (price, liq) in quotes.items():
                self.db.execute("UPDATE paper_positions SET last_price=?, liq_usd=? WHERE address=? AND qty>0",
                                (price, liq, addr))
            self.db.commit()
            self.gen += 1

    def snapshot(self, now: float) -> None:
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO paper_snapshots VALUES (?,?)", (now, self.equity()))
            self.db.commit()
            self.gen += 1

    def pending_count(self) -> int:
        """How many orders wait to fill (same as len(report()["pending"]) without reading the whole account)."""
        with self.lock:
            return self.db.execute("SELECT COUNT(*) FROM paper_orders WHERE status='pending'").fetchone()[0]

    # ---- reading ----
    def report(self, now: float | None = None) -> dict:
        now = now or time.time()
        with self.lock:
            cash, start, started = self._get("cash"), self._get("start"), self._get("started_at")
            positions = [dict(r) for r in self.db.execute("SELECT * FROM paper_positions ORDER BY opened_at DESC")]
            fills = [dict(r) for r in self.db.execute("SELECT * FROM paper_fills ORDER BY t DESC LIMIT 200")]
            pending = [dict(r) for r in self.db.execute("SELECT * FROM paper_orders WHERE status='pending' ORDER BY due_at, id")]
            snaps = self.db.execute("SELECT * FROM paper_snapshots ORDER BY t").fetchall()
        open_pos = [p for p in positions if p["qty"] > 0]
        for p in positions:
            value = p["qty"] * (p["last_price"] or 0)
            p["value_usd"] = round(value, 2)
            p["pnl_usd"] = round(p["proceeds_usd"] + value - p["cost_usd"], 2)
            p["pnl_pct"] = round(100 * p["pnl_usd"] / p["cost_usd"], 1) if p["cost_usd"] else None
        equity = cash + sum(p["value_usd"] for p in open_pos)
        with self.lock:
            try:
                categories = {r[0]: r[1] for r in self.db.execute("SELECT id, category FROM callouts")}
            except sqlite3.OperationalError:   # no callouts table (bare account): categories unknown
                categories = {}

        def value_at(t):
            before = [s["equity"] for s in snaps if s["t"] <= t]
            return before[-1] if before else start

        periods = {k: start_t for k, start_t in period_starts(now).items()}
        periods["all"] = started
        out_periods = {}
        for name, t in periods.items():
            begin = value_at(max(t, started))
            out_periods[name] = {"pnl_usd": round(equity - begin, 2),
                                 "pnl_pct": round(100 * (equity - begin) / begin, 2) if begin else None}
        closed = [p for p in positions if p["qty"] <= 0 and p["closed_at"]]
        wins = [p for p in closed if p["pnl_usd"] > 0]
        step = max(1, len(snaps) // 300)
        curve = [{"t": s["t"], "equity": round(s["equity"], 2)} for s in snaps[::step]]
        curve.append({"t": now, "equity": round(equity, 2)})
        return {
            "start_usd": start, "started_at": started, "cash_usd": round(cash, 2), "equity_usd": round(equity, 2),
            "periods": out_periods, "open": open_pos, "closed": closed[:100], "fills": fills, "pending": pending,
            "curve": curve,
            # the same trades split by how they were sized; the UI shows the one for the current mode
            "mode_stats": {m: mode_summary(positions, categories, m) for m in ("unlimited", "limited")},
            "stats": {"trades": len(closed), "win_rate_pct": round(100 * len(wins) / len(closed), 1) if closed else None,
                      "fees_usd": round(sum(f["fees_usd"] for f in fills), 2),
                      "avg_reaction_move_pct": round(sum((f["price"] / f["alert_price"] - 1) * 100 for f in fills
                                                         if f["side"] == "buy" and f["alert_price"])
                                                     / max(1, sum(1 for f in fills if f["side"] == "buy" and f["alert_price"])), 2)},
        }
