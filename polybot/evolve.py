"""Population-based PPO: generations of bots that train, get scored on later unseen data,
and the best ones breed (gene crossover) and mutate. One niche per price band, so the final
roster holds a specialist bot for each range of entry prices.

  python -m polybot.evolve run [generations]   train + select on train/validation
  python -m polybot.evolve test                score the final roster ONCE on the newest 20%
"""
from __future__ import annotations
import json, pickle, sys, time
from pathlib import Path
import numpy as np
from . import dataset, env, ppo, metrics

OUT = Path("params/evo")
BANDS = [(0.05, 0.35), (0.35, 0.55), (0.55, 0.75), (0.75, 0.95)]   # price paid per share
PER_NICHE = 4
VAL_HS = 0.02          # validation charges a 2c half-spread: stricter than training
MIN_TRADES = 300
FOLDS = 3              # validation split into 3 chronological periods; fitness = worst period


def load_split(tf="5m"):
    df = dataset.load(tf)
    df = df[df["t"].map(len) >= 3].reset_index(drop=True)
    t0, close = env.cb_grid()
    d = env.tensors(df, t0, close, dataset.SECS[tf])
    keep = d["mask"].any(1)
    d = {k: v[keep] for k, v in d.items()}
    n = len(d["up_won"]); a, b = int(n * 0.6), int(n * 0.8)
    cut = lambda lo, hi: {k: v[lo:hi] for k, v in d.items()}
    tr, va, te = cut(0, a), cut(a, b), cut(b, n)
    m = tr["mask"]
    mu = tr["obs"][m].mean(0); sd = tr["obs"][m].std(0) + 1e-6      # normalisation from train only
    return tr, va, te, (mu.astype(np.float32), sd.astype(np.float32))


def new_genes(rng, band):
    return {"lo": band[0], "hi": band[1], "lr": float(10 ** rng.uniform(-3.7, -2.7)),
            "ent": float(10 ** rng.uniform(-3, -1.5)), "hs": float(rng.choice([0.01, 0.015, 0.02, 0.03])),
            "tmin": float(rng.choice([-90, 0, 60])), "tmax": float(rng.choice([150, 210, 280])),
            "loss_aversion": float(rng.choice([0.0, 0.1, 0.25]))}


def mutate(g, rng):
    g = dict(g)
    if rng.random() < 0.5: g["lr"] = float(np.clip(g["lr"] * rng.choice([0.7, 1.4]), 5e-5, 5e-3))
    if rng.random() < 0.5: g["ent"] = float(np.clip(g["ent"] * rng.choice([0.6, 1.6]), 1e-4, 0.1))
    if rng.random() < 0.3: g["hs"] = float(rng.choice([0.01, 0.015, 0.02, 0.03]))
    if rng.random() < 0.3: g["tmin"] = float(rng.choice([-90, 0, 60]))
    if rng.random() < 0.3: g["tmax"] = float(rng.choice([150, 210, 280]))
    if rng.random() < 0.3: g["loss_aversion"] = float(rng.choice([0.0, 0.1, 0.25]))
    return g


def breed(pa, pb, rng):
    """Child: each gene from either parent, network from the fitter parent plus small noise."""
    genes = {k: (pa if rng.random() < 0.5 else pb)["genes"][k] for k in pa["genes"]}
    genes["lo"], genes["hi"] = pa["genes"]["lo"], pa["genes"]["hi"]
    w = {k: v + rng.standard_normal(v.shape).astype(np.float32) * 0.01 * (np.abs(v).mean() + 1e-3)
         for k, v in pa["w"].items()}
    genes = mutate(genes, rng)
    return {"genes": genes, "w": w, "opt": ppo.Adam(w, genes["lr"]), "born": pa.get("gen", 0), "parents": [pa["id"], pb["id"]]}


def fitness(s, folds=None):
    if s["trades"] < MIN_TRADES:
        return -1e6 + s["trades"]
    base = s["pnl_usd"] - 0.5 * s["max_drawdown_usd"]
    if folds:                                   # must hold up in every period, not one lucky stretch
        return min(min(f["pnl_usd"] for f in folds) * FOLDS, base)
    return base


def fold_stats(a, va, stats):
    n = len(va["up_won"]); cuts = np.linspace(0, n, FOLDS + 1).astype(int)
    return [ppo.evaluate(a["w"], {k: v[cuts[i]:cuts[i + 1]] for k, v in va.items()}, a["genes"], stats, VAL_HS)
            for i in range(FOLDS)]


