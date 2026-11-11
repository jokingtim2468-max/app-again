"""Train and honestly test the coin model (callout_master/coinmodel.py) on cached 4h charts.

    pip install scikit-learn numpy
    python tools/train_coinmodel.py <chart cache folder> [out.json]

The cache folder is the one the BASE BREAK backtest fills (ohlcv4h_*.json + list_*.json).

Honest testing:
- Time split: the model learns only from examples whose 7-day outcome finished before the cutoff;
  it is graded on the last TEST_DAYS days, which it never saw.
- The test is a trading simulation with $25 per buy at the next candle's open, 1% fee each side,
  price impact from pool depth, exits at +100% / -40% / 7 days (the label's own rules).
- Compared on the same days against: buying every chance (the base rate) and the BASE BREAK rule.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
from sklearn.ensemble import GradientBoostingClassifier  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

from callout_master import basebreak, coinmodel  # noqa: E402

TEST_DAYS = 21
STAKE, FEE = 25.0, 0.01


def load(folder: Path) -> list[dict]:
    meta = {}
    for f in folder.glob("list_*.json"):
        for p in (json.loads(f.read_text()) or {}).get("data") or []:
            a = p["attributes"]
            meta[a["address"]] = {"name": a["name"].split(" / ")[0], "fdv": float(a.get("fdv_usd") or 0),
                                  "price": float(a.get("base_token_price_usd") or 0),
                                  "liq": float(a.get("reserve_in_usd") or 0)}
    coins = []
    for f in folder.glob("ohlcv4h_*.json"):
        pool = f.stem.split("_", 1)[1]
        m = meta.get(pool)
        rows = ((((json.loads(f.read_text()) or {}).get("data") or {}).get("attributes") or {}).get("ohlcv_list") or [])
        cs = sorted([float(x) for x in r] for r in rows)
        if not m or m["price"] <= 0 or m["fdv"] <= 0 or len(cs) < 40:
            continue
        coins.append({**m, "pool": pool, "candles": cs, "supply": m["fdv"] / m["price"]})
    return coins


def trade(coin: dict, i: int) -> tuple[float, int]:
    """$25 bought at candle i+1's open, exits by the label's rules. Returns (dollars back, exit index)."""
    cs, entry_raw = coin["candles"], coin["candles"][i + 1][1]

    def impact(usd, px):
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


def simulate(coins, picks) -> dict:
    """picks(coin_index, i) -> bool. One position per coin at a time."""
    put = got = wins = n = 0
    best = []
    for k, coin in enumerate(coins):
        i = coin["test_from"]
        while i + 1 < len(coin["candles"]):
            if picks(k, i):
                back, j = trade(coin, i)
                put, got, n = put + STAKE, got + back, n + 1
                wins += back > STAKE
                best.append((back, coin["name"]))
                i = j + 1
            else:
                i += 1
    return {"trades": n, "put": put, "got": got, "wins": wins, "best": sorted(best, reverse=True)[:5]}


def main(folder: Path, out: Path | None) -> None:
    coins = load(folder)
    end = max(c["candles"][-1][0] for c in coins)
    cutoff = end - TEST_DAYS * 86400
    X_tr, y_tr, X_te, y_te, te_index = [], [], [], [], []
    for k, coin in enumerate(coins):
        cs = coin["candles"]
        coin["test_from"] = next((i for i, x in enumerate(cs) if x[0] >= cutoff), len(cs))
        coin["feat"] = {}
        for i in range(len(cs) - 1):
            x = coinmodel.features(cs, i, coin["supply"])
            if x is None:
                continue
            coin["feat"][i] = x
            y = coinmodel.label(cs, i)
            done_at = cs[min(len(cs) - 1, i + 1 + coinmodel.HORIZON)][0]
            if cs[i][0] < cutoff and done_at < cutoff and y is not None:
                X_tr.append(x); y_tr.append(y)
            elif cs[i][0] >= cutoff and y is not None:
                X_te.append(x); y_te.append(y); te_index.append((k, i))
    X_tr, y_tr, X_te, y_te = map(np.array, (X_tr, y_tr, X_te, y_te))
    print(f"{len(coins)} coins | train {len(y_tr)} examples ({y_tr.mean():.1%} doubled first) | "
          f"test {len(y_te)} examples over the last {TEST_DAYS} days ({y_te.mean():.1%} doubled first)")

    model = GradientBoostingClassifier(n_estimators=150, max_depth=3, learning_rate=0.05, subsample=0.8,
                                       min_samples_leaf=40, random_state=7).fit(X_tr, y_tr)
    p_tr, p_te = model.predict_proba(X_tr)[:, 1], model.predict_proba(X_te)[:, 1]
    print(f"AUC train {roc_auc_score(y_tr, p_tr):.3f} | test {roc_auc_score(y_te, p_te):.3f} (0.5 = coin flip)")
    thr = float(np.quantile(p_tr, 0.97))   # buy only the top 3% of scores, threshold set on TRAIN data
    print(f"Buy threshold (top 3% on training data): {thr:.3f}")
    score = {(k, i): p for (k, i), p in zip(te_index, p_te)}
    for name, rule in [
        ("Coin model (top 3%)", lambda k, i: score.get((k, i), 0) >= thr),
        ("Buy every chance (baseline)", lambda k, i: (k, i) in score),
        ("BASE BREAK rule", lambda k, i: basebreak.entry_signal(coins[k]["candles"], i, coins[k]["supply"],
                                                                 basebreak.BaseRules())[0]),
    ]:
        r = simulate(coins, rule)
        if r["trades"]:
            print(f"  {name:28} {r['trades']:5} trades | won {r['wins'] / r['trades']:.0%} | "
                  f"${r['put']:,.0f} in -> ${r['got']:,.0f} out ({100 * (r['got'] / r['put'] - 1):+.1f}%) | "
                  f"best: " + ", ".join(f"{n} ${b:.0f}" for b, n in r["best"][:3]))
        else:
            print(f"  {name:28} no trades")
    imp = sorted(zip(model.feature_importances_, coinmodel.FEATURES), reverse=True)
    print("What the model leans on: " + ", ".join(f"{n} {v:.0%}" for v, n in imp[:6]))
    if out:
        prior = float(model.init_.class_prior_[1])
        spec = {"features": coinmodel.FEATURES, "init": math.log(prior / (1 - prior)),
                "learning_rate": model.learning_rate, "threshold": thr,
                "trained_until": cutoff, "coins": len(coins), "examples": int(len(y_tr)),
                "trees": [{"left": t.tree_.children_left.tolist(), "right": t.tree_.children_right.tolist(),
                           "feature": t.tree_.feature.tolist(), "threshold": t.tree_.threshold.tolist(),
                           "value": [float(v[0][0]) for v in t.tree_.value]} for t in model.estimators_[:, 0]]}
        out.write_text(json.dumps(spec))
        mine = coinmodel.Model(spec)
        diffs = [abs(mine.predict(list(x)) - p) for x, p in zip(X_te[:500], p_te[:500])]
        print(f"Exported {len(spec['trees'])} trees to {out}; app predictor matches scikit-learn to within {max(diffs):.2e}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None)
