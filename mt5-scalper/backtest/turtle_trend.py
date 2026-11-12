"""Turtle-style swing trend follower (the logic used in GoldSwingTrend.mq5).
Entry: close breaks the prior 20-bar high (long) / low (short), only in direction of EMA200.
Exit:  close crosses the prior 10-bar low (long) / high (short), or the 3-ATR hard stop."""
import numpy as np


class Strategy:
    def __init__(self, n_in=20, n_out=10, ema_n=200, stop_atr=3.0):
        self.n_in, self.n_out, self.stop_atr = n_in, n_out, stop_atr
        self.a = 2 / (ema_n + 1); self.e = None; self.atr = None
        self.side = 0

    def on_bar(self, view, broker):
        i = view.bar_index
        c = float(view.close[-1]); h = float(view.high[-1]); l = float(view.low[-1])
        if self.e is None:
            self.e = c; self.atr = h - l; return
        pc = float(view.close[-2])
        self.e += self.a * (c - self.e)
        self.atr = (self.atr * 13 + max(h - l, abs(h - pc), abs(l - pc))) / 14
        if i < 210:
            return
        if broker.position is None:
            self.side = 0
        hi_in = float(np.max(view.high[i - self.n_in:i])); lo_in = float(np.min(view.low[i - self.n_in:i]))
        hi_out = float(np.max(view.high[i - self.n_out:i])); lo_out = float(np.min(view.low[i - self.n_out:i]))
        if self.side == 1 and c < lo_out:
            broker.close_position(reason="EXIT_10L"); self.side = 0; return
        if self.side == -1 and c > hi_out:
            broker.close_position(reason="EXIT_10H"); self.side = 0; return
        if self.side != 0:
            return
        sl = self.atr * self.stop_atr
        if c > hi_in and c > self.e:
            broker.buy(sl_points=sl, tp_points=sl * 50, reason="BRK_UP"); self.side = 1
        elif c < lo_in and c < self.e:
            broker.sell(sl_points=sl, tp_points=sl * 50, reason="BRK_DN"); self.side = -1
