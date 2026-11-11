"""Swing strategy: coins worth holding for hours to days.

One set of rules, used unchanged by the live scanner and by the backtest, so a backtest result is
a result for the bot you actually run. Everything works on 15-minute candles and only looks at the
past: a decision at candle i uses candles 0..i, and the trade fills at candle i+1's open.

Entry (all must hold):
- the coin has at least 6 hours of trading history,
- market cap between $250k and $50M,
- trend: price above its 8-hour average, and that average rising over the last 2 hours,
- breakout: the close is within 10% of the highest close of the last 24 hours,
- demand: the last 4 hours traded at least 1.5x the volume of the 4 hours before,
- not late: up no more than 150% in the last 4 hours,
- not dead: no more than 50% below its all-time high.

Exit plan (built to let a runner run):
- sell 50% at 2x and 25% at 4x; after the first sale the stop moves to break-even,
- the rest rides a trailing stop 30% below the highest close, armed once up 40%,
- stop-loss -30%; out after 7 days whatever happens.
"""
from __future__ import annotations

from dataclasses import dataclass, field

CANDLE_S = 900          # 15 minutes
H = 4                   # candles per hour


@dataclass
class SwingRules:
    min_age_h: float = 6
    min_mcap: float = 250_000
    max_mcap: float = 50_000_000
    ema_h: float = 8
    breakout_window_h: float = 24
    breakout_within_pct: float = 10
    vol_ratio: float = 1.5
    min_daily_volume_pct_of_mcap: float = 2.0  # fake-token filter, see Config; 0 = off
    max_4h_gain_pct: float = 150
    max_drawdown_from_ath_pct: float = 50
    # exits
    trims: list = field(default_factory=lambda: [(100.0, 0.5), (300.0, 0.25)])
    stop_pct: float = -30
    trail_arm_pct: float = 40
    trail_drop_pct: float = 30
    max_hold_h: float = 168
    reentry_wait_h: float = 12


def ema(values: list[float], span: int) -> list[float]:
    k, out = 2 / (span + 1), []
    for v in values:
        out.append(v if not out else out[-1] + k * (v - out[-1]))
    return out


def entry_signal(candles: list[list[float]], i: int, supply: float, r: SwingRules,
                 cache: dict | None = None) -> tuple[bool, str]:
    """Should the bot buy at the close of candle i? candles: [t, open, high, low, close, volume_usd],
    oldest first. supply converts price to market cap. Returns (yes, reason or why not)."""
    if i < r.min_age_h * H:
        return False, "too young"
    close = candles[i][4]
    mcap = close * supply
    if not r.min_mcap <= mcap <= r.max_mcap:
        return False, f"market cap ${mcap:,.0f} out of range"
    v24 = sum(c[5] for c in candles[max(0, i - 24 * H + 1): i + 1])
    if i >= 24 * H and r.min_daily_volume_pct_of_mcap > 0 and v24 < mcap * r.min_daily_volume_pct_of_mcap / 100:
        return False, f"fake-looking: ${v24:,.0f} daily volume on ${mcap:,.0f} market cap"
    closes = [c[4] for c in candles[: i + 1]]
    span = int(r.ema_h * H)
    if cache is not None:  # backtests walk forward one candle at a time: extend instead of recompute
        e = cache.setdefault("ema", [])
        k = 2 / (span + 1)
        while len(e) <= i:
            v = candles[len(e)][4]
            e.append(v if not e else e[-1] + k * (v - e[-1]))
    else:
        e = ema(closes, span)
    if not (close > e[i] and e[i] > e[i - 2 * H]):
        return False, "no uptrend"
    win = int(r.breakout_window_h * H)
    top = max(closes[max(0, i - win + 1): i + 1])
    if close < top * (1 - r.breakout_within_pct / 100):
        return False, "not near its 24h high"
    v_now = sum(c[5] for c in candles[i - 4 * H + 1: i + 1])
    v_before = sum(c[5] for c in candles[max(0, i - 8 * H + 1): i - 4 * H + 1])
    if v_before <= 0 or v_now < r.vol_ratio * v_before:
        return False, "volume not rising"
    gain4 = (close / candles[i - 4 * H][4] - 1) * 100
    if gain4 > r.max_4h_gain_pct:
        return False, f"already up {gain4:.0f}% in 4h"
    ath = max(closes)
    if close < ath * (1 - r.max_drawdown_from_ath_pct / 100):
        return False, "too far below its high"
    return True, (f"breakout near 24h high, 4h volume {v_now / v_before:.1f}x the 4h before, "
                  f"+{gain4:.0f}% in 4h, MC ${mcap:,.0f}")


@dataclass
class Position:
    entry: float
    opened: int            # candle index
    cost_usd: float
    qty: float
    left: float = 1.0      # share of the original position still held
    trims: int = 0
    high: float = 0.0
    proceeds: float = 0.0


def step_exit(pos: Position, candle: list[float], i: int, r: SwingRules) -> list[tuple[float, float, str]]:
    """Exits on this candle: [(share of original to sell, price, reason)]. Uses the candle's high and
    low; when a stop and a target could both have hit inside one candle, the stop is assumed first
    (the pessimistic order)."""
    _, o, hi, lo, c, _ = candle
    out = []
    stop = pos.entry if pos.trims else pos.entry * (1 + r.stop_pct / 100)  # break-even after a trim
    trail_on = pos.high >= pos.entry * (1 + r.trail_arm_pct / 100)
    trail = pos.high * (1 - r.trail_drop_pct / 100) if trail_on else 0
    floor = max(stop, trail)
    if lo <= floor:
        price = min(o, floor)  # a gap down fills at the open, not at the stop
        out.append((pos.left, price, "trailing stop" if trail_on and trail >= stop else
                    ("break-even stop" if pos.trims else "stop-loss")))
        return out
    left = pos.left
    for n, (gain, share) in enumerate(r.trims):
        if n < pos.trims:
            continue
        target = pos.entry * (1 + gain / 100)
        if hi >= target and left > 1e-9:
            take = min(share, left)
            out.append((take, max(o, target), f"trim {share * 100:.0f}% at +{gain:.0f}%"))
            left -= take
    if left > 1e-9 and i - pos.opened >= r.max_hold_h * H:
        out.append((left, c, "max hold reached"))
    return out
