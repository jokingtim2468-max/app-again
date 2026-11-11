"""Coin model: learned odds that a coin doubles within 7 days before it falls 40%.

Features come from a coin's 4-hour chart using ONLY candles up to the moment of the decision, so
the same function serves live scoring and training (one set of rules for both). The model itself
is a small gradient-boosted tree ensemble trained offline (tools/train_coinmodel.py, scikit-learn)
and exported to JSON; predict() below walks those trees with the standard library, so the app
needs no extra packages.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

WIN_X, LOSE_X, HORIZON = 2.0, 0.6, 42   # label: +100% before -40% within 42 candles (7 days)
MIN_HISTORY = 12                          # candles needed before a coin can be scored

FEATURES = ["ret_4h", "ret_1d", "ret_3d", "ret_7d", "vol_spike", "vol_trend", "range_7d", "pos_in_range",
            "from_ath", "age_days", "log_mcap", "higher_lows", "turnover", "volatility", "green_share"]


def features(candles: list[list[float]], i: int, supply: float) -> list[float] | None:
    """Feature vector at candle i (its close is the last thing known). None if too little history."""
    if i < MIN_HISTORY or candles[i][4] <= 0:
        return None
    c = candles[i][4]
    lo_i = max(0, i - 41)
    win = candles[lo_i: i + 1]
    closes = [x[4] for x in win]
    vols = [x[5] for x in win]

    def ret(k):
        j = i - k
        return math.log(c / candles[j][4]) if j >= 0 and candles[j][4] > 0 else 0.0

    avg_vol = sum(vols) / len(vols) or 1e-9
    recent, prior = vols[-6:], vols[:-6] or vols
    lo, hi = min(closes), max(closes)
    third = max(1, len(win) // 3)
    lows = [x[3] for x in win]
    rets = [math.log(closes[k] / closes[k - 1]) for k in range(max(1, len(closes) - 18), len(closes))
            if closes[k - 1] > 0 and closes[k] > 0]
    mean = sum(rets) / len(rets) if rets else 0.0
    ath = max(x[2] for x in candles[: i + 1])
    mcap = c * supply
    return [
        ret(1), ret(6), ret(18), ret(min(i, 42)),
        math.log((vols[-1] + 1) / (avg_vol + 1)),
        math.log((sum(recent) / len(recent) + 1) / (sum(prior) / len(prior) + 1)),
        math.log(hi / lo) if lo > 0 else 0.0,
        (c - lo) / (hi - lo) if hi > lo else 0.5,
        math.log(c / ath) if ath > 0 else 0.0,
        (candles[i][0] - candles[0][0]) / 86400,
        math.log10(max(mcap, 1.0)),
        1.0 if min(lows[-third:]) > min(lows[:third]) else 0.0,
        (sum(recent) / len(recent)) / mcap if mcap > 0 else 0.0,
        math.sqrt(sum((r - mean) ** 2 for r in rets) / len(rets)) if rets else 0.0,
        sum(1 for x in win[-18:] if x[4] >= x[1]) / len(win[-18:]),
    ]


def label(candles: list[list[float]], i: int) -> int | None:
    """1 if, buying at the next candle's open, price hits WIN_X before LOSE_X within HORIZON
    candles; 0 otherwise (a candle touching both counts as a loss). None if the future is too short."""
    if i + 1 + HORIZON > len(candles):
        return None
    entry = candles[i + 1][1]
    if entry <= 0:
        return None
    for x in candles[i + 1: i + 1 + HORIZON]:
        if x[3] <= entry * LOSE_X:
            return 0
        if x[2] >= entry * WIN_X:
            return 1
    return 0


class Model:
    """Gradient-boosted trees exported from scikit-learn (see tools/train_coinmodel.py)."""

    def __init__(self, spec: dict):
        self.spec = spec
        self.trees = spec["trees"]
        self.init = spec["init"]
        self.lr = spec["learning_rate"]

    @classmethod
    def load(cls, path: Path) -> "Model | None":
        try:
            return cls(json.loads(Path(path).read_text(encoding="utf-8")))
        except (OSError, ValueError, KeyError):
            return None

    def predict(self, x: list[float]) -> float:
        raw = self.init
        for t in self.trees:
            n = 0
            while t["left"][n] != -1:
                n = t["left"][n] if x[t["feature"][n]] <= t["threshold"][n] else t["right"][n]
            raw += self.lr * t["value"][n]
        return 1 / (1 + math.exp(-raw))
