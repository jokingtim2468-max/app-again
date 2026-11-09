"""Records real executable asks at every turn open on both venues, plus our pre-turn signal
and the official resolution. Read-only: places no orders. Writes only within the first
OPEN_WINDOW seconds of a turn; later snapshots are refused (no backfilling, Rule 3)."""
from __future__ import annotations
import json, sqlite3, threading, time, traceback
from . import signal
from .config import Config
from .data import polymarket as pm, kalshi as ks
from .paper import decide, log

OPEN_WINDOW = 20
DEPTH_USD = 5.0
SCHEMA = """CREATE TABLE IF NOT EXISTS quotes(
 venue TEXT, tf TEXT, turn_start INTEGER, side INTEGER, ref TEXT,
 up_ask REAL, up_depth_usd REAL, down_ask REAL, down_depth_usd REAL,
 up_fill_5 REAL, down_fill_5 REAL, captured_at REAL, up_won INTEGER,
 PRIMARY KEY(venue, tf, turn_start))"""

# 15m signal params: best 15m row of the IN-SAMPLE grid (RSI35/BB2.0). Never holdout-tested.
PARAMS = {"5m": None, "15m": signal.Params(35, 2.0)}


def walk(ladder, usd):
    shares = spent = 0.0
    for px, sz in ladder:
        take = min(sz, (usd - spent) / px)
        if take <= 0:
            break
        shares += take; spent += take * px
    return (spent / shares if shares else None), sum(px * sz for px, sz in ladder[:3])


class Recorder(threading.Thread):
    daemon = True

    def __init__(self, db_path: str, frozen: dict | None):
        super().__init__()
        self.db = sqlite3.connect(db_path, check_same_thread=False)
        self.db.execute(SCHEMA); self.db.commit()
        if frozen:
            PARAMS["5m"] = signal.Params(frozen["rsi_lo"], frozen["bb_k"])
        self.lock = threading.Lock()

    def save(self, venue, tf, start, side, ref, lad, now=None):
        now = time.time() if now is None else now
        if not (start <= now < start + OPEN_WINDOW):
            return False
        ua, ud = (lad["up"][0][0], walk(lad["up"], DEPTH_USD)) if lad["up"] else (None, (None, 0))
        da, dd = (lad["down"][0][0], walk(lad["down"], DEPTH_USD)) if lad["down"] else (None, (None, 0))
        with self.lock:
            self.db.execute("INSERT OR IGNORE INTO quotes VALUES(?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
                            (venue, tf, start, side, ref, ua, ud[1], da, dd[1], ud[0], dd[0], now))
            self.db.commit()
        return True

    def snapshot(self, tf: str, start: int):
        p = PARAMS[tf]
        side = decide(Config(timeframe=tf), p, start) if p else 0
        m = pm.market_by_slug(f"btc-updown-{tf}-{start}")
        if m:
            t = pm.token_ids(m)
            lad = {}
            for k in ("up", "down"):
                bk = pm.book(t[k])
                lad[k] = sorted((float(a["price"]), float(a["size"])) for a in bk.get("asks", []))
            self.save("polymarket", tf, start, side, m["slug"], lad)
        if tf == "15m":
            km = ks.market_for_open(start)
            if km:
                self.save("kalshi", tf, start, side, km["ticker"], ks.asks(km["ticker"]))

    def resolve(self):
        rows = self.db.execute("SELECT venue,tf,turn_start,ref FROM quotes WHERE up_won IS NULL").fetchall()
        for venue, tf, start, ref in rows:
            if time.time() < start + {"5m": 300, "15m": 900}[tf] + 60:
                continue
            won = None
            if venue == "polymarket":
                m = pm.market_by_slug(ref)
                op = json.loads(m["outcomePrices"]) if m and m.get("outcomePrices") else None
                if op and not set(op) - {"0", "1"}:
                    won = op[0] == "1"
            else:
                won = ks.result(ks.market(ref))
            if won is not None:
                with self.lock:
                    self.db.execute("UPDATE quotes SET up_won=? WHERE venue=? AND tf=? AND turn_start=?",
                                    (int(won), venue, tf, start)); self.db.commit()

    def run(self):
        log("venue recorder started (Polymarket 5m+15m, Kalshi 15m)")
        done = set(); last_res = 0
        while True:
            try:
                now = int(time.time())
                for tf, L in (("5m", 300), ("15m", 900)):
                    s = now // L * L
                    if now - s < OPEN_WINDOW - 5 and (tf, s) not in done:
                        done.add((tf, s))
                        threading.Thread(target=self._safe, args=(tf, s), daemon=True).start()
                if now - last_res > 60:
                    last_res = now; self.resolve()
            except Exception as e:
                log(f"recorder error {e!r}")
            time.sleep(1)

    def _safe(self, tf, s):
        try:
            self.snapshot(tf, s)
        except Exception as e:
            log(f"recorder {tf} {s}: {e!r}"); traceback.print_exc()
