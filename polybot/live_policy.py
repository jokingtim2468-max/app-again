"""Runs the evolved roster against live markets. Features come from env.tensors itself
(fed recent real candles + the turn's live price points), so live and training inputs match."""
from __future__ import annotations
import pickle
from pathlib import Path
import numpy as np
import pandas as pd
from . import env, ppo

ROSTER = Path("params/evo/roster.pkl")


def load():
    if not ROSTER.exists():
        return None
    R = pickle.load(open(ROSTER, "rb"))
    return R if any(r["active"] for r in R["roster"]) else None


def observe(start: int, pts_t: list[int], pts_p: list[float], df1m: pd.DataFrame, L: int = 300):
    """Feature row for the latest live price point. df1m: Coinbase 1m candles, index = open time UTC."""
    s = df1m["close"].astype(float)
    s = s[~s.index.duplicated()].sort_index().asfreq("1min").ffill(limit=5)
    t0 = int(s.index[0].timestamp())
    one = pd.DataFrame({"start": [start], "up_won": [False], "t": [np.array(pts_t)], "p": [np.array(pts_p)]})
    d = env.tensors(one, t0, s.to_numpy(float), L)
    k = int(d["mask"][0].sum()) - 1
    if k < 0 or d["t"][0, k] != pts_t[-1]:
        return None                                        # latest point unusable (outside window / no candles)
    return d["obs"][0, k]


def choose(R, x: np.ndarray, t: int, ask_up: float | None, ask_down: float | None):
    """Highest-fitness active bot whose band admits the real ask and whose greedy choice is to buy."""
    for r in sorted([r for r in R["roster"] if r["active"]], key=lambda r: -r["fit"]):
        g = r["genes"]
        if not (g["tmin"] <= t <= g["tmax"]):
            continue
        am = np.array([True,
                       ask_up is not None and g["lo"] <= ask_up <= g["hi"],
                       ask_down is not None and g["lo"] <= ask_down <= g["hi"]])
        if not am[1:].any():
            continue
        logits, _, _ = ppo.forward(r["w"], ((x - R["stats"][0]) / R["stats"][1])[None].astype(np.float32))
        a = int(ppo.probs(logits, am[None])[0].argmax())
        if a != env.WAIT:
            return a, r
    return env.WAIT, None
