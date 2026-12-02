"""Reinforcement learning: REINFORCE (policy gradient) with a linear-logistic policy.
State = feature vector + current position. Action = be long (1) or flat (0).
Reward per hour = log equity change, including % fees, price impact and the fixed network fee
scaled to the account size (so at $20 the agent learns that over-trading kills it)."""
import numpy as np
from .features import FEATURES
from .backtest import CHAIN_FIXED_FEE, PCT_FEE

D = len(FEATURES) + 2  # features + position + bias


def _probs(W, X, pos):
    z = X @ W[:-2] + pos * W[-2] + W[-1]
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


def episode(W, X, close, meta, capital, rng=None, greedy=False):
    """Run one coin. Returns total log-return, and grads if sampling."""
    lr = np.diff(np.log(close)); n = len(lr)
    fee = PCT_FEE + 2 * capital / max(meta["liquidity_usd"], 1e4) + CHAIN_FIXED_FEE.get(meta["chain"], 0.5) / capital
    pos, total = 0.0, 0.0
    rewards, grads = np.zeros(n), np.zeros((n, D))
    for t in range(n):
        p = 1 / (1 + np.exp(-np.clip(X[t] @ W[:-2] + pos * W[-2] + W[-1], -30, 30)))
        a = float(p > 0.5) if greedy else float(rng.random() < p)
        r = (np.log1p(-min(fee, 0.99)) if a != pos else 0.0) + a * lr[t]  # act at t, earn bar t->t+1
        if not greedy:
            grads[t, :-2] = (a - p) * X[t]; grads[t, -2] = (a - p) * pos; grads[t, -1] = a - p
        rewards[t] = r; total += r; pos = a
    return total, rewards, grads


def train(W, coins, capital=20.0, iters=30, lr=0.01, gamma=0.97, seed=0):
    rng = np.random.default_rng(seed); W = W.copy()
    for _ in range(iters):
        g = np.zeros(D)
        for X, df, m in coins:
            _, r, gr = episode(W, X, df["close"].to_numpy(float), m, capital, rng)
            G = np.zeros_like(r); acc = 0.0
            for t in range(len(r) - 1, -1, -1):
                acc = r[t] + gamma * acc; G[t] = acc
            G = (G - G.mean()) / (G.std() + 1e-9)  # baseline + normalisation
            g += (gr * G[:, None]).mean(0)
        W += lr * g / len(coins)
    return W


def score(W, coins, capital=20.0):
    """Greedy (no randomness) run: final $ per coin."""
    return np.array([capital * np.exp(episode(W, X, df["close"].to_numpy(float), m, capital, greedy=True)[0])
                     for X, df, m in coins])


def breed_and_train(coins, capital=20.0, pop=12, gens=6, seed=0, log=print):
    """GA + RL hybrid: RL fine-tunes every individual, then the best are bred with mutation."""
    rng = np.random.default_rng(seed)
    P = [rng.normal(0, 0.3, D) + np.r_[np.zeros(D - 1), -1.0] for _ in range(pop)]  # start biased to flat
    best, bestW = -np.inf, None
    for gen in range(gens):
        P = [train(W, coins, capital, iters=5, seed=seed + gen * 100 + i) for i, W in enumerate(P)]
        fit = np.array([np.mean(np.log(score(W, coins, capital) / capital)) for W in P])
        order = np.argsort(-fit); P = [P[i] for i in order]
        if fit[order[0]] > best: best, bestW = fit[order[0]], P[0].copy()
        log(f"[rl] gen {gen} best mean log-return={fit[order[0]]:.4f}")
        elite = P[: pop // 3]
        kids = [W.copy() for W in elite]
        while len(kids) < pop:
            a, b = elite[rng.integers(len(elite))], elite[rng.integers(len(elite))]
            kids.append(np.where(rng.random(D) < 0.5, a, b) + rng.normal(0, 0.1, D) * (rng.random(D) < 0.3))
        P = kids
    return bestW, best
