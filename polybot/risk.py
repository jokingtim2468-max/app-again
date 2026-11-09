"""Hard risk gate. Every order (paper or live) passes through approve()."""
from __future__ import annotations
from dataclasses import dataclass, field
from .config import RiskCaps


@dataclass
class RiskState:
    realized_today: float = 0.0
    open_positions: int = 0
    killed: bool = False
    reasons: list[str] = field(default_factory=list)


def approve(caps: RiskCaps, st: RiskState, stake: float, ask: float, win_rate_est: float) -> tuple[bool, str, float]:
    if st.killed:
        return False, "kill switch engaged", 0.0
    if st.realized_today <= -caps.daily_loss_stop_usd:
        st.killed = True
        return False, "daily loss stop hit", 0.0
    if st.open_positions >= caps.max_open_positions:
        return False, "max open positions", 0.0
    if ask > win_rate_est - caps.edge_margin:
        return False, f"ask {ask:.3f} > breakeven {win_rate_est:.3f} - margin", 0.0
    return True, "ok", min(stake, caps.max_bet_usd)
