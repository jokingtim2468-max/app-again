"""Daily swing backtester for a small Robinhood cash account.
Long-only, fully invested when in a trade (fractional shares), $0 commission, COST round trip for spread and slippage.
Signals are computed on the close; fills are at the NEXT day's open (no look-ahead). Prices are split-adjusted, not
dividend-adjusted, for both the strategy and buy-and-hold, so they are compared like for like (both miss dividends).

A strategy is a function (bars) -> list of (entry_index, exit_index) built only from data up to each decision bar.
Periods: TRAIN <= 2021-12-31, VALIDATE 2022-01-01..2026-06-30, SEALED 2026-07-01.. (separate folder, not loaded here)."""
import csv, math
from pathlib import Path

HERE = Path(__file__).resolve().parent
COST = 0.0005
UNIVERSE = ["SPY", "QQQ", "IWM", "DIA", "XLK", "XLF", "XLE", "SMH", "XLV", "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA"]
PERIODS = {"train": ("0000", "2021-12-31"), "validate": ("2022-01-01", "2026-06-30")}


def load(sym, sealed=False):
    p = HERE / "data" / ("sealed" if sealed else "") / f"{sym}.csv"
    return [dict(t=r["t"], o=float(r["o"]), h=float(r["h"]), l=float(r["l"]), c=float(r["c"])) for r in csv.DictReader(open(p))]


def sma(xs, n):
    out, s = [], 0.0
    for i, x in enumerate(xs):
        s += x
        if i >= n: s -= xs[i - n]
        out.append(s / n if i >= n - 1 else None)
    return out


def rsi(cl, n=2):
    out, ag, al = [None], 0.0, 0.0
    for i in range(1, len(cl)):
        d = cl[i] - cl[i - 1]; ag = (ag * (n - 1) + max(d, 0)) / n; al = (al * (n - 1) + max(-d, 0)) / n
        out.append(100.0 if al == 0 else 100 - 100 / (1 + ag / al))
    return out


# ---------------- baseline strategies ----------------
def rsi2(b, lo=10):
    cl = [x["c"] for x in b]; s200 = sma(cl, 200); s5 = sma(cl, 5); r = rsi(cl); tr = []; i = 200
    while i < len(b) - 1:
        if r[i] is not None and s200[i] and r[i] < lo and cl[i] > s200[i]:
            j = i + 1
            while j < len(b) - 1 and not (cl[j] > s5[j]): j += 1
            tr.append((i + 1, j + 1 if j + 1 < len(b) else j)); i = j + 1
        else: i += 1
    return tr


def turtle_long(b, n_in=20, n_out=10):
    cl = [x["c"] for x in b]; s200 = sma(cl, 200); tr = []; i = 200
    while i < len(b) - 1:
        if cl[i] > max(x["h"] for x in b[i - n_in:i]) and cl[i] > s200[i]:
            j = i + 1
            while j < len(b) - 1 and not (cl[j] < min(x["l"] for x in b[j - n_out:j])): j += 1
            tr.append((i + 1, j + 1 if j + 1 < len(b) else j)); i = j + 1
        else: i += 1
    return tr


def trend_200(b):
    """Hold while the close is above the 200-day average (classic trend filter)."""
    cl = [x["c"] for x in b]; s200 = sma(cl, 200); tr = []; i = 200
    while i < len(b) - 1:
        if cl[i] > s200[i]:
            j = i + 1
            while j < len(b) - 1 and cl[j] > s200[j]: j += 1
            tr.append((i + 1, j + 1 if j + 1 < len(b) else j)); i = j + 1
        else: i += 1
    return tr


# ---------------- evaluation ----------------
def evaluate(b, trades, d0, d1):
    """Daily equity curve inside [d0, d1]: invested from the entry open to the exit open, else cash."""
    idx = [i for i, x in enumerate(b) if d0 <= x["t"] <= d1]
    if len(idx) < 30: return None
    # daily return segments: entry day = open->close (minus cost); full days = close->close; exit day = prev close->exit open
    seg = {}
    for e, x in trades:
        if x <= e: continue
        seg.setdefault(e, []).append(b[e]["c"] / b[e]["o"] - 1 - COST)
        for k in range(e + 1, x): seg.setdefault(k, []).append(b[k]["c"] / b[k - 1]["c"] - 1)
        seg.setdefault(x, []).append(b[x]["o"] / b[x - 1]["c"] - 1)
    inpos = seg
    eq, peak, mdd, rets, n_tr, wins = 1.0, 1.0, 0.0, [], 0, 0
    for k in idx[1:]:
        r = 1.0
        for g in seg.get(k, []): r *= 1 + g
        r -= 1
        rets.append(r); eq *= 1 + r; peak = max(peak, eq); mdd = max(mdd, 1 - eq / peak)
    for e, x in trades:
        if d0 <= b[e]["t"] <= d1:
            n_tr += 1; wins += b[x]["o"] / b[e]["o"] - 1 - COST > 0
    yrs = len(idx) / 252
    m = sum(rets) / len(rets); sd = (sum((r - m) ** 2 for r in rets) / (len(rets) - 1)) ** .5
    bh = [b[k]["c"] / b[k - 1]["c"] - 1 for k in idx[1:]]
    bm = sum(bh) / len(bh); bsd = (sum((r - bm) ** 2 for r in bh) / (len(bh) - 1)) ** .5
    beq, bpk, bdd = 1.0, 1.0, 0.0
    for r in bh: beq *= 1 + r; bpk = max(bpk, beq); bdd = max(bdd, 1 - beq / bpk)
    exposure = sum(1 for k in idx if k in inpos) / len(idx)
    return dict(cagr=(eq ** (1 / yrs) - 1) * 100, mdd=mdd * 100, sharpe=m / sd * math.sqrt(252) if sd else 0, trades=n_tr,
                win=wins / n_tr * 100 if n_tr else 0, exposure=exposure * 100,
                bh_cagr=(beq ** (1 / yrs) - 1) * 100, bh_mdd=bdd * 100, bh_sharpe=bm / bsd * math.sqrt(252))


if __name__ == "__main__":
    STRATS = {"RSI2": rsi2, "Turtle-long": turtle_long, "Trend-200": trend_200}
    print(f"{'sym':5} {'strategy':12} {'period':9} {'CAGR':>6} {'MDD':>6} {'Shrp':>5} {'n':>4} {'win':>4} {'exp':>4} | {'B&H CAGR':>8} {'MDD':>6} {'Shrp':>5} | dShrp")
    rows = []
    for sym in UNIVERSE:
        b = load(sym)
        for name, f in STRATS.items():
            tr = f(b)
            for p, (d0, d1) in PERIODS.items():
                r = evaluate(b, tr, d0, d1)
                if not r: continue
                rows.append((sym, name, p, r))
                print(f"{sym:5} {name:12} {p:9} {r['cagr']:6.1f} {r['mdd']:6.1f} {r['sharpe']:5.2f} {r['trades']:4} {r['win']:4.0f} {r['exposure']:4.0f} | "
                      f"{r['bh_cagr']:8.1f} {r['bh_mdd']:6.1f} {r['bh_sharpe']:5.2f} | {r['sharpe']-r['bh_sharpe']:+.2f}")
    import json; (HERE / "baseline_results.json").write_text(json.dumps(rows))
