"""One-day-hold baselines (pre-registered, written before looking at results). Each trade: buy at an open, sell at the next open.
  ALL-DAYS : hold every day (open-to-open buy-and-hold, minus a cost every day) - the cost of trading daily.
  DIP-1D   : after a down close while above the 200-day average, hold the next day (short-term mean reversion in an uptrend).
  RSI2-1D  : RSI(2) < 10 and above the 200-day average, hold one day.
  UP-1D    : after an up close while above the 200-day average, hold the next day (short-term momentum)."""
from bt_daily import UNIVERSE, load, evaluate, sma, rsi, PERIODS


def one_day(cond):
    def f(b):
        cl = [x["c"] for x in b]; s = sma(cl, 200); r = rsi(cl)
        return [(i + 1, i + 2) for i in range(200, len(b) - 2) if cond(i, cl, s, r)]
    return f


STRATS = {"ALL-DAYS": one_day(lambda i, c, s, r: True),
          "DIP-1D": one_day(lambda i, c, s, r: c[i] < c[i - 1] and c[i] > s[i]),
          "RSI2-1D": one_day(lambda i, c, s, r: r[i] is not None and r[i] < 10 and c[i] > s[i]),
          "UP-1D": one_day(lambda i, c, s, r: c[i] > c[i - 1] and c[i] > s[i])}

if __name__ == "__main__":
    for name, f in STRATS.items():
        for p, (d0, d1) in PERIODS.items():
            res = [evaluate(load(s), f(load(s)), d0, d1) for s in UNIVERSE]; res = [r for r in res if r]
            n = len(res); a = lambda k: sum(r[k] for r in res) / n
            beat = sum(r["sharpe"] > r["bh_sharpe"] for r in res)
            print(f"{name:9} {p:9} CAGR {a('cagr'):6.1f}% MDD {a('mdd'):5.1f}% Sharpe {a('sharpe'):5.2f} trades {a('trades'):5.0f} | "
                  f"B&H CAGR {a('bh_cagr'):5.1f}% MDD {a('bh_mdd'):5.1f}% Sharpe {a('bh_sharpe'):.2f} | beat B&H Sharpe {beat}/{n}")
