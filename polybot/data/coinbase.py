"""Coinbase Exchange BTC-USD 1m candles (public, no key). Cached to Parquet."""
from __future__ import annotations
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
import httpx
import pandas as pd

URL = "https://api.exchange.coinbase.com/products/BTC-USD/candles"


def fetch_1m(start: datetime, end: datetime, cache_dir: str = "data_cache") -> pd.DataFrame:
    path = Path(cache_dir) / f"cb_1m_{start:%Y%m%d}_{end:%Y%m%d}.parquet"
    if path.exists():
        return pd.read_parquet(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    rows, t = [], start
    with httpx.Client(timeout=20, headers={"User-Agent": "polybot"}) as c:
        while t < end:
            t2 = min(t + timedelta(minutes=300), end)
            r = c.get(URL, params={"granularity": 60, "start": t.isoformat(), "end": t2.isoformat()})
            r.raise_for_status()
            rows += r.json()
            t = t2
            time.sleep(0.12)  # stay under public rate limit
    df = pd.DataFrame(rows, columns=["time", "low", "high", "open", "close", "volume"])
    df["time"] = pd.to_datetime(df["time"], unit="s", utc=True)
    df = df.drop_duplicates("time").set_index("time").sort_index()
    df.to_parquet(path)
    return df


def resample(df1m: pd.DataFrame, rule: str) -> pd.DataFrame:
    """rule '5min' or '15min'; bars labelled by OPEN time, left-closed."""
    agg = {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}
    return df1m.resample(rule, label="left", closed="left").agg(agg).dropna()
