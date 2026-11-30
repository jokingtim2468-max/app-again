"""Playbook lab: lets a trader test a rule playbook on the TRAINING period only (2007..2021), on anonymized assets.

  python3 playbook_lab.py test <playbook.py>

A playbook file defines   def trades(bars): -> list of (entry_index, exit_index)
  bars: list of dicts {t, o, h, l, c} (daily, oldest first). Decide using bars[0..i] only, at bar i's close;
  enter at bars[i+1]['o'] (so entry_index = i+1) and exit at an open as well. Long only, fully invested, one position at a time.
  Helpers you may import:  from bt_daily import sma, rsi

The output shows, per anonymized asset A..P and on average: CAGR, max drawdown, Sharpe, trades, exposure, the same asset's
buy-and-hold, and dSharpe (strategy Sharpe minus buy-and-hold Sharpe). Goal: dSharpe > 0 on most assets with >= 30 trades,
without a much worse drawdown. Validation and sealed data are not reachable from here."""
import importlib.util, sys
from bt_daily import UNIVERSE, load, evaluate

ALIAS = {s: chr(65 + i) for i, s in enumerate(UNIVERSE)}
TRAIN = ("0000", "2021-12-31")


def run(path, period=TRAIN, alias=True):
    spec = importlib.util.spec_from_file_location("pb", path); pb = importlib.util.module_from_spec(spec); spec.loader.exec_module(pb)
    out = []
    for s in UNIVERSE:
        b = [x for x in load(s) if x["t"] <= period[1]]
        tr = [(e, x) for e, x in pb.trades(b) if 0 < e <= x < len(b)]
        r = evaluate(b, tr, *period)
        if r: out.append((ALIAS[s] if alias else s, r))
    return out


def show(out):
    print(f"{'asset':5} {'CAGR':>6} {'MDD':>6} {'Shrp':>5} {'n':>4} {'exp%':>5} | {'B&H CAGR':>8} {'B&H MDD':>7} {'B&H Shrp':>8} | dShrp")
    for a, r in out:
        print(f"{a:5} {r['cagr']:6.1f} {r['mdd']:6.1f} {r['sharpe']:5.2f} {r['trades']:4} {r['exposure']:5.0f} | {r['bh_cagr']:8.1f} {r['bh_mdd']:7.1f} {r['bh_sharpe']:8.2f} | {r['sharpe']-r['bh_sharpe']:+.2f}")
    n = len(out); avg = lambda k: sum(r[k] for _, r in out) / n
    pos = sum(1 for _, r in out if r["sharpe"] > r["bh_sharpe"])
    print(f"AVG   {avg('cagr'):6.1f} {avg('mdd'):6.1f} {avg('sharpe'):5.2f} {avg('trades'):4.0f} {avg('exposure'):5.0f} | {avg('bh_cagr'):8.1f} {avg('bh_mdd'):7.1f} {avg('bh_sharpe'):8.2f} | "
          f"{avg('sharpe')-avg('bh_sharpe'):+.2f}   assets beating B&H Sharpe: {pos}/{n}")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "test":
        print(__doc__); sys.exit(1)
    show(run(sys.argv[2]))
