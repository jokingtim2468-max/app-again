"""PPO (clipped objective, GAE, entropy bonus) for the turn environment, in plain NumPy
so the trained bots run inside the desktop app without a deep-learning runtime."""
from __future__ import annotations
import numpy as np
from . import metrics
from .env import pnl_tables, action_mask, F, WAIT, UP, DOWN, FEE_RATE

H = 64


def init(rng, f: int = F, h: int = H) -> dict:
    g = lambda a, b, s: (rng.standard_normal((a, b)) * s / np.sqrt(a)).astype(np.float32)
    return {"W1": g(f, h, 1.0), "b1": np.zeros(h, np.float32), "W2": g(h, h, 1.0), "b2": np.zeros(h, np.float32),
            "Wp": g(h, 3, 0.01), "bp": np.array([1.0, 0, 0], np.float32),   # start biased to wait
            "Wv": g(h, 1, 1.0), "bv": np.zeros(1, np.float32)}


def forward(w, x):
    h1 = np.tanh(x @ w["W1"] + w["b1"]); h2 = np.tanh(h1 @ w["W2"] + w["b2"])
    return h2 @ w["Wp"] + w["bp"], (h2 @ w["Wv"] + w["bv"])[:, 0], (x, h1, h2)


def backward(w, cache, dlog, dv):
    x, h1, h2 = cache
    g = {"Wp": h2.T @ dlog, "bp": dlog.sum(0), "Wv": h2.T @ dv[:, None], "bv": dv.sum(keepdims=True)}
    d2 = (dlog @ w["Wp"].T + dv[:, None] @ w["Wv"].T) * (1 - h2 ** 2)
    g["W2"] = h1.T @ d2; g["b2"] = d2.sum(0)
    d1 = (d2 @ w["W2"].T) * (1 - h1 ** 2)
    g["W1"] = x.T @ d1; g["b1"] = d1.sum(0)
    return g


def probs(logits, am):
    z = np.where(am, logits, -1e9); z = z - z.max(-1, keepdims=True)
    e = np.exp(z) * am
    return e / e.sum(-1, keepdims=True)


class Adam:
    def __init__(self, w, lr):
        self.lr = lr; self.t = 0
        self.m = {k: np.zeros_like(v) for k, v in w.items()}; self.v = {k: np.zeros_like(v) for k, v in w.items()}

    def step(self, w, g):
        self.t += 1
        gn = np.sqrt(sum(float((x ** 2).sum()) for x in g.values()))
        sc = min(1.0, 0.5 / (gn + 1e-8))                          # global grad-norm clip 0.5
        for k in w:
            gk = g[k] * sc
            self.m[k] = 0.9 * self.m[k] + 0.1 * gk; self.v[k] = 0.999 * self.v[k] + 0.001 * gk * gk
            mh = self.m[k] / (1 - 0.9 ** self.t); vh = self.v[k] / (1 - 0.999 ** self.t)
            w[k] -= (self.lr * mh / (np.sqrt(vh) + 1e-8)).astype(np.float32)


def _norm(d, stats):
    return (d["obs"] - stats[0]) / stats[1]


