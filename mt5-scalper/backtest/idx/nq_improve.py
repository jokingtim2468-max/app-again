"""Nasdaq swing improvements, each with a reason, validated on SPY and on both halves of the data.
Base   : 1h turtle long-only (20-bar break, EMA200 filter, exit on a 10-bar low, 3xATR stop).
V1 regime  : only trade when the DAILY trend is up (1h close above its EMA 1400, about 200 trading days). Indices trend up in bull regimes and chop in bear ones.
V2 chandelier: exit with a trailing stop 3xATR below the highest close since entry, not a 10-bar low (lets trends run, cuts reversals).
V3 pullback  : in an up regime, buy RSI(2)<10 dips instead of breakouts (the idea that was significant on SPY daily), exit when close > EMA5.
V4 = V1 + V2."""
import sys, math
sys.path.insert(0, '.')
import bt
from bt import load, ema, atr, rsi

COST = 0.0002


class Base(bt.Turtle):
    def __init__(self, b, regime=False, chand=False):
        super().__init__(b, long_only=True); self.reg = ema(self.cl, 1400) if regime else None; self.ch = chand; self.hc = None
    def entry(self, i):
        if self.reg is not None and (i < 1400 or self.cl[i] < self.reg[i]): return None
        s = super().entry(i)
        if s: self.hc = None
        return s
    def exit(self, i, p):
        if not self.ch: return super().exit(i, p)
        self.hc = max(self.hc or p['entry'], self.cl[i])
        return self.cl[i] < self.hc - 3 * self.a[i]


class Pull:
    def __init__(self, b):
        self.b = b; self.cl = [x[4] for x in b]; self.reg = ema(self.cl, 1400); self.e5 = ema(self.cl, 5); self.r = rsi(self.cl, 2); self.a = atr(b)
    def entry(self, i):
        if i < 1400 or self.cl[i] < self.reg[i]: return None
        if self.r[i] < 10: return ('L', 3 * self.a[i], None)
    def exit(self, i, p): return self.cl[i] > self.e5[i]


def rlist(b, s):
    out = []; pos = None; sig = None
    for i, (t, o, h, l, c) in enumerate(b):
        if pos is None and sig:
            pos = {'side': 'L', 'entry': o, 'stop': o - sig[1], 'tgt': None, 'sd': sig[1]}; sig = None
        if pos:
            x = min(o, pos['stop']) if l <= pos['stop'] else (c if s.exit(i, pos) else None)
            if x is not None:
                out.append(((x - pos['entry']) - COST * pos['entry']) / pos['sd']); pos = None; continue
        if pos is None: sig = s.entry(i)
    return out


def stats(r):
    n = len(r)
    if n < 2: return f"n={n}"
    m = sum(r) / n; sd = (sum((x - m) ** 2 for x in r) / (n - 1)) ** .5
    w = sum(x for x in r if x > 0); l = -sum(x for x in r if x <= 0)
    eq = 1; pk = 1; dd = 0
    for x in r: eq *= 1 + .01 * x; pk = max(pk, eq); dd = max(dd, 1 - eq / pk)
    return f"n={n:3} PF={w/l if l else 99:5.2f} avgR={m:+.3f} t={m/(sd/n**.5):5.2f} ret={(eq-1)*100:6.1f}% DD={dd*100:4.1f}%"


if __name__ == '__main__':
    variants = [('Base turtle long-only', lambda b: Base(b)), ('V1 + daily regime', lambda b: Base(b, regime=True)),
                ('V2 chandelier exit', lambda b: Base(b, chand=True)), ('V3 RSI2 pullback + regime', lambda b: Pull(b)),
                ('V4 regime + chandelier', lambda b: Base(b, regime=True, chand=True))]
    for d in ('qqq_1h', 'spy_1h'):
        b = load(d); half = len(b) // 2
        print(f"\n== {d}  ({b[0][0][:10]} -> {b[-1][0][:10]}; halves split at {b[half][0][:10]})")
        for name, mk in variants:
            full = rlist(b, mk(b))
            h1 = rlist(b[:half], mk(b[:half])); h2 = rlist(b, mk(b))  # second half: run on full, keep trades after split
            # second-half trades: rerun counting only entries after split
            s = mk(b); r2 = []; pos = None; sig = None
            for i, (t, o, h, l, c) in enumerate(b):
                if pos is None and sig:
                    pos = {'side': 'L', 'entry': o, 'stop': o - sig[1], 'tgt': None, 'sd': sig[1], 'i': i}; sig = None
                if pos:
                    x = min(o, pos['stop']) if l <= pos['stop'] else (c if s.exit(i, pos) else None)
                    if x is not None:
                        if pos['i'] >= half: r2.append(((x - pos['entry']) - COST * pos['entry']) / pos['sd'])
                        pos = None; continue
                if pos is None: sig = s.entry(i)
            print(f"  {name:26} FULL {stats(full)}\n  {'':26} 1st  {stats(h1)}\n  {'':26} 2nd  {stats(r2)}")
