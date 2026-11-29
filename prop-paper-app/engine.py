"""Prop paper-trading engine: NY-open swing strategy on 5m bars + one PropGuard per simulated account.
Strategy (same as propfirm-nq/prop_engine.py and backtest bt.ORB(with_swing=True)):
  opening range 09:30-10:00 ET; after 10:00 and before 15:00, the first 5m close beyond the range in the direction
  of the swing EMA (1560 x 5m bars, about 20 sessions) -> enter at the next bar's open; stop distance = close - range
  low (long) / range high - close (short); target 2R; flat at the 15:55 bar; max one trade per day.
Prices come from QQQ (the Nasdaq-100 ETF); P&L is converted to MNQ futures with NQ_PER_QQQ (NQ points per QQQ dollar)."""
import json, sys
from dataclasses import dataclass, field, asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "propfirm-nq"))
from prop_engine import PropRules, PropGuard  # noqa: E402

EMA_N = 1560
MNQ_PER_POINT = 2.0
COMMISSION_RT = 1.20      # $ per MNQ round trip (typical)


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
    start_date: str = ""            # YYYY-MM-DD; the account only trades from this date (staggered starts)


class Strategy:
    def __init__(self):
        self.ema = None; self.a = 2 / (EMA_N + 1); self.n = 0
        self.day = None; self.orh = self.orl = None; self.done = False

    def on_bar(self, b: Bar):
        """Update with a CLOSED bar. Returns ('L'|'S', stop_dist_qqq) or None."""
        self.ema = b.c if self.ema is None else self.ema + self.a * (b.c - self.ema); self.n += 1
        d, hm = b.t[:10], b.t[11:16]
        if d != self.day:
            self.day, self.orh, self.orl, self.done = d, None, None, False
        if hm < "10:00":
            if "09:30" <= hm:
                self.orh = max(self.orh or -1e18, b.h); self.orl = min(self.orl or 1e18, b.l)
            return None
        if self.done or self.orh is None or hm >= "15:00" or self.n < 1600:
            return None
        if b.c > self.orh and b.c > self.ema:
            self.done = True; return ("L", b.c - self.orl)
        if b.c < self.orl and b.c < self.ema:
            self.done = True; return ("S", self.orh - b.c)
        return None


@dataclass
class Account:
    cfg: AccountCfg
    guard: PropGuard
    pos: dict = None
    trades: list = field(default_factory=list)
    equity_curve: list = field(default_factory=list)
    last_day: str = ""


class Engine:
    def __init__(self, accounts, rules: PropRules, nq_per_qqq=41.0, log=print):
        self.s = Strategy(); self.rules = rules; self.k = nq_per_qqq; self.log = log
        self.accts = [Account(c, PropGuard(rules)) for c in accounts]
        self.pending = None; self.bars = []; self.events = []

    def _ev(self, msg):
        self.events.append(msg); self.events = self.events[-200:]; self.log(msg)

    def on_bar(self, b: Bar):
        self.bars.append(b); self.bars = self.bars[-600:]
        d, hm = b.t[:10], b.t[11:16]
        for a in self.accts:
            if a.last_day and a.last_day != d and a.guard.status == "ACTIVE":
                a.guard.on_close_day(); a.equity_curve.append((a.last_day, round(a.guard.bal, 2)))
                if a.guard.status != "ACTIVE":
                    self._ev(f"{a.cfg.name}: challenge {a.guard.status} at ${a.guard.bal:,.2f}")
            a.last_day = d
        # 1) fill a pending signal at this bar's open
        if self.pending:
            side, sd = self.pending; self.pending = None
            for a in self.accts:
                if a.pos or a.guard.status != "ACTIVE" or (a.cfg.start_date and d < a.cfg.start_date) or not a.guard.can_trade():
                    continue
                pts = sd * self.k
                n = a.guard.size(a.cfg.risk_usd, pts, MNQ_PER_POINT)
                if n <= 0:
                    self._ev(f"{a.cfg.name}: skip - size 0 (room ${a.guard.room():,.0f})"); continue
                stop = b.o - sd if side == "L" else b.o + sd
                tgt = b.o + 2 * sd if side == "L" else b.o - 2 * sd
                a.pos = dict(side=side, e=b.o, stop=stop, tgt=tgt, n=n, t=b.t)
                self._ev(f"{a.cfg.name}: {'BUY' if side=='L' else 'SELL'} {n} MNQ @QQQ {b.o:.2f} stop {stop:.2f} tgt {tgt:.2f} "
                         f"(risk ${n*pts*MNQ_PER_POINT:,.0f})")
        # 2) manage open positions on this bar
        for a in self.accts:
            p = a.pos
            if not p: continue
            x = None; why = ""
            if p["side"] == "L":
                if b.l <= p["stop"]: x, why = min(b.o, p["stop"]), "stop"
                elif b.h >= p["tgt"]: x, why = max(b.o, p["tgt"]), "target"
            else:
                if b.h >= p["stop"]: x, why = max(b.o, p["stop"]), "stop"
                elif b.l <= p["tgt"]: x, why = min(b.o, p["tgt"]), "target"
            if x is None and hm >= "15:55": x, why = b.c, "flat 15:55"
            if x is not None:
                mv = (x - p["e"]) if p["side"] == "L" else (p["e"] - x)
                pnl = mv * self.k * MNQ_PER_POINT * p["n"] - COMMISSION_RT * p["n"]
                a.guard.on_trade(pnl); a.pos = None
                a.trades.append(dict(entry_t=p["t"], exit_t=b.t, side=p["side"], n=p["n"], entry=round(p["e"], 2),
                                     exit=round(x, 2), pnl=round(pnl, 2), why=why, bal=round(a.guard.bal, 2)))
                self._ev(f"{a.cfg.name}: EXIT {why} @ {x:.2f}  P&L ${pnl:+,.2f}  balance ${a.guard.bal:,.2f}")
                if a.guard.status == "FAILED":
                    self._ev(f"{a.cfg.name}: challenge FAILED (drawdown floor ${a.guard.floor:,.2f})")
        # 3) new signal from this closed bar
        sig = self.s.on_bar(b)
        if sig:
            self.pending = sig
            self._ev(f"SIGNAL {b.t}: {'LONG' if sig[0]=='L' else 'SHORT'} break of opening range "
                     f"[{self.s.orl:.2f}-{self.s.orh:.2f}], swing EMA {self.s.ema:.2f}")

    def snapshot(self):
        return {
            "last_bar": asdict(self.bars[-1]) if self.bars else None,
            "bars": [asdict(b) for b in self.bars[-300:]],
            "opening_range": [self.s.orl, self.s.orh], "ema": self.s.ema, "warmup": min(self.s.n / 1600, 1.0),
            "rules": asdict(self.rules),
            "accounts": [{
                "name": a.cfg.name, "risk": a.cfg.risk_usd, "start_date": a.cfg.start_date, "status": a.guard.status,
                "balance": round(a.guard.bal, 2), "floor": round(a.guard.floor, 2), "day_pnl": round(a.guard.day_pnl, 2),
                "target": self.rules.start + self.rules.profit_target, "room": round(a.guard.room(), 2),
                "position": a.pos, "trades": a.trades[-50:], "equity": a.equity_curve[-200:]} for a in self.accts],
            "events": self.events[-60:],
        }

    def save(self, path):
        Path(path).write_text(json.dumps(self.snapshot(), indent=1))
