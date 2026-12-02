import numpy as np, pandas as pd
from memetrader import features, evolve as ev
from memetrader.backtest import run, evaluate

def fake(n=600, seed=1, drift=0.0):
    r = np.random.default_rng(seed)
    c = 1e-3 * np.exp(np.cumsum(r.normal(drift, 0.02, n)))
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({"ts": np.arange(n) * 3600, "open": o, "close": c,
                         "high": np.maximum(o, c) * 1.01, "low": np.minimum(o, c) * 0.99,
                         "volume": r.lognormal(10, 1, n)})

def test_features_no_nan_and_no_lookahead():
    df = fake(); X = features.build(df)
    assert X.shape == (600, len(features.FEATURES)) and np.isfinite(X).all()
    X2 = features.build(df.iloc[:300]); assert np.allclose(X[:300], X2)

def test_never_trading_keeps_capital():
    df = fake(); X = features.build(df); g = (ev.LO + ev.HI) / 2; g[len(features.FEATURES)] = 99
    f, dd, t, w = run(X, *(df[k].to_numpy(float) for k in ("open", "close", "high", "low")), g, 20.0, 0.02, 1e6, 0.003)
    assert f == 20.0 and t == 0 and dd == 0

def test_fees_hurt_small_accounts_more():
    df = fake(); X = features.build(df); g = (ev.LO + ev.HI) / 2; F=len(features.FEATURES); g[F] = -99; g[F+1:F+6] = [0.99, 50, 0.99, 10**6, 1.0]  # one buy-and-hold trade
    m = {"chain": "ethereum", "liquidity_usd": 1e7}
    small = evaluate(g, [(X, df, m)], 20.0)[0, 0] / 20; big = evaluate(g, [(X, df, m)], 2000.0)[0, 0] / 2000
    assert small < big

def test_evolution_improves_and_respects_hard_caps():
    coins = [(features.build(d), d, {"chain": "solana", "liquidity_usd": 1e6}) for d in (fake(seed=s, drift=0.002) for s in range(3))]
    g, best, hist = ev.evolve(coins, "small", pop=16, gens=5)
    assert hist[-1] >= hist[0] - 1e-9 or best >= hist[0]
    assert (g >= ev.HARD_LO - 1e-9).all() and (g <= ev.HARD_HI + 1e-9).all()

def test_rl_learns_to_stay_flat_when_fees_dominate():
    from memetrader import rl
    d = fake(n=400, seed=5)
    coins = [(features.build(d), d, {"chain": "ethereum", "liquidity_usd": 1e6})]  # $3 fee on $20 = brutal
    W0 = np.zeros(rl.D); W0[-1] = -1.0  # start cautious (flat)
    W = rl.train(W0, coins, capital=20.0, iters=40, lr=0.05)
    assert rl.score(W, coins, 20.0)[0] >= 0.9 * 20  # learned not to churn away the account
