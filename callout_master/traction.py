"""Multi-day traction: coins that keep getting attention at the same hours of the day, and INU coins.

Two things, both judged by the learners and the sims rather than by hand:

- Session patterns. Every watched coin with real activity gets one hourly bucket per UTC hour in a
  14-day history (the volume seen in that hour, its first and last price, buy and sell counts). A
  pattern is a window of 2-4 hours of the day (any start hour) where the average volume is at least
  2x the coin's own median hour on at least 3 of the last 5 complete days. Its score is
  consistency x size (size capped at 10x). Top patterns get a heads-up 30 minutes before the window,
  are watched from then until an hour after it, and their calls are tagged category SESSION.
- INU coins. A coin whose symbol ends in INU, or whose name has the word or ends in "inu", is watched
  for as long as it keeps trading, and its calls are tagged category INU. Nothing here adds score.

Both only add coins to the watch list and tag their calls. No buy is forced: the normal scoring,
the call line and the learners decide. Plain sqlite3 and the standard library only.
"""
from __future__ import annotations

import math
import re
import sqlite3
import statistics
import threading
import time
from dataclasses import dataclass
from itertools import groupby
from pathlib import Path

DAY, HOUR = 86400, 3600
RETAIN_DAYS = 14          # hourly history kept
LOOKBACK_DAYS = 5         # a pattern must recur within the last 5 complete UTC days
MIN_DAYS_DATA = 3         # a coin needs this many days of history before it is judged
MIN_HITS = 3              # spike days needed inside the lookback
MIN_CONSISTENCY = 0.6     # spike days / days with data in the lookback
SPIKE_X = 2.0             # window volume vs the coin's own median hour
SIZE_CAP = 10.0           # size term cap, so one giant day cannot dominate the score
MIN_SCORE = 1.5
LEAD_S = 1800             # heads-up and watch start this long before a window
MAX_COINS = 5000          # coins kept in the history; the quietest are evicted past this
EVICT_TO = 4500
ALERT_TOP = 5             # heads-up alerts only for the strongest patterns
INU_RETAIN_DAYS = 30

# Named trading sessions in UTC hours (start, end). A window takes the one it overlaps most.
SESSIONS = (("Asian", 0, 8), ("European", 7, 15), ("US", 13, 21))

_NON_ALNUM = re.compile(r"[^a-z0-9]")

_HOURLY_UPSERT = (
    "INSERT INTO hourly (chain, addr, hour, vol, p_first, p_last, buys, sells) VALUES (?,?,?,?,?,?,?,?) "
    "ON CONFLICT(chain, addr, hour) DO UPDATE SET vol=MAX(vol, excluded.vol), p_last=excluded.p_last, "
    "buys=MAX(buys, excluded.buys), sells=MAX(sells, excluded.sells)")

SCHEMA = """
CREATE TABLE IF NOT EXISTS hourly (chain TEXT, addr TEXT, hour INTEGER, vol REAL, p_first REAL, p_last REAL,
    buys INTEGER, sells INTEGER, PRIMARY KEY (chain, addr, hour)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS coins (chain TEXT, addr TEXT, symbol TEXT, seen REAL, PRIMARY KEY (chain, addr)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS inu (chain TEXT, addr TEXT, symbol TEXT, first_seen REAL, last_active REAL,
    PRIMARY KEY (chain, addr)) WITHOUT ROWID;
"""


def is_inu(name: str, symbol: str) -> bool:
    """True for INU coins: the symbol ends in INU (SHIBAINU, DOGINU), or the name has the word Inu
    ("Akita Inu") or ends in it. "Minus", "Inuit" and "Linux" do not match."""
    sym = _NON_ALNUM.sub("", (symbol or "").lower())
    if sym.endswith("inu"):
        return True
    name = name or ""
    if re.search(r"\binu\b", name, re.IGNORECASE):
        return True
    return _NON_ALNUM.sub("", name.lower()).endswith("inu")


def session_name(start: int, length: int) -> str:
    """The named session a window overlaps most, or "" when it overlaps none."""
    best, best_overlap = "", 0
    for name, lo, hi in SESSIONS:
        overlap = min(start + length, hi) - max(start, lo)
        if overlap > best_overlap:
            best, best_overlap = name, overlap
    return best


def window_label(start: int, length: int) -> str:
    end = (start + length) % 24
    return f"{start:02d}:00-{end:02d}:00 UTC"


