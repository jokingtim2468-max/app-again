"""Pre-registered strategy candidates (written down BEFORE looking at results). Selection = mean R per trade and t-stat
on the DISCOVERY period only (2025-09-11 .. 2026-04-13). The later period is reported but must not drive the choice.
The sealed holdout (holdout/qqq_5m_holdout.csv) is NOT touched here.

Candidates and the market reason for each:
  A base        : 30-min ORB + swing EMA, stop at the far side of the range, 2R target, flat at close.
  B no_target   : same, no target (hold to close). Reason: 106/155 trades already exit at the close; the target only cuts winners.
  C mid_stop    : stop at the range midpoint. Reason: a breakout that falls back halfway into the range has failed; tighter stop = more contracts per $ risk.
  D or15        : 15-minute opening range. Reason: earlier signal captures more of the trend day.
  E morning     : entries only before 12:00. Reason: opening-drive momentum fades by midday; late breaks are noise.
  F vol_filter  : skip days when the prior-20-day average range > 1.6%. Reason: breakouts fail in choppy high-vol regimes.
Prior variants already tried this session (multiple-testing context): MT5 EMA scalper x3, mean-reversion fade, swing fractal
x2, turtle x6 markets, micro-scalp, RSI2 x6, ORB x4, TJR x16, NY-ORB grid x32, NQ swing improvements x5 -> about 80 configurations."""
import csv, json, math, sys
from pathlib import Path
from engine import Engine, Bar, AccountCfg, Costs
from prop_engine import PropRules

HERE = Path(__file__).resolve().parent
CFG = json.loads((HERE / "config.json").read_text())
CANDIDATES = {"A base": {}, "B no_target": dict(rr=None), "C mid_stop": dict(stop_mode="mid"), "D or15": dict(or_end="09:45"),
              "E morning": dict(last_entry="12:00"), "F vol_filter": dict(vol_max=0.016)}
DISCOVERY_END = "2026-04-14"


def per_contract_trades(bars, **kw):
    e = Engine([AccountCfg("X", 1e9)], PropRules(start=1e9, profit_target=1e12, max_drawdown=1e12, daily_loss_limit=1e12,
                                                   consistency=0, max_contracts_nq=10**6),
               kw.pop("k", CFG["nq_per_qqq"]), Costs(**CFG["costs"]), 0, log=lambda m: None, **kw)
    e.accts[0].guard.size = lambda risk, pts, pv=2.0: 1
    for b in bars: e.on_bar(b)
    return e.accts[0].trades


def summ(tr):
    r = [t["pnl_per_contract"] / t["risk_per_contract"] for t in tr if t["risk_per_contract"] > 0]
    if len(r) < 2: return dict(n=len(r), meanR=0, t=0, win=0)
    m = sum(r) / len(r); sd = (sum((x - m) ** 2 for x in r) / (len(r) - 1)) ** .5
    return dict(n=len(r), meanR=m, t=m / (sd / len(r) ** .5), win=sum(x > 0 for x in r) / len(r) * 100)


def load(path):
    return [Bar(r["t"][:16], float(r["o"]), float(r["h"]), float(r["l"]), float(r["c"])) for r in csv.DictReader(open(path))]


if __name__ == "__main__":
    bars = load(HERE.parent / "mt5-scalper/backtest/idx/qqq_5m_1y.csv")
    out = ["| Candidate | Discovery n | Discovery meanR | Discovery t | Later n | Later meanR | Later t |", "|---|---|---|---|---|---|---|"]
    for name, kw in CANDIDATES.items():
        tr = per_contract_trades(bars, **kw)
        a = summ([t for t in tr if t["entry_t"] < DISCOVERY_END]); b = summ([t for t in tr if t["entry_t"] >= DISCOVERY_END])
        out.append(f"| {name} | {a['n']} | {a['meanR']:+.3f} | {a['t']:.2f} | {b['n']} | {b['meanR']:+.3f} | {b['t']:.2f} |")
    print("\n".join(out)); (HERE / "variants_results.md").write_text("\n".join(out) + "\n")
