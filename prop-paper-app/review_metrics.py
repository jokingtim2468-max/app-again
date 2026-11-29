"""Trading-review-loop metrics (profitability gate). Strategy run on a plain $50,000 account risking a fixed $500
(1%) per trade, with no prop limits, so the strategy itself is measured. All results are NET of commission and slippage.
Reports: in-sample (1st half) / out-of-sample (2nd half) / buy-and-hold QQQ benchmark, quarterly walk-forward windows,
and +/-20% parameter sensitivity. Usage: python review_metrics.py [--vol-filter]"""
import csv, json, math, sys
from collections import OrderedDict
from pathlib import Path
from engine import Engine, Bar, AccountCfg, Costs
from prop_engine import PropRules

HERE = Path(__file__).resolve().parent
CSV = HERE.parent / "mt5-scalper/backtest/idx/qqq_5m_1y.csv"
CFG = json.loads((HERE / "config.json").read_text())
START, RISK = 50_000.0, 500.0
BARS = [Bar(r["t"][:16], float(r["o"]), float(r["h"]), float(r["l"]), float(r["c"])) for r in csv.DictReader(open(CSV))]
WARM_DAY = None


def run(ema_n=1560, rr=2.0, vol_max=None, slip_mult=1.0, k=None, extra_comm=0.0):
    c = dict(CFG["costs"]); c = {kk: (v * slip_mult if "slip" in kk else v) for kk, v in c.items()}
    c["commission_rt"] += extra_comm
    e = Engine([AccountCfg("X", RISK)], PropRules(start=START, profit_target=1e12, max_drawdown=1e12, daily_loss_limit=1e12,
                                                   consistency=0, max_contracts_nq=10**6),
               k or CFG["nq_per_qqq"], Costs(**c), 0, log=lambda m: None, ema_n=ema_n, rr=rr, vol_max=vol_max)
    for b in BARS: e.on_bar(b)
    return e.accts[0].trades


def stats(trades, d0, d1, start=START):
    tr = [t for t in trades if d0 <= t["exit_t"][:10] < d1]
    days = sorted({b.t[:10] for b in BARS if d0 <= b.t[:10] < d1})
    pnl_by_day = OrderedDict((d, 0.0) for d in days)
    for t in tr: pnl_by_day[t["exit_t"][:10]] += t["pnl"]
    eq, pk, dd, rets = start, start, 0.0, []
    for d, p in pnl_by_day.items():
        rets.append(p / eq); eq += p; pk = max(pk, eq); dd = max(dd, 1 - eq / pk)
    m = sum(rets) / len(rets) if rets else 0; sd = (sum((r - m) ** 2 for r in rets) / max(len(rets) - 1, 1)) ** .5
    ddu = 0.0; e2 = start; p2 = start
    for p in pnl_by_day.values(): e2 += p; p2 = max(p2, e2); ddu = max(ddu, p2 - e2)
    return dict(ret=(eq / start - 1) * 100, mdd=dd * 100, ddu=ddu, sharpe=(m / sd * math.sqrt(252)) if sd else 0, trades=len(tr),
                win=(sum(t["pnl"] > 0 for t in tr) / len(tr) * 100) if tr else 0, fees=sum(t.get("fees", 0) for t in tr))


def bh(d0, d1):
    bs = [b for b in BARS if d0 <= b.t[:10] < d1]
    if not bs: return dict(ret=0, mdd=0, ddu=0, sharpe=0, trades=1, win=0, fees=0)
    eq0 = bs[0].o; closes = {}
    for b in bs: closes[b.t[:10]] = b.c
    cl = [eq0] + list(closes.values())                     # same basis as the strategy: daily, from the first open
    rets = [cl[i] / cl[i - 1] - 1 for i in range(1, len(cl))]
    pk = eq0; dd = 0
    for c in cl: pk = max(pk, c); dd = max(dd, 1 - c / pk)  # end-of-day drawdown, like the strategy
    m = sum(rets) / len(rets); sd = (sum((r - m) ** 2 for r in rets) / (len(rets) - 1)) ** .5
    return dict(ret=(bs[-1].c / eq0 - 1) * 100, mdd=dd * 100, ddu=dd * START, sharpe=m / sd * math.sqrt(252), trades=1, win=0, fees=0)


def row(name, s):
    return f"| {name} | {s['ret']:+.2f}% | {s['mdd']:.2f}% (${s['ddu']:,.0f}) | {s['sharpe']:.2f} | {s['trades']} | {s['win']:.0f}% | ${s['fees']:,.0f} |"


if __name__ == "__main__":
    vf = 0.016 if "--vol-filter" in sys.argv else None
    trades = run(vol_max=vf)
    first_trade = trades[0]["exit_t"][:10]
    days = sorted({b.t[:10] for b in BARS if b.t[:10] >= first_trade}); mid = days[len(days) // 2]; end = "9999"
    H = "| Period | Return | Max DD (EOD) | Sharpe (daily, x sqrt 252) | Trades | Win | Fees |\n|---|---|---|---|---|---|---|"
    out = [f"# Results ({'with' if vf else 'without'} volatility filter)", f"Data: QQQ 5m {days[0]} to {days[-1]} "
           f"({len(days)} trading days after warm-up). $50,000 account, $500 fixed risk/trade, MNQ via QQQ x{CFG['nq_per_qqq']}, "
           f"costs {CFG['costs']}.", "", "## In-sample / out-of-sample / benchmark", H,
           row(f"In-sample {days[0]}..{mid}", stats(trades, days[0], mid)),
           row(f"Out-of-sample {mid}..{days[-1]}", stats(trades, mid, end)),
           row("Full period", stats(trades, days[0], end)),
           row("Buy & hold QQQ (unlevered), out-of-sample", bh(mid, end)),
           row("Buy & hold QQQ, full period", bh(days[0], end)), "", "## Quarterly calendar windows (one fixed-parameter run sliced by date; NOT a re-fitted walk-forward). Each window restarts at $50,000, so % drawdowns are per window; $ drawdowns compare directly.", H]
    q = [days[i] for i in range(0, len(days), 63)] + [end]
    wins = 0
    for i in range(len(q) - 1):
        s = stats(trades, q[i], q[i + 1]); b = bh(q[i], q[i + 1]); wins += s["ret"] > 0
        out.append(row(f"{q[i]}..{q[i+1] if q[i+1] != end else days[-1]} (B&H {b['ret']:+.1f}%)", s))
    out += [f"Profitable windows: {wins}/{len(q)-1}", "", "## Parameter sensitivity (full period)", H]
    for name, kw in [("base", {}), ("EMA -20% (1248)", dict(ema_n=1248)), ("EMA +20% (1872)", dict(ema_n=1872)),
                     ("target 1.6R", dict(rr=1.6)), ("target 2.4R", dict(rr=2.4)), ("slippage x2", dict(slip_mult=2.0)),
                     ("NQ/QQQ ratio 37", dict(k=37.0)), ("NQ/QQQ ratio 45", dict(k=45.0)), ("commission +$2/contract", dict(extra_comm=2.0))]:
        out.append(row(name, stats(run(vol_max=vf, **kw), days[0], end)))
    if vf:
        for name, v in [("vol filter 1.3%", 0.013), ("vol filter 1.9%", 0.019)]:
            out.append(row(name, stats(run(vol_max=v), days[0], end)))
    txt = "\n".join(out); print(txt)
    (HERE / "review").mkdir(exist_ok=True)
    (HERE / "review" / ("results_volfilter.md" if vf else "results.md")).write_text(txt + "\n")
