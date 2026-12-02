"""Feature matrix per coin. All features use only past/current-bar data (no lookahead)."""
import numpy as np
import pandas as pd

FEATURES = ["ret1", "ret6", "ret24", "vol_z", "whale_z", "range_z", "close_pos", "rsi", "dd_from_high", "social_z"]


def _z(s, w=72):
    m = s.rolling(w, min_periods=12).mean(); sd = s.rolling(w, min_periods=12).std()
    return ((s - m) / sd.replace(0, np.nan)).clip(-5, 5)


def build(df):
    c, h, l, v = df["close"], df["high"], df["low"], df["volume"]
    f = pd.DataFrame(index=df.index)
    lr = np.log(c).diff()
    f["ret1"] = lr; f["ret6"] = np.log(c).diff(6); f["ret24"] = np.log(c).diff(24)
    f["vol_z"] = _z(np.log1p(v))
    # whale proxy for history: volume per bar far above its own norm AND a big candle body
    body = (c - df["open"]).abs() / c
    f["whale_z"] = _z(np.log1p(v) * (1 + 10 * body))
    f["range_z"] = _z((h - l) / c)
    f["close_pos"] = ((c - l) / (h - l).replace(0, np.nan)).fillna(0.5) * 2 - 1  # buy pressure proxy
    up = lr.clip(lower=0).rolling(14).mean(); dn = (-lr.clip(upper=0)).rolling(14).mean()
    f["rsi"] = (up / (up + dn).replace(0, np.nan)).fillna(0.5) * 2 - 1
    f["dd_from_high"] = np.log(c / c.rolling(72, min_periods=1).max())
    f["social_z"] = _z(df["tweets"].fillna(0)) if "tweets" in df else 0.0
    # standardise slow features so one weight scale fits all
    for k in ["ret1", "ret6", "ret24", "dd_from_high"]:
        f[k] = _z(f[k], 168)
    return f[FEATURES].fillna(0).to_numpy(np.float64)
