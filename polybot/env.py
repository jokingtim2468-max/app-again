"""Turns real market history into a decision problem.

One 5m market = one episode. Decision points are the real Polymarket price points inside the
turn (about one per minute). At each point the agent may wait, buy Up or buy Down (one entry,
held to the official resolution).

No look-ahead: at decision time ts only Coinbase 1m candles that have fully closed (open+60 <= ts)
and the Polymarket price at that point are visible. tests/test_env.py mutates the future to prove it.
"""
from __future__ import annotations
from pathlib import Path
import numpy as np
import pandas as pd

K = 7                      # max decision points per turn
FEATS = ["t_frac", "p", "dp", "ret", "avg_gap", "proj_gap", "z_move", "rv", "mom5", "mom15", "in_window"]
F = len(FEATS)
WAIT, UP, DOWN = 0, 1, 2
FEE_RATE = 0.07            # current schedule, applied to every period (older markets may have been cheaper)


def cb_grid(cache: str = "data_cache") -> tuple[int, np.ndarray]:
    """Contiguous 1m close grid from every cached Coinbase file. Returns (t0_unix, closes)."""
    dfs = [pd.read_parquet(f)[["close"]] for f in sorted(Path(cache).glob("cb_1m_*.parquet"))]
    s = pd.concat(dfs)["close"]
    s = s[~s.index.duplicated()].sort_index()
    s = s.asfreq("1min").ffill(limit=5)
    return int(s.index[0].timestamp()), s.to_numpy(dtype=float)


def _rv(close: np.ndarray, n: int = 30) -> np.ndarray:
    r = np.diff(np.log(np.where(close > 0, close, np.nan)), prepend=np.nan)
    return pd.Series(r).rolling(n, min_periods=10).std().to_numpy() * 1e4


def tensors(df: pd.DataFrame, t0: int, close: np.ndarray, L: int = 300) -> dict:
    N = len(df)
    obs = np.zeros((N, K, F), np.float32); mask = np.zeros((N, K), bool)
    price = np.zeros((N, K), np.float32); tsec = np.zeros((N, K), np.float32)
    rv = _rv(close); M = len(close); nmin = L // 60
    starts = df["start"].to_numpy(); T = df["t"].to_numpy(); P = df["p"].to_numpy()
    for i in range(N):
        st = int(starts[i]); r = (st - t0) // 60 - 1          # last candle closed at or before the open
        k = 0; prev_p = np.nan
        for t, p in zip(T[i], P[i]):
            if t < -90 or t > L - 25 or k >= K or not (0.0 < p < 1.0):
                continue
            j = (st + int(t) - t0) // 60 - 1                   # last fully closed candle at decision time
            if r < 30 or j >= M or j < 30 or not np.isfinite(close[j]) or not np.isfinite(close[r]):
                continue
            inw = t >= 0 and j >= r
            ref = close[r]
            ret = (close[j] / ref - 1) * 1e4 if inw else 0.0
            n = j - r if inw else 0
            avg = close[r + 1:j + 1].mean() if n > 0 else ref
            avg_gap = (avg / ref - 1) * 1e4 if inw else 0.0
            cur = close[j] if inw else ref
            proj = ((n * avg + (nmin - n) * cur) / nmin / ref - 1) * 1e4
            vol = rv[j] if np.isfinite(rv[j]) and rv[j] > 0 else 5.0
            rem = max((L - t) / 60.0, 0.5)
            obs[i, k] = (t / L, p, 0.0 if np.isnan(prev_p) else p - prev_p, ret, avg_gap, proj,
                         proj / (vol * np.sqrt(rem)), vol,
                         (close[j] / close[j - 5] - 1) * 1e4, (close[j] / close[j - 15] - 1) * 1e4, float(inw))
            mask[i, k] = True; price[i, k] = p; tsec[i, k] = t
            prev_p = p; k += 1
    obs = np.nan_to_num(obs, nan=0.0, posinf=0.0, neginf=0.0)
    return {"obs": obs, "mask": mask, "price": price, "t": tsec,
            "up_won": df["up_won"].to_numpy(bool), "start": starts.astype(np.int64)}


def pnl_tables(price: np.ndarray, up_won: np.ndarray, hs: float, fee: float = FEE_RATE):
    """$ P&L per $1 staked for buying Up / Down at each point, paying mid + half-spread hs and the taker fee."""
    cu = price + hs; cd = 1.0 - price + hs
    w = up_won[:, None]

    def pnl(c, win):
        c = np.clip(c, 1e-3, 0.999)
        f = fee * c * (1 - c)                       # fee per share
        return np.where(win, (1.0 - f) / c - 1.0, -1.0 - f / c)
    return pnl(cu, w), pnl(cd, ~w), cu, cd


def action_mask(d: dict, cu, cd, lo: float, hi: float, tmin: float, tmax: float) -> np.ndarray:
    ok_t = d["mask"] & (d["t"] >= tmin) & (d["t"] <= tmax)
    am = np.zeros(d["mask"].shape + (3,), bool)
    am[..., WAIT] = True
    am[..., UP] = ok_t & (cu >= lo) & (cu <= hi)
    am[..., DOWN] = ok_t & (cd >= lo) & (cd <= hi)
    return am
