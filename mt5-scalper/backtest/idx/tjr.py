"""Mechanical TJR / SMC liquidity-sweep model, no look-ahead.
Liquidity  : prior session high/low (PDH/PDL) and the day's opening-range (first 30 min) high/low.
Sweep      : a bar wicks beyond a level and CLOSES back inside it (stop hunt).
BOS        : within 12 bars, a close breaks the last swing point (extreme of the 6 bars before the sweep) the other way.
Entry      : the fair value gap left by the impulse (3-bar gap). Limit order at its midpoint, valid 12 bars.
Stop       : beyond the sweep wick (+0.02% buffer). Target: 2R. Flat by 15:55 (intraday). One trade per day.
Bias option: only trade in the direction of the daily trend (close vs EMA of ~20 days on that timeframe).
Costs      : round-trip fraction of price. Risk 1% of equity per trade, compounded."""
import sys
sys.path.insert(0, '.')
from bt import load, ema

COST = 0.0002


def day_of(t): return t[:10]


def run(b, bars_per_day, bias=False, levels=('pd', 'or'), rr=2.0):
    n = len(b); e = ema([x[4] for x in b], bars_per_day * 20)
    # per-day highs/lows
    days = {}
    for t, o, h, l, c in b:
        d = day_of(t); hi, lo = days.get(d, (-1e18, 1e18)); days[d] = (max(hi, h), min(lo, l))
    dl = sorted(days); prev = {dl[k]: days[dl[k-1]] for k in range(1, len(dl))}
    eq, peak, mdd, rs = 1.0, 1.0, 0.0, []
    state = None; pos = None; traded = None
    orh = orl = None; cur = None
    for i in range(n):
        t, o, h, l, c = b[i]; d = day_of(t); hm = t[11:16]
        if d != cur:
            cur = d; orh, orl = -1e18, 1e18; state = None
            if pos:  # safety: close at prior close (intraday model)
                pass
        intraday = bars_per_day > 1
        # --- manage open position
        if pos:
            x = None
            if pos['s'] == 'L':
                if l <= pos['stop']: x = min(o, pos['stop'])
                elif h >= pos['tgt']: x = max(o, pos['tgt'])
            else:
                if h >= pos['stop']: x = max(o, pos['stop'])
                elif l <= pos['tgt']: x = min(o, pos['tgt'])
            if x is None and intraday and hm >= '15:55': x = c
            if x is not None:
                mv = (x - pos['e']) if pos['s'] == 'L' else (pos['e'] - x)
                r = (mv - COST * pos['e']) / pos['sd']; rs.append(r); eq *= 1 + 0.01 * r
                peak = max(peak, eq); mdd = max(mdd, 1 - eq / peak); pos = None
            continue
        # opening range (first 30 min)
        if intraday and hm < '10:00':
            orh, orl = max(orh, h), min(orl, l)
        if d not in prev or traded == d or (intraday and hm >= '15:00'):
            continue
        lv_hi, lv_lo = [], []
        if 'pd' in levels: lv_hi.append(prev[d][0]); lv_lo.append(prev[d][1])
        if 'or' in levels and intraday and hm >= '10:00' and orh > -1e17: lv_hi.append(orh); lv_lo.append(orl)
        # --- pending FVG limit order
        if state and state['stage'] == 'fvg':
            if i - state['bar'] > 12: state = None
            elif (state['s'] == 'S' and h >= state['mid']) or (state['s'] == 'L' and l <= state['mid']):
                ep = state['mid'] if not (state['s'] == 'S' and o > state['mid']) and not (state['s'] == 'L' and o < state['mid']) else o
                sd = abs(state['stop'] - ep)
                if sd > 0:
                    pos = {'s': state['s'], 'e': ep, 'stop': state['stop'], 'sd': sd,
                           'tgt': ep - rr * sd if state['s'] == 'S' else ep + rr * sd}
                    traded = d
                state = None
                continue
        # --- waiting for BOS after sweep
        if state and state['stage'] == 'sweep':
            if i - state['bar'] > 12: state = None
            elif state['s'] == 'S' and c < state['swing']:
                # bearish FVG inside impulse: bar k-2 low > bar k high, search last 3 bars
                for k in range(i, max(state['bar'], i - 3), -1):
                    if b[k-2][3] > b[k][2]:
                        state = {'stage': 'fvg', 's': 'S', 'mid': (b[k-2][3] + b[k][2]) / 2,
                                 'stop': state['ext'] * 1.0002, 'bar': i}; break
                else: state = None
            elif state['s'] == 'L' and c > state['swing']:
                for k in range(i, max(state['bar'], i - 3), -1):
                    if b[k-2][2] < b[k][3]:
                        state = {'stage': 'fvg', 's': 'L', 'mid': (b[k-2][2] + b[k][3]) / 2,
                                 'stop': state['ext'] * 0.9998, 'bar': i}; break
                else: state = None
            if state and state['stage'] == 'sweep':
                if state['s'] == 'S': state['ext'] = max(state['ext'], h)
                else: state['ext'] = min(state['ext'], l)
            continue
        # --- detect sweep
        if i < 7: continue
        up = c > e[i]
        for L in lv_hi:
            if h > L and c < L and (not bias or not up):
                state = {'stage': 'sweep', 's': 'S', 'ext': h, 'swing': min(x[3] for x in b[i-6:i]), 'bar': i}; break
        if state: continue
        for L in lv_lo:
            if l < L and c > L and (not bias or up):
                state = {'stage': 'sweep', 's': 'L', 'ext': l, 'swing': max(x[2] for x in b[i-6:i]), 'bar': i}; break
    k = len(rs)
    if not k: return dict(trades=0)
    w = sum(r for r in rs if r > 0); ls = -sum(r for r in rs if r <= 0); m = sum(rs) / k
    sd = (sum((r - m) ** 2 for r in rs) / (k - 1)) ** .5 if k > 1 else 0
    return dict(trades=k, win=round(sum(r > 0 for r in rs) / k * 100, 1), pf=round(w / ls, 2) if ls else 99,
                avgR=round(m, 3), t=round(m / (sd / k ** .5), 2) if sd else 0, ret=round((eq - 1) * 100, 1), mdd=round(mdd * 100, 1))


if __name__ == '__main__':
    print(f"{'data':7} {'variant':28} trades win%   PF   avgR  t-stat ret%@1% maxDD%")
    for s, bpd in [('qqq_5m', 78), ('spy_5m', 78), ('qqq_1h', 7), ('spy_1h', 7)]:
        b = load(s)
        for name, kw in [('PDH/PDL + opening range', {}), ('  + daily-trend bias', {'bias': True}),
                         ('PDH/PDL only', {'levels': ('pd',)}), ('PDH/PDL only + bias', {'levels': ('pd',), 'bias': True})]:
            r = run(b, bpd, **kw)
            if not r['trades']: print(f"{s:7} {name:28} 0 trades"); continue
            print(f"{s:7} {name:28} {r['trades']:6} {r['win']:5} {r['pf']:5} {r['avgR']:+.3f} {r['t']:6} {r['ret']:7} {r['mdd']:6}")
