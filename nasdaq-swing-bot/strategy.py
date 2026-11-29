"""Nasdaq swing strategy (pure logic, no I/O) - identical rules to the backtest in
mt5-scalper/backtest/idx/nq_improve.py, variant V2:
  Entry : a 1h bar (09:30-anchored regular-hours bars) CLOSES above the highest high of the prior 20 bars
          AND above EMA(200) of closes. Long only. Needs >= 210 bars of history.
  Stop  : hard stop = entry price - 3 x ATR(14) at the signal bar.
  Exit  : chandelier - at a bar close, exit if close < (highest close since entry) - 3 x ATR(14).
  Size  : risk RISK_PCT of equity: shares = equity * risk / stop distance (fractional), capped at cash.
"""
from dataclasses import dataclass, field, asdict

LOOKBACK = 20
EMA_N = 200
ATR_N = 14
STOP_ATR = 3.0
MIN_BARS = 210


@dataclass
class Bar:
    t: str
    o: float
    h: float
    l: float
    c: float


@dataclass
class PositionState:
    in_position: bool = False
    entry: float = 0.0
    stop: float = 0.0
    highest_close: float = 0.0
    qty: float = 0.0
    entry_time: str = ""

    def to_dict(self): return asdict(self)


def ema_series(xs, n):
    a, out, e = 2 / (n + 1), [], None
    for x in xs:
        e = x if e is None else e + a * (x - e)
        out.append(e)
    return out


def atr_series(bars, n=ATR_N):
    out, a = [], None
    for i, b in enumerate(bars):
        tr = b.h - b.l if i == 0 else max(b.h - b.l, abs(b.h - bars[i - 1].c), abs(b.l - bars[i - 1].c))
        a = tr if a is None else (a * (n - 1) + tr) / n
        out.append(a)
    return out


@dataclass
class Signal:
    action: str            # 'BUY', 'SELL', 'HOLD', 'WAIT'
    reason: str
    stop: float = 0.0
    atr: float = 0.0
    info: dict = field(default_factory=dict)


def evaluate(bars, pos: PositionState) -> Signal:
    """Call once after each CLOSED 1h bar. bars = full closed-bar history, oldest first."""
    if len(bars) < MIN_BARS:
        return Signal('WAIT', f'need {MIN_BARS} bars, have {len(bars)}')
    i = len(bars) - 1
    closes = [b.c for b in bars]
    ema = ema_series(closes, EMA_N)[i]
    atr = atr_series(bars)[i]
    c = closes[i]
    info = {'close': c, 'ema200': round(ema, 4), 'atr': round(atr, 4)}
    if pos.in_position:
        hc = max(pos.highest_close or pos.entry, c)
        trail = hc - STOP_ATR * atr
        info.update(highest_close=hc, chandelier=round(trail, 4))
        if c < trail:
            return Signal('SELL', f'chandelier exit: close {c:.2f} < {trail:.2f}', atr=atr, info=info)
        return Signal('HOLD', 'in trend', atr=atr, info=info)
    hi = max(b.h for b in bars[i - LOOKBACK:i])
    info['high20'] = hi
    if c > hi and c > ema:
        return Signal('BUY', f'breakout: close {c:.2f} > 20-bar high {hi:.2f} and EMA200 {ema:.2f}',
                      stop=STOP_ATR * atr, atr=atr, info=info)
    return Signal('HOLD', 'no setup', atr=atr, info=info)


def position_size(equity, cash, price, stop_dist, risk_pct):
    """Fractional shares risking risk_pct of equity; never more than available cash (no margin)."""
    if stop_dist <= 0 or price <= 0:
        return 0.0
    qty = equity * risk_pct / stop_dist
    qty = min(qty, cash * 0.98 / price)
    return round(max(qty, 0.0), 4)


def hourly_from_30m(bars30):
    """Build 09:30-anchored regular-hours 1h bars (09:30, 10:30 ... 15:30 half bar) from 30-minute bars,
    matching the backtest data. bars30: list of Bar with t = 'YYYY-MM-DD HH:MM' in US/Eastern."""
    out, cur = [], None
    for b in bars30:
        hm = b.t[11:16]
        if not ('09:30' <= hm < '16:00'):
            continue
        h, m = int(hm[:2]), int(hm[3:])
        mins = (h * 60 + m) - (9 * 60 + 30)
        slot_start = 9 * 60 + 30 + (mins // 60) * 60
        key = f"{b.t[:10]} {slot_start // 60:02d}:{slot_start % 60:02d}"
        if cur is None or cur.t != key:
            if cur: out.append(cur)
            cur = Bar(key, b.o, b.h, b.l, b.c)
        else:
            cur.h, cur.l, cur.c = max(cur.h, b.h), min(cur.l, b.l), b.c
    if cur: out.append(cur)
    return out
