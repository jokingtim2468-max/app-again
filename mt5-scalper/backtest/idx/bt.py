"""Small no-look-ahead backtester for index ETF bars (QQQ ~ NQ, SPY ~ ES).
Signals use only closed bars; entries fill at the NEXT bar's open; stop/target are checked intrabar
(stop first if both touched). Cost = round-trip fraction of price (spread + commission + slippage).
Sizing: risk RISK of current equity per trade (compounded). Usage: python3 bt.py"""
import csv, math, sys
from datetime import datetime

RISK = 0.01


def load(name):
    rows = list(csv.DictReader(open(name + '.csv')))
    return [(r['t'], float(r['o']), float(r['h']), float(r['l']), float(r['c'])) for r in rows]


def ema(xs, n):
    a, out, e = 2 / (n + 1), [], None
    for x in xs:
        e = x if e is None else e + a * (x - e); out.append(e)
    return out


def atr(b, n=14):
    out, a = [], None
    for i, (_, o, h, l, c) in enumerate(b):
        tr = h - l if i == 0 else max(h - l, abs(h - b[i-1][4]), abs(l - b[i-1][4]))
        a = tr if a is None else (a * (n - 1) + tr) / n; out.append(a)
    return out


def rsi(cl, n=2):
    out, ag, al = [50.0], 0.0, 0.0
    for i in range(1, len(cl)):
        d = cl[i] - cl[i-1]
        ag = (ag * (n-1) + max(d, 0)) / n; al = (al * (n-1) + max(-d, 0)) / n
        out.append(100.0 if al == 0 else 100 - 100 / (1 + ag / al))
    return out


def run(b, strat, cost):
    """strat(i, state) -> None or ('L'|'S', stop_dist, target_dist|None); exits via state['exit'](i)."""
    eq, peak, mdd = 1.0, 1.0, 0.0
    pos = None; pnl_r = []; gross_w = gross_l = 0.0
    sig = None
    for i in range(len(b)):
        t, o, h, l, c = b[i]
        if pos is None and sig is not None:
            side, sd, td = sig
            pos = {'side': side, 'entry': o, 'stop': o - sd if side == 'L' else o + sd,
                   'tgt': None if td is None else (o + td if side == 'L' else o - td), 'sd': sd, 'bar': i}
            sig = None
        if pos:
            exitp = None
            if pos['side'] == 'L':
                if l <= pos['stop']: exitp = min(o, pos['stop'])
                elif pos['tgt'] and h >= pos['tgt']: exitp = max(o, pos['tgt'])
            else:
                if h >= pos['stop']: exitp = max(o, pos['stop'])
                elif pos['tgt'] and l <= pos['tgt']: exitp = min(o, pos['tgt'])
            if exitp is None and strat.exit(i, pos):
                exitp = c
            if exitp is not None:
                move = (exitp - pos['entry']) if pos['side'] == 'L' else (pos['entry'] - exitp)
                r = (move - cost * pos['entry']) / pos['sd']
                pnl_r.append(r); eq *= (1 + RISK * r)
                if r > 0: gross_w += r
                else: gross_l -= r
                peak = max(peak, eq); mdd = max(mdd, 1 - eq / peak)
                pos = None
                continue
        if pos is None:
            sig = strat.entry(i)
    n = len(pnl_r)
    pf = gross_w / gross_l if gross_l else float('inf')
    wr = sum(1 for r in pnl_r if r > 0) / n * 100 if n else 0
    return dict(trades=n, win=round(wr, 1), pf=round(pf, 2), ret=round((eq - 1) * 100, 1), mdd=round(mdd * 100, 1),
                avgR=round(sum(pnl_r) / n, 3) if n else 0)


class Turtle:
    """Swing: 20-bar breakout with EMA200 trend filter, exit on 10-bar opposite break, 3xATR stop."""
    def __init__(self, b, long_only=False):
        self.b = b; self.cl = [x[4] for x in b]; self.e = ema(self.cl, 200); self.a = atr(b); self.lo = long_only
    def entry(self, i):
        if i < 210: return None
        c = self.cl[i]; hi = max(x[2] for x in self.b[i-20:i]); lo = min(x[3] for x in self.b[i-20:i])
        if c > hi and c > self.e[i]: return ('L', 3 * self.a[i], None)
        if not self.lo and c < lo and c < self.e[i]: return ('S', 3 * self.a[i], None)
    def exit(self, i, p):
        c = self.cl[i]
        if p['side'] == 'L': return c < min(x[3] for x in self.b[i-10:i])
        return c > max(x[2] for x in self.b[i-10:i])


