"""Prop paper-trading engine: NY-open swing strategy on 5m bars + one PropGuard per simulated account.

Strategy (must match backtest bt.ORB(with_swing=True); checked by test_app.test_signal_parity):
  opening range 09:30-10:00 ET; after 10:00 and before 15:00, the first 5m close beyond the range in the
  direction of the swing EMA (1560 x 5m bars, about 20 sessions) -> enter at the next bar's open; stop distance =
  close - range low (long) / range high - close (short); target 2R; flat at 15:55 (bar or wall clock);
  max one signal per day.
Prices come from QQQ; P&L is converted to MNQ futures with nq_per_qqq (NQ points per QQQ dollar).
Realism: whole contracts, commission per contract, slippage in NQ ticks on entries and stops.
"""
import json, sys
from dataclasses import dataclass, field, asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "propfirm-nq"))
from prop_engine import PropRules, PropGuard  # noqa: E402

EMA_N = 1560
WARM = 1600
MNQ_PER_POINT = 2.0
NQ_TICK = 0.25


@dataclass
class Bar:
    t: str
    o: float
    h: float
    l: float
    c: float


@dataclass
class AccountCfg:
    name: str
    risk_usd: float
    start_date: str = ""            # YYYY-MM-DD; trades only from this date (staggered starts)


@dataclass
class Costs:
    commission_rt: float = 1.20     # $ per MNQ round trip
    slip_entry_ticks: float = 1     # NQ ticks against us on market entries
    slip_stop_ticks: float = 2      # NQ ticks against us on stop fills
    slip_exit_ticks: float = 1      # on 15:55 flatten (targets are limits: no slippage)


class Strategy:
    def __init__(self, ema_n=EMA_N, vol_max=None, or_end="10:00", last_entry="15:00", stop_mode="range"):
        """vol_max: skip days whose prior-20-day average daily range (fraction of open) exceeds this (None = off)."""
        self.ema = None; self.a = 2 / (ema_n + 1); self.n = 0; self.vol_max = vol_max
        self.or_end, self.last_entry, self.stop_mode = or_end, last_entry, stop_mode
        self.day = None; self.orh = self.orl = None; self.done = False
        self.ranges = []; self.dh = self.dl = self.do = None

    def on_bar(self, b: Bar):
        """Update with a CLOSED bar. Returns ('L'|'S', stop_dist_qqq) or None."""
        self.ema = b.c if self.ema is None else self.ema + self.a * (b.c - self.ema); self.n += 1
        d, hm = b.t[:10], b.t[11:16]
        if d != self.day:
            if self.do: self.ranges = (self.ranges + [(self.dh - self.dl) / self.do])[-20:]
            self.day, self.orh, self.orl, self.done = d, None, None, False
            self.dh, self.dl, self.do = b.h, b.l, b.o
            if self.vol_max and self.ranges and sum(self.ranges) / len(self.ranges) > self.vol_max:
                self.done = True          # high-volatility regime: no trade today
        self.dh, self.dl = max(self.dh, b.h), min(self.dl, b.l)
        if hm < self.or_end:
            if "09:30" <= hm:
                self.orh = b.h if self.orh is None else max(self.orh, b.h)
                self.orl = b.l if self.orl is None else min(self.orl, b.l)
            return None
        if self.done or self.orh is None or hm >= self.last_entry or self.n < WARM:
            return None
        mid = (self.orh + self.orl) / 2
        if b.c > self.orh and b.c > self.ema:
            self.done = True; return ("L", b.c - (mid if self.stop_mode == "mid" else self.orl))
        if b.c < self.orl and b.c < self.ema:
            self.done = True; return ("S", (mid if self.stop_mode == "mid" else self.orh) - b.c)
        return None

    def to_dict(self): return {k: getattr(self, k) for k in ("ema", "n", "day", "orh", "orl", "done", "ranges", "dh", "dl", "do")}

    def load(self, d):
        for k, v in d.items(): setattr(self, k, v)


@dataclass
class Account:
    cfg: AccountCfg
    guard: PropGuard
    pos: dict = None
    trades: list = field(default_factory=list)
    equity_curve: list = field(default_factory=list)
    last_day: str = ""
    stuck_logged: bool = False


