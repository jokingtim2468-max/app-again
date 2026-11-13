"""Coin model training in pure standard library (the daily job behind coinmodel.py).

It runs inside the daily auto-improve, after the swing-rule backtest:
1. Charts: the 4-hour chart of each pool in the cached pool lists. Charts are reused from the cache
   (ohlcv4h_<pool>.json, the same files basebreak.candles_4h writes); a chart older than
   MAX_CHART_AGE_S is downloaded again, and at most MAX_CHARTS are downloaded per run.
2. Examples: coinmodel.features and coinmodel.label on every 4h candle, the same rules as live.
3. Time split: train on examples whose 7-day outcome finished before the cutoff; test on the last
   TEST_DAYS days, which training never sees.
4. Gradient boosting (logistic loss, shallow regression trees, histogram splits on quantile buckets)
   written as JSON that coinmodel.Model loads. The size (trees, depth) is picked from SIZES on the
   older 80% of the training examples, scored on the newest 20%, with a speed limit per coin; the
   test window never takes part.
5. The probability threshold is picked on training trades only.
6. Test: the same trade simulation as tools/train_coinmodel.py ($25 a buy at the next candle's open,
   1% fee each side, price impact from pool depth, exits +100% / -40% / 7 days), against buying every
   chance and the current model.
7. Adopted only if, on the test window, the model's average return per trade beats both by
   MIN_EDGE_PTS points with at least MIN_TEST_TRADES trades. Otherwise the saved model is not touched.

Adopted: models/coinmodel.json is replaced and the old one kept as models/coinmodel.prev.json (Undo).
Every run writes reports/model-YYYY-MM-DD.md.
"""
from __future__ import annotations

import bisect
import json
import math
import os
import random
import shutil
import time
from pathlib import Path

from . import coinmodel

CANDLE_S = 4 * 3600
TEST_DAYS = 21
STAKE, FEE = 25.0, 0.01
TREES, DEPTH, RATE, BINS = 80, 3, 0.1, 32
MIN_LEAF = 40            # fewest examples in a leaf
L2 = 1.0                 # regularisation on leaf values
SUBSAMPLE = 0.5          # share of the fit rows each tree is grown on
MAX_ROWS = 30_000        # fit rows (a seeded random sample of the training examples) to keep the fit fast
MIN_COINS = 40
MIN_CANDLES = 60         # 4h candles a coin needs to be used at all
MIN_TRAIN_EXAMPLES = 2000
MIN_TRAIN_TRADES = 30    # threshold candidates need this many trades on the training data
MIN_TEST_TRADES = 10     # ...and the adopted model needs this many on the test window
MIN_EDGE_PTS = 3.0       # avg return per trade must beat each rival by this many points
QUANTILES = (0.90, 0.95, 0.97, 0.98, 0.99)   # threshold candidates: top 10% ... top 1% of training scores
FALLBACK_QUANTILE = 0.97
MAX_CHART_AGE_S = 20 * 3600
MAX_CHARTS = 250         # GeckoTerminal downloads per run (new or refreshed charts)
SIZES = [(30, 2), (80, 3), (150, 3)]   # (trees, depth) candidates for the size search (TREES/DEPTH above are fit()'s defaults)
VALID_FRAC = 0.2         # newest share of the TRAINING examples used to score each size (never the test window)
SEARCH_MAX_ROWS = 150_000  # fit rows for the size search (a seeded sample above this)
MAX_PREDICT_MS = 1.0     # a size slower than this per coin is rejected
PREDICT_CALLS = 1000     # feature vectors timed per candidate
MIN_VAL_TRADES = 10      # every candidate needs this many validation trades to be scored by avg return
SIZE_TOL_PTS = 1.0       # a smaller size within this many points of the best score is preferred
SIZE_TOL_AUC = 0.005     # ...or within this much AUC (used when trades are too few)
EMPTY = {"trades": 0, "avg_pct": 0.0, "won_pct": None, "net_usd": 0.0}