class RSI2:
    """Swing pullback (Connors-style): long when RSI(2)<10 and above SMA200-ish EMA; exit when close > EMA5.
    Short mirror optional. Wide 3xATR disaster stop."""
    def __init__(self, b, long_only=True, intraday=False):
        self.b = b; self.cl = [x[4] for x in b]; self.e200 = ema(self.cl, 200); self.e5 = ema(self.cl, 5)
        self.r = rsi(self.cl, 2); self.a = atr(b); self.lo = long_only; self.intraday = intraday
    def entry(self, i):
        if i < 210: return None
        if self.intraday and self.b[i][0][11:16] >= '15:30': return None
        if self.r[i] < 10 and self.cl[i] > self.e200[i]: return ('L', 3 * self.a[i], None)
        if not self.lo and self.r[i] > 90 and self.cl[i] < self.e200[i]: return ('S', 3 * self.a[i], None)
    def exit(self, i, p):
        if self.intraday and self.b[i][0][11:16] >= '15:55': return True
        c = self.cl[i]
        return c > self.e5[i] if p['side'] == 'L' else c < self.e5[i]


class ORB:
    """Scalp: 30-min opening-range breakout on 5m bars in the direction of the daily swing (close vs EMA of 5m*?).
    Stop = other side of range, target 2R, flat by 15:55."""
    def __init__(self, b, with_swing=True):
        self.b = b; self.cl = [x[4] for x in b]; self.e = ema(self.cl, 78 * 20); self.ws = with_swing
        self.day = None; self.hi = self.lo = None; self.done = False
    def entry(self, i):
        t = self.b[i][0]; d, hm = t[:10], t[11:16]
        if d != self.day: self.day, self.hi, self.lo, self.done = d, None, None, False
        if hm < '10:00':
            self.hi = max(self.hi or -1e9, self.b[i][2]); self.lo = min(self.lo or 1e9, self.b[i][3]); return None
        if self.done or self.hi is None or hm >= '15:00' or i < 1600: return None
        c = self.cl[i]; rng = self.hi - self.lo
        if rng <= 0: return None
        if c > self.hi and (not self.ws or c > self.e[i]): self.done = True; return ('L', c - self.lo, 2 * (c - self.lo))
        if c < self.lo and (not self.ws or c < self.e[i]): self.done = True; return ('S', self.hi - c, 2 * (self.hi - c))
    def exit(self, i, p):
        return self.b[i][0][11:16] >= '15:55'


if __name__ == '__main__':
    tests = [
        ('Swing turtle L/S', Turtle, {}, ['qqq_1d', 'spy_1d', 'qqq_1h', 'spy_1h']),
        ('Swing turtle long-only', Turtle, {'long_only': True}, ['qqq_1d', 'spy_1d', 'qqq_1h', 'spy_1h']),
        ('Swing RSI2 pullback long-only', RSI2, {}, ['qqq_1d', 'spy_1d', 'qqq_1h', 'spy_1h']),
        ('Scalp RSI2 5m intraday long-only', RSI2, {'intraday': True}, ['qqq_5m', 'spy_5m']),
        ('Scalp ORB 5m with swing', ORB, {}, ['qqq_5m', 'spy_5m']),
        ('Scalp ORB 5m no filter', ORB, {'with_swing': False}, ['qqq_5m', 'spy_5m']),
    ]
    print(f"{'strategy':34} {'data':7} {'cost':>5} {'trades':>6} {'win%':>5} {'PF':>5} {'ret%@1%':>8} {'maxDD%':>7}")
    for name, cls, kw, sets in tests:
        for s in sets:
            b = load(s)
            for cost in (0.0, 0.0002):
                r = run(b, cls(b, **kw), cost)
                print(f"{name:34} {s:7} {cost*100:>4.2f}% {r['trades']:>6} {r['win']:>5} {r['pf']:>5} {r['ret']:>8} {r['mdd']:>7}")
