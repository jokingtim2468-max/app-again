"""EURUSD trend scalper, wider: EMA cross with trend filter, 2.5 ATR stop, 2R target, London/NY 7-16 UTC.
Run with the Sandbox backtester (Strategy().on_bar(view, broker))."""
from datetime import datetime, timezone


class Strategy:
    def __init__(self):
        self.af, self.as_, self.at = 2/10, 2/22, 2/1001
        self.f = self.s = self.t = self.pf = self.ps = None
        self.ag = self.al = 0.0; self.atr = 0.0005

    def on_bar(self, view, broker):
        i = view.bar_index
        c = float(view.close[-1]); h = float(view.high[-1]); l = float(view.low[-1])
        if self.f is None:
            self.f = self.s = self.t = c; return
        pc = float(view.close[-2]); d = c - pc
        self.pf, self.ps = self.f, self.s
        self.f += self.af*(c-self.f); self.s += self.as_*(c-self.s); self.t += self.at*(c-self.t)
        self.ag = (self.ag*6 + max(d, 0))/7; self.al = (self.al*6 + max(-d, 0))/7
        rsi = 100.0 if self.al == 0 else 100 - 100/(1 + self.ag/self.al)
        self.atr = (self.atr*13 + max(h-l, abs(h-pc), abs(l-pc)))/14
        if broker.position is not None or i < 1200:
            return
        dt = datetime.fromtimestamp(int(view.time[-1]), tz=timezone.utc)
        if dt.weekday() >= 5 or dt.hour < 7 or dt.hour >= 16:
            return
        sl = max(self.atr*2.5, 0.0005); tp = sl*2.0
        if self.pf <= self.ps and self.f > self.s and c > self.t and 50 < rsi < 75:
            broker.buy(sl_points=sl, tp_points=tp, reason="X_UP")
        elif self.pf >= self.ps and self.f < self.s and c < self.t and 25 < rsi < 50:
            broker.sell(sl_points=sl, tp_points=tp, reason="X_DN")
