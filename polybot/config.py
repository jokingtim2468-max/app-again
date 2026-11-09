"""Runtime configuration and hard risk caps. Caps are enforced in risk.py, not advisory."""
from __future__ import annotations
import os
from dataclasses import dataclass, field

TIMEFRAMES = {"5m": 300, "15m": 900}


@dataclass(frozen=True)
class RiskCaps:
    flat_bet_usd: float = 1.00          # always test flat $1 first
    max_bet_usd: float = 5.00           # liquidity-bounded ceiling, never exceeded
    daily_loss_stop_usd: float = 10.00  # kill switch trips at this realized daily loss
    max_open_positions: int = 1
    edge_margin: float = 0.02           # skip if ask > breakeven_ask - margin


@dataclass(frozen=True)
class Config:
    timeframe: str = os.getenv("POLYBOT_TIMEFRAME", "15m")
    mode: str = os.getenv("POLYBOT_MODE", "paper")  # backtest | paper | live
    db_path: str = os.getenv("POLYBOT_DB", "polybot_state.sqlite")
    data_dir: str = os.getenv("POLYBOT_DATA", "data_cache")
    host: str = "127.0.0.1"  # localhost only, never 0.0.0.0
    port: int = int(os.getenv("POLYBOT_PORT", "8000"))
    caps: RiskCaps = field(default_factory=RiskCaps)

    @property
    def turn_seconds(self) -> int:
        if self.timeframe not in TIMEFRAMES:
            raise ValueError(f"timeframe must be one of {list(TIMEFRAMES)}")
        return TIMEFRAMES[self.timeframe]
