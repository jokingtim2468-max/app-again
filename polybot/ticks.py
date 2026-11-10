"""1-second BTC-USD candles built from real Coinbase trades (public REST, polled each second).
Seconds with no trades get no candle: nothing is invented or carried forward."""
from __future__ import annotations
import threading, time
from datetime import datetime
import httpx

TRADES = "https://api.exchange.coinbase.com/products/BTC-USD/trades"


class Candles1s:
    def __init__(self, keep_seconds: int = 1800):
        self.c: dict[int, list[float]] = {}   # sec -> [open, high, low, close]
        self.last_id = 0
        self.keep = keep_seconds
        self.lock = threading.Lock()

    def add(self, trades: list[dict]) -> int:
        new = sorted((t for t in trades if int(t["trade_id"]) > self.last_id), key=lambda t: int(t["trade_id"]))
        with self.lock:
            for t in new:
                sec = int(datetime.fromisoformat(t["time"].replace("Z", "+00:00")).timestamp())
                p = float(t["price"])
                k = self.c.get(sec)
                if k is None:
                    self.c[sec] = [p, p, p, p]
                else:
                    k[1] = max(k[1], p); k[2] = min(k[2], p); k[3] = p
                self.last_id = int(t["trade_id"])
            if self.c:
                cut = max(self.c) - self.keep
                for s in [s for s in self.c if s < cut]:
                    del self.c[s]
        return len(new)

    def since(self, ts: int) -> list[list[float]]:
        with self.lock:
            return [[s, *self.c[s]] for s in sorted(self.c) if s >= ts]


class Ticker(threading.Thread):
    daemon = True

    def __init__(self):
        super().__init__()
        self.book = Candles1s()
        self.error: str | None = None

    def run(self):
        with httpx.Client(timeout=5, headers={"User-Agent": "polybot"}) as c:
            while True:
                t0 = time.time()
                try:
                    r = c.get(TRADES, params={"limit": 1000})
                    r.raise_for_status()
                    self.book.add(r.json())
                    self.error = None
                except Exception as e:
                    self.error = repr(e)[:160]
                time.sleep(max(0.0, 1.0 - (time.time() - t0)))