# ---------------- data ----------------
def load_charts(folder: Path, now: float | None = None) -> list[dict]:
    """4h charts of the pools in the cached pool lists. Downloads only what is missing or stale, at
    most MAX_CHARTS per run. Each coin: symbol, pool, candles, supply, price, liq."""
    from .backtest import Fetcher, pool_list
    from .basebreak import candles_4h
    now = now or time.time()
    f = Fetcher(folder / "charts", refresh=False, gap_s=4.0)
    budget, coins = MAX_CHARTS, []
    for p in pool_list(f):
        if p["price"] <= 0 or p["fdv"] <= 0:
            continue
        path = f.folder / f"ohlcv4h_{p['pool']}.json"
        if path.exists() and now - path.stat().st_mtime > MAX_CHART_AGE_S:
            path.unlink()
        if not path.exists():
            if budget <= 0:
                continue
            budget -= 1
        cs = candles_4h(f, p["pool"])
        if len(cs) >= MIN_CANDLES:
            coins.append({"symbol": p["name"].split(" / ")[0], "pool": p["pool"], "candles": cs,
                          "supply": p["fdv"] / p["price"], "price": p["price"], "liq": p["liq"]})
    return coins


def build_examples(coins: list[dict], cutoff: float):
    """(train, test): each a list of (coin index, candle index, features, label). Train examples'
    7-day outcome ends before the cutoff; test examples start at or after it."""
    train, test = [], []
    for k, coin in enumerate(coins):
        cs = coin["candles"]
        for i in range(len(cs) - 1):
            y = coinmodel.label(cs, i)
            x = coinmodel.features(cs, i, coin["supply"]) if y is not None else None
            if x is None:
                continue
            if cs[i][0] >= cutoff:
                test.append((k, i, x, y))
            elif cs[i + coinmodel.HORIZON][0] + CANDLE_S <= cutoff:
                train.append((k, i, x, y))
    return train, test


def build_all_examples(coins: list[dict]) -> list[tuple]:
    """Every finished example of coins with no time split (extra training data only, never judged)."""
    out = []
    for k, coin in enumerate(coins):
        cs = coin["candles"]
        for i in range(len(cs) - 1):
            y = coinmodel.label(cs, i)
            x = coinmodel.features(cs, i, coin["supply"]) if y is not None else None
            if x is not None:
                out.append((k, i, x, y))
    return out


def trade(coin: dict, i: int) -> tuple[float, int]:
    """$25 bought at candle i+1's open, exits by the label's rules. Returns (dollars back, exit index)."""
    cs, entry_raw = coin["candles"], coin["candles"][i + 1][1]

    def impact(usd: float, px: float) -> float:
        depth = max(coin["liq"] * px / coin["price"], 1000.0) / 2
        return usd / (depth + usd)

    entry = entry_raw * (1 + impact(STAKE, entry_raw)) / (1 - FEE)
    for j in range(i + 1, min(len(cs), i + 1 + coinmodel.HORIZON)):
        o, hi, lo = cs[j][1], cs[j][2], cs[j][3]
        if lo <= entry_raw * coinmodel.LOSE_X:
            px = min(o, entry_raw * coinmodel.LOSE_X)
            break
        if hi >= entry_raw * coinmodel.WIN_X:
            px = max(o, entry_raw * coinmodel.WIN_X)
            break
    else:
        j = min(len(cs), i + 1 + coinmodel.HORIZON) - 1
        px = cs[j][4]
    usd = STAKE * px / entry
    return usd * (1 - impact(usd, px)) * (1 - FEE), j


def simulate(coins: list[dict], pick) -> list[float]:
    """Return of each trade (fraction of the stake). pick(k, i) -> bool; one open position per coin."""
    rets = []
    for k, coin in enumerate(coins):
        cs = coin["candles"]
        i = 0
        while i + 1 < len(cs):
            if pick(k, i):
                back, j = trade(coin, i)
                rets.append(back / STAKE - 1)
                i = j + 1
            else:
                i += 1
    return rets


def stats(rets: list[float]) -> dict:
    n = len(rets)
    if not n:
        return dict(EMPTY)
    return {"trades": n, "avg_pct": round(100 * sum(rets) / n, 2),
            "won_pct": round(100 * sum(r > 0 for r in rets) / n, 1), "net_usd": round(STAKE * sum(rets), 2)}


def auc(scores: list[float], labels: list[int]) -> float:
    """Chance a random doubler is scored above a random non-doubler (ties ignored)."""
    pos = sum(labels)
    neg = len(labels) - pos
    if not pos or not neg:
        return 0.5
    order = sorted(range(len(scores)), key=scores.__getitem__)
    rank_sum = sum(r for r, i in enumerate(order, 1) if labels[i])
    return (rank_sum - pos * (pos + 1) / 2) / (pos * neg)


