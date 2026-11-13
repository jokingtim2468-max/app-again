"""Follow traders by their public Solana wallet (e.g. a FOMO trader's wallet from their profile).

Read-only: we look at what the wallet holds, never log in anywhere and never trade. Every coin a
followed wallet buys is logged with our own entry price; when it leaves the wallet the trade is
closed at the price then. A trader only sends BUY alerts once they are *proven*: enough closed
trades, a win rate at or above your bar, and more profit than loss overall. Until then their buys
are tracked quietly so their record builds up.
"""
from __future__ import annotations

import sqlite3
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS trader_trades (
    id INTEGER PRIMARY KEY, wallet TEXT, mint TEXT, symbol TEXT,
    opened_at REAL, entry_price REAL, closed_at REAL, exit_price REAL, result_pct REAL,
    pool TEXT, created_ms REAL, early INTEGER
);
CREATE INDEX IF NOT EXISTS trader_open ON trader_trades(wallet, mint, closed_at);
CREATE INDEX IF NOT EXISTS trader_mint ON trader_trades(mint, opened_at);
"""
# Columns added after the first release: older databases get them on open (NULL = not known).
NEW_COLUMNS = (("pool", "TEXT"), ("created_ms", "REAL"), ("early", "INTEGER"))
MIN_POSITION_USD = 20.0  # ignore airdropped dust and spam tokens
EARLY_MIN = 15           # a buy this many minutes after the pair was created or less is an EARLY buy (smart.py)


def parse(entries: list[str]) -> dict[str, str]:
    """'Name:Address' or 'Address' -> {address: name}."""
    out = {}
    for e in entries:
        name, _, addr = e.rpartition(":")
        addr = addr.strip()
        if addr:
            out[addr] = name.strip() or addr[:4] + "…" + addr[-4:]
    return out


class TraderBook:
    def __init__(self, db: sqlite3.Connection):
        self.db = db
        self.db.executescript(SCHEMA)
        have = {row[1] for row in self.db.execute("PRAGMA table_info(trader_trades)")}
        for name, kind in NEW_COLUMNS:
            if name not in have:
                self.db.execute(f"ALTER TABLE trader_trades ADD COLUMN {name} {kind}")
        self.db.commit()
        self.held: dict[str, set[str]] = {}   # wallet -> mints of their open (tracked) trades
        self.known: dict[str, set[str]] = {}  # wallet -> every mint seen in it last scan

    # ---------- record keeping ----------
    def open(self, wallet: str, mint: str, symbol: str, price: float, now: float,
             pool: str = "", created_ms: float = 0) -> None:
        early = 1 if created_ms and now - created_ms / 1000 <= EARLY_MIN * 60 else 0
        self.db.execute("INSERT INTO trader_trades (wallet,mint,symbol,opened_at,entry_price,pool,created_ms,early) "
                        "VALUES (?,?,?,?,?,?,?,?)", (wallet, mint, symbol, now, price, pool, created_ms, early))
        self.db.commit()

    def close(self, wallet: str, mint: str, price: float | None, now: float) -> dict | None:
        row = self.db.execute("SELECT * FROM trader_trades WHERE wallet=? AND mint=? AND closed_at IS NULL "
                              "ORDER BY id DESC LIMIT 1", (wallet, mint)).fetchone()
        if not row:
            return None
        if price is None or price <= 0:  # no price any more = rugged / delisted: a full loss
            price = 0.0
        result = (price / row["entry_price"] - 1) * 100 if row["entry_price"] > 0 else 0.0
        self.db.execute("UPDATE trader_trades SET closed_at=?, exit_price=?, result_pct=? WHERE id=?",
                        (now, price, result, row["id"]))
        self.db.commit()
        return {**dict(row), "exit_price": price, "result_pct": result}

    def record(self, wallet: str) -> dict:
        rows = self.db.execute("SELECT result_pct FROM trader_trades WHERE wallet=? AND closed_at IS NOT NULL",
                               (wallet,)).fetchall()
        res = [r["result_pct"] for r in rows]
        wins = sum(1 for r in res if r > 0)
        open_n = self.db.execute("SELECT COUNT(*) FROM trader_trades WHERE wallet=? AND closed_at IS NULL",
                                 (wallet,)).fetchone()[0]
        return {"closed": len(res), "open": open_n, "wins": wins,
                "win_rate_pct": round(100 * wins / len(res), 1) if res else 0.0,
                "avg_result_pct": round(sum(res) / len(res), 1) if res else 0.0,
                "net_pct": round(sum(res), 1)}

    @staticmethod
    def proven(rec: dict, min_trades: int, min_win_rate: float) -> bool:
        return rec["closed"] >= min_trades and rec["win_rate_pct"] >= min_win_rate and rec["net_pct"] > 0

    # ---------- one scan of one wallet ----------
    def changes(self, wallet: str, tokens: dict[str, float]) -> set[str]:
        """Mints that need a price this scan: new in the wallet, or gone from what we track."""
        if wallet not in self.known:
            return set()
        return (set(tokens) - self.known[wallet]) | (self.held.get(wallet, set()) - set(tokens))

    def scan(self, wallet: str, tokens: dict[str, float], pairs: dict[str, dict], now: float | None = None,
             lookup_ok: bool = True) -> tuple[list[dict], list[dict]]:
        """tokens = {mint: amount} the wallet holds now, pairs = DexScreener pairs for changes().
        lookup_ok = False when the price lookup failed: sells then wait for the next scan instead of
        being booked at zero. The first scan of a wallet only learns what it already holds."""
        now = now or time.time()
        first = wallet not in self.known
        before_known, before_held = self.known.get(wallet, set()), self.held.get(wallet, set())
        self.known[wallet] = set(tokens)
        if first:
            self.held[wallet] = set()  # what they held before we started is not their record
            return [], []
        buys, sells, held = [], [], set(before_held) & set(tokens)
        for mint in set(tokens) - before_known:
            p = pairs.get(mint) or {}
            usd = tokens[mint] * float(p.get("priceUsd") or 0)
            if usd < MIN_POSITION_USD:
                continue  # airdropped dust / spam
            sym = (p.get("baseToken") or {}).get("symbol", "?")
            self.open(wallet, mint, sym, float(p.get("priceUsd") or 0), now,
                      pool=p.get("pairAddress") or "", created_ms=float(p.get("pairCreatedAt") or 0))
            held.add(mint)
            buys.append({"wallet": wallet, "mint": mint, "symbol": sym, "pair": p, "usd": usd})
        for mint in before_held - set(tokens):  # fully sold (a partial sell keeps the trade open)
            p = pairs.get(mint)
            if p is None and not lookup_ok:
                held.add(mint)                   # price unknown right now: settle it next scan
                self.known[wallet].add(mint)
                continue
            row = self.close(wallet, mint, float(p.get("priceUsd") or 0) if p else None, now)
            if row:
                sells.append(row)
        self.held[wallet] = held
        return buys, sells
