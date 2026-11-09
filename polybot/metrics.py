"""Dollar-true trading metrics for $1-payout binary contracts."""
from __future__ import annotations
from dataclasses import dataclass, asdict
from typing import Sequence


def payout_multiplier(ask: float) -> float:
    _check_ask(ask)
    return (1.0 - ask) / ask


def ev_per_dollar(win_rate: float, ask: float) -> float:
    """EV per $1 staked, as a fraction (multiply by 100 for %)."""
    _check_ask(ask)
    return win_rate / ask - 1.0


def breakeven_ask(win_rate: float) -> float:
    return float(win_rate)


def trade_pnl(stake_usd: float, ask: float, won: bool) -> float:
    """Buying stake/ask shares at `ask`; each pays $1 on win, $0 on loss."""
    _check_ask(ask)
    return stake_usd * (1.0 - ask) / ask if won else -stake_usd


def profit_factor(pnls: Sequence[float]) -> float:
    gain = sum(p for p in pnls if p > 0)
    loss = -sum(p for p in pnls if p < 0)
    return gain / max(1e-6, loss)


def max_drawdown(pnls: Sequence[float]) -> float:
    peak = eq = dd = 0.0
    for p in pnls:
        eq += p
        peak = max(peak, eq)
        dd = max(dd, peak - eq)
    return dd


@dataclass
class Summary:
    trades: int
    wins: int
    win_rate: float
    pnl_usd: float
    gross_gain_usd: float
    gross_loss_usd: float
    profit_factor: float
    max_drawdown_usd: float
    breakeven_ask: float

    def as_dict(self) -> dict:
        return asdict(self)


def summarize(pnls: Sequence[float]) -> Summary:
    n = len(pnls)
    wins = sum(1 for p in pnls if p > 0)
    wr = wins / n if n else 0.0
    gain = sum(p for p in pnls if p > 0)
    loss = -sum(p for p in pnls if p < 0)
    return Summary(n, wins, wr, sum(pnls), gain, loss, profit_factor(pnls),
                   max_drawdown(pnls), breakeven_ask(wr))


def _check_ask(ask: float) -> None:
    if not (0.0 < ask < 1.0):
        raise ValueError(f"ask must be in (0,1), got {ask}")
