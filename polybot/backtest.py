"""Bar backtest. Signal decided with info through bar t-1 is entered at open of bar t
(== 'decided at close of t-1, fill at open of next bar') and settles at close of bar t.
Outcome must come from the settlement source (Chainlink) when available.
"""
from __future__ import annotations
import pandas as pd
from . import features, signal, metrics


def twap_outcomes(df1m: pd.DataFrame, rule: str) -> pd.Series:
    """Up iff mean of 1m closes in window >= window open (first 1m open).
    Proxy for Chainlink BTC/USD 60s-TWAP stream settlement; basis vs Coinbase is NOT VERIFIED."""
    g = df1m.resample(rule, label="left", closed="left")
    return (g["close"].mean() >= g["open"].first()).rename("up_won")


def run(bars: pd.DataFrame, p: signal.Params, ask: float, stake: float = 1.0, fee_rate: float = 0.0,
        outcome_col: str | None = None) -> tuple[pd.DataFrame, metrics.Summary]:
    feat = features.build(bars)
    sig = signal.direction(feat, p)
    if outcome_col:
        up_won = bars[outcome_col].astype(bool)
    else:
        raise ValueError("outcome_col required: use twap_outcomes(); close>open is not the settlement rule")
    rows = []
    for ts, s in sig.items():
        if s == signal.FLAT:
            continue
        won = bool(up_won[ts]) if s == signal.UP else not bool(up_won[ts])
        rows.append((ts, int(s), won, metrics.trade_pnl(stake, ask, won, fee_rate)))
    trades = pd.DataFrame(rows, columns=["ts", "side", "won", "pnl"])
    return trades, metrics.summarize(trades["pnl"].tolist())


def ask_sweep(trades: pd.DataFrame, asks=(0.50, 0.52, 0.54, 0.56, 0.58, 0.60, 0.65, 0.70, 0.80), fee_rate: float = 0.0):
    out = []
    for a in asks:
        pnls = [metrics.trade_pnl(1.0, a, w, fee_rate) for w in trades["won"]]
        s = metrics.summarize(pnls)
        out.append({"ask": a, "pf": s.profit_factor, "pnl": s.pnl_usd,
                    "ev_pct": (s.pnl_usd / len(pnls) * 100) if pnls else 0.0})  # fee-inclusive, per $1
    return out
