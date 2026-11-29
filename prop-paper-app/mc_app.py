"""Challenge pass odds using the REAL app engine (whole MNQ contracts, commission, slippage, wide-day skips).
1) Run the engine once on the replay data with 1 contract per trade to get, for every trading day, either no trade
   or (risk per contract, P&L per contract).
2) Monte Carlo: build 60-day challenges by resampling whole trading days; size each trade with PropGuard exactly as
   the app does (risk $ / risk per contract, cut to the rule room, capped)."""
import csv, json, random, sys
from pathlib import Path
from engine import Engine, Bar, AccountCfg, Costs
from prop_engine import PropRules, PropGuard

HERE = Path(__file__).resolve().parent
CSV = HERE.parent / "mt5-scalper/backtest/idx" / (sys.argv[1] if len(sys.argv) > 1 else "qqq_5m_1y.csv")


def day_outcomes(cfg):
    bars = [Bar(r["t"][:16], float(r["o"]), float(r["h"]), float(r["l"]), float(r["c"])) for r in csv.DictReader(open(CSV))]
    e = Engine([AccountCfg("X", 1e9)], PropRules(start=1e9, profit_target=1e12, max_drawdown=1e12, daily_loss_limit=1e12,
                                                   consistency=0, max_contracts_nq=10**6),
               cfg.get("nq_per_qqq", 41.0), Costs(**cfg.get("costs", {})), 0, log=lambda m: None)
    e.accts[0].guard.size = lambda risk, pts, pv=2.0: 1            # 1 contract -> per-contract outcomes
    first_live = None
    for i, b in enumerate(bars):
        e.on_bar(b)
        if first_live is None and e.s.n >= 1600: first_live = b.t[:10]
    days = sorted({b.t[:10] for b in bars if b.t[:10] >= first_live})
    trades = {t["entry_t"][:10]: (t["risk_per_contract"], t["pnl_per_contract"]) for t in e.accts[0].trades}
    return [trades.get(d) for d in days]


def mc(outcomes, risk, rules, runs=20000, max_days=60, min_room=150, seed=11):
    rnd = random.Random(seed); res = {"PASSED": 0, "FAILED": 0, "STUCK": 0, "TIMEOUT": 0}; dp = []
    for _ in range(runs):
        g = PropGuard(rules)
        for d in range(max_days):
            o = rnd.choice(outcomes)
            if o and g.can_trade():
                n = g.size(risk, o[0] / 2.0, 2.0)
                if n > 0: g.on_trade(n * o[1])
            g.on_close_day()
            if g.status == "ACTIVE" and g.bal - g.floor < min_room: g.status = "STUCK"
            if g.status != "ACTIVE": break
        st = g.status if g.status != "ACTIVE" else "TIMEOUT"; res[st] += 1
        if st == "PASSED": dp.append(d + 1)
    out = {k: round(v / runs * 100, 1) for k, v in res.items()}
    out["median_days"] = sorted(dp)[len(dp) // 2] if dp else None
    return out


if __name__ == "__main__":
    cfg = json.loads((HERE / "config.json").read_text()); rules = PropRules(**cfg["rules"])
    oc = day_outcomes(cfg); tr = [o for o in oc if o]
    print(f"{len(oc)} tradable days, {len(tr)} trades; per contract: avg risk ${sum(o[0] for o in tr)/len(tr):.0f}, "
          f"avg P&L ${sum(o[1] for o in tr)/len(tr):+.0f}, win {sum(o[1]>0 for o in tr)/len(tr)*100:.0f}%")
    print(f"{'risk/trade':>10} {'pass%':>6} {'fail%':>6} {'stuck%':>7} {'timeout%':>8} {'median days':>12}")
    for r in (300, 500, 750, 1000):
        p = mc(oc, r, rules, min_room=cfg.get("min_room", 150))
        print(f"${r:>9} {p['PASSED']:6} {p['FAILED']:6} {p['STUCK']:7} {p['TIMEOUT']:8} {str(p['median_days']):>12}")
