"""Rank prop firms for a frozen strategy.
For each firm plan in firms/firm_rules.json:
  - rolling challenge starts on every tradable day (real day order, no resampling), run until PASSED / FAILED / STUCK
    or the data ends (OPEN); no time limit unless the firm has one;
  - intraday rules use each trade's worst/best excursion (MAE/MFE): the peak is applied first, then the trough (worst case);
  - STUCK = room above the floor < typical 1-contract risk (median), the same for every firm;
  - zero-edge baseline: the same trades with the mean R removed (so a lenient firm does not look good on luck);
  - fees: one-time fee per attempt, or the monthly fee x months used; plus activation on pass.
Outputs pass/fail/stuck/open %, the edge over baseline, and expected fees per funded account.
Usage: python firm_sim.py [data_csv] [--holdout]"""
import json, math, statistics, sys
from pathlib import Path
from engine import Bar
from prop_engine import PropRules, PropGuard
import variants

HERE = Path(__file__).resolve().parent
FROZEN = dict(vol_max=0.016)            # frozen strategy: candidate F (selected on discovery only)
RISKS = (500, 750, 1000)


def day_records(bars, **kw):
    tr = variants.per_contract_trades(bars, **dict(FROZEN, **kw))
    days = sorted({b.t[:10] for b in bars})
    first = tr[0]["entry_t"][:10] if tr else days[0]
    by = {t["entry_t"][:10]: t for t in tr}
    return [by.get(d) for d in days if d >= first]


def zero_edge(recs):
    r = [t["pnl_per_contract"] / t["risk_per_contract"] for t in recs if t]
    m = sum(r) / len(r)
    return [dict(t, pnl_per_contract=t["pnl_per_contract"] - m * t["risk_per_contract"]) if t else None for t in recs]


def rules_of(f):
    return PropRules(start=50_000, profit_target=f["target"], max_drawdown=f["max_loss"],
                     daily_loss_limit=f.get("dll") or 1e12, consistency=f.get("eval_consistency") or 0,
                     max_contracts_nq=f.get("max_contracts_mini") or 5, lock_offset=f.get("lock_offset") or 0,
                     dd_type=f.get("dd_type") or "eod", dll_type=f.get("dll_type") or "soft")


def attempt(recs, start, rules, risk, stuck_room, max_days=None):
    g = PropGuard(rules); days = 0
    for t in recs[start:]:
        days += 1
        if t and g.can_trade():
            n = g.size(risk, t["risk_per_contract"] / 2.0, 2.0)
            if n > 0:
                g.mark(g.bal + n * t.get("mfe_per_contract", 0), g.bal - n * min(t.get("mae_per_contract", 0), t["risk_per_contract"]))
                if g.status == "ACTIVE": g.on_trade(n * t["pnl_per_contract"])
        g.on_close_day()
        if g.status == "ACTIVE" and g.bal - g.floor < stuck_room: g.status = "STUCK"
        if g.status != "ACTIVE" or (max_days and days >= max_days): break
    return (g.status if g.status != "ACTIVE" else "OPEN"), days


def evaluate(recs, f, risk, stuck_room):
    rules = rules_of(f); res = {"PASSED": 0, "FAILED": 0, "STUCK": 0, "OPEN": 0}; cost = 0.0; n = 0
    for s in range(len(recs) - 20):
        st, days = attempt(recs, s, rules, risk, stuck_room, f.get("time_limit_days"))
        res[st] += 1; n += 1
        months = math.ceil(days / 21)
        cost += f["fee"] * (months if f["fee_type"] == "monthly" else 1) + (f.get("activation_fee") or 0) * (st == "PASSED")
    p = {k: v / n * 100 for k, v in res.items()}
    p["cost_per_pass"] = cost / res["PASSED"] if res["PASSED"] else float("inf")
    return p


def main():
    holdout = "--holdout" in sys.argv
    path = (HERE.parent / "mt5-scalper/backtest/idx" / ("holdout/qqq_5m_holdout.csv" if holdout else "qqq_5m_1y.csv"))
    bars = variants.load(path)
    firms = json.loads((HERE / "firms/firm_rules.json").read_text())
    recs = day_records(bars); z = zero_edge(recs)
    tr = [t for t in recs if t]
    stuck = statistics.median(t["risk_per_contract"] for t in tr)
    out = [f"# Firm ranking - frozen strategy F, {'HOLDOUT ' if holdout else ''}data {path.name} ({len(recs)} days, {len(tr)} trades)",
           f"STUCK room threshold = median 1-contract risk ${stuck:,.0f}. Rolling starts, real day order.", "",
           "| Firm / plan | Risk | Pass % | Fail % | Stuck % | Open % | Zero-edge pass % | Edge (pp) | Fees per funded |",
           "|---|---|---|---|---|---|---|---|---|"]
    rows = []
    for f in firms:
        if not f.get("target") or not f.get("max_loss") or f.get("fee") is None: continue
        for risk in RISKS:
            a = evaluate(recs, f, risk, stuck); b = evaluate(z, f, risk, stuck)
            rows.append((a["cost_per_pass"], f"| {f['firm']} {f['plan']} | ${risk} | {a['PASSED']:.1f} | {a['FAILED']:.1f} | "
                         f"{a['STUCK']:.1f} | {a['OPEN']:.1f} | {b['PASSED']:.1f} | {a['PASSED']-b['PASSED']:+.1f} | "
                         f"{'$'+format(a['cost_per_pass'], ',.0f') if a['cost_per_pass'] != float('inf') else 'n/a'} |"))
    out += [r for _, r in sorted(rows)]
    txt = "\n".join(out); print(txt)
    (HERE / "firms" / ("ranking_holdout.md" if holdout else "ranking.md")).write_text(txt + "\n")


if __name__ == "__main__":
    main()