class Engine:
    def __init__(self, accounts, rules: PropRules, nq_per_qqq=41.0, costs: Costs = None, min_room=0.0, log=print,
                 ema_n=EMA_N, rr=2.0, vol_max=None, or_end="10:00", last_entry="15:00", stop_mode="range"):
        self.s = Strategy(ema_n, vol_max, or_end, last_entry, stop_mode); self.rr = rr if rr else 1e6; self.rules = rules; self.k = nq_per_qqq; self.costs = costs or Costs(); self.log = log
        self.min_room = min_room          # if room < this after a day closes the account is STUCK (cannot size 1 MNQ)
        self.accts = [Account(c, PropGuard(rules)) for c in accounts]
        self.pending = None; self.bars = []; self.events = []; self.closed_days = set()

    # ---------- helpers ----------
    def _ev(self, msg):
        self.events.append(msg); self.events = self.events[-200:]; self.log(msg)

    def _slip(self, ticks):  # NQ ticks -> QQQ dollars
        return ticks * NQ_TICK / self.k

    def warm(self, b: Bar):
        """Warm-up: update strategy state only. Accounts never trade on warm-up history."""
        self.bars.append(b); self.bars = self.bars[-600:]
        self.pending = None
        self.s.on_bar(b)
        self.pending = None

    # ---------- day boundaries ----------
    def close_day(self, d):
        """End of trading day d (call once; from the bar stream or the 16:00 wall clock)."""
        if d in self.closed_days: return
        self.closed_days.add(d)
        for a in self.accts:
            if a.guard.status != "ACTIVE" or (a.cfg.start_date and d < a.cfg.start_date):
                continue
            a.guard.on_close_day(); a.equity_curve.append((d, round(a.guard.bal, 2)))
            if a.guard.status != "ACTIVE":
                self._ev(f"{a.cfg.name}: challenge {a.guard.status} at ${a.guard.bal:,.2f}")
            elif self.min_room and a.guard.bal - a.guard.floor < self.min_room:
                a.guard.status = "STUCK"
                self._ev(f"{a.cfg.name}: STUCK - only ${a.guard.bal - a.guard.floor:,.0f} above the drawdown floor; "
                         f"cannot size even 1 MNQ on a normal stop. Treat as failed.")

    def force_flat(self, price, t, why="flat 15:58 (clock)"):
        """Close every open position at `price` (wall-clock flatten when the 15:55 bar is missing)."""
        for a in self.accts:
            if a.pos: self._exit(a, price, t, why, slip=self.costs.slip_exit_ticks)

    # ---------- main bar handler ----------
    @staticmethod
    def valid(b: Bar):
        return min(b.o, b.h, b.l, b.c) > 0 and b.h >= max(b.o, b.c, b.l) and b.l <= min(b.o, b.c)

    def on_bar(self, b: Bar):
        if not self.valid(b):
            self._ev(f"BAD BAR ignored: {b}"); return
        self.bars.append(b); self.bars = self.bars[-600:]
        d, hm = b.t[:10], b.t[11:16]
        # day rollover (if the clock did not close the previous day already)
        prev = self.s.day
        if prev and prev != d:
            for a in self.accts:   # safety: never carry a position overnight
                if a.pos: self._exit(a, a.pos.get("last", a.pos["e"]), b.t, "overnight safety flatten", slip=self.costs.slip_exit_ticks)
            self.close_day(prev)
        # 1) fill a pending signal at this bar's open
        if self.pending:
            side, sd = self.pending; self.pending = None
            self._enter(side, sd, b)
        # 2) manage open positions on this bar
        for a in self.accts:
            p = a.pos
            if not p: continue
            p["last"] = b.c
            fav = (b.h - p["e"]) if p["side"] == "L" else (p["e"] - b.l)
            adv = (p["e"] - b.l) if p["side"] == "L" else (b.h - p["e"])
            adv = min(adv, abs(p["e"] - p["stop"]) + self._slip(self.costs.slip_stop_ticks))   # the stop fills first
            p["mfe"] = max(p.get("mfe", 0.0), fav); p["mae"] = max(p.get("mae", 0.0), adv)
            usd = self.k * MNQ_PER_POINT * p["n"]
            a.guard.mark(a.guard.bal + fav * usd, a.guard.bal - adv * usd)
            if a.guard.status == "FAILED":
                self._exit(a, (p["e"] - adv) if p["side"] == "L" else (p["e"] + adv), b.t, "rule breach (intraday)", 0); continue
            if p["side"] == "L":
                if b.l <= p["stop"]: self._exit(a, min(b.o, p["stop"]), b.t, "stop", self.costs.slip_stop_ticks); continue
                if b.h >= p["tgt"]: self._exit(a, max(b.o, p["tgt"]), b.t, "target", 0); continue
            else:
                if b.h >= p["stop"]: self._exit(a, max(b.o, p["stop"]), b.t, "stop", self.costs.slip_stop_ticks); continue
                if b.l <= p["tgt"]: self._exit(a, min(b.o, p["tgt"]), b.t, "target", 0); continue
            if hm >= "15:55": self._exit(a, b.c, b.t, "flat 15:55", self.costs.slip_exit_ticks)
        # 3) new signal from this closed bar
        sig = self.s.on_bar(b)
        if sig:
            self.pending = sig
            self._ev(f"SIGNAL {b.t}: {'LONG' if sig[0]=='L' else 'SHORT'} break of opening range "
                     f"[{self.s.orl:.2f}-{self.s.orh:.2f}], swing EMA {self.s.ema:.2f}")

    def _enter(self, side, sd, b):
        d = b.t[:10]
        if self.kill_switch():
            self._ev("KILL SWITCH active (file STOP exists): no new entries"); return
        if self.catching_up:
            self._ev(f"catch-up: signal at {b.t} not traded (stale bar after restart)"); return
        for a in self.accts:
            if a.pos or a.guard.status != "ACTIVE" or (a.cfg.start_date and d < a.cfg.start_date) or not a.guard.can_trade():
                continue
            fill = b.o + self._slip(self.costs.slip_entry_ticks) * (1 if side == "L" else -1)
            pts = (sd + self._slip(self.costs.slip_stop_ticks)) * self.k     # size for the slipped stop
            n = a.guard.size(a.cfg.risk_usd, pts, MNQ_PER_POINT)
            if n <= 0:
                self._ev(f"{a.cfg.name}: skip - 1 MNQ would risk ${pts*MNQ_PER_POINT:,.0f} > allowed "
                         f"(risk ${a.cfg.risk_usd:,.0f}, room ${a.guard.room():,.0f})"); continue
            stop = b.o - sd if side == "L" else b.o + sd
            tgt = b.o + self.rr * sd if side == "L" else b.o - self.rr * sd
            a.pos = dict(side=side, e=fill, stop=stop, tgt=tgt, n=n, t=b.t, last=b.o, risk_per_contract=round(pts * MNQ_PER_POINT, 2))
            self._ev(f"{a.cfg.name}: {'BUY' if side=='L' else 'SELL'} {n} MNQ @QQQ {fill:.2f} stop {stop:.2f} tgt {tgt:.2f} "
                     f"(risk ${n*pts*MNQ_PER_POINT:,.0f})")

    def _exit(self, a, x, t, why, slip=0):
        p = a.pos
        x = x - self._slip(slip) if p["side"] == "L" else x + self._slip(slip)
        mv = (x - p["e"]) if p["side"] == "L" else (p["e"] - x)
        comm = self.costs.commission_rt * p["n"]
        slip_usd = (self.costs.slip_entry_ticks + slip) * NQ_TICK * MNQ_PER_POINT * p["n"]
        pnl = mv * self.k * MNQ_PER_POINT * p["n"] - comm
        a.guard.on_trade(pnl); a.pos = None
        a.trades.append(dict(entry_t=p["t"], exit_t=t, side=p["side"], n=p["n"], entry=round(p["e"], 2),
                             exit=round(x, 2), pnl=round(pnl, 2), why=why, bal=round(a.guard.bal, 2),
                             risk_per_contract=p.get("risk_per_contract", 0), pnl_per_contract=round(pnl / p["n"], 2),
                             fees=round(comm + slip_usd, 2),
                             mfe_per_contract=round(p.get("mfe", 0.0) * self.k * MNQ_PER_POINT, 2),
                             mae_per_contract=round(p.get("mae", 0.0) * self.k * MNQ_PER_POINT, 2)))
        self._ev(f"{a.cfg.name}: EXIT {why} @ {x:.2f}  P&L ${pnl:+,.2f}  balance ${a.guard.bal:,.2f}")
        if a.guard.status == "FAILED":
            self._ev(f"{a.cfg.name}: challenge FAILED (drawdown floor ${a.guard.floor:,.2f})")

    kill_file = None
    catching_up = False

    def kill_switch(self):
        return bool(self.kill_file) and Path(self.kill_file).exists()

    # ---------- persistence ----------
    def to_state(self):
        return {"strategy": self.s.to_dict(), "pending": self.pending, "closed_days": sorted(self.closed_days)[-30:],
                "accounts": [{"name": a.cfg.name, "bal": a.guard.bal, "hwm": a.guard.hwm, "day_pnl": a.guard.day_pnl,
                              "days": a.guard.days, "status": a.guard.status, "pos": a.pos, "trades": a.trades,
                              "equity": a.equity_curve} for a in self.accts]}

    def load_state(self, st):
        self.s.load(st["strategy"]); self.pending = tuple(st["pending"]) if st.get("pending") else None
        self.closed_days = set(st.get("closed_days", []))
        by = {x["name"]: x for x in st["accounts"]}
        for a in self.accts:
            x = by.get(a.cfg.name)
            if not x: continue
            g = a.guard; g.bal, g.hwm, g.day_pnl, g.days, g.status = x["bal"], x["hwm"], x["day_pnl"], x["days"], x["status"]
            a.pos, a.trades, a.equity_curve = x["pos"], x["trades"], [tuple(e) for e in x["equity"]]

    def save(self, path):
        Path(path).write_text(json.dumps(self.to_state(), indent=1))

    def snapshot(self):
        return {
            "last_bar": asdict(self.bars[-1]) if self.bars else None,
            "bars": [asdict(b) for b in self.bars[-300:]],
            "opening_range": [self.s.orl, self.s.orh], "ema": self.s.ema, "warmup": min(self.s.n / WARM, 1.0),
            "rules": asdict(self.rules),
            "accounts": [{
                "name": a.cfg.name, "risk": a.cfg.risk_usd, "start_date": a.cfg.start_date, "status": a.guard.status,
                "balance": round(a.guard.bal, 2), "floor": round(a.guard.floor, 2), "day_pnl": round(a.guard.day_pnl, 2),
                "target": self.rules.start + self.rules.profit_target, "room": round(a.guard.room(), 2),
                "position": a.pos, "trades": a.trades[-50:], "equity": a.equity_curve[-200:]} for a in self.accts],
            "events": self.events[-60:],
        }
