"""Bar loading. CSV columns: time,open,high,low,close  (time = ISO, New York local time)."""
import csv
from dataclasses import dataclass
from datetime import datetime


@dataclass
class Bar:
    time: datetime
    open: float
    high: float
    low: float
    close: float


def load_csv(path):
    bars = []
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            bars.append(Bar(datetime.fromisoformat(r["time"]), float(r["open"]),
                            float(r["high"]), float(r["low"]), float(r["close"])))
    bars.sort(key=lambda b: b.time)
    return bars


def group_by_day(bars):
    days = {}
    for b in bars:
        days.setdefault(b.time.date(), []).append(b)
    return [days[d] for d in sorted(days)]


def daily_ohlc(day_bars):
    return Bar(day_bars[0].time, day_bars[0].open, max(b.high for b in day_bars),
               min(b.low for b in day_bars), day_bars[-1].close)
