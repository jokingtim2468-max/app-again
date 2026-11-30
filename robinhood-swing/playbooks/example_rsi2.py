"""Example playbook (the RSI2 baseline) - shows the required format."""
from bt_daily import sma, rsi


def trades(bars):
    cl = [x["c"] for x in bars]; s200 = sma(cl, 200); s5 = sma(cl, 5); r = rsi(cl); out = []; i = 200
    while i < len(bars) - 1:
        if r[i] is not None and r[i] < 10 and cl[i] > s200[i]:
            j = i + 1
            while j < len(bars) - 1 and not (cl[j] > s5[j]): j += 1
            out.append((i + 1, min(j + 1, len(bars) - 1))); i = j + 1
        else:
            i += 1
    return out
