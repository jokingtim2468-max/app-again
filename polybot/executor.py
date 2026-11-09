"""Paper and live executors share one interface. Live is locked behind explicit gates."""
from __future__ import annotations
import os
from pathlib import Path
import json
from .config import Config
from .risk import RiskState, approve
from .state import Store
from .data import polymarket as pm


class GateError(RuntimeError):
    pass


def live_gate(cfg: Config, gate_file: str = "params/gate.json") -> None:
    """Raise unless every live precondition holds. Called before any live order."""
    if os.getenv("LIVE") != "1":
        raise GateError("LIVE=1 not set")
    if not os.getenv("POLY_PRIVATE_KEY"):
        raise GateError("POLY_PRIVATE_KEY missing (.env)")
    p = Path(gate_file)
    if not p.exists():
        raise GateError("no gate.json: holdout + paper evidence not recorded")
    g = json.loads(p.read_text())
    if g.get("holdout_pf_at_recorded_ask", 0) <= 1.0:
        raise GateError(f"holdout PF {g.get('holdout_pf_at_recorded_ask')} <= 1")
    if g.get("paper_days", 0) < 14 or g.get("paper_pf", 0) <= 1.0:
        raise GateError("paper evidence insufficient (need >=14 days, PF>1)")


class Executor:
    fee_rate: float = 0.0
    def __init__(self, cfg: Config, store: Store, risk: RiskState, win_rate_est: float):
        self.cfg, self.store, self.risk, self.wr = cfg, store, risk, win_rate_est

    def submit(self, turn_start: int, side: int, token_id: str) -> dict:
        bk = pm.book(token_id)
        top = pm.best_ask(bk)
        if top is None:
            return {"ok": False, "reason": "empty book"}
        ok, why, stake = approve(self.cfg.caps, self.risk, self.cfg.caps.flat_bet_usd, top[0], self.wr)
        if not ok:
            return {"ok": False, "reason": why}
        shares, avg = pm.fill_cost(bk, stake)
        if shares <= 0:
            return {"ok": False, "reason": "no depth"}
        from .metrics import fee_breakeven_win_rate
        need = fee_breakeven_win_rate(avg, self.fee_rate)
        if need > self.wr - self.cfg.caps.edge_margin:
            return {"ok": False, "reason": f"fill {avg:.3f} needs {need:.3f} win rate (est {self.wr:.3f})"}
        if self.cfg.mode == "live":
            live_gate(self.cfg)
            self._live_order(token_id, avg, shares)
        self.risk.open_positions += 1
        self.store.record_trade(turn_start=turn_start, mode=self.cfg.mode, side=side,
                                ask=avg, stake=shares * avg, shares=shares)
        return {"ok": True, "ask": avg, "shares": shares}

    def _live_order(self, token_id: str, price: float, shares: float) -> None:
        # py-clob-client: FOK limit at the walked price so we never pay past breakeven.
        from py_clob_client.client import ClobClient
        from py_clob_client.clob_types import OrderArgs, OrderType
        from py_clob_client.order_builder.constants import BUY
        c = ClobClient("https://clob.polymarket.com", key=os.environ["POLY_PRIVATE_KEY"], chain_id=137,
                       signature_type=int(os.getenv("POLY_SIG_TYPE", "0")), funder=os.getenv("POLY_FUNDER"))
        c.set_api_creds(c.create_or_derive_api_creds())
        o = c.create_order(OrderArgs(token_id=token_id, price=round(price, 2), size=round(shares, 2), side=BUY))
        c.post_order(o, OrderType.FOK)
