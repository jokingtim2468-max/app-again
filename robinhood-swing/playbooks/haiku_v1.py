"""haiku_v1: long-only trend filter on the close vs its 200-day simple moving average.

Rules:
  - Decide at the close of bar i. If the close is above SMA200 and we are flat, buy at bar i+1's open.
  - While long, hold until the close is below SMA200. Sell at the next bar's open.
  - One position at a time, fully invested when long, no leverage, no shorting.
  - Parameters are fixed in advance (200-day SMA, no bands, no tuning).

Market reason: equity indices and large-cap stocks trend, and deep drawdowns tend to happen
while the price sits below its long-run average. Staying invested in uptrends and stepping aside
in downtrends should keep most of the return while cutting volatility and max drawdown.
Expected exposure is high (roughly 65-80%), so flat-day Sharpe penalties stay small.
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
            # Enter at the next open; hold while the close stays above SMA200.
            entry = i + 1
            j = i + 1
            while j < n - 1 and s200[j] is not None and cl[j] > s200[j]:
                j += 1
            # Signal exit at bar j (close below SMA200); fill at bar j+1's open.
            exit_idx = min(j + 1, n - 1)
            if exit_idx > entry:
                out.append((entry, exit_idx))
            i = j + 1
        else:
            i += 1
    return out
