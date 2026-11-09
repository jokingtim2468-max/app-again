"""Indicators. Every output at row t uses only rows 0..t-1 (shift(1))."""
from __future__ import annotations
import numpy as np
import pandas as pd


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    rs = up / dn.replace(0, np.nan)
    return (100 - 100 / (1 + rs)).shift(1)


def bollinger_z(close: pd.Series, n: int = 20) -> pd.Series:
    m = close.rolling(n).mean()
    s = close.rolling(n).std(ddof=0)
    return ((close - m) / s.replace(0, np.nan)).shift(1)


def build(bars: pd.DataFrame, rsi_n: int = 14, bb_n: int = 20) -> pd.DataFrame:
    """bars: columns open, high, low, close indexed by bar open time (UTC)."""
    out = pd.DataFrame(index=bars.index)
    out["rsi"] = rsi(bars["close"], rsi_n)
    out["bbz"] = bollinger_z(bars["close"], bb_n)
    out["prev_ret"] = bars["close"].pct_change().shift(1)
    return out
