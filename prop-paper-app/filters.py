"""Which trades to avoid? Tag every trade the real engine takes (1 contract) with its conditions, then measure the
average R per bucket. Filters are judged on the FIRST half (discovery) and must also hold on the SECOND half
(validation) to count. Output: filters_results.txt"""
import csv, json, sys
from collections import defaultdict
from pathlib import Path
from engine import Engine, Bar, AccountCfg, Costs
from prop_engine import PropRules

HERE = Path(__file__).resolve().parent
CSV = HERE.parent / "mt5-scalper/backtest/idx/qqq_5m_1y.csv"
cfg = json.loads((HERE / "config.json").read_text())
bars = [Bar(r["t"][:16], float(r["o"]), float(r["h"]), float(r["l"]), float(r["c"])) for r in csv.DictReader(open(CSV))]

e = Engine([AccountCfg("X", 1e9)], PropRules(start=1e9, profit_target=1e12, max_drawdown=1e12, daily_loss_limit=1e12,
                                               consistency=0, max_contracts_nq=10**6),
           cfg["nq_per_qqq"], Costs(**cfg["costs"]), 0, log=lambda m: None)
e.accts[0].guard.size = lambda risk, pts, pv=2.0: 1
# per-day context computed only from information available at entry time
ctx = {}; day_open = {}; prev_close = None; cur = None; atr = []; rng = []
by_day = defaultdict(list)
for b in bars: by_day[b.t[:10]].append(b)
days = sorted(by_day); pc = None; dr = []
for d in days:
    bs = by_day[d]; o = bs[0].o
    orb = [x for x in bs if x.t[11:16] < "10:00"]
    orw = (max(x.h for x in orb) - min(x.l for x in orb)) / o if orb else None
    avg_dr = sum(dr[-20:]) / len(dr[-20:]) if dr else None          # prior 20-day average daily range %
    ctx[d] = dict(gap=(o - pc) / pc if pc else None, orw=orw, avg_dr=avg_dr)
    hi, lo = max(x.h for x in bs), min(x.l for x in bs); dr.append((hi - lo) / o); pc = bs[-1].c
for b in bars: e.on_bar(b)
T = []
for t in e.accts[0].trades:
    d = t["entry_t"][:10]; c = ctx[d]; r = t["pnl_per_contract"] / t["risk_per_contract"]
    from datetime import date
    wd = date.fromisoformat(d).weekday()
    T.append(dict(d=d, r=r, side=t["side"], hour=t["entry_t"][11:13], wd="MonTueWedThuFri"[wd*3:wd*3+3],
                  gap_dir=("gap with" if c["gap"] and ((c["gap"] > 0) == (t["side"] == "L")) else "gap against"),
                  gap_big=("gap>0.5%" if c["gap"] and abs(c["gap"]) > 0.005 else "gap<=0.5%"),
                  orw=("OR wide" if c["orw"] and c["avg_dr"] and c["orw"] > 0.5 * c["avg_dr"] else "OR normal/narrow"),
                  vol=("high-vol regime" if c["avg_dr"] and c["avg_dr"] > 0.016 else "low-vol regime"),
                  risk=("risk/contract>$500" if t["risk_per_contract"] > 500 else "risk/contract<=$500")))
half = T[len(T) // 2]["d"]
A = [t for t in T if t["d"] < half]; B = [t for t in T if t["d"] >= half]
out = [f"{len(T)} trades; discovery {T[0]['d']}..{half} (n={len(A)}), validation {half}..{T[-1]['d']} (n={len(B)})",
       f"ALL: discovery avgR {sum(t['r'] for t in A)/len(A):+.3f} | validation {sum(t['r'] for t in B)/len(B):+.3f}", ""]
out.append(f"{'feature':10} {'bucket':22} {'disc n':>6} {'disc avgR':>9} {'val n':>6} {'val avgR':>9}  verdict")
cands = []
for f in ("side", "hour", "wd", "gap_dir", "gap_big", "orw", "vol", "risk"):
    for v in sorted({t[f] for t in T}):
        a = [t["r"] for t in A if t[f] == v]; b = [t["r"] for t in B if t[f] == v]
        if len(a) < 8 or len(b) < 8: continue
        ma, mb = sum(a) / len(a), sum(b) / len(b)
        verdict = "AVOID (holds)" if ma < -0.05 and mb < 0 else ("KEEP (holds)" if ma > 0.15 and mb > 0 else
                  ("avoid? fails validation" if ma < -0.05 else ""))
        if verdict.startswith("AVOID"): cands.append((f, v))
        out.append(f"{f:10} {v:22} {len(a):6} {ma:+9.3f} {len(b):6} {mb:+9.3f}  {verdict}")
out.append("")
for f, v in cands:
    keepA = [t["r"] for t in A if t[f] != v]; keepB = [t["r"] for t in B if t[f] != v]
    out.append(f"Skip '{v}': discovery {sum(keepA)/len(keepA):+.3f}R (n={len(keepA)}) | validation {sum(keepB)/len(keepB):+.3f}R (n={len(keepB)})")
Path(HERE / "filters_results.txt").write_text("\n".join(out)); print("\n".join(out))
