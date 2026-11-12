"""EURUSD swing-structure trader. Swing points = 5-bar fractals (confirmed 2 bars later).
Uptrend = higher swing high AND higher swing low; entry when price closes above the last swing high (mirror for shorts).
Stop beyond the opposite swing (+0.2 ATR, clamped 0.8-4 ATR); target 2R. Backtest result: no edge in 2026 (see RESULTS.md)."""
from datetime import datetime, timezone


class Strategy:
    def __init__(self, k=2, rr=2.0):
        self.k, self.rr = k, rr
        self.highs, self.lows = [], []
        self.atr = 0.001
        self.used_high = self.used_low = None

    def on_bar(self, view, broker):
        i = view.bar_index
        c = float(view.close[-1]); h = float(view.high[-1]); l = float(view.low[-1])
        if i < 2 * self.k + 2:
            return
        pc = float(view.close[-2])
        self.atr = (self.atr * 13 + max(h - l, abs(h - pc), abs(l - pc))) / 14
        k = self.k
        H = view.high[i - 2 * k: i + 1]; L = view.low[i - 2 * k: i + 1]
        ph, pl = float(H[k]), float(L[k])
        if ph == float(max(H)):
            self.highs.append(ph); self.highs = self.highs[-3:]
        if pl == float(min(L)):
            self.lows.append(pl); self.lows = self.lows[-3:]
        if broker.position is not None or len(self.highs) < 2 or len(self.lows) < 2:
            return
        dt = datetime.fromtimestamp(int(view.time[-1]), tz=timezone.utc)
        if dt.weekday() >= 5:
            return
        up = self.highs[-1] > self.highs[-2] and self.lows[-1] > self.lows[-2]
        dn = self.highs[-1] < self.highs[-2] and self.lows[-1] < self.lows[-2]
        a = self.atr
        if up and c > self.highs[-1] and self.used_high != self.highs[-1]:
            sl = min(max(c - self.lows[-1] + 0.2 * a, 0.8 * a), 4 * a)
            broker.buy(sl_points=sl, tp_points=sl * self.rr, reason="SWING_UP")
            self.used_high = self.highs[-1]
        elif dn and c < self.lows[-1] and self.used_low != self.lows[-1]:
            sl = min(max(self.highs[-1] - c + 0.2 * a, 0.8 * a), 4 * a)
            broker.sell(sl_points=sl, tp_points=sl * self.rr, reason="SWING_DN")
            self.used_low = self.lows[-1]
