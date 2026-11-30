"""haiku_1d_v3: one-day continuation buy after an up close, inside an uptrend.

Rules (daily bars):
  - At bar i's close: if close > SMA200 (uptrend) and close > previous close (an up day), buy at bar i+1's open.
  - Exit at bar i+2's open: every trade holds exactly one trading day (exit = entry + 1).
  - One position at a time, long only, fully invested while in a trade.

Market reason: short-term momentum. Strength in an established uptrend can persist for a
session as buyers keep chasing it and as slow-moving money adds to the position, so the next
open-to-open day may be better than average. This is the direct opposite of v1's reversal
trigger, tested on the same trend filter, to see which direction has an edge net of costs.
"""
from bt_daily import sma


def trades(bars):
    cl = [x["c"] for x in bars]
    s200 = sma(cl, 200)
    n = len(bars)
    out = []
    for i in range(201, n - 2):
        if s200[i] is not None and cl[i] > s200[i] and cl[i] > cl[i - 1]:
            out.append((i + 1, i + 2))
    return out
