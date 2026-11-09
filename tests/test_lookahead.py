"""Future-mutation test: corrupting bars >= t must not change features/signals at < t+1... 
precisely, row t's feature uses only rows < t, so mutating rows >= t leaves rows <= t unchanged."""
import numpy as np
import pandas as pd
from polybot import features, signal

# Deterministic arithmetic fixture (a test vector, NOT market data and never used for results).
idx = pd.date_range("2024-01-01", periods=200, freq="15min", tz="UTC")
c = 100 + np.cumsum(np.sin(np.arange(200) / 3.0))
BARS = pd.DataFrame({"open": c, "high": c + 1, "low": c - 1, "close": c}, index=idx)


def test_future_mutation_identical():
    p = signal.Params(rsi_lo=40, bb_k=1.0)
    base_f = features.build(BARS)
    base_s = signal.direction(base_f, p)
    for t in (30, 77, 150, 199):
        mut = BARS.copy()
        mut.iloc[t:] = -999999.0
        f = features.build(mut)
        pd.testing.assert_frame_equal(f.iloc[: t + 1], base_f.iloc[: t + 1])
        pd.testing.assert_series_equal(signal.direction(f, p).iloc[: t + 1], base_s.iloc[: t + 1])
