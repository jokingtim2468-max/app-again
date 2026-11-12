"""Seeded generator of realistic "normal market day" meme-coin launches.

TRAINING DATA ONLY. Coins from here may be added to training sets and used to test the
learners. They must never be used to judge a model: the outcomes are made up by the rules
below, not observed. Everything is driven by random.Random(seed), so the same seed gives the
same day.

Each coin:
  path     [(t, price), ...] every 10 seconds for the first 6 hours (2161 points)
  candles  84 four-hour candles [t, open, high, low, close, volume] covering 14 days, in the
           layout coinmodel.features() and label() read. Candles 0-1 come from the 10-second
           path; later ones come from an hourly path with simulated intra-candle wicks.

Outcome kinds (default mix): instant_rug 6%, rug 39%, fade 25%, flat 20%, runner 8%, moonshot 2%.
Leading signals (dev_share, liq_usd, top10_share, volume) only partly predict the kind: their
distributions overlap heavily.
"""
from __future__ import annotations

import bisect
import math
import random
import statistics

KINDS = ("instant_rug", "rug", "fade", "flat", "runner", "moonshot")
DEFAULT_MIX = {"instant_rug": 0.06, "rug": 0.39, "fade": 0.25, "flat": 0.20, "runner": 0.08, "moonshot": 0.02}
DEFAULT_START = 1_794_000_000

DAY = 86400.0
HOUR = 3600.0
END = 14 * DAY                 # the simulated window: 14 days after launch
PATH_END = 6 * 3600            # 10-second path covers the first 6 hours
PATH_STEP = 10
CANDLE_S = 4 * 3600
N_CANDLES = 84                 # 14 days of 4-hour candles
RET_CANDLE = 41                # candle 41 closes at day 7 (42 candles = 7 days)

_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def simulate_day(seed: int, n_launches: int | None = None, start: float = DEFAULT_START,
                 mix: dict | None = None) -> list[dict]:
    """One day of launches, sorted by launch time. mix replaces the default mix (missing kinds get 0)."""
    rng = random.Random(seed)
    weights = _normalise_mix(mix)
    n = rng.randint(150, 400) if n_launches is None else int(n_launches)
    kinds = _kinds_for_day(n, weights, rng)
    coins = [_make_coin(kind, rng, start + rng.uniform(0.0, DAY)) for kind in kinds]
    coins.sort(key=lambda c: c["launch_t"])
    return coins


def simulate_days(n_days: int, seed: int, n_launches: int | None = None, mix: dict | None = None,
                  start: float = DEFAULT_START) -> list[dict]:
    """Consecutive days (day d starts d*86400 seconds after start), each from its own derived seed."""
    out: list[dict] = []
    for d in range(n_days):
        out.extend(simulate_day(seed * 1000 + d, n_launches=n_launches, start=start + d * DAY, mix=mix))
    return out


def summary(coins: list[dict]) -> dict:
    """Per kind: coin count and median 7-day return (candle 41 close vs the launch price)."""
    by: dict[str, list[float]] = {k: [] for k in KINDS}
    for c in coins:
        by.setdefault(c["kind"], []).append(_ret7(c))
    return {k: {"count": len(v), "median_7d_return": statistics.median(v) if v else None}
            for k, v in by.items()}


def _ret7(c: dict) -> float:
    return c["candles"][RET_CANDLE][4] / c["path"][0][1] - 1.0


def _normalise_mix(mix: dict | None) -> dict:
    if mix is None:
        mix = DEFAULT_MIX
    unknown = set(mix) - set(KINDS)
    if unknown:
        raise ValueError(f"unknown kinds in mix: {sorted(unknown)}")
    weights = {k: float(mix.get(k, 0.0)) for k in KINDS}
    total = sum(weights.values())
    if any(w < 0 for w in weights.values()) or total <= 0:
        raise ValueError("mix weights must be >= 0 and sum to more than 0")
    return {k: w / total for k, w in weights.items()}


def _kinds_for_day(n: int, weights: dict, rng: random.Random) -> list[str]:
    """Stratified: each kind gets its share of n (largest remainder), then the order is shuffled."""
    exact = {k: weights[k] * n for k in KINDS}
    counts = {k: int(math.floor(exact[k])) for k in KINDS}
    left = n - sum(counts.values())
    for k in sorted(KINDS, key=lambda k: (-(exact[k] - counts[k]), KINDS.index(k)))[:left]:
        counts[k] += 1
    kinds = [k for k in KINDS for _ in range(counts[k])]
    rng.shuffle(kinds)
    return kinds


# ---- price skeletons: log-price anchors (seconds after launch, log multiple of launch price) ----
# each returns (ts, ys, volume_windows, volume_trend); windows are (t0, t1, multiplier)