def run(generations=12, iters=6, seed=11):
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    tr, va, te, stats = load_split()
    print(f"turns: train {len(tr['up_won'])}  validation {len(va['up_won'])}  test {len(te['up_won'])} (untouched)", flush=True)
    pop, nid = [], 0
    for ni, band in enumerate(BANDS):
        for _ in range(PER_NICHE):
            g = new_genes(rng, band); w = ppo.init(rng)
            pop.append({"id": nid, "niche": ni, "genes": g, "w": w, "opt": ppo.Adam(w, g["lr"]), "gen": 0, "parents": []}); nid += 1
    log = []
    for gen in range(1, generations + 1):
        t = time.time()
        for a in pop:
            a["opt"].lr = a["genes"]["lr"]
            for _ in range(iters):
                ppo.train_iter(a["w"], a["opt"], tr, a["genes"], stats, rng)
            a["val"] = ppo.evaluate(a["w"], va, a["genes"], stats, VAL_HS)
            a["folds"] = fold_stats(a, va, stats)
            a["fit"] = fitness(a["val"], a["folds"])
        row = {"gen": gen, "niches": []}
        nxt = []
        for ni in range(len(BANDS)):
            grp = sorted([a for a in pop if a["niche"] == ni], key=lambda a: -a["fit"])
            b = grp[0]
            row["niches"].append({"band": BANDS[ni], "best_id": b["id"], "fit": round(b["fit"], 2),
                                  **{k: round(b["val"][k], 4) for k in ("trades", "win_rate", "pnl_usd", "profit_factor", "max_drawdown_usd")}})
            elites = grp[:2]; nxt += elites                         # top half survives unchanged
            for _ in range(PER_NICHE - 2):                          # bottom half replaced by children
                c = breed(elites[0], elites[1], rng); c.update(id=nid, niche=ni, gen=gen); nid += 1
                nxt.append(c)
        pop = nxt
        row["secs"] = round(time.time() - t, 1); log.append(row)
        print(json.dumps(row), flush=True)
        from . import activity
        activity.record("training", f"generation {gen} done", **row)
        (OUT / "gen_log.json").write_text(json.dumps(log, indent=1))
        _save(pop, stats)
    return pop


def _save(pop, stats):
    roster = []
    for ni in range(len(BANDS)):
        grp = [a for a in pop if a["niche"] == ni and "val" in a]
        if not grp:
            continue
        b = max(grp, key=lambda a: a["fit"])
        ok = (b["val"]["trades"] >= MIN_TRADES and b["val"]["profit_factor"] > 1.05
              and all(f["pnl_usd"] > 0 for f in b.get("folds", [])))
        roster.append({"id": b["id"], "niche": ni, "genes": b["genes"], "w": b["w"], "val": b["val"], "fit": b["fit"],
                       "folds": [{k: f[k] for k in ("trades", "pnl_usd", "profit_factor")} for f in b.get("folds", [])],
                       "active": bool(ok)})
    with open(OUT / "roster.pkl", "wb") as f:
        pickle.dump({"roster": roster, "stats": stats, "feats": env.FEATS}, f)
    (OUT / "roster.json").write_text(json.dumps([{k: v for k, v in r.items() if k != "w"} for r in roster], indent=1))


def roster_decide(R, d, hs):
    """Ensemble: at each turn the earliest entry among active bots wins; ties go to the bot with better validation fitness."""
    N = len(d["up_won"])
    best_step = np.full(N, 99); act = np.zeros(N, int); who = np.full(N, -1)
    tables = env.pnl_tables(d["price"], d["up_won"], hs)
    for r in sorted([r for r in R["roster"] if r["active"]], key=lambda r: -r["fit"]):
        s, a, _, _ = ppo.decide(r["w"], d, r["genes"], R["stats"], hs)
        better = (s >= 0) & (s < best_step)
        best_step[better] = s[better]; act[better] = a[better]; who[better] = r["niche"]
    step = np.where(best_step < 99, best_step, -1)
    return step, act, who, tables


def test(label="test_result"):
    """Round 1 used this slice once (test_result_round1.json). Later rounds are SECOND LOOKS:
    the slice is no longer unseen, so their results are labelled contaminated."""
    out = OUT / f"{label}.json"
    if out.exists():
        sys.exit(f"{out} already exists; refusing to re-run")
    R = pickle.load(open(OUT / "roster.pkl", "rb"))
    tr, va, te, _ = load_split()
    res = {"turns": int(len(te["up_won"])), "from": int(te["start"][0]), "to": int(te["start"][-1]),
           "active_bots": [r["niche"] for r in R["roster"] if r["active"]], "roster": {}, "per_bot": {}, "baselines": {}}
    for hs in (0.01, 0.02, 0.03):
        step, act, who, tables = roster_decide(R, te, hs)
        res["roster"][f"spread_{int(hs*100)}c"] = ppo.trade_stats(step, act, tables)[0]
        if hs == 0.02:
            # Stress: same decisions, but filled at the NEXT price point (~1 min later) + 2c.
            nxt = np.minimum(step + 1, te["mask"].shape[1] - 1)
            ok = (step >= 0) & te["mask"][np.arange(len(step)), nxt]
            dstep = np.where(ok, nxt, -1)
            res["roster"]["spread_2c_fill_delayed_one_point"] = ppo.trade_stats(dstep, act * ok, tables)[0]
            for r in R["roster"]:
                res["per_bot"][f"band_{r['genes']['lo']}-{r['genes']['hi']}"] = {
                    "active": r["active"], **ppo.evaluate(r["w"], te, r["genes"], R["stats"], hs)}
            # baselines at the same costs
            ru, rd, cu, cd = tables
            k = np.argmax(te["mask"] & (te["t"] >= 0), 1); i = np.arange(len(k))
            fav_up = te["price"][i, k] >= 0.5
            res["baselines"]["never_trade"] = {"pnl_usd": 0.0, "trades": 0}
            res["baselines"]["always_favourite_at_first_point"] = metrics.summarize(np.where(fav_up, ru[i, k], rd[i, k]).tolist()).as_dict()
            res["baselines"]["always_underdog_at_first_point"] = metrics.summarize(np.where(fav_up, rd[i, k], ru[i, k]).tolist()).as_dict()
    res["note"] = ("FIRST LOOK: clean out-of-sample" if label == "test_result_round1" else
                   "SECOND LOOK: this slice was already seen in round 1; treat as contaminated, not proof")
    out.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(int(sys.argv[2]) if len(sys.argv) > 2 else 12)
    else:
        test(sys.argv[2] if len(sys.argv) > 2 else "test_result")
