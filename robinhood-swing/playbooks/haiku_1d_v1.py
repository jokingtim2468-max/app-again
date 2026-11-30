"""haiku_1d_v1: one-day pullback buy in an uptrend.

Rules (daily bars):
  - At bar i's close: if close > SMA200 (uptrend) and close < previous close (a down day), buy at bar i+1's open.
  - Exit at bar i+2's open: every trade holds exactly one trading day (exit = entry + 1).
  - One position at a time, long only, fully invested while in a trade.

Market reason: short-term reversal. In an established uptrend, a single down day is often
an overreaction that partly reverses the next session, so the next open-to-open day tends to
be better than average. The trend filter keeps us away from falling markets where dips keep falling.
"""
from bt_daily import sma


def trades(bars):
    cl = [x["c"] for x in bars]
    s200 = sma(cl, 200)
    n = len(bars)
    out = []
    for i in range(201, n - 2):
        if s200[i] is not None and cl[i] > s200[i] and cl[i] < cl[i - 1]:
            out.append((i + 1, i + 2))
    return out
