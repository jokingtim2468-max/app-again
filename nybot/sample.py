"""Synthetic 5-minute bars (random walk with trending regimes) for demos and tests."""
import csv
import random
from datetime import datetime, timedelta


def generate(path, days=120, seed=7, start_price=18000.0):
    rng = random.Random(seed)
    price, d, drift = start_price, datetime(2026, 1, 5), 0.0
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["time", "open", "high", "low", "close"])
        made = 0
        while made < days:
            if d.weekday() < 5:
                if rng.random() < 0.15:
                    drift = rng.uniform(-3, 3)
                t = d.replace(hour=4)
                while t.hour < 16:
                    o = price
                    c = o + drift + rng.gauss(0, 12)
                    w.writerow([t.isoformat(), round(o, 2), round(max(o, c) + abs(rng.gauss(0, 5)), 2),
                                round(min(o, c) - abs(rng.gauss(0, 5)), 2), round(c, 2)])
                    price, t = c, t + timedelta(minutes=5)
                made += 1
            d += timedelta(days=1)
