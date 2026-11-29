"""NY open 15-minute range breakout with momentum confirmation (no look-ahead).
Range       : high/low of the first three 5m candles (09:30-09:45 ET).
Break       : a 5m candle CLOSES beyond the range by at least THRESH (fraction of price; 0.45% ~ 100 NQ points).
Confirmation: the NEXT 5m candle closes further in the same direction (momentum continues).
Entry       : open of the candle after the confirmation, in the break direction. One trade a day, no entries after 12:00.
Stop        : variant 'range' = other side of the 15m range; 'mid' = range midpoint.
Exit        : target 2R, or flat at 15:55. Risk 1% of equity per trade, cost 0.02% round trip."""
import sys
sys.path.insert(0, '.')
from bt import load

COST = 0.0002


def run(b, thresh, stop_mode='mid', rr=2.0, eod_only=False):
    rs, eq, peak, mdd = [], 1.0, 1.0, 0.0
    day = None; pos = None; pend = None
    for i, (t, o, h, l, c) in enumerate(b):
        d, hm = t[:10], t[11:16]
        if d != day:
            day, hi, lo, brk, done = d, -1e18, 1e18, None, False
        if pend is not None and pos is None:
            side, stop = pend; pend = None
            sd = abs(o - stop)
            if sd > 0 and ((side == 'L' and stop < o) or (side == 'S' and stop > o)):
                pos = {'s': side, 'e': o, 'stop': stop, 'sd': sd, 'tgt': None if eod_only else (o + rr * sd if side == 'L' else o - rr * sd)}
        if pos:
            x = None
            if pos['s'] == 'L':
                if l <= pos['stop']: x = min(o, pos['stop'])
                elif pos['tgt'] and h >= pos['tgt']: x = max(o, pos['tgt'])
            else:
                if h >= pos['stop']: x = max(o, pos['stop'])
                elif pos['tgt'] and l <= pos['tgt']: x = min(o, pos['tgt'])
            if x is None and hm >= '15:55': x = c
            if x is not None:
                mv = (x - pos['e']) if pos['s'] == 'L' else (pos['e'] - x)
                r = (mv - COST * pos['e']) / pos['sd']; rs.append(r); eq *= 1 + 0.01 * r
                peak = max(peak, eq); mdd = max(mdd, 1 - eq / peak); pos = None
            continue
        if hm < '09:45':
            hi, lo = max(hi, h), min(lo, l); continue
        if done or hm >= '12:00' or hi < -1e17: continue
        mid = (hi + lo) / 2
        if brk is None:
            if c > hi * (1 + thresh): brk = ('L', c)
            elif c < lo * (1 - thresh): brk = ('S', c)
            continue
        side, bc = brk
        if (side == 'L' and c > bc) or (side == 'S' and c < bc):
            stop = (lo if side == 'L' else hi) if stop_mode == 'range' else mid
            pend = (side, stop); done = True
        else:
            brk = None  # momentum failed; wait for a fresh break
    k = len(rs)
    if not k: return None
    w = sum(r for r in rs if r > 0); ls = -sum(r for r in rs if r <= 0); m = sum(rs) / k
    sd = (sum((r - m) ** 2 for r in rs) / (k - 1)) ** .5 if k > 1 else 0
    return dict(trades=k, win=round(sum(r > 0 for r in rs) / k * 100, 1), pf=round(w / ls, 2) if ls else 99,
                avgR=m, t=m / (sd / k ** .5) if sd else 0, ret=(eq - 1) * 100, mdd=mdd * 100)


if __name__ == '__main__':
    print(f"{'data':7} {'break size':>10} {'stop':5} {'exit':6} trades  win%    PF   avgR  t-stat  ret%@1%  maxDD%")
    for s in ('qqq_5m', 'spy_5m'):
        b = load(s)
        for th in (0.0, 0.001, 0.0025, 0.0045):
            for sm in ('mid', 'range'):
                for eod in (False, True):
                    r = run(b, th, sm, eod_only=eod)
                    lab = f"{th*100:.2f}%"
                    if not r: print(f"{s:7} {lab:>10} {sm:5} {'EOD' if eod else '2R':6} 0 trades"); continue
                    print(f"{s:7} {lab:>10} {sm:5} {'EOD' if eod else '2R':6} {r['trades']:6} {r['win']:5} {r['pf']:5} {r['avgR']:+.3f} {r['t']:6.2f} {r['ret']:8.1f} {r['mdd']:7.1f}")
