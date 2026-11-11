"""Live paper loop: real Coinbase bars + real Polymarket books + real Gamma resolutions.

Timeline per turn N (start N, length L):
  N-15s .. N-1s : decide side from bars completed before N, LOCK it (Rule 3: never after N)
  N .. N+20s    : enter at live ask (same pre-turn entry the holdout tested)
  after N+L     : settle from Gamma outcomePrices only (no self-scored outcomes)
"""
from __future__ import annotations
import json, threading, time, traceback
from collections import deque
from pathlib import Path
import httpx
import pandas as pd
from . import features, signal, metrics
from .config import Config
from .data import coinbase, polymarket as pm
from .executor import Executor
from .risk import RiskState
from .state import Store, open_trades, settle

FEE = 0.07
events: deque = deque(maxlen=60)


def log(msg: str, kind: str = "bot", **fields) -> None:
    from . import activity
    events.appendleft({"t": int(time.time()), "msg": msg})
    k = kind
    if kind == "bot":
        k = ("error" if msg.startswith(("error", "recorder error")) else "settle" if "settled" in msg
             else "trade" if ("entered" in msg or "skipped" in msg) else "decision" if "locked" in msg else "bot")
    activity.record(k, msg, **fields)


def recent_1m(minutes: int) -> pd.DataFrame:
    end = int(time.time()) // 60 * 60
    rows, t = [], end - minutes * 60
    with httpx.Client(timeout=10) as c:
        while t < end:
            t2 = min(t + 300 * 60, end)
            r = c.get(coinbase.URL, params={"granularity": 60, "start": t, "end": t2})
            r.raise_for_status(); rows += r.json(); t = t2
    df = pd.DataFrame(rows, columns=["time", "low", "high", "open", "close", "volume"])
    df["time"] = pd.to_datetime(df["time"], unit="s", utc=True)
    return df.drop_duplicates("time").set_index("time").sort_index()