# ---------------- boosting ----------------
def _edges(col: list[float], bins: int) -> list[float]:
    """Split points at quantiles (strictly increasing). Bin of x = bisect_left(edges, x), so
    x <= edges[j] exactly when bin <= j, which is how the exported tree splits."""
    s = sorted(col)
    n = len(s)
    out: list[float] = []
    for k in range(1, bins):
        v = s[min(n - 1, k * n // bins)]
        if not out or v > out[-1]:
            out.append(v)
    return out


def _grow(idx, g, h, cols, edges, depth, tree, gains) -> int:
    """Grow one regression tree on the rows idx (Newton steps on the logistic gradients)."""
    node = len(tree["left"])
    for key in ("left", "right", "feature", "bin", "value"):
        tree[key].append(-1 if key in ("left", "right") else (-2 if key == "feature" else 0))
    G = sum(g[i] for i in idx)
    H = sum(h[i] for i in idx)
    tree["value"][node] = -G / (H + L2)
    if depth == 0 or len(idx) < 2 * MIN_LEAF:
        return node
    gs = [g[i] for i in idx]
    hs = [h[i] for i in idx]
    n = len(idx)
    base = G * G / (H + L2)
    best = None
    for f, col in enumerate(cols):
        sub = [col[i] for i in idx]
        nb = len(edges[f]) + 1
        sg, sh, sn = [0.0] * nb, [0.0] * nb, [0] * nb
        for b, gi, hi in zip(sub, gs, hs):
            sg[b] += gi
            sh[b] += hi
            sn[b] += 1
        Gl = Hl = 0.0
        nl = 0
        for j in range(nb - 1):
            Gl += sg[j]
            Hl += sh[j]
            nl += sn[j]
            if nl < MIN_LEAF or n - nl < MIN_LEAF:
                continue
            gain = Gl * Gl / (Hl + L2) + (G - Gl) ** 2 / ((H - Hl) + L2) - base
            if best is None or gain > best[0]:
                best = (gain, f, j)
    if best is None or best[0] <= 1e-9:
        return node
    gain, f, j = best
    gains[f] += gain
    col = cols[f]
    left_idx = [i for i in idx if col[i] <= j]
    right_idx = [i for i in idx if col[i] > j]
    tree["feature"][node], tree["bin"][node] = f, j
    tree["left"][node] = _grow(left_idx, g, h, cols, edges, depth - 1, tree, gains)
    tree["right"][node] = _grow(right_idx, g, h, cols, edges, depth - 1, tree, gains)
    return node


def fit(X: list[list[float]], y: list[int], trees: int = TREES, depth: int = DEPTH, rate: float = RATE,
        seed: int = 7) -> tuple[dict, list[float]]:
    """Gradient boosting with logistic loss. Returns (spec that coinmodel.Model loads, gain per feature)."""
    n, nf = len(X), len(X[0])
    prior = min(max(sum(y) / n, 1e-4), 1 - 1e-4)
    init = math.log(prior / (1 - prior))
    edges = [_edges([row[f] for row in X], BINS) for f in range(nf)]
    cols = [[bisect.bisect_left(edges[f], row[f]) for row in X] for f in range(nf)]
    rng = random.Random(seed)
    raw = [init] * n
    gains = [0.0] * nf
    grown = []
    for _ in range(trees):
        p = [1 / (1 + math.exp(-r)) for r in raw]
        g = [pi - yi for pi, yi in zip(p, y)]
        h = [max(pi * (1 - pi), 1e-6) for pi in p]
        rows = [i for i in range(n) if rng.random() < SUBSAMPLE]
        tree = {"left": [], "right": [], "feature": [], "bin": [], "value": []}
        _grow(rows, g, h, cols, edges, depth, tree, gains)
        grown.append(tree)
        for i in range(n):                              # this tree's step, for every row
            nd = 0
            while tree["left"][nd] != -1:
                nd = tree["left"][nd] if cols[tree["feature"][nd]][i] <= tree["bin"][nd] else tree["right"][nd]
            raw[i] += rate * tree["value"][nd]
    out = []
    for t in grown:
        thr = [(edges[f][j] if f >= 0 else -2.0) for f, j in zip(t["feature"], t["bin"])]
        out.append({"left": t["left"], "right": t["right"], "feature": t["feature"], "threshold": thr,
                    "value": t["value"]})
    spec = {"features": coinmodel.FEATURES, "init": init, "learning_rate": rate, "trees": out}
    return spec, gains


# ---------------- the run ----------------
def pick_threshold(coins: list[dict], scores: dict) -> tuple[float, dict]:
    """Threshold from TRAINING trades only: the quantile of training scores whose simulated trades
    averaged the most (at least MIN_TRAIN_TRADES trades). Falls back to the top 3%."""
    ps = sorted(scores.values())
    best = None
    for q in QUANTILES:
        t = ps[min(len(ps) - 1, int(q * len(ps)))]
        st = stats(simulate(coins, lambda k, i: scores.get((k, i), -1.0) >= t))
        if st["trades"] >= MIN_TRAIN_TRADES and (best is None or st["avg_pct"] > best[2]["avg_pct"]):
            best = (t, q, st)
    if best is None:
        t = ps[min(len(ps) - 1, int(FALLBACK_QUANTILE * len(ps)))]
        return t, {"quantile": FALLBACK_QUANTILE, "threshold": t, "train": None}
    return best[0], {"quantile": best[1], "threshold": best[0], "train": best[2]}


def params_of(trees: int, depth: int) -> int:
    """Rough parameter count: each tree has 2^depth - 1 split nodes and 2^depth leaf values."""
    return trees * (2 ** depth - 1 + 2 ** depth)


def size_split(train: list[tuple], coins: list[dict]) -> tuple[list[tuple], list[tuple]]:
    """(fit, validation) from the TRAINING examples, split by time: the older 80% fit, the newest 20%
    validate. A fit example is kept only if its 7-day outcome ended before validation starts."""
    order = sorted(train, key=lambda r: coins[r[0]]["candles"][r[1]][0])
    cut = int(len(order) * (1 - VALID_FRAC))
    val = order[cut:]
    if not val:
        return [], []
    v0 = coins[val[0][0]]["candles"][val[0][1]][0]
    fit = [r for r in order[:cut]
           if coins[r[0]]["candles"][r[1] + coinmodel.HORIZON][0] + CANDLE_S <= v0]
    return fit, val


def predict_ms(spec: dict, rows: list[list[float]]) -> float:
    """Milliseconds per coin: the time coinmodel.Model.predict takes over PREDICT_CALLS vectors (the
    best of 3 passes, so one slow pass does not decide it)."""
    model = coinmodel.Model(spec)
    xs = [rows[j % len(rows)] for j in range(PREDICT_CALLS)]
    best = None
    for _ in range(3):
        t0 = time.perf_counter()
        for x in xs:
            model.predict(x)
        dt = time.perf_counter() - t0
        best = dt if best is None else min(best, dt)
    return best * 1000 / PREDICT_CALLS


def choose_size(cands: list[dict], mode: str) -> dict | None:
    """Among candidates within MAX_PREDICT_MS (each has 'score', 'params', 'ms'), take the best score,
    then the smallest one within the tolerance of it. None if every candidate is too slow."""
    eligible = [c for c in cands if c["ms"] <= MAX_PREDICT_MS]
    if not eligible:
        return None
    tol = SIZE_TOL_PTS if mode == "trades" else SIZE_TOL_AUC
    best = max(c["score"] for c in eligible)
    return min((c for c in eligible if c["score"] >= best - tol), key=lambda c: c["params"])


def adopt_ok(model: dict, base: dict, current: dict) -> bool:
    """The rule: enough test trades, and avg return per trade beats both rivals by MIN_EDGE_PTS."""
    return (model["trades"] >= MIN_TEST_TRADES and model["avg_pct"] >= base["avg_pct"] + MIN_EDGE_PTS
            and model["avg_pct"] >= current["avg_pct"] + MIN_EDGE_PTS)


def _why_not(model: dict, base: dict, current: dict) -> str:
    if model["trades"] < MIN_TEST_TRADES:
        return f"only {model['trades']} trades on the test window (needs {MIN_TEST_TRADES})"
    parts = []
    if model["avg_pct"] < base["avg_pct"] + MIN_EDGE_PTS:
        parts.append(f"{model['avg_pct'] - base['avg_pct']:+.1f} points vs buying every chance (needs +{MIN_EDGE_PTS:g})")
    if model["avg_pct"] < current["avg_pct"] + MIN_EDGE_PTS:
        parts.append(f"{model['avg_pct'] - current['avg_pct']:+.1f} points vs the current model (needs +{MIN_EDGE_PTS:g})")
    return "; ".join(parts)


def score_now(folder: Path, candles: list[list[float]], supply: float, now: float | None = None) -> float | None:
    """The saved model's chance for a live coin, from its 4h candles. The newest candle is dropped if
    it is still forming. None if there is no model, or too little history (the call then stands)."""
    model = coinmodel.Model.load(Path(folder) / "models" / "coinmodel.json")
    if model is None or model.spec.get("features") != coinmodel.FEATURES or not candles:
        return None
    i = len(candles) - 1
    if candles[-1][0] + CANDLE_S > (now or time.time()):
        i -= 1
    if i < 0:
        return None
    x = coinmodel.features(candles, i, supply)
    return None if x is None else model.predict(x)


def restore_prev(folder: Path) -> None:
    """Undo: put back the model that was replaced (or remove the model if there was none)."""
    target = Path(folder) / "models" / "coinmodel.json"
    prev = target.with_name("coinmodel.prev.json")
    if prev.exists():
        os.replace(prev, target)
    elif target.exists():
        target.unlink()


def run(coin_charts: list[dict], folder: Path, now: float | None = None,
        current_model_path: Path | None = None, extra_train: list[dict] | None = None) -> dict:
    """One training run. Returns {adopted, kept, report, threshold, model, buy_every_chance, current,
    basebreak, auc_test, ...}; writes the report, and the model only if it is adopted.

    extra_train (e.g. simulated markets) adds TRAINING examples only: it never reaches the threshold,
    the test window or the adoption check, which use the real held-out charts alone. The new model is
    always compared with the current one on the same test days; the current one stays unless the new
    one beats it by MIN_EDGE_PTS."""
    now = now or time.time()
    day = lambda t: time.strftime("%b %d", time.gmtime(t))
    coins = [c for c in coin_charts if len(c["candles"]) >= MIN_CANDLES]
    if len(coins) < MIN_COINS:
        return {"adopted": False, "kept": "none", "threshold": None, "coins": len(coins),
                "report": f"Only {len(coins)} coins have 4-hour history (need {MIN_COINS}). No model trained."}
    end = max(c["candles"][-1][0] for c in coins)
    cutoff = end - TEST_DAYS * 86400
    train, test = build_examples(coins, cutoff)            # real charts only: train and judged
    extra = build_all_examples([c for c in (extra_train or []) if len(c["candles"]) >= MIN_CANDLES])
    if len(train) < MIN_TRAIN_EXAMPLES or len(test) < 100:
        return {"adopted": False, "kept": "none", "threshold": None, "coins": len(coins),
                "report": f"Not enough finished examples ({len(train)} to train on, {len(test)} to test on)."}
    # Size search: fit on the older training examples, score on the newest ones. The test window is
    # never touched here. Extra examples enter the fit only.
    fit_real, val = size_split(train, coins)
    search = fit_real + extra
    search_rows = random.Random(7).sample(search, SEARCH_MAX_ROWS) if len(search) > SEARCH_MAX_ROWS else search
    search_note = (f"fit set subsampled to {SEARCH_MAX_ROWS:,} of {len(search):,} examples" if len(search) > SEARCH_MAX_ROWS
                   else f"all {len(search):,} fit examples used")
    val_x = [x for _, _, x, _ in val]
    cands = []
    for trees, depth in SIZES:
        spec_c, _ = fit([r[2] for r in search_rows], [r[3] for r in search_rows], trees, depth)
        m_c = coinmodel.Model(spec_c)
        fit_sc = {(k, i): m_c.predict(x) for k, i, x, _ in fit_real}
        val_sc = {(k, i): m_c.predict(x) for k, i, x, _ in val}
        thr_c, _info = pick_threshold(coins, fit_sc)       # threshold from the fit window only
        st = stats(simulate(coins, lambda k, i: val_sc.get((k, i), -1.0) >= thr_c))
        cands.append({"trees": trees, "depth": depth, "params": params_of(trees, depth), "trades": st["trades"],
                      "avg_pct": st["avg_pct"], "auc": auc([val_sc[(k, i)] for k, i, _, _ in val],
                                                           [y for _, _, _, y in val]),
                      "ms": predict_ms(spec_c, val_x)})
    mode = "trades" if all(c["trades"] >= MIN_VAL_TRADES for c in cands) else "auc"
    for c in cands:
        c["score"] = c["avg_pct"] if mode == "trades" else c["auc"]
    chosen = choose_size(cands, mode)
    size_lines = ["Model size: picked on the older training examples, scored on the newest "
                  f"{VALID_FRAC:.0%} ({len(val)} examples, not the test window). {search_note}. "
                  f"Score = avg return per trade with fees ({MIN_VAL_TRADES}+ validation trades for every size); "
                  "AUC is used instead when any size has fewer. Speed limit "
                  f"{MAX_PREDICT_MS:g} ms per coin, timed on {PREDICT_CALLS} vectors.", "",
                  "| size | ~params | validation score | predict ms/coin | result |", "|---|---|---|---|---|"]
    for c in cands:
        shown = (f"{c['avg_pct']:+.1f}% a trade ({c['trades']} trades)" if mode == "trades"
                 else f"AUC {c['auc']:.3f} ({c['trades']} trades)")
        if c is chosen:
            result = "CHOSEN"
        elif c["ms"] > MAX_PREDICT_MS:
            result = "rejected: too slow"
        else:
            result = "not chosen"
        size_lines.append(f"| {c['trees']} trees, depth {c['depth']} | {c['params']:,} | {shown} | {c['ms']:.3f} | {result} |")
    size_lines.append("")
    if chosen is None:
        text = "\n".join(size_lines + ["No size met the speed limit, so no model was trained or saved."]) + "\n"
        try:
            (Path(folder) / "reports").mkdir(parents=True, exist_ok=True)
            (Path(folder) / "reports" / f"model-{time.strftime('%Y-%m-%d', time.localtime(now))}.md").write_text(text, encoding="utf-8")
        except OSError:
            pass
        return {"adopted": False, "kept": "none", "threshold": None, "coins": len(coins), "report": text}
    trees, depth = chosen["trees"], chosen["depth"]
    size_lines.append(f"Chosen: {trees} trees, depth {depth} (~{chosen['params']:,} params). It is retrained on all "
                      "training examples (a seeded sample of up to "
                      f"{MAX_ROWS:,} rows, as before) before the threshold and test below.")
    size_lines.append("")

    fit_pool = train + extra                               # extra examples enter the fit only
    fit_rows = random.Random(7).sample(fit_pool, MAX_ROWS) if len(fit_pool) > MAX_ROWS else fit_pool
    spec, gains = fit([r[2] for r in fit_rows], [r[3] for r in fit_rows], trees, depth)
    spec["size"] = {"trees": trees, "depth": depth, "params": chosen["params"]}
    model = coinmodel.Model(spec)
    tr_scores = {(k, i): model.predict(x) for k, i, x, _ in train}
    te_scores = {(k, i): model.predict(x) for k, i, x, _ in test}
    thr, thr_info = pick_threshold(coins, tr_scores)

    m_st = stats(simulate(coins, lambda k, i: te_scores.get((k, i), -1.0) >= thr))
    base_st = stats(simulate(coins, lambda k, i: (k, i) in te_scores))
    current = coinmodel.Model.load(current_model_path) if current_model_path else None
    if current is not None and current.spec.get("features") != coinmodel.FEATURES:
        current = None
    cur_st, cur_thr = dict(EMPTY), None
    if current is not None:
        cur_thr = float(current.spec.get("threshold", thr))
        cur_scores = {(k, i): current.predict(x) for k, i, x, _ in test}
        cur_st = stats(simulate(coins, lambda k, i: cur_scores.get((k, i), -1.0) >= cur_thr))
    from . import basebreak
    bb_keys = {(k, i) for k, i, _, _ in test
               if basebreak.entry_signal(coins[k]["candles"], i, coins[k]["supply"], basebreak.BaseRules())[0]}
    bb_st = stats(simulate(coins, lambda k, i: (k, i) in bb_keys))
    auc_tr = auc([tr_scores[(k, i)] for k, i, _, _ in train], [y for _, _, _, y in train])
    auc_te = auc([te_scores[(k, i)] for k, i, _, _ in test], [y for _, _, _, y in test])
    adopted = adopt_ok(m_st, base_st, cur_st)

    top = sorted(zip(gains, coinmodel.FEATURES), reverse=True)
    total_gain = sum(gains) or 1.0
    lines = [f"# Coin model run {time.strftime('%Y-%m-%d %H:%M', time.localtime(now))}", "",
             f"{len(coins)} coins with 4-hour charts. Trained on {len(train)} examples whose 7-day outcome ended before "
             f"{day(cutoff)}; tested on {len(test)} examples from {day(cutoff)} to {day(end)} "
             f"({TEST_DAYS} days the model never saw). $25 a buy at the next candle's open, 1% fee each side, "
             "price impact from pool depth, exits +100% / -40% / 7 days.", "",
             f"Doubled before -40%: {sum(y for *_, y in train) / len(train):.1%} of training examples, "
             f"{sum(y for *_, y in test) / len(test):.1%} of test examples. "
             f"AUC (0.5 = coin flip): train {auc_tr:.3f}, test {auc_te:.3f}.", "",
             f"Threshold {thr:.3f} = top {100 * (1 - thr_info['quantile']):g}% of training scores. Picked on training trades only: "
             + (f"{thr_info['train']['trades']} trades, {thr_info['train']['avg_pct']:+.1f}% avg."
                if thr_info["train"] else "too few training trades, so the top 3% was used."), "",
             ""] + size_lines + [
             "| rule (test window) | trades | avg per trade | won | net on $25 buys |", "|---|---|---|---|---|"]
    for name, st in ((f"Coin model (chance >= {thr:.0%})", m_st), ("Buy every chance", base_st),
                     (f"Current model (chance >= {cur_thr:.0%})" if current is not None else "Current model (none yet)", cur_st),
                     ("BASE BREAK rule (for reference, not in the test)", bb_st)):
        won = "-" if st["won_pct"] is None else f"{st['won_pct']:.0f}%"
        lines.append(f"| {name} | {st['trades']} | {st['avg_pct']:+.1f}% | {won} | ${st['net_usd']:+,.0f} |")
    lines += [""]
    if current is not None:
        lines.append(f"Same test days: new model {m_st['avg_pct']:+.1f}% a trade ({m_st['trades']} trades) vs current model "
                     f"{cur_st['avg_pct']:+.1f}% ({cur_st['trades']} trades). The "
                     + ("NEW model is kept." if adopted else "CURRENT model stays."))
        lines.append("")
    if adopted:
        lines.append(f"ADOPTED: the model beat buying every chance by {m_st['avg_pct'] - base_st['avg_pct']:+.1f} points and the "
                     f"current model by {m_st['avg_pct'] - cur_st['avg_pct']:+.1f} points per trade on the test window. "
                     "Live buys now skip coins under the threshold. Undo in Health.")
    else:
        lines.append("NOT ADOPTED, the saved model is unchanged: " + _why_not(m_st, base_st, cur_st) + ".")
    lines += ["", "What it leans on: " + ", ".join(f"{n} {g / total_gain:.0%}" for g, n in top[:6]), ""]
    text = "\n".join(lines)

    models = Path(folder) / "models"
    if adopted:
        models.mkdir(parents=True, exist_ok=True)
        target = models / "coinmodel.json"
        if target.exists():
            shutil.copyfile(target, models / "coinmodel.prev.json")
        elif (models / "coinmodel.prev.json").exists():
            (models / "coinmodel.prev.json").unlink()
        saved = {**spec, "threshold": thr, "trained_at": now, "trained_until": cutoff, "coins": len(coins),
                 "examples": len(train), "test": {"model": m_st, "buy_every_chance": base_st, "auc": round(auc_te, 4)}}
        tmp = models / "coinmodel.tmp"
        tmp.write_text(json.dumps(saved), encoding="utf-8")
        os.replace(tmp, target)
    try:
        (Path(folder) / "reports").mkdir(parents=True, exist_ok=True)
        (Path(folder) / "reports" / f"model-{time.strftime('%Y-%m-%d', time.localtime(now))}.md").write_text(text, encoding="utf-8")
    except OSError:
        pass
    kept = "new" if adopted else ("current" if current is not None else "none")
    return {"adopted": adopted, "kept": kept, "report": text, "threshold": thr, "coins": len(coins), "at": now,
            "extra_examples": len(extra), "size": spec["size"],
            "model": m_st, "buy_every_chance": base_st, "current": cur_st, "basebreak": bb_st,
            "auc_test": auc_te}