def train_iter(w, opt, d, genes, stats, rng, epochs=3, mb=8192, clip=0.2, vf=0.5, lam=0.95, sample=30000):
    """One PPO iteration: roll out the stochastic policy over sampled real turns, then update."""
    idx = rng.choice(len(d["up_won"]), min(sample, len(d["up_won"])), replace=False)
    sub = {k: v[idx] for k, v in d.items()}
    N, K = sub["mask"].shape
    ru, rd, cu, cd = pnl_tables(sub["price"], sub["up_won"], genes["hs"])
    am = action_mask(sub, cu, cd, genes["lo"], genes["hi"], genes["tmin"], genes["tmax"])
    X = _norm(sub, stats).reshape(N * K, -1)
    logits, v, _ = forward(w, X)
    pi = probs(logits, am.reshape(N * K, 3))
    a = (rng.random((N * K, 1)) > np.cumsum(pi, 1)).sum(1).clip(0, 2).reshape(N, K)
    v = v.reshape(N, K)
    entered = (a != WAIT) & sub["mask"]
    before = np.cumsum(entered, 1) - entered                      # entries strictly earlier in the turn
    alive = sub["mask"] & (before == 0)
    r = np.where(a == UP, ru, np.where(a == DOWN, rd, 0.0)) * alive
    r = np.where(r < 0, r * (1 + genes["loss_aversion"]), r)
    adv = np.zeros((N, K), np.float32); last = np.zeros(N, np.float32)
    for k in range(K - 1, -1, -1):
        nxt_alive = alive[:, k + 1] & ~entered[:, k] if k + 1 < K else np.zeros(N, bool)
        nv = np.where(nxt_alive, v[:, k + 1], 0.0) if k + 1 < K else 0.0
        delta = r[:, k] + nv - v[:, k]
        last = delta + lam * np.where(nxt_alive, last, 0.0)
        adv[:, k] = last
    ret = adv + v
    sel = alive.reshape(-1)
    Xs, As, AMs = X[sel], a.reshape(-1)[sel], am.reshape(N * K, 3)[sel]
    ADV, RET = adv.reshape(-1)[sel], ret.reshape(-1)[sel]
    oldp = pi[sel, As].clip(1e-8)
    ADV = (ADV - ADV.mean()) / (ADV.std() + 1e-8)
    n = len(Xs)
    for _ in range(epochs):
        perm = rng.permutation(n)
        for s in range(0, n, mb):
            b = perm[s:s + mb]; B = len(b)
            lg, vv, cache = forward(w, Xs[b])
            p = probs(lg, AMs[b]); pa = p[np.arange(B), As[b]].clip(1e-8)
            ratio = pa / oldp[b]; A = ADV[b]
            live = ((A >= 0) & (ratio < 1 + clip)) | ((A < 0) & (ratio > 1 - clip))
            onehot = np.zeros_like(p); onehot[np.arange(B), As[b]] = 1
            dlog = -(A * ratio * live)[:, None] * (onehot - p)
            logp = np.log(p.clip(1e-8)); ent = -(p * logp).sum(1, keepdims=True)
            dlog += genes["ent"] * p * (logp + ent)                # gradient of -ent_coef * entropy
            dlog = np.where(AMs[b], dlog, 0.0) / B
            dv = vf * 2 * (vv - RET[b]) / B
            opt.step(w, backward(w, cache, dlog.astype(np.float32), dv.astype(np.float32)))


def decide(w, d, genes, stats, hs):
    """Greedy policy over every turn: returns (entry_step, action) per turn, entry_step=-1 if no trade."""
    N, K = d["mask"].shape
    ru, rd, cu, cd = pnl_tables(d["price"], d["up_won"], hs)
    am = action_mask(d, cu, cd, genes["lo"], genes["hi"], genes["tmin"], genes["tmax"])
    logits, _, _ = forward(w, _norm(d, stats).reshape(N * K, -1))
    pi = probs(logits, am.reshape(N * K, 3)).reshape(N, K, 3)
    a = pi.argmax(-1) * d["mask"]
    took = a != WAIT
    step = np.where(took.any(1), took.argmax(1), -1)
    act = a[np.arange(N), np.maximum(step, 0)] * (step >= 0)
    conf = pi[np.arange(N), np.maximum(step, 0)].max(-1)
    return step, act, conf, (ru, rd, cu, cd)


def trade_stats(step, act, tables, extra=None):
    ru, rd, cu, cd = tables
    i = np.where(step >= 0)[0]                                    # turns are already in time order
    pn = np.where(act[i] == UP, ru[i, step[i]], rd[i, step[i]])
    cost = np.where(act[i] == UP, cu[i, step[i]], cd[i, step[i]])
    s = metrics.summarize(pn.tolist()).as_dict()
    s["avg_price_paid"] = float(cost.mean()) if len(i) else 0.0
    s["ev_pct_per_trade"] = float(pn.mean() * 100) if len(i) else 0.0
    return s, pn, i


def evaluate(w, d, genes, stats, hs):
    step, act, _, tables = decide(w, d, genes, stats, hs)
    return trade_stats(step, act, tables)[0]