def decide(cfg: Config, p: signal.Params, turn_start: int) -> int:
    L = cfg.turn_seconds
    df = recent_1m(L // 60 * 80)
    df = df[df.index < pd.Timestamp(turn_start, unit="s", tz="UTC")]  # completed data only
    bars = coinbase.resample(df, f"{L // 60}min")
    # NOTE: at N-15s the last bar's final 1m candle is still forming (~45s of it). Backtest uses the
    # completed bar. Known live/backtest mismatch; it uses no future data.
    nxt = pd.Timestamp(turn_start, unit="s", tz="UTC")
    bars.loc[nxt] = float("nan")  # placeholder row; its features only read earlier rows
    f = features.build(bars.astype(float))
    return int(signal.direction(f, p).iloc[-1])


class PaperLoop(threading.Thread):
    daemon = True

    def __init__(self, cfg: Config, store: Store, risk: RiskState):
        super().__init__()
        self.cfg, self.store, self.risk = cfg, store, risk
        fz = Path("params/frozen.json")
        self.frozen = json.loads(fz.read_text()) if fz.exists() else None
        self.locked: dict[int, int] = {}
        self.entered: set[int] = set()
        self.state = "waiting"

    def run(self):
        from . import live_policy
        self.R = live_policy.load()
        if self.R:
            object.__setattr__(self.cfg, "timeframe", "5m")
            ex = Executor(self.cfg, self.store, self.risk, 1.0)   # bands + caps gate entries; see v2_step
            ex.fee_rate = FEE
            bots = [f"{r['genes']['lo']:.2f}-{r['genes']['hi']:.2f}" for r in self.R["roster"] if r["active"]]
            log(f"v2 paper loop: evolved bots for price bands {bots}")
            self.pts: dict[int, tuple[list, list]] = {}
            while True:
                try:
                    self.v2_step(ex)
                    self.settle()
                except Exception as e:
                    log(f"error: {e!r}"); traceback.print_exc()
                time.sleep(1)
        if not self.frozen:
            self.state = "no frozen params: run `python -m polybot.research insample` first"
            log(self.state); return
        if self.frozen["timeframe"] != self.cfg.timeframe:
            log(f"note: frozen timeframe is {self.frozen['timeframe']}; using it")
            object.__setattr__(self.cfg, "timeframe", self.frozen["timeframe"])
        p = signal.Params(self.frozen["rsi_lo"], self.frozen["bb_k"])
        ex = Executor(self.cfg, self.store, self.risk, self.frozen["insample_win_rate"])
        ex.fee_rate = FEE
        log(f"paper loop started: {self.cfg.timeframe}, RSI {p.rsi_lo}/BB {p.bb_k}")
        while True:
            try:
                self.step(p, ex)
            except Exception as e:
                log(f"error: {e!r}"); traceback.print_exc()
            time.sleep(1)

    def v2_step(self, ex):
        """Every ~60s inside a turn: record the live price point, ask the roster, enter at most once."""
        from . import live_policy
        L = 300; now = time.time(); cur = int(now) // L * L; t = int(now - cur)
        ts, ps = self.pts.setdefault(cur, ([], []))
        if cur in self.entered or not (15 <= t <= 275) or (ts and t - ts[-1] < 60):
            self.state = f"turn {cur}: {len(ts)} checks, {'entered' if cur in self.entered else 'watching'}"
            return
        m = pm.market_by_slug(f"btc-updown-5m-{cur}")
        if not m:
            return
        tok = pm.token_ids(m); bu, bd = pm.book(tok["up"]), pm.book(tok["down"])
        au, ad = pm.best_ask(bu), pm.best_ask(bd)
        bids = [float(b["price"]) for b in bu.get("bids", [])]
        if not au or not bids:
            return
        mid = (au[0] + max(bids)) / 2
        ts.append(t); ps.append(mid)
        x = live_policy.observe(cur, ts, ps, recent_1m(120))
        if x is None:
            return
        a, bot = live_policy.choose(self.R, x, t, au[0] if au else None, ad[0] if ad else None)
        if bot is None:
            return
        self.entered.add(cur)
        band = f"{bot['genes']['lo']:.2f}-{bot['genes']['hi']:.2f}"
        r = ex.submit(cur, 1 if a == 1 else -1, tok["up" if a == 1 else "down"])
        log(f"{cur} t+{t}s bot {band}: {'Up' if a == 1 else 'Down'} {'entered' if r['ok'] else 'skipped'} {r}")

    def settle(self):
        now = time.time()
        for t in open_trades(self.store):
            if now < t["turn_start"] + 330:
                continue
            m = pm.market_by_slug(f"btc-updown-5m-{t['turn_start']}")
            op = json.loads(m["outcomePrices"]) if m and m.get("outcomePrices") else None
            if not op or set(op) - {"0", "1"}:
                continue
            up_won = op[0] == "1"
            won = up_won if t["side"] > 0 else not up_won
            fee = t["shares"] * metrics.taker_fee_per_share(t["ask"], FEE)
            pnl = (t["shares"] if won else 0.0) - t["stake"] - fee
            settle(self.store, t["id"], won, pnl)
            self.risk.realized_today += pnl
            self.risk.open_positions = max(0, self.risk.open_positions - 1)
            log(f"{t['turn_start']}: settled {'WIN' if won else 'LOSS'} {pnl:+.2f}")

    def step(self, p, ex):
        L = self.cfg.turn_seconds
        now = time.time()
        cur = int(now) // L * L
        nxt = cur + L
        if nxt - 15 <= now < nxt and nxt not in self.locked:
            side = decide(self.cfg, p, nxt)
            self.locked[nxt] = side
            if self.store.lock(nxt, side):
                log(f"locked {nxt}: {'UP' if side > 0 else 'DOWN' if side < 0 else 'no signal'}")
        self.state = f"turn {cur}, side {self.locked.get(cur, 'not locked (skipped)')}"
        # Enter at turn open, exactly what the holdout tested (pre-turn signal, fill at open).
        if cur <= now < cur + 20 and cur not in self.entered and self.locked.get(cur, 0) != 0:
            self.entered.add(cur)
            if self.store.status(cur) != "LOCKED":
                return
            side = self.locked[cur]
            m = pm.market_by_slug(f"btc-updown-{self.cfg.timeframe}-{cur}")
            if not m:
                log(f"{cur}: market not found"); return
            r = ex.submit(cur, side, pm.token_ids(m)["up" if side > 0 else "down"])
            log(f"{cur}: {'entered' if r['ok'] else 'skipped'} {r}")
        for t in open_trades(self.store):
            if now < t["turn_start"] + L + 30:
                continue
            m = pm.market_by_slug(f"btc-updown-{self.cfg.timeframe}-{t['turn_start']}")
            op = json.loads(m["outcomePrices"]) if m and m.get("outcomePrices") else None
            if not op or set(op) - {"0", "1"}:
                continue  # not resolved yet
            up_won = op[0] == "1"
            won = up_won if t["side"] > 0 else not up_won
            fee = t["shares"] * metrics.taker_fee_per_share(t["ask"], FEE)
            pnl = (t["shares"] if won else 0.0) - t["stake"] - fee
            settle(self.store, t["id"], won, pnl)
            self.risk.realized_today += pnl
            self.risk.open_positions = max(0, self.risk.open_positions - 1)
            log(f"{t['turn_start']}: settled {'WIN' if won else 'LOSS'} {pnl:+.2f}")