@dataclass
class Pattern:
    chain: str
    addr: str
    symbol: str
    start: int            # UTC hour the window opens (0-23)
    length: int           # hours
    hits: int             # spike days inside the lookback
    days: int             # lookback days that had data for this window
    avg_ratio: float      # average window volume vs the coin's median hour, on spike days
    avg_change_pct: float # average price change across the window, on spike days
    score: float

    @property
    def session(self) -> str:
        return session_name(self.start, self.length)

    @property
    def window(self) -> str:
        return window_label(self.start, self.length)

    def text(self) -> str:
        label = f" ({self.session} session)" if self.session else ""
        return (f"spikes most days {self.window}{label}, {self.hits} of {self.days} days, "
                f"avg {self.avg_change_pct:+.0f}% in window")

    def start_ts(self, day: int) -> int:
        return day * DAY + self.start * HOUR

    def end_ts(self, day: int) -> int:
        return self.start_ts(day) + self.length * HOUR


def detect(buckets: dict[int, tuple[float, float, float]], today: int, chain: str = "", addr: str = "",
           symbol: str = "") -> Pattern | None:
    """The strongest recurring session window for one coin. buckets: hour timestamp -> (volume, first
    price, last price) for the hours it traded. today: UTC day number; only complete days before it
    are judged. Pure, so tests call it on synthetic hours."""
    if len({h // DAY for h in buckets}) < MIN_DAYS_DATA:
        return None
    vols = [v for v, _, _ in buckets.values() if v > 0]
    if len(vols) < 24:
        return None
    baseline = statistics.median(vols)
    if baseline <= 0:
        return None
    lookback = range(today - LOOKBACK_DAYS, today)
    best = None
    for start in range(24):
        for length in (2, 3, 4):
            hits, days, ratios, changes = 0, 0, [], []
            for d in lookback:
                s = d * DAY + start * HOUR
                if s + length * HOUR > today * DAY:
                    continue  # the window runs into today, which is not complete
                hours = [buckets[s + k * HOUR] for k in range(length) if s + k * HOUR in buckets]
                if not hours:
                    continue
                days += 1
                ratio = (sum(v for v, _, _ in hours) / len(hours)) / baseline
                if ratio >= SPIKE_X:
                    hits += 1
                    ratios.append(ratio)
                    first = next((p for _, p, _ in hours if p > 0), 0)
                    last = next((p for _, _, p in reversed(hours) if p > 0), 0)
                    if first > 0 and last > 0:
                        changes.append((last / first - 1) * 100)
            if days < MIN_DAYS_DATA or hits < MIN_HITS:
                continue
            consistency = hits / days
            if consistency < MIN_CONSISTENCY:
                continue
            avg_ratio = sum(ratios) / len(ratios)
            score = consistency * min(avg_ratio, SIZE_CAP)
            key = (score, length)   # equal scores: the longer window is the fuller description
            if best is None or key > best[0]:
                avg_change = sum(changes) / len(changes) if changes else 0.0
                best = (key, Pattern(chain, addr, symbol, start, length, hits, days,
                                     round(avg_ratio, 2), round(avg_change, 1), round(score, 2)))
    if best is None or best[1].score < MIN_SCORE:
        return None
    return best[1]


class TractionBook:
    """The hourly history, the INU registry and the latest patterns. One thread (the monitor's)
    writes; the lock only guards the sqlite connection."""

    def __init__(self, path: Path | str = ":memory:", *, min_volume_usd: float = 500.0, max_coins: int = MAX_COINS,
                 top: int = 10):
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        self.lock = threading.Lock()
        self.db.executescript(SCHEMA)
        self.min_volume = min_volume_usd
        self.max_coins = max_coins
        self.top = top
        self._buf: dict[tuple[str, str, int], list] = {}      # (chain, addr, hour) -> [vol, p_first, p_last, buys, sells]
        self._seen: dict[tuple[str, str], tuple[str, float]] = {}
        self.inu: dict[tuple[str, str], list] = {}            # (chain, addr) -> [symbol, first_seen, last_active]
        self._inu_dirty: set[tuple[str, str]] = set()
        for chain, addr, symbol, first, last in self.db.execute("SELECT * FROM inu"):
            self.inu[(chain, addr)] = [symbol, first, last]
        self.patterns: list[Pattern] = []
        self.scanned_at = 0.0
        self._alerted: set[tuple[str, str, int]] = set()

    # ---------------- recording ----------------
    def observe_pair(self, chain: str, addr: str, pair: dict, snap: dict, now: float, *,
                     traction: bool = True, inu: bool = True) -> None:
        """Called for every coin the poll fetched. Memory only; flush() writes it."""
        base = pair.get("baseToken") or {}
        symbol = base.get("symbol") or "?"
        if inu and is_inu(base.get("name") or "", symbol):
            self.mark_inu(chain, addr, symbol, now, active=bool(snap and snap.get("v1h", 0) > 0))
        if not traction or not snap or snap.get("price", 0) <= 0:
            return
        vol = float(snap.get("v1h") or 0)
        if vol < self.min_volume:
            return
        price = float(snap["price"])
        buys, sells = int(snap.get("b1h") or 0), int(snap.get("s1h") or 0)
        hour = int(now) // HOUR * HOUR
        cur = self._buf.get((chain, addr, hour))
        if cur is None:
            self._buf[(chain, addr, hour)] = [vol, price, price, buys, sells]
        else:
            cur[0] = max(cur[0], vol)
            cur[2] = price
            cur[3], cur[4] = max(cur[3], buys), max(cur[4], sells)
        self._seen[(chain, addr)] = (symbol, now)

    def mark_inu(self, chain: str, addr: str, symbol: str, now: float, active: bool) -> None:
        key = (chain, addr)
        row = self.inu.get(key)
        if row is None:
            row = self.inu[key] = [symbol, now, 0.0]
        row[0] = symbol
        if active:
            row[2] = now
        self._inu_dirty.add(key)

    def flush(self, now: float) -> None:
        """Write the buffered hours and the INU registry in one transaction."""
        with self.lock:
            if self._buf:
                self.db.executemany(_HOURLY_UPSERT, [(c, a, h, v[0], v[1], v[2], v[3], v[4])
                                                     for (c, a, h), v in self._buf.items()])
                self.db.executemany(
                    "INSERT INTO coins (chain, addr, symbol, seen) VALUES (?,?,?,?) "
                    "ON CONFLICT(chain, addr) DO UPDATE SET symbol=excluded.symbol, seen=excluded.seen",
                    [(c, a, sym, seen) for (c, a), (sym, seen) in self._seen.items()])
            if self._inu_dirty:
                self.db.executemany(
                    "INSERT INTO inu (chain, addr, symbol, first_seen, last_active) VALUES (?,?,?,?,?) "
                    "ON CONFLICT(chain, addr) DO UPDATE SET symbol=excluded.symbol, last_active=MAX(last_active, excluded.last_active)",
                    [(c, a, *self.inu[(c, a)]) for c, a in self._inu_dirty])
            self.db.commit()
            self._buf.clear()
            self._seen.clear()
            self._inu_dirty.clear()

    def prune(self, now: float) -> None:
        """Drop hours past the retention, INU coins idle for a month, and evict the quietest coins past the cap."""
        with self.lock:
            self.db.execute("DELETE FROM hourly WHERE hour < ?", (int(now) - RETAIN_DAYS * DAY,))
            self.db.execute("DELETE FROM coins WHERE seen < ?", (now - RETAIN_DAYS * DAY,))
            count = self.db.execute("SELECT COUNT(*) FROM coins").fetchone()[0]
            if count > self.max_coins:
                n = count - min(EVICT_TO, self.max_coins)
                victims = "SELECT chain, addr FROM coins ORDER BY seen ASC LIMIT ?"
                self.db.execute(f"DELETE FROM hourly WHERE (chain, addr) IN ({victims})", (n,))
                self.db.execute(f"DELETE FROM coins WHERE (chain, addr) IN ({victims})", (n,))
            self.db.commit()
        cutoff = now - INU_RETAIN_DAYS * DAY
        with self.lock:
            self.db.execute("DELETE FROM inu WHERE COALESCE(NULLIF(last_active, 0), first_seen) < ?", (cutoff,))
            self.db.commit()
        for key in [k for k, v in self.inu.items() if (v[2] or v[1]) < cutoff]:
            del self.inu[key]

    # ---------------- scanning ----------------
    def scan(self, now: float) -> list[Pattern]:
        """Judge every coin's complete days. Keeps the strongest patterns, best first."""
        today = int(now) // DAY
        lo, hi = (today - RETAIN_DAYS) * DAY, today * DAY
        found: list[Pattern] = []
        with self.lock:
            rows = self.db.execute(
                "SELECT h.chain, h.addr, c.symbol, h.hour, h.vol, h.p_first, h.p_last FROM hourly h "
                "LEFT JOIN coins c ON c.chain = h.chain AND c.addr = h.addr "
                "WHERE h.hour >= ? AND h.hour < ? ORDER BY h.chain, h.addr, h.hour", (lo, hi))
            for (chain, addr, symbol), group in groupby(rows, key=lambda r: (r[0], r[1], r[2])):
                buckets = {r[3]: (r[4], r[5], r[6]) for r in group}
                pattern = detect(buckets, today, chain, addr, symbol or "?")
                if pattern:
                    found.append(pattern)
        found.sort(key=lambda p: (p.score, p.hits), reverse=True)
        self.patterns = found[:self.top]
        self.scanned_at = now
        return self.patterns

    def _windows(self, now: float):
        """(pattern, start_ts, end_ts) for every window that is open now or opens within LEAD_S."""
        today = int(now) // DAY
        for p in self.patterns:
            for d in (today - 1, today, today + 1):
                s, e = p.start_ts(d), p.end_ts(d)
                if s - LEAD_S <= now < e:
                    yield p, s, e

    def active_keys(self, now: float) -> set[tuple[str, str]]:
        """Coins whose session window is open, or opens within LEAD_S: their calls are category SESSION."""
        return {(p.chain, p.addr) for p, _, _ in self._windows(now)}

    def watch_plan(self, now: float) -> list[tuple[str, str, float]]:
        """(chain, addr, watch-until) for session coins, from LEAD_S before their window to an hour after it."""
        out: dict[tuple[str, str], float] = {}
        for p, _, e in self._windows(now):
            until = e + HOUR
            key = (p.chain, p.addr)
            out[key] = max(out.get(key, 0.0), until)
        return [(c, a, t) for (c, a), t in out.items()]

    @staticmethod
    def _next_start(p: Pattern, now: float) -> int | None:
        """When this pattern's next window opens (later than now), or None."""
        today = int(now) // DAY
        starts = [s for s in (p.start_ts(today), p.start_ts(today + 1)) if s > now]
        return min(starts) if starts else None

    def heads_up(self, now: float) -> list[dict]:
        """Once per coin and window: the strongest patterns whose next window opens within LEAD_S."""
        out = []
        for p in self.patterns[:ALERT_TOP]:
            s = self._next_start(p, now)
            if s is None or not 0 < s - now <= LEAD_S:
                continue
            key = (p.chain, p.addr, s)
            if key in self._alerted:
                continue
            self._alerted.add(key)
            mins = math.ceil((s - now) / 60)
            where = f"during the {p.session} session" if p.session else f"in the {p.window} window"
            out.append({"pattern": p, "minutes": mins, "start": s,
                        "text": (f"⏰ SESSION: {p.symbol} usually runs {where} - window opens in {mins} min\n"
                                 f"{p.text()}\nCA: {p.addr}\nhttps://dexscreener.com/{p.chain}/{p.addr}")})
        self._alerted = {k for k in self._alerted if k[2] >= now - DAY}
        return out

    def view(self, now: float) -> list[dict]:
        """The Multi-day traction list for the Swing tab."""
        open_now = self.active_keys(now)
        rows = []
        for p in self.patterns:
            s = self._next_start(p, now)
            rows.append({"chain": p.chain, "address": p.addr, "symbol": p.symbol,
                         "url": f"https://dexscreener.com/{p.chain}/{p.addr}", "pattern": p.text(),
                         "window": p.window, "session": p.session, "hits": p.hits, "days": p.days,
                         "score": p.score, "active": (p.chain, p.addr) in open_now,
                         "next_start": s and time.strftime("%a %H:%M UTC", time.gmtime(s))})
        return rows

    # ---------------- INU ----------------
    def inu_keep(self, now: float, idle_s: float) -> list[tuple[str, str, str]]:
        """INU coins that traded within idle_s: (chain, addr, symbol). The monitor keeps them watched."""
        return [(c, a, v[0]) for (c, a), v in self.inu.items() if v[2] and now - v[2] <= idle_s]

    def tag_for(self, chain: str, addr: str, now: float, *, traction: bool = True, inu: bool = True) -> str:
        """The call category this coin gets from these two systems: INU first, then SESSION, else ""."""
        if inu and (chain, addr) in self.inu:
            return "INU"
        if traction and (chain, addr) in self.active_keys(now):
            return "SESSION"
        return ""