def _skel_instant(rng: random.Random):
    drop = rng.uniform(0.01, 0.09)              # keeps 91-99% of the value gone
    ts, ys, vwin = [0.0], [0.0], []
    base, t_prev = 0.0, 0.0
    if rng.random() < 0.5:                      # early pump, then the crash
        tp0 = rng.uniform(5, 120)
        tp1 = tp0 + rng.uniform(10, 40)
        base = math.log(rng.uniform(1.2, 2.5))
        ts += [tp0, tp1]
        ys += [0.0, base]
        t_prev = tp1
    tc = t_prev + rng.uniform(2, 30)            # crash starts 2-30 s after launch / pump
    ts.append(tc)
    ys.append(base)
    if rng.random() < 0.5:                      # one 10-second step: a gap
        ts.append(tc + 1)
        ys.append(base + math.log(drop))
    else:                                       # two steps, the first small, the second a gap
        f1 = rng.uniform(0.8, 0.95)
        t2 = tc + rng.uniform(10, 15)
        ts += [tc + 1, t2, t2 + 1]
        ys += [base + math.log(f1), base + math.log(f1), base + math.log(drop)]
    vwin.append((tc, tc + HOUR, 25.0))
    return ts, ys, vwin, 0.0


def _skel_rug(rng: random.Random):
    lm = math.log(rng.uniform(1.5, 6.0))        # spike to 1.5-6x
    tp = rng.uniform(600, 3 * HOUR)
    lf = math.log(rng.uniform(0.01, 0.2))       # then -80% to -99%
    dump = rng.uniform(HOUR, 3 * DAY)
    ts, ys = [0.0], [0.0]
    for k in (1, 2, 3):
        ts.append(tp * k / 4)
        ys.append(lm * (k / 4) ** 1.5 + rng.gauss(0.0, 0.08))
    ts.append(tp)
    ys.append(lm)
    for k in range(1, 9):
        u = k / 8
        ts.append(tp + dump * u)
        ys.append(lm + (lf - lm) * u ** 0.6 + (rng.gauss(0.0, 0.12) if k < 8 else 0.0))
    return ts, ys, [(tp, tp + dump, 3.0)], 0.0


def _skel_fade(rng: random.Random):
    lf = math.log(rng.uniform(0.3, 0.6))        # bleeds 40-70% over a week
    ts, ys = [0.0], [0.0]
    for k in range(1, 15):
        ts.append(k * 0.5 * DAY)
        ys.append(lf * k / 14 + (rng.gauss(0.0, 0.06) if k < 14 else 0.0))
    for k in range(15, 29):
        ts.append(k * 0.5 * DAY)
        ys.append(lf + rng.gauss(0.0, 0.05))
    return ts, ys, [], 0.0


def _skel_flat(rng: random.Random):
    ts = [h * HOUR for h in range(337)]
    ys, x = [0.0], 0.0
    for _ in range(336):
        x = 0.85 * x + rng.gauss(0.0, 0.12)     # mean-reverting chop of roughly +-25%
        ys.append(x)
    return ts, ys, [], 0.0


def _skel_run(rng: random.Random, lo: float, hi: float, kmin: int, kmax: int, dmin: float, dmax: float):
    """Legs up, each pullback bottoming higher than the last. Volume spikes before each leg."""
    ly = math.log(rng.uniform(lo, hi))
    k_n = rng.randint(kmin, kmax)
    horizon = rng.uniform(dmin, dmax) * DAY
    pk_t = [horizon * (k + 1) / k_n * rng.uniform(0.9, 1.0) for k in range(k_n)]
    ts, ys, vwin = [0.0], [0.0], []
    prev_low = 0.0
    for k in range(k_n):
        if k == k_n - 1:
            pk_y = ly
        else:
            pk_y = max(ly * (k + 1) / k_n * rng.uniform(0.95, 1.05), prev_low + 0.06)
        ts.append(pk_t[k])
        ys.append(pk_y)
        if k == k_n - 1:
            break
        low_t = pk_t[k] + rng.uniform(0.3, 0.6) * (pk_t[k + 1] - pk_t[k])
        pull = rng.uniform(0.15, 0.35)
        low = min(max(pk_y - pull, prev_low + 0.03), pk_y - 0.02)
        ts.append(low_t)
        ys.append(low)
        vwin.append((low_t - 8 * HOUR, low_t, 4.0))
        prev_low = low
    return ts, ys, vwin, 3.0


_SKELETONS = {
    "instant_rug": _skel_instant,
    "rug": _skel_rug,
    "fade": _skel_fade,
    "flat": _skel_flat,
    "runner": lambda rng: _skel_run(rng, 2.0, 6.0, 3, 5, 3.0, 8.0),
    "moonshot": lambda rng: _skel_run(rng, 10.0, 40.0, 4, 7, 2.0, 10.0),
}


