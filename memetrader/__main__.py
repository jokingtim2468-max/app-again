"""CLI: python -m memetrader fetch | evolve [--mode small|growth] """
import argparse, json, os
import numpy as np
from . import data, features
from .evolve import evolve, describe, MODES
from .backtest import evaluate
from .log import get_logger

log = get_logger()


def main():
    ap = argparse.ArgumentParser(prog="memetrader")
    ap.add_argument("cmd", choices=["fetch", "evolve", "rl", "watch"])
    ap.add_argument("--mode", choices=list(MODES), default="small")
    ap.add_argument("--gens", type=int, default=40); ap.add_argument("--pop", type=int, default=60)
    ap.add_argument("--data", default="data"); ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--hours", type=float, default=None)
    a = ap.parse_args()
    if a.cmd == "fetch":
        data.fetch_all(out=a.data); return
    if a.cmd == "watch":
        from . import watcher; watcher.run(hours=a.hours); return
    loaded = {s: v for s, v in data.load(a.data).items() if len(v[0]) >= 1500}  # need long history to share a window
    # 1) same start + end for every coin: keep only the shared time window
    start = max(df["ts"].min() for df, _ in loaded.values())
    end = min(df["ts"].max() for df, _ in loaded.values())
    aligned = {s: (df[(df.ts >= start) & (df.ts <= end)].reset_index(drop=True), m) for s, (df, m) in loaded.items()}
    aligned = {s: v for s, v in aligned.items() if len(v[0]) >= 300}
    # 2) split by COIN, fixed shuffle: test coins are never seen during evolution
    names = sorted(aligned); np.random.default_rng(1234).shuffle(names)
    k = len(names) // 2
    train_names, test_names = sorted(names[:k]), sorted(names[k:])
    build = lambda ns: [(features.build(aligned[n][0]), aligned[n][0], aligned[n][1]) for n in ns]
    coins, unseen = build(train_names), build(test_names)
    log.info("window %s -> %s | train=%s | test(unseen)=%s", start, end, train_names, test_names)
    if a.cmd == "rl":
        from . import rl
        W, fit = rl.breed_and_train(coins, 20.0, gens=a.gens, seed=a.seed, log=log.info)
        res = {}
        for cap in (20.0, 100.0, 1000.0):
            f = rl.score(W, unseen, cap)
            hold = [df["close"].iloc[-1] / df["close"].iloc[0] for _, df, _ in unseen]
            res[f"${cap:g}"] = {"per_coin_final": dict(zip(test_names, np.round(f, 2).tolist())),
                                "avg_final": round(float(f.mean()), 2),
                                "buy_and_hold_avg_final": round(float(np.mean(hold) * cap), 2)}
        os.makedirs("results", exist_ok=True)
        rep = {"train_coins": train_names, "unseen_test_coins": test_names, "train_fitness": fit, "test": res}
        json.dump({**rep, "W": W.tolist()}, open("results/rl_policy.json", "w"), indent=1)
        print(json.dumps(rep, indent=1)); return
    g, fit, hist = evolve(coins, a.mode, a.pop, a.gens, seed=a.seed, end=1.0)
    report = {"mode": a.mode, "train_coins": train_names, "unseen_test_coins": test_names,
              "bars_per_coin": len(coins[0][1]), "train_fitness": fit, "genome": g.tolist(), "rules": describe(g), "test": {}}
    for cap in MODES[a.mode] + ([100.0] if a.mode == "small" else []):
        r = evaluate(g, unseen, cap)  # evaluated ONCE on coins evolution never touched
        hold = [df["close"].iloc[-1] / df["close"].iloc[0] for _, df, _ in unseen]
        report["test"][f"${cap:g}"] = {
            "portfolio_avg_final": round(float(r[:, 0].mean()), 2),
            "median_final": round(float(np.median(r[:, 0])), 2),
            "coins_profitable": f"{int((r[:, 0] > cap).sum())}/{len(r)}",
            "avg_max_drawdown": f"{r[:, 1].mean():.1%}", "trades": int(r[:, 2].sum()),
            "win_rate": f"{r[:, 3].sum() / max(r[:, 2].sum(), 1):.1%}",
            "buy_and_hold_avg_final": round(float(np.mean(hold) * cap), 2)}
    os.makedirs("results", exist_ok=True)
    json.dump(report, open(f"results/{a.mode}.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in report.items() if k != "genome"}, indent=1))


if __name__ == "__main__":
    main()
