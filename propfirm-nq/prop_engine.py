"""Prop-firm NQ NY-open swing engine: strategy + prop-rule guard + challenge Monte Carlo.

STRATEGY (intraday swing from NY open, flat by 15:55 ET; most futures prop firms ban holding overnight)
  - Opening range = 09:30-10:00 ET high/low (5m bars).
  - Swing filter  = price vs a long EMA (about 20 sessions of 5m bars), i.e. the bigger trend.
  - After 10:00, the first 5m close beyond the range IN the swing direction -> enter at the next bar's open.
  - Stop = other side of the opening range. Target = 2R. Otherwise flat at 15:55. Max one trade per day.
  (This is bt.ORB(with_swing=True), the best intraday variant tested: QQQ 5m, 23 trades, PF 1.57 - a SMALL sample.)

PROP RULES (defaults = a typical 50K futures evaluation; change PropRules to match YOUR firm exactly)
  - profit_target   : pass when the balance reaches start + target.
  - max_drawdown    : trailing from the end-of-day high-water mark; stops trailing once it reaches start (lock).
  - daily_loss_limit: stop trading for the day after this loss (the guard also sizes so one stop cannot exceed it).
  - consistency     : the best single day must be <= this fraction of total profit at the time of passing (0 = off).
  - max_contracts   : contract cap (NQ = $20/pt, MNQ = $2/pt).
"""
import random, sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mt5-scalper/backtest/idx"))


@dataclass
class PropRules:
    start: float = 50_000
    profit_target: float = 3_000
    max_drawdown: float = 2_000
    daily_loss_limit: float = 1_000
    consistency: float = 0.5
    max_contracts_nq: int = 5          # 5 NQ = 50 MNQ
    lock_offset: float = 0.0           # trailing floor stops at start + lock_offset (Lucid: +$100)
    dd_type: str = "eod"               # "eod" (trail on closing balance), "intraday" (trail on unrealized equity peaks), "static"
    dll_type: str = "soft"             # "soft" = stop for the day; "hard" = breaching the daily loss limit fails the account


