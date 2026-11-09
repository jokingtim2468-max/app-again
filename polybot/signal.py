"""Directional signal. One signal feeds both pre-turn and intra-turn entry (Rule 24).

Mean-reversion: RSI <= rsi_lo AND bb z <= -bb_k -> UP; mirrored -> DOWN.
Parameters are frozen from in-sample only; defaults here are placeholders until
the in-sample fit writes params/frozen.json.
"""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
import pandas as pd

UP, DOWN, FLAT = 1, -1, 0


@dataclass(frozen=True)
class Params:
    rsi_lo: float = 30.0
    bb_k: float = 2.5

    @property
    def rsi_hi(self) -> float:
        return 100.0 - self.rsi_lo


def direction(feat: pd.DataFrame, p: Params) -> pd.Series:
    up = (feat["rsi"] <= p.rsi_lo) & (feat["bbz"] <= -p.bb_k)
    dn = (feat["rsi"] >= p.rsi_hi) & (feat["bbz"] >= p.bb_k)
    s = np.where(up, UP, np.where(dn, DOWN, FLAT))
    return pd.Series(s, index=feat.index, dtype="int8")


def intra_turn_confirm(sig: int, first_minute_open: float, first_minute_close: float) -> int:
    """Keep the pre-turn signal only if the first completed 1m candle agrees."""
    if sig == FLAT:
        return FLAT
    move = first_minute_close - first_minute_open
    return sig if np.sign(move) == sig else FLAT