def _interp(ts: list[float], ys: list[float], t: float) -> float:
    i = bisect.bisect_right(ts, t) - 1
    if i < 0:
        return ys[0]
    if i >= len(ts) - 1:
        return ys[-1]
    t0, t1 = ts[i], ts[i + 1]
    if t1 <= t0:
        return ys[i + 1]
    return ys[i] + (ys[i + 1] - ys[i]) * (t - t0) / (t1 - t0)


def _signals(kind: str, rng: random.Random) -> tuple[float, float, float]:
    """Leading signals: rugs skew to higher dev share, lower liquidity, higher top-10 share. Noisy."""
    rugish = kind in ("instant_rug", "rug")
    big = kind in ("runner", "moonshot")
    dev = min(0.6, rng.lognormvariate(math.log(0.12 if rugish else 0.06), 0.6))
    liq = rng.lognormvariate(math.log(12_000 if rugish else (45_000 if big else 35_000)), 0.9)
    top10 = min(0.98, max(0.05, rng.gauss(0.46 if rugish else 0.32, 0.12)))
    return round(dev, 4), round(liq, 2), round(top10, 4)


def _vmult(t: float, vwin: list, vtrend: float) -> float:
    m = (0.3 + 0.7 * math.exp(-t / (3 * DAY))) * (1.0 + vtrend * t / END)
    for t0, t1, k in vwin:
        if t0 <= t < t1:
            m *= k
    return m


def _make_coin(kind: str, rng: random.Random, launch_t: float) -> dict:
    ts, ys, vwin, vtrend = _SKELETONS[kind](rng)
    if ts[-1] < END:
        ts.append(END)
        ys.append(ys[-1])
    p0 = 10 ** rng.uniform(-6.5, -4.0)
    supply = 10 ** rng.uniform(8.7, 10.0)
    symbol = "".join(rng.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in range(rng.randint(3, 6)))
    address = "".join(rng.choice(_B58) for _ in range(44))
    dev, liq, top10 = _signals(kind, rng)
    turnover = rng.uniform(0.3, 2.0)

    pts = _walk(ts, ys, rng, p0)
    candles = _candles(pts, launch_t, liq, turnover, vwin, vtrend, rng)
    path = [(launch_t + t, p) for t, p in pts[: PATH_END // PATH_STEP + 1]]
    return {
        "address": address, "symbol": symbol, "kind": kind, "launch_t": launch_t, "supply": supply,
        "path": path, "candles": candles, "dev_share": dev, "liq_usd": liq, "top10_share": top10,
    }


def _walk(ts: list[float], ys: list[float], rng: random.Random, p0: float) -> list[tuple[float, float]]:
    """(seconds since launch, price): 10 s steps to 6 h, then hourly steps to 14 days."""
    gauss = rng.gauss
    pts: list[tuple[float, float]] = []
    n = 0.0
    for j in range(PATH_END // PATH_STEP + 1):
        t = float(PATH_STEP * j)
        if j:
            n = 0.9 * n + 0.012 * gauss(0.0, 1.0)
        pts.append((t, p0 * math.exp(_interp(ts, ys, t) + n)))
    for j in range(1, int((END - PATH_END) // HOUR) + 1):
        t = float(PATH_END + HOUR * j)
        n = 0.8 * n + 0.02 * gauss(0.0, 1.0)
        pts.append((t, p0 * math.exp(_interp(ts, ys, t) + n)))
    return pts


def _candles(pts, launch_t, liq, turnover, vwin, vtrend, rng) -> list[list[float]]:
    gauss = rng.gauss
    out: list[list[float]] = []
    idx, n_pts = 0, len(pts)
    prev_close = pts[0][1]
    for m in range(N_CANDLES):
        a = m * CANDLE_S
        b = a + CANDLE_S
        while idx < n_pts and pts[idx][0] < a:
            prev_close = pts[idx][1]
            idx += 1
        o = prev_close
        win = []
        while idx < n_pts and pts[idx][0] < b:
            win.append(pts[idx][1])
            idx += 1
        c = win[-1] if win else o
        if win:
            prev_close = c
        hi = max([o] + win)
        lo = min([o] + win)
        wick = 0.005 if b <= PATH_END else 0.04     # hourly points understate the wicks
        hi *= math.exp(abs(gauss(0.0, wick)))
        lo *= math.exp(-abs(gauss(0.0, wick)))
        o, hi, lo, c = (x * math.exp(gauss(0.0, 0.02)) for x in (o, hi, lo, c))
        hi = max(hi, o, c)
        lo = min(lo, o, c)
        move = abs(math.log(c / o)) if o > 0 else 0.0
        vol = liq * turnover * _vmult(a + CANDLE_S / 2, vwin, vtrend) * (1.0 + 8.0 * move) * math.exp(gauss(0.0, 0.5))
        out.append([launch_t + a, o, hi, lo, c, max(vol, 0.0)])
    return out
