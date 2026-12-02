"""New York breakout rules that follow the daily projected swing.

1. Daily bias (projected swing direction), from completed daily bars:
   - LONG if yesterday closed above its midpoint AND above the N-day SMA of closes.
   - SHORT if yesterday closed below its midpoint AND below the SMA.
   - otherwise no trade that day.
2. Projected swing: today's open +/- ATR(N) of daily bars (the expected daily range).
3. NY range: high/low of bars from range_start (08:00 ET) up to the NY open (09:30 ET).
4. Entry: between 09:30 and entry_end (11:30 ET), the first bar that CLOSES beyond the
   range in the bias direction. Only with the bias -- counter-bias breaks are ignored.
5. Stop: opposite side of the NY range. Target: projected swing level.
   Skip if reward:risk < min_rr. Position is a swing trade: held overnight until
   stop/target or max_hold_days, stop moves to breakeven once price reaches +1R.
"""
from dataclasses import dataclass
from datetime import time


@dataclass
class StrategyConfig:
    range_start: time = time(8, 0)
    ny_open: time = time(9, 30)
    entry_end: time = time(11, 30)
    lookback: int = 14
    min_rr: float = 1.5
    max_hold_days: int = 5
    breakeven_at_r: float = 1.0


def atr(daily, n):
    if len(daily) < n + 1:
        return None
    trs = [max(d.high - d.low, abs(d.high - p.close), abs(d.low - p.close))
           for p, d in zip(daily[-n - 1:-1], daily[-n:])]
    return sum(trs) / n


def daily_bias(daily, n):
    """daily = completed days before today. Returns 'long', 'short' or None."""
    if len(daily) < n:
        return None
    y = daily[-1]
    sma = sum(d.close for d in daily[-n:]) / n
    mid = (y.high + y.low) / 2
    if y.close > mid and y.close > sma:
        return "long"
    if y.close < mid and y.close < sma:
        return "short"
    return None


@dataclass
class Signal:
    side: str
    time: object
    entry: float
    stop: float
    target: float


def find_signal(day_bars, daily_history, cfg: StrategyConfig):
    bias = daily_bias(daily_history, cfg.lookback)
    a = atr(daily_history, cfg.lookback)
    if bias is None or a is None:
        return None
    rng = [b for b in day_bars if cfg.range_start <= b.time.time() < cfg.ny_open]
    if not rng:
        return None
    hi, lo = max(b.high for b in rng), min(b.low for b in rng)
    day_open = day_bars[0].open
    for b in day_bars:
        t = b.time.time()
        if t < cfg.ny_open or t >= cfg.entry_end:
            continue
        if bias == "long" and b.close > hi:
            entry, stop, target = b.close, lo, day_open + a
        elif bias == "short" and b.close < lo:
            entry, stop, target = b.close, hi, day_open - a
        else:
            continue
        risk, reward = abs(entry - stop), (target - entry) * (1 if bias == "long" else -1)
        if risk <= 0 or reward / risk < cfg.min_rr:
            return None  # swing already used up -- no trade today
        return Signal(bias, b.time, entry, stop, target)
    return None
