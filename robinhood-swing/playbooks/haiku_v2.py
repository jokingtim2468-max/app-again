"""haiku_v2: v1 trend filter with a hysteresis band on the exit.

Rules:
  - Entry: at bar i's close, if the close is above SMA200 and we are flat, buy at bar i+1's open.
  - Exit: while long, sell only when the close falls below 0.97 x SMA200 (a 3% band under the average).
    Sell at the next bar's open.
  - Between SMA200 and the band (0.97 x SMA200) we stay in the position. One position at a time,
    fully invested when long, long only.
  - Parameters fixed in advance: 200-day SMA and a 3% band. The band is a single change from v1.

Market reason: a close just under a long moving average is often noise inside a trend, and
selling on it then re-buying a few days later costs round-trip fees and misses the bounce.
The band cuts that churn and keeps exposure higher, which should help Sharpe on trending assets.
The cost is that a real breakdown is confirmed a little later, so max drawdown may rise a bit.
"""
from bt_daily import sma


def trades(bars):
    cl = [x["c"] for x in bars]
    s200 = sma(cl, 200)
    out = []
    n = len(bars)
    i = 200
    while i < n - 1:
        if s200[i] is not None and cl[i] > s200[i]:
            entry = i + 1
            j = i + 1
            while j < n - 1 and s200[j] is not None and cl[j] >= 0.97 * s200[j]:
                j += 1
            exit_idx = min(j + 1, n - 1)
            if exit_idx > entry:
                out.append((entry, exit_idx))
            i = j + 1
        else:
            i += 1
    return out
