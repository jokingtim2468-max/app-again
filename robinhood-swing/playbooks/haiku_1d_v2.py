"""haiku_1d_v2: one-day dip buy below the 5-day average, inside an uptrend.

Rules (daily bars):
  - At bar i's close: if close > SMA200 (uptrend) and close < SMA5 (short-term dip), buy at bar i+1's open.
  - Exit at bar i+2's open: every trade holds exactly one trading day (exit = entry + 1).
  - One position at a time, long only, fully invested while in a trade.

Market reason: short-term mean reversion. Prices that sit below their 5-day average inside a
long-term uptrend tend to bounce back over the next session, because forced sellers and
noise-driven selling are often absorbed. The single change from v1 is the trigger: a dip below
the 5-day average instead of one down close.
"""
from bt_daily import sma


def trades(bars):
    cl = [x["c"] for x in bars]
    s200 = sma(cl, 200)
    s5 = sma(cl, 5)
    n = len(bars)
    out = []
    for i in range(201, n - 2):
        if s200[i] is not None and s5[i] is not None and cl[i] > s200[i] and cl[i] < s5[i]:
            out.append((i + 1, i + 2))
    return out
