"""Trading journal: your real trades, with notes, and the numbers stock traders track.

Trades get here three ways:
- automatically when a coin lands in a watched wallet (closed when it leaves),
- when you press "I took this" on a signal (closed when the signal closes),
- added by hand.
Every field stays editable, because automatic prices are market prices at the moment the app
saw the trade, not your exact fills.
"""
from __future__ import annotations

import csv
import io
import sqlite3
import threading
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS journal (
    id INTEGER PRIMARY KEY,
    signal_id INTEGER,               -- callouts.id this trade follows (NULL for manual trades)
    source TEXT DEFAULT 'manual',    -- wallet | signal | manual
    chain TEXT DEFAULT 'solana', address TEXT DEFAULT '', symbol TEXT DEFAULT '',
    setup TEXT DEFAULT '',           -- MIGRATED, NEW PAIR, MIGRATION play...
    callers TEXT DEFAULT '',
    opened_at REAL, closed_at REAL,
    entry_price REAL, exit_price REAL,
    size_usd REAL, fees_usd REAL DEFAULT 0,
    followed_plan INTEGER,           -- 1 yes / 0 no / NULL not rated
    mistakes TEXT DEFAULT '',        -- comma separated tags
    emotion TEXT DEFAULT '',
    rating INTEGER,                  -- 1-5, how well you traded it (not how it paid)
    notes TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_journal_signal ON journal(signal_id);
"""

WALLET_CALL_WINDOW = 2 * 3600   # a wallet buy within 2 h of our call on the same coin is "bot call"

MISTAKES = ["FOMO", "chased a pump", "ignored stop", "sold too early", "held too long",
            "oversized", "revenge trade", "no plan", "ignored warning"]
EMOTIONS = ["calm", "confident", "excited", "anxious", "greedy", "fearful", "bored", "tilted"]
EDITABLE = {"symbol": str, "address": str, "setup": str, "opened_at": float, "closed_at": float,
            "entry_price": float, "exit_price": float, "size_usd": float, "fees_usd": float,
            "followed_plan": int, "mistakes": str, "emotion": str, "rating": int, "notes": str}


def _pnl(row: dict) -> dict:
    """Adds pnl_usd / pnl_pct / status to a trade dict."""
    out = dict(row)
    closed = row.get("exit_price") and row.get("entry_price") and row.get("closed_at")
    out["status"] = "closed" if closed else "open"
    if closed:
        gross = (row["size_usd"] or 0) * (row["exit_price"] / row["entry_price"] - 1)
        out["pnl_usd"] = round(gross - (row.get("fees_usd") or 0), 2)
        out["pnl_pct"] = round(100 * out["pnl_usd"] / row["size_usd"], 2) if row.get("size_usd") else None
    else:
        out["pnl_usd"] = out["pnl_pct"] = None
    return out


def _group(trades: list[dict], key) -> dict:
    groups: dict[str, list[dict]] = {}
    for t in trades:
        for k in key(t):
            groups.setdefault(k, []).append(t)
    return {k: {"trades": len(v), "win_rate_pct": round(100 * sum(t["pnl_usd"] > 0 for t in v) / len(v), 1),
                "pnl_usd": round(sum(t["pnl_usd"] for t in v), 2)} for k, v in groups.items()}


def summarize(trades: list[dict]) -> dict:
    """The stats stock traders keep, over closed trades, oldest first."""
    closed = sorted((t for t in trades if t["status"] == "closed"), key=lambda t: t["closed_at"])
    out = {"open": sum(t["status"] == "open" for t in trades), "closed": len(closed)}
    if not closed:
        return out
    pnl = [t["pnl_usd"] for t in closed]
    wins, losses = [p for p in pnl if p > 0], [p for p in pnl if p <= 0]
    equity, peak, drawdown, curve = 0.0, 0.0, 0.0, []
    for t in closed:
        equity += t["pnl_usd"]
        peak = max(peak, equity)
        drawdown = max(drawdown, peak - equity)
        curve.append({"t": t["closed_at"], "equity": round(equity, 2)})
    best = worst = run = 0
    for p in pnl:
        run = run + 1 if p > 0 and run >= 0 else -1 if p <= 0 and run > 0 else 1 if p > 0 else run - 1
        best, worst = max(best, run), min(worst, run)
    rated = [t for t in closed if t.get("followed_plan") is not None]
    out.update({
        "total_pnl_usd": round(sum(pnl), 2),
        "win_rate_pct": round(100 * len(wins) / len(pnl), 1),
        "avg_win_usd": round(sum(wins) / len(wins), 2) if wins else 0,
        "avg_loss_usd": round(sum(losses) / len(losses), 2) if losses else 0,
        "profit_factor": round(sum(wins) / -sum(losses), 2) if losses and sum(losses) < 0 else None,
        "expectancy_usd": round(sum(pnl) / len(pnl), 2),
        "largest_win_usd": round(max(pnl), 2), "largest_loss_usd": round(min(pnl), 2),
        "max_drawdown_usd": round(drawdown, 2),
        "best_streak": best, "worst_streak": -worst,
        "avg_hold_min": round(sum(t["closed_at"] - t["opened_at"] for t in closed) / len(closed) / 60, 1),
        "curve": curve,
        "by_setup": _group(closed, lambda t: [t.get("setup") or "untagged"]),
        "by_source": _group(closed, lambda t: [t.get("source") or "manual"]),
        "by_mistake": _group(closed, lambda t: [m for m in (t.get("mistakes") or "").split(",") if m] or ["none"]),
        "by_emotion": _group([t for t in closed if t.get("emotion")], lambda t: [t["emotion"]]),
        "by_plan": _group(rated, lambda t: ["followed plan" if t["followed_plan"] else "broke plan"]),
        "by_hour": _group(closed, lambda t: [f"{time.localtime(t['opened_at']).tm_hour:02d}:00"]),
        "by_weekday": _group(closed, lambda t: [time.strftime("%a", time.localtime(t["opened_at"]))]),
        "by_caller": _group([t for t in closed if t.get("callers")], lambda t: t["callers"].split(",")),
    })
    return out


class Journal:
    def __init__(self, path: Path | str):
        self.db = sqlite3.connect(str(path), check_same_thread=False, timeout=10)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.Lock()  # the monitor thread and the web server both use it
        with self.lock:
            self.db.executescript(SCHEMA)

    # ---- automatic entries ----
    def open_auto(self, source: str, signal: dict, size_usd: float | None, fee_pct: float, now: float) -> int:
        with self.lock:
            cur = self.db.execute(
                "INSERT INTO journal (signal_id,source,chain,address,symbol,setup,callers,opened_at,entry_price,"
                "size_usd,fees_usd) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (signal.get("id"), source, signal.get("chain", "solana"), signal.get("address", ""),
                 signal.get("symbol", ""), signal.get("category", ""), signal.get("callers", "") or "", now,
                 signal.get("entry_price"), size_usd, round((size_usd or 0) * fee_pct / 100, 2)))
            self.db.commit()
            return cur.lastrowid

    def open_wallet(self, bag: dict, size_usd: float | None, fee_pct: float, now: float,
                    window: int = WALLET_CALL_WINDOW) -> int | None:
        """A coin your linked wallet just bought (bag = its MY BAG row, so the wallet sell closes it).
        Source is 'bot call' when one of our calls on the same coin was made within `window` seconds
        of the buy, else 'own trade'. One open entry per coin, so a rescan never duplicates it."""
        chain, address = bag.get("chain", "solana"), bag.get("address", "")
        with self.lock:
            if self.db.execute("SELECT 1 FROM journal WHERE chain=? AND address=? AND closed_at IS NULL "
                               "AND source IN ('bot call','own trade')", (chain, address)).fetchone():
                return None
            call = self.db.execute(
                "SELECT category, callers FROM callouts WHERE chain=? AND address=? AND category!='MY BAG' "
                "AND ABS(called_at-?) <= ? ORDER BY ABS(called_at-?) LIMIT 1",
                (chain, address, now, window, now)).fetchone()
            source = "bot call" if call else "own trade"
            setup = call["category"] if call else bag.get("category", "")
            callers = (call["callers"] if call else bag.get("callers", "")) or ""
            cur = self.db.execute(
                "INSERT INTO journal (signal_id,source,chain,address,symbol,setup,callers,opened_at,entry_price,"
                "size_usd,fees_usd) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (bag.get("id"), source, chain, address, bag.get("symbol", ""), setup, callers, now,
                 bag.get("entry_price"), size_usd, round((size_usd or 0) * fee_pct / 100, 2)))
            self.db.commit()
            return cur.lastrowid

    def close_for_signal(self, signal_id: int, exit_price: float, now: float) -> int:
        """Close the open trades that follow this signal. Returns how many were closed."""
        with self.lock:
            cur = self.db.execute("UPDATE journal SET exit_price=?, closed_at=? WHERE signal_id=? AND closed_at IS NULL",
                                  (exit_price, now, signal_id))
            self.db.commit()
            return cur.rowcount

    def take(self, signal_id: int, fee_pct: float) -> int:
        """You took a signal: log it as a trade, sized as the signal suggested."""
        with self.lock:
            sig = self.db.execute("SELECT * FROM callouts WHERE id=?", (int(signal_id),)).fetchone()
            if sig is None:
                raise ValueError("no such signal")
            have = self.db.execute("SELECT id FROM journal WHERE signal_id=?", (sig["id"],)).fetchone()
        if have:
            return have["id"]
        trade = self.open_auto("signal", dict(sig), sig["size_usd"], fee_pct, sig["called_at"])
        if sig["status"] != "open":  # taken after the fact: close it the way the signal closed
            self.close_for_signal(sig["id"], sig["last_price"], sig["closed_at"])
        return trade

    def taken_ids(self) -> list[int]:
        with self.lock:
            return [r[0] for r in self.db.execute("SELECT signal_id FROM journal WHERE signal_id IS NOT NULL")]

    def taken(self, signal_id: int) -> bool:
        with self.lock:
            return self.db.execute("SELECT 1 FROM journal WHERE signal_id=?", (signal_id,)).fetchone() is not None

    # ---- editing ----
    def save(self, data: dict) -> int:
        """Create (no id) or update a trade from the edit form. Raises ValueError on bad input."""
        fields = {}
        for key, kind in EDITABLE.items():
            if key not in data:
                continue
            value = data[key]
            if value in ("", None):
                fields[key] = "" if kind is str else None
                continue
            fields[key] = kind(value)
            if key == "rating" and not 1 <= fields[key] <= 5:
                raise ValueError("rating must be 1-5")
            if key in ("entry_price", "exit_price", "size_usd") and fields[key] <= 0:
                raise ValueError(f"{key.replace('_', ' ')} must be above 0")
        if fields.get("mistakes"):
            fields["mistakes"] = ",".join(m.strip() for m in fields["mistakes"].split(",") if m.strip())
        if fields.get("exit_price") and not fields.get("closed_at") and not data.get("id"):
            fields["closed_at"] = time.time()
        with self.lock:
            if data.get("id"):
                if fields:
                    sets = ", ".join(f"{k}=?" for k in fields)
                    self.db.execute(f"UPDATE journal SET {sets} WHERE id=?", (*fields.values(), int(data["id"])))
                trade_id = int(data["id"])
            else:
                fields.setdefault("opened_at", time.time())
                if not fields.get("symbol"):
                    raise ValueError("give the coin a name")
                cols = ", ".join(fields)
                cur = self.db.execute(f"INSERT INTO journal (source, {cols}) VALUES ('manual', {', '.join('?' * len(fields))})",
                                      tuple(fields.values()))
                trade_id = cur.lastrowid
            self.db.commit()
        return trade_id

    def delete(self, trade_id: int) -> None:
        with self.lock:
            self.db.execute("DELETE FROM journal WHERE id=?", (int(trade_id),))
            self.db.commit()

    # ---- reading ----
    def trades(self) -> list[dict]:
        with self.lock:
            rows = self.db.execute("SELECT * FROM journal ORDER BY opened_at DESC").fetchall()
        return [_pnl(dict(r)) for r in rows]

    def report(self) -> dict:
        trades = self.trades()
        return {"trades": trades, "stats": summarize(trades), "mistakes": MISTAKES, "emotions": EMOTIONS}

    def csv(self) -> str:
        buf = io.StringIO()
        cols = ["id", "source", "symbol", "address", "setup", "opened", "closed", "entry_price", "exit_price",
                "size_usd", "fees_usd", "pnl_usd", "pnl_pct", "followed_plan", "mistakes", "emotion", "rating",
                "callers", "notes"]
        w = csv.writer(buf)
        w.writerow(cols)
        stamp = lambda t: time.strftime("%Y-%m-%d %H:%M", time.localtime(t)) if t else ""
        for t in reversed(self.trades()):
            w.writerow([t["id"], t["source"], t["symbol"], t["address"], t["setup"], stamp(t["opened_at"]),
                        stamp(t["closed_at"]), t["entry_price"], t["exit_price"], t["size_usd"], t["fees_usd"],
                        t["pnl_usd"], t["pnl_pct"], {1: "yes", 0: "no"}.get(t["followed_plan"], ""),
                        t["mistakes"], t["emotion"], t["rating"], t["callers"], t["notes"]])
        return buf.getvalue()
