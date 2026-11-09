"""In-sample fit -> timeframe choice -> frozen params -> ONE holdout evaluation.

Usage:  python -m polybot.research insample   (2021-01-01..2024-12-31, picks tf+params)
        python -m polybot.research holdout    (2025-01-01..yesterday, runs once; refuses if already run)
"""
from __future__ import annotations
import json, sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
import pandas as pd
from .data import coinbase
from . import backtest, signal, features, metrics

FEE = 0.07          # Gamma feeSchedule.rate on 2026-11-09
REF_ASK = 0.50      # in-sample has no real asks; compare at a fixed reference ask (stated, not a claim of fills)
GRID_RSI = (20, 25, 30, 35)
GRID_BB = (1.5, 2.0, 2.5, 3.0)
MIN_TRADES = 300
P = Path("params")


def load(start, end):
    parts, t = [], start
    while t < end:
        t2 = min(datetime(t.year + 1, 1, 1, tzinfo=timezone.utc), end)
        parts.append(coinbase.fetch_1m(t, t2))
        t = t2
    df = pd.concat(parts).sort_index()
    return df[~df.index.duplicated()]


def evaluate(df1m, tf, p):
    rule = {"5m": "5min", "15m": "15min"}[tf]
    bars = coinbase.resample(df1m, rule)
    bars["up_won"] = backtest.twap_outcomes(df1m, rule).reindex(bars.index)
    bars = bars.dropna()
    tr, s = backtest.run(bars, p, REF_ASK, fee_rate=FEE, outcome_col="up_won")
    return tr, s


def insample():
    df = load(datetime(2021, 1, 1, tzinfo=timezone.utc), datetime(2025, 1, 1, tzinfo=timezone.utc))
    rows = []
    for tf in ("5m", "15m"):
        for r in GRID_RSI:
            for b in GRID_BB:
                _, s = evaluate(df, tf, signal.Params(r, b))
                rows.append({"tf": tf, "rsi_lo": r, "bb_k": b, **s.as_dict()})
                print(rows[-1], flush=True)
    ok = [x for x in rows if x["trades"] >= MIN_TRADES]
    best = max(ok, key=lambda x: x["pnl_usd"]) if ok else None
    P.mkdir(exist_ok=True)
    (P / "insample_grid.json").write_text(json.dumps(rows, indent=1))
    if best:
        (P / "frozen.json").write_text(json.dumps({"timeframe": best["tf"], "rsi_lo": best["rsi_lo"],
            "bb_k": best["bb_k"], "insample_win_rate": best["win_rate"], "insample_pf": best["profit_factor"],
            "frozen_at": datetime.now(timezone.utc).isoformat()}, indent=1))
    print("BEST", best)


def holdout():
    fz = json.loads((P / "frozen.json").read_text())
    out = P / "holdout_result.json"
    if out.exists():
        sys.exit("holdout already evaluated once; refusing to re-run (Rule 27)")
    end = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=1)
    df = load(datetime(2025, 1, 1, tzinfo=timezone.utc), end)
    tr, s = evaluate(df, fz["timeframe"], signal.Params(fz["rsi_lo"], fz["bb_k"]))
    res = {"frozen": fz, "ref_ask": REF_ASK, "fee_rate": FEE, "summary": s.as_dict(),
           "ask_sweep": backtest.ask_sweep(tr, fee_rate=FEE), "end": end.isoformat()}
    out.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    {"insample": insample, "holdout": holdout}[sys.argv[1]]()