class PropGuard:
    """Enforces the rules live: call can_trade() before entering, size() for contracts, on_close_day() at the end of each day."""
    def __init__(self, r: PropRules):
        self.r = r; self.bal = r.start; self.hwm = r.start; self.day_pnl = 0.0; self.days = []
        self.status = "ACTIVE"

    @property
    def floor(self):
        if self.r.dd_type == "static":
            return self.r.start - self.r.max_drawdown
        return min(self.hwm - self.r.max_drawdown, self.r.start + self.r.lock_offset)  # trailing, then locks

    def mark(self, eq_high, eq_low):
        """Intraday check with unrealized equity inside a bar or trade. Worst order: the peak first (raises an
        intraday-trailing floor), then the trough (tests the floor and a hard daily limit)."""
        if self.status != "ACTIVE": return
        if self.r.dd_type == "intraday": self.hwm = max(self.hwm, eq_high)
        if eq_low <= self.floor: self.status = "FAILED"
        elif self.r.dll_type == "hard" and self.r.daily_loss_limit and self.day_pnl + (eq_low - self.bal) <= -self.r.daily_loss_limit:
            self.status = "FAILED"

    def room(self):
        """Largest loss allowed right now without breaking any rule."""
        return max(0.0, min(self.bal - self.floor, self.r.daily_loss_limit + self.day_pnl))

    def can_trade(self):
        return self.status == "ACTIVE" and self.room() > 0

    def size(self, risk_usd, stop_points, point_value=2.0):
        """Contracts (MNQ by default) for a desired $ risk, cut so a full stop stays inside room()."""
        risk = min(risk_usd, self.room() * 0.95)
        n = int(risk // (stop_points * point_value))
        cap = self.r.max_contracts_nq * (10 if point_value == 2.0 else 1)
        return max(0, min(n, cap))

    def on_trade(self, pnl):
        self.bal += pnl; self.day_pnl += pnl
        if self.r.dd_type == "intraday": self.hwm = max(self.hwm, self.bal)
        if self.bal <= self.floor: self.status = "FAILED"
        elif self.r.dll_type == "hard" and self.r.daily_loss_limit and self.day_pnl <= -self.r.daily_loss_limit:
            self.status = "FAILED"

    def on_close_day(self):
        self.days.append(self.day_pnl); self.day_pnl = 0.0
        self.hwm = max(self.hwm, self.bal)
        if self.status == "ACTIVE" and self.bal >= self.r.start + self.r.profit_target:
            prof = self.bal - self.r.start
            if not self.r.consistency or max(self.days) <= self.r.consistency * prof:
                self.status = "PASSED"


def strategy_trades():
    """Per-trade R multiples (after 0.02% cost) and trades per day, from the backtest on QQQ 5m."""
    import bt
    b = bt.load(str(Path(bt.__file__).parent / "qqq_5m"))
    s = bt.ORB(b, with_swing=True)
    rs, pos, sig = [], None, None
    for i, (t, o, h, l, c) in enumerate(b):
        if pos is None and sig:
            sd = sig[1]; pos = dict(side=sig[0], e=o, stop=o - sd if sig[0] == 'L' else o + sd,
                                    tgt=o + sig[2] if sig[0] == 'L' else o - sig[2], sd=sd); sig = None
        if pos:
            x = None
            if pos['side'] == 'L':
                if l <= pos['stop']: x = min(o, pos['stop'])
                elif h >= pos['tgt']: x = max(o, pos['tgt'])
            else:
                if h >= pos['stop']: x = max(o, pos['stop'])
                elif l <= pos['tgt']: x = min(o, pos['tgt'])
            if x is None and s.exit(i, pos): x = c
            if x is not None:
                mv = (x - pos['e']) if pos['side'] == 'L' else (pos['e'] - x)
                rs.append((mv - 0.0002 * pos['e']) / pos['sd']); pos = None; continue
        if pos is None: sig = s.entry(i)
    days = len({x[0][:10] for x in b})
    return rs, len(rs) / days


def monte_carlo(rs, trades_per_day, risk_usd, rules=PropRules(), runs=20_000, max_days=60, seed=7):
    rnd = random.Random(seed); out = {"PASSED": 0, "FAILED": 0, "TIMEOUT": 0}; days_to_pass = []
    for _ in range(runs):
        g = PropGuard(rules)
        for d in range(max_days):
            if rnd.random() < trades_per_day and g.can_trade():
                risk = min(risk_usd, g.room() * 0.95)
                g.on_trade(rnd.choice(rs) * risk)
            g.on_close_day()
            if g.status != "ACTIVE": break
        st = g.status if g.status != "ACTIVE" else "TIMEOUT"
        out[st] += 1
        if st == "PASSED": days_to_pass.append(d + 1)
    p = {k: v / runs * 100 for k, v in out.items()}
    p["median_days"] = sorted(days_to_pass)[len(days_to_pass) // 2] if days_to_pass else None
    return p


if __name__ == "__main__":
    rs, tpd = strategy_trades()
    m = sum(rs) / len(rs)
    print(f"Strategy sample: {len(rs)} trades, {tpd:.2f} trades/day, avg {m:+.3f}R, win {sum(r>0 for r in rs)/len(rs)*100:.0f}%")
    R = PropRules()
    print(f"Rules: 50K, target ${R.profit_target:,.0f}, trailing DD ${R.max_drawdown:,.0f}, daily limit ${R.daily_loss_limit:,.0f}, "
          f"consistency {R.consistency:.0%}, 60 trading days")
    print(f"{'risk/trade':>10} {'pass%':>6} {'fail%':>6} {'timeout%':>8} {'median days to pass':>20}")
    for risk in (250, 500, 750, 1000, 1500):
        p = monte_carlo(rs, tpd, risk)
        print(f"${risk:>9} {p['PASSED']:6.1f} {p['FAILED']:6.1f} {p['TIMEOUT']:8.1f} {str(p['median_days']):>20}")
    print("\nCoin-flip baseline (same win/loss sizes, zero edge):")
    zero = [r - m for r in rs]
    for risk in (500, 1000):
        p = monte_carlo(zero, tpd, risk)
        print(f"${risk:>9} {p['PASSED']:6.1f} {p['FAILED']:6.1f} {p['TIMEOUT']:8.1f}")
