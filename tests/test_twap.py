import pandas as pd
from polybot.backtest import twap_outcomes


def test_twap_differs_from_close_vs_open():
    # Deterministic test vector: closes ABOVE open but average BELOW -> Down under TWAP rule.
    idx = pd.date_range("2025-01-01", periods=15, freq="1min", tz="UTC")
    closes = [99.0] * 14 + [101.0]
    df = pd.DataFrame({"open": [100.0] + closes[:-1], "close": closes}, index=idx)
    assert bool(twap_outcomes(df, "15min").iloc[0]) is False
