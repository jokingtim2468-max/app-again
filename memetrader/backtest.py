"""Fast, cost-aware long-only backtester (numba). Built for tiny accounts:
fixed per-swap network fees matter at $20, price impact matters as capital grows."""
import numpy as np
from numba import njit

CHAIN_FIXED_FEE = {"solana": 0.02, "base": 0.05, "bsc": 0.10, "ethereum": 3.00}
PCT_FEE = 0.003          # DEX LP fee + aggregator spread
MIN_TRADE = 1.0          # don't open positions below $1

# genome layout: [w_0..w_{F-1}, threshold, stop, take, trail, max_hold, size_frac]
N_EXTRA = 6


@njit(cache=True)
def run(X, o, c, h, l, g, capital, fixed_fee, liq, pct_fee):
    F = X.shape[1]
    thr, stop, take, trail, max_hold, frac = g[F], g[F+1], g[F+2], g[F+3], g[F+4], g[F+5]
    cash = capital; qty = 0.0; entry = 0.0; peak = 0.0; held = 0
    eq_peak = capital; max_dd = 0.0; trades = 0; wins = 0
    n = len(c)
    for t in range(n - 1):
        if qty > 0:
            held += 1
            peak = max(peak, h[t])
            exit_px = 0.0
            if l[t] <= entry * (1 - stop):
                exit_px = entry * (1 - stop)            # stop hit intrabar (pessimistic: checked first)
            elif h[t] >= entry * (1 + take):
                exit_px = entry * (1 + take)
            elif c[t] <= peak * (1 - trail) or held >= max_hold:
                exit_px = o[t + 1]
            if exit_px > 0:
                val = qty * exit_px
                impact = min(0.5, 2 * val / liq)
                proceeds = val * (1 - pct_fee - impact) - fixed_fee
                if proceeds > qty * entry: wins += 1
                cash += max(proceeds, 0.0); qty = 0.0; trades += 1
        else:
            s = 0.0
            for k in range(F):
                s += g[k] * X[t, k]
            if s > thr:
                spend = cash * frac
                if spend >= MIN_TRADE and spend > 4 * fixed_fee:
                    impact = min(0.5, 2 * spend / liq)
                    px = o[t + 1] * (1 + impact)
                    qty = (spend * (1 - pct_fee) - fixed_fee) / px
                    cash -= spend; entry = px; peak = px; held = 0
        eq = cash + qty * c[t]
        eq_peak = max(eq_peak, eq)
        max_dd = max(max_dd, 1 - eq / eq_peak)
    final = cash + qty * c[n - 1] * (1 - pct_fee) - (fixed_fee if qty > 0 else 0.0)
    return final, max_dd, trades, wins


def evaluate(g, coins, capital, start=0.0, end=1.0):
    """coins: list of (X, df, meta). Returns per-coin (final, dd, trades, wins) over [start,end) fraction."""
    res = []
    for X, df, m in coins:
        n = len(df); a, b = int(n * start), int(n * end)
        o, c, h, l = (df[k].to_numpy(np.float64)[a:b] for k in ("open", "close", "high", "low"))
        res.append(run(X[a:b], o, c, h, l, g, capital,
                       CHAIN_FIXED_FEE.get(m["chain"], 0.5), max(m["liquidity_usd"], 1e4), PCT_FEE))
    return np.array(res)
