import numpy as np
import pandas as pd
from polybot import env, ppo


def _fixture():
    # Deterministic arithmetic vectors for mechanics only; never used for results.
    close = 100 + np.cumsum(np.sin(np.arange(400) / 5.0))
    t0 = 1_700_000_040 // 60 * 60
    starts = [t0 + 60 * 100 + 300 * i for i in range(20)]
    df = pd.DataFrame({"start": starts, "up_won": [i % 2 == 0 for i in range(20)],
                       "t": [np.array([-45, 15, 75, 135, 195, 255, 315])] * 20,
                       "p": [np.array([.5, .52, .6, .4, .7, .9, .99])] * 20})
    return df, t0, close


def test_no_lookahead_future_mutation():
    df, t0, close = _fixture()
    base = env.tensors(df, t0, close)
    for cut_i in (130, 171, 190):
        mut = close.copy(); mut[cut_i:] = -999999.0          # candle cut_i closes at t0+60*(cut_i+1)
        m = env.tensors(df, t0, mut)
        ts = base["start"][:, None] + base["t"]
        visible = base["mask"] & (ts < t0 + 60 * (cut_i + 1))  # decisions made before that candle closed
        assert visible.any()
        np.testing.assert_array_equal(m["obs"][visible], base["obs"][visible])


def test_post_close_point_excluded_and_pnl_math():
    df, t0, close = _fixture()
    d = env.tensors(df, t0, close)
    assert d["t"].max() <= 275                                  # the t=315 resolved price is never a decision
    ru, rd, cu, cd = env.pnl_tables(np.array([[0.48]], np.float32), np.array([True]), 0.02, 0.07)
    f = 0.07 * 0.5 * 0.5
    assert abs(ru[0, 0] - ((1 - f) / 0.5 - 1)) < 1e-6 and abs(rd[0, 0] - (-1 - (0.07 * .54 * .46) / .54)) < 1e-6


def test_band_mask_and_ppo_step_runs():
    df, t0, close = _fixture()
    d = env.tensors(df, t0, close)
    ru, rd, cu, cd = env.pnl_tables(d["price"], d["up_won"], 0.01)
    am = env.action_mask(d, cu, cd, 0.35, 0.55, 0, 280)
    assert am[..., 0].all() and not am[:, 0, 1:].any()          # t=-45 blocked by tmin=0
    assert ((cu[am[..., 1]] >= 0.35) & (cu[am[..., 1]] <= 0.55)).all()
    rng = np.random.default_rng(0); w = ppo.init(rng); g = {"lo": .35, "hi": .55, "hs": .01, "tmin": 0, "tmax": 280, "ent": .01, "loss_aversion": 0, "lr": 1e-3}
    stats = (np.zeros(env.F, np.float32), np.ones(env.F, np.float32))
    before = w["W1"].copy()
    ppo.train_iter(w, ppo.Adam(w, 1e-3), d, g, stats, rng)
    assert np.isfinite(w["W1"]).all() and not np.array_equal(before, w["W1"])
    step, act, _, _ = ppo.decide(w, d, g, stats, 0.01)
    assert ((act == 0) == (step < 0)).all()
