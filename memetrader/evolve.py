"""Genetic breeding with mutation, plus two ways of breaking through a ceiling:
1. Plateau breaker: if the best score stalls for `patience` generations, mutation is
   tripled (hypermutation) and the weakest 40% are replaced by fresh immigrants.
2. Bound breaker: if the elite keeps pushing a gene against its allowed limit, that limit
   is widened (up to a hard safety limit), so the search can go past the original cap.
Modes: 'small' = optimise for a $20 start; 'growth' = must also hold up at $500 and $5,000
(where price impact starts to bite)."""
import numpy as np
from .backtest import evaluate, N_EXTRA
from .features import FEATURES
from .log import get_logger

log = get_logger()
F = len(FEATURES)
LO = np.array([-2.0] * F + [0.0, 0.02, 0.05, 0.02, 2, 0.2])
HI = np.array([2.0] * F + [3.0, 0.30, 1.00, 0.40, 72, 1.0])
HARD_LO = np.array([-6.0] * F + [-1.0, 0.01, 0.02, 0.01, 1, 0.05])
HARD_HI = np.array([6.0] * F + [8.0, 0.60, 5.00, 0.80, 336, 1.0])
MODES = {"small": [20.0], "growth": [20.0, 500.0, 5000.0]}


def fitness(g, coins, mode, start=0.0, end=0.7):
    scores = []
    for cap in MODES[mode]:
        r = evaluate(g, coins, cap, start, end)
        logret = np.log(np.maximum(r[:, 0], 1e-3) / cap)
        trades = r[:, 2].sum()
        # robust across coins: blend median and mean, penalise drawdown and inactivity
        s = 0.5 * np.median(logret) + 0.5 * logret.mean() - 0.5 * r[:, 1].mean()
        if trades < 3 * len(coins) * (end - start):
            s -= 0.5
        scores.append(s)
    return float(np.min(scores)) if mode == "growth" else scores[0]  # growth: worst capital tier must hold


def evolve(coins, mode="small", pop=60, gens=40, patience=6, seed=0, elite=6, end=0.7):
    rng = np.random.default_rng(seed)
    lo, hi = LO.copy(), HI.copy()
    P = rng.uniform(lo, hi, (pop, len(lo)))
    sigma, best, best_g, stall, history = 0.10, -np.inf, None, 0, []
    for gen in range(gens):
        fit = np.array([fitness(g, coins, mode, 0.0, end) for g in P])
        order = np.argsort(-fit); P, fit = P[order], fit[order]
        if fit[0] > best + 1e-4:
            best, best_g, stall, sigma = fit[0], P[0].copy(), 0, 0.10
        else:
            stall += 1
        history.append(float(fit[0]))
        # bound breaker: elites pressed against an edge -> widen that edge
        el = P[:elite]
        span = hi - lo
        for side, arr, hard in ((0, lo, HARD_LO), (1, hi, HARD_HI)):
            near = (np.abs(el - arr) < 0.05 * span).mean(0) > 0.5
            if near.any():
                arr[near] = np.clip(arr[near] + (span[near] * 0.5 * (1 if side else -1)), HARD_LO[near], HARD_HI[near])
                log.info("gen %d: breached cap on genes %s", gen, np.where(near)[0].tolist())
        # plateau breaker
        immigrants = 0
        if stall >= patience:
            sigma, immigrants, stall = 0.30, int(pop * 0.4), 0
            log.info("gen %d: plateau -> hypermutation + %d immigrants", gen, immigrants)
        log.info("[%s] gen %2d best=%.4f all-time=%.4f sigma=%.2f", mode, gen, fit[0], best, sigma)
        # breed: tournament selection, blend + uniform crossover, gaussian mutation
        kids = [P[i].copy() for i in range(elite)]
        while len(kids) < pop - immigrants:
            a, b = (P[min(rng.integers(0, pop, 3))] for _ in range(2))
            mask = rng.random(len(lo)) < 0.5
            alpha = rng.random()
            child = np.where(mask, a, alpha * a + (1 - alpha) * b)
            mut = rng.random(len(lo)) < 0.25
            child += mut * rng.normal(0, sigma, len(lo)) * (hi - lo)
            kids.append(np.clip(child, lo, hi))
        kids += list(rng.uniform(lo, hi, (immigrants, len(lo))))
        P = np.array(kids)
        P[:, F + 4] = np.round(P[:, F + 4])
    return best_g, best, history


def describe(g):
    d = {f: round(float(w), 3) for f, w in zip(FEATURES, g[:F])}
    d.update(threshold=round(float(g[F]), 3), stop_loss=f"{g[F+1]:.1%}", take_profit=f"{g[F+2]:.1%}",
             trailing=f"{g[F+3]:.1%}", max_hold_h=int(g[F+4]), size=f"{g[F+5]:.0%}")
    return d
