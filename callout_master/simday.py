"""Seeded generator of realistic "normal market day" meme-coin launches.

TRAINING DATA ONLY. Coins from here may be added to training sets and used to test the
learners. They must never be used to judge a model: the outcomes are made up by the rules
below, not observed. Everything is driven by random.Random(seed), so the same seed gives the
same day.

Each coin:
  path     [(t, price), ...] every 10 seconds for the first 6 hours (2161 points)
  pop      [(t, holders, buyers_5m, sellers_5m, new_wallets_5m), ...] aligned with path: holder
           count and the trailing 5-minute trader counts at each 10-second step
  candles  84 four-hour candles [t, open, high, low, close, volume, holders, buyers_5m, sellers_5m]
           covering 14 days. The first six fields are the layout coinmodel.features() and label()
           read; the three trailing population fields are the values at the candle close.
  regime   "risk_on", "normal" or "risk_off": the market regime of the day the coin launched in
  dev_share, liq_usd, top10_share: static signals (noisy, with decoys; see below)

Outcome kinds (default mix): instant_rug 6%, rug 39%, fade 25%, flat 20%, runner 8%, moonshot 2%.
The kind is drawn first from the mix (tilted by the day's regime); then the path gets a per-coin
luck drift, fat-tailed noise and the kind's own shape. Realism that keeps the bot from ever
"knowing" a coin:
  - Decoys: 25% of rugs have healthy-looking signals and population until the dump; 25% of runners
    have rug-like signals (high dev share, thin liquidity) and run anyway.
  - Leading signals overlap heavily: static signals alone give a rank AUC well below 0.72 for rugs.
  - Population leads the events only partly: rug sellers start 0-25 minutes before the dump on
    most rugs and not at all on decoys; sentiment is noisy and bursts at random.
  - Fat-tailed wicks on candles and occasional spikes on the path (never on instant rugs, whose
    gap-through-the-floor shape is exact); fake pumps and a bounce on fades; 30-50% pullbacks on
    runners; two coins with identical signals can end very differently.
"""
from __future__ import annotations

import bisect
import math
import random
import statistics
from collections import deque

KINDS = ("instant_rug", "rug", "fade", "flat", "runner", "moonshot")
DEFAULT_MIX = {"instant_rug": 0.06, "rug": 0.39, "fade": 0.25, "flat": 0.20, "runner": 0.08, "moonshot": 0.02}
DEFAULT_START = 1_794_000_000

DAY = 86400.0
HOUR = 3600.0
END = 14 * DAY                 # the simulated window: 14 days after launch
PATH_END = 6 * 3600            # 10-second path covers the first 6 hours
PATH_STEP = 10
N_PATH = PATH_END // PATH_STEP + 1     # 2161 path points
CANDLE_S = 4 * 3600
N_CANDLES = 84                 # 14 days of 4-hour candles
RET_CANDLE = 41                # candle 41 closes at day 7 (42 candles = 7 days)
EXIT_P = 0.08                  # share of sellers who also leave the holder count

REGIMES = ("risk_on", "normal", "risk_off")
REGIME_WEIGHTS = (0.3, 0.4, 0.3)
# per regime: log drift added to every coin over the 14 days, and multipliers on the kind mix
_REGIME_EFFECTS = {
    "risk_on": (0.25, {"runner": 1.4, "moonshot": 1.3, "rug": 0.9, "instant_rug": 0.9, "fade": 0.9}),
    "normal": (0.0, {}),
    "risk_off": (-0.3, {"rug": 1.15, "instant_rug": 1.2, "runner": 0.7, "moonshot": 0.6, "fade": 1.1}),
}
DECOY_RUG = 0.25               # rugs whose signals and population look healthy until the dump
DECOY_RUNNER = 0.25            # runners whose signals look like a rug's and that run anyway

_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def simulate_day(seed: int, n_launches: int | None = None, start: float = DEFAULT_START,
                 mix: dict | None = None) -> list[dict]:
    """One day of launches, sorted by launch time. mix replaces the default mix (missing kinds get 0)."""
    rng = random.Random(seed)
    regime = rng.choices(REGIMES, REGIME_WEIGHTS)[0]
    weights = _tilt(_normalise_mix(mix), regime)
    n = rng.randint(150, 400) if n_launches is None else int(n_launches)
    kinds = _kinds_for_day(n, weights, rng)
    coins = [_make_coin(kind, rng, start + rng.uniform(0.0, DAY), regime) for kind in kinds]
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


def _tilt(weights: dict, regime: str) -> dict:
    """The regime nudges the kind mix a little; the average over regimes stays near the mix."""
    tilt = _REGIME_EFFECTS[regime][1]
    raw = {k: w * tilt.get(k, 1.0) for k, w in weights.items()}
    total = sum(raw.values())
    return {k: w / total for k, w in raw.items()}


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
# Each returns a dict (see _sk): ts/ys anchors, volume windows (t0, t1, multiplier), volume trend,
# population phases (t0, t1, sentiment, new-wallet multiplier, sell multiplier), growth, bumps.

def _sk(ts, ys, vwin=(), vtrend=0.0, phases=(), growth=0.0, bumps=()) -> dict:
    return {"ts": list(ts), "ys": list(ys), "vwin": list(vwin), "vtrend": vtrend,
            "phases": list(phases), "growth": growth, "bumps": list(bumps)}


def _skel_instant(rng: random.Random, decoy: bool) -> dict:
    drop = rng.uniform(0.01, 0.09)              # keeps 91-99% of the value gone
    ts, ys = [0.0], [0.0]
    base, t_prev = 0.0, 0.0
    phases = []
    if rng.random() < 0.5:                      # early pump, then the crash
        tp0 = rng.uniform(5, 120)
        tp1 = tp0 + rng.uniform(10, 40)
        base = math.log(rng.uniform(1.2, 2.5))
        ts += [tp0, tp1]
        ys += [0.0, base]
        t_prev = tp1
        phases.append((0.0, tp1, 0.5, 3.0, 1.0))
    tc = t_prev + rng.uniform(2, 30)            # crash starts 2-30 s after launch / pump
    ts.append(tc)
    ys.append(base)
    phases.append((tc, tc + 12, -1.0, 0.3, 25.0))   # the seller spike lands in the same 10 seconds
    phases.append((tc + 12, END, -0.4, 0.1, 1.0))
    if rng.random() < 0.5:                      # one 10-second step: a gap
        ts.append(tc + 1)
        ys.append(base + math.log(drop))
    else:                                       # two steps, the first small, the second a gap
        f1 = rng.uniform(0.8, 0.95)
        t2 = tc + rng.uniform(10, 15)
        ts += [tc + 1, t2, t2 + 1]
        ys += [base + math.log(f1), base + math.log(f1), base + math.log(drop)]
    vwin = [(tc, tc + HOUR, 25.0)]
    return _sk(ts, ys, vwin, 0.0, phases, growth=0.0)


def _skel_rug(rng: random.Random, decoy: bool) -> dict:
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
    phases = [(tp + dump, END, -0.2, 0.1, 1.0)]  # holders keep leaving after the dump
    if decoy:                                   # looks like a runner until it dumps; no lead-in
        phases += [(0.0, tp, 0.5, 1.6, 1.0), (tp, tp + dump, -0.6, 0.2, 1.0)]
    else:
        lead = rng.uniform(0.0, 25 * 60) if rng.random() < 0.7 else 0.0
        phases += [(0.0, HOUR, 0.5, 4.0, 1.0),  # bots and bundles buy in early
                   (tp - lead, tp + dump, -0.6, 0.2, 1.0)]
    return _sk(ts, ys, [(tp, tp + dump, 3.0)], 0.0, phases)


def _skel_fade(rng: random.Random, decoy: bool) -> dict:
    lf = math.log(rng.uniform(0.3, 0.6))        # bleeds 40-70% over a week
    ts, ys = [0.0], [0.0]
    for k in range(1, 15):
        ts.append(k * 0.5 * DAY)
        ys.append(lf * k / 14 + (rng.gauss(0.0, 0.06) if k < 14 else 0.0))
    for k in range(15, 29):
        ts.append(k * 0.5 * DAY)
        ys.append(lf + rng.gauss(0.0, 0.05))
    phases = [(0.0, END, -0.3, 0.6, 1.0)]     # sellers outnumber buyers, holders plateau then fall
    bumps = []
    if rng.random() < 0.6:                      # a fake pump that bleeds straight back
        t_pk = rng.uniform(1 * DAY, 8 * DAY)
        bumps.append((t_pk, HOUR, 6 * HOUR, math.log(rng.uniform(1.6, 2.6))))
        phases += [(t_pk - HOUR, t_pk, 0.8, 2.5, 1.0), (t_pk, t_pk + 6 * HOUR, -0.6, 0.5, 1.0)]
    t_b = rng.uniform(9 * DAY, 12 * DAY)        # a slow bleed that bounces
    bumps.append((t_b, DAY, 2 * DAY, math.log(rng.uniform(1.1, 1.3))))
    phases.append((t_b - DAY, t_b + 2 * DAY, 0.2, 1.0, 1.0))
    return _sk(ts, ys, phases=phases, bumps=bumps)


def _skel_flat(rng: random.Random, decoy: bool) -> dict:
    ts = [h * HOUR for h in range(337)]
    ys, x = [0.0], 0.0
    for _ in range(336):
        x = 0.85 * x + rng.gauss(0.0, 0.12)     # mean-reverting chop of roughly +-25%
        ys.append(x)
    return _sk(ts, ys)


def _skel_run(rng: random.Random, lo: float, hi: float, kmin: int, kmax: int, dmin: float, dmax: float,
              growth: float) -> dict:
    """Legs up, each pullback bottoming higher than the last. Volume spikes before each leg."""
    ly = math.log(rng.uniform(lo, hi))
    k_n = rng.randint(kmin, kmax)
    horizon = rng.uniform(dmin, dmax) * DAY
    pk_t = [horizon * (k + 1) / k_n * rng.uniform(0.9, 1.0) for k in range(k_n)]
    ts, ys, vwin, phases = [0.0], [0.0], [], []
    prev_low, prev_end = 0.0, 0.0
    for k in range(k_n):
        if k == k_n - 1:
            pk_y = ly
        else:
            pk_y = max(ly * (k + 1) / k_n * rng.uniform(0.95, 1.05), prev_low + 0.06)
        ts.append(pk_t[k])
        ys.append(pk_y)
        phases.append((prev_end, pk_t[k], 0.45, 1.6, 1.0))      # the leg up: buyers ahead of it
        if k == k_n - 1:
            phases.append((pk_t[k], pk_t[k] + DAY, -0.3, 0.7, 1.0))
            break
        low_t = pk_t[k] + rng.uniform(0.3, 0.6) * (pk_t[k + 1] - pk_t[k])
        if rng.random() < 0.5:                                  # deep: 30-50% down
            pull = -math.log(1.0 - rng.uniform(0.30, 0.50))
        else:
            pull = rng.uniform(0.15, 0.35)
        low = min(max(pk_y - pull, prev_low + 0.03), pk_y - 0.02)
        ts.append(low_t)
        ys.append(low)
        vwin.append((low_t - 8 * HOUR, low_t, 4.0))
        phases.append((pk_t[k], low_t, -0.35, 0.8, 1.0))        # the pullback: sellers ahead
        prev_low, prev_end = low, low_t
    return _sk(ts, ys, vwin, 3.0, phases, growth)


_SKELETONS = {
    "instant_rug": _skel_instant,
    "rug": _skel_rug,
    "fade": _skel_fade,
    "flat": _skel_flat,
    "runner": lambda rng, decoy: _skel_run(rng, 2.0, 6.0, 3, 5, 3.0, 8.0, 0.5),
    "moonshot": lambda rng, decoy: _skel_run(rng, 10.0, 40.0, 4, 7, 2.0, 10.0, 0.9),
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


def _signals(rugish: bool, big: bool, rng: random.Random) -> tuple[float, float, float]:
    """Leading signals. Their distributions overlap heavily: rugish means 'looks like a rug'."""
    dev = min(0.6, rng.lognormvariate(math.log(0.09 if rugish else 0.065), 0.75))
    liq = rng.lognormvariate(math.log(16_000 if rugish else (40_000 if big else 30_000)), 1.0)
    top10 = min(0.98, max(0.05, rng.gauss(0.40 if rugish else 0.34, 0.13)))
    return round(dev, 4), round(liq, 2), round(top10, 4)


def _vmult(t: float, vwin: list, vtrend: float) -> float:
    m = (0.3 + 0.7 * math.exp(-t / (3 * DAY))) * (1.0 + vtrend * t / END)
    for t0, t1, k in vwin:
        if t0 <= t < t1:
            m *= k
    return m


def _bump(t: float, t_peak: float, rise: float, decay: float, amp: float) -> float:
    if t <= t_peak - rise:
        return 0.0
    if t <= t_peak:
        return amp * (t - (t_peak - rise)) / rise
    return amp * math.exp(-(t - t_peak) / decay)


def _fat(rng: random.Random) -> float:
    """Fat-tailed wick size in log units: usually a few percent, occasionally up to e^1."""
    return min(0.15 * (rng.paretovariate(1.8) - 1.0), 1.0)


def _phase_at(phases: list, t: float) -> tuple[float, float, float]:
    s, nm, boost = 0.0, 1.0, 1.0
    for t0, t1, ps, pn, pb in phases:           # later windows override earlier ones
        if t0 <= t < t1:
            s, nm, boost = ps, pn, pb
    return s, nm, boost


def _poisson(rng: random.Random, lam: float) -> int:
    if lam <= 0:
        return 0
    if lam < 30:
        limit, k, p = math.exp(-lam), 0, 1.0
        while True:
            p *= rng.random()
            if p <= limit:
                return k
            k += 1
    return max(0, int(round(rng.gauss(lam, math.sqrt(lam)))))


def _make_coin(kind: str, rng: random.Random, launch_t: float, regime: str = "normal") -> dict:
    drift_day = _REGIME_EFFECTS[regime][0]
    decoy = (kind == "rug" and rng.random() < DECOY_RUG) or (kind == "runner" and rng.random() < DECOY_RUNNER)
    sk = _SKELETONS[kind](rng, decoy)
    ts, ys = sk["ts"], sk["ys"]
    if ts[-1] < END:
        ts.append(END)
        ys.append(ys[-1])
    p0 = 10 ** rng.uniform(-6.5, -4.0)
    supply = 10 ** rng.uniform(8.7, 10.0)
    symbol = "".join(rng.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in range(rng.randint(3, 6)))
    address = "".join(rng.choice(_B58) for _ in range(44))
    rugish = kind == "instant_rug" or (kind == "rug" and not decoy) or (kind == "runner" and decoy)
    big = kind in ("runner", "moonshot") and not rugish
    dev, liq, top10 = _signals(rugish, big, rng)
    turnover = rng.uniform(0.3, 2.0)
    luck = rng.gauss(0.0, 0.35)                 # per-coin drift: identical signals end very differently
    offset = _offset_fn(drift_day + luck, sk["bumps"])

    pts = _walk(ts, ys, rng, p0, offset, spikes=kind != "instant_rug")
    activity = min(3.0, max(0.3, math.sqrt(liq / 30_000.0)))
    pop = _population(pts, sk, activity, rng)
    candles = _candles(pts, pop, launch_t, liq, turnover, sk["vwin"], sk["vtrend"], rng)
    path = [(launch_t + t, p) for t, p in pts[:N_PATH]]
    pop_path = [(launch_t + t, h, b, s, n) for (t, _), (h, b, s, n) in zip(pts[:N_PATH], pop[:N_PATH])]
    return {
        "address": address, "symbol": symbol, "kind": kind, "launch_t": launch_t, "supply": supply,
        "regime": regime, "path": path, "pop": pop_path, "candles": candles,
        "dev_share": dev, "liq_usd": liq, "top10_share": top10,
    }


def _offset_fn(drift: float, bumps: list):
    """Extra log-price offset over time: the day's drift and the coin's luck, plus any bumps."""
    def offset(t: float) -> float:
        y = drift * t / END
        for t_peak, rise, decay, amp in bumps:
            y += _bump(t, t_peak, rise, decay, amp)
        return y
    return offset


def _walk(ts: list[float], ys: list[float], rng: random.Random, p0: float, offset,
          spikes: bool) -> list[tuple[float, float]]:
    """(seconds since launch, price): 10 s steps to 6 h, then hourly steps to 14 days.
    Spikes are short fat-tailed wicks; they are never allowed on instant rugs."""
    gauss = rng.gauss
    pts: list[tuple[float, float]] = []
    n = 0.0
    spike, spike_left = 0.0, 0
    for j in range(N_PATH):
        t = float(PATH_STEP * j)
        if j:
            n = 0.9 * n + 0.012 * gauss(0.0, 1.0)
        if spike_left:
            spike_left -= 1
        elif spikes and rng.random() < 0.002:
            spike = _fat(rng) * (1.0 if rng.random() < 0.6 else -1.0)
            spike_left = rng.randint(1, 3)
        else:
            spike = 0.0
        pts.append((t, p0 * math.exp(_interp(ts, ys, t) + offset(t) + n + spike)))
    for j in range(1, int((END - PATH_END) // HOUR) + 1):
        t = float(PATH_END + HOUR * j)
        n = 0.8 * n + 0.02 * gauss(0.0, 1.0)
        spike = 0.0
        if spikes and rng.random() < 0.01:
            spike = _fat(rng) * (1.0 if rng.random() < 0.6 else -1.0)
        pts.append((t, p0 * math.exp(_interp(ts, ys, t) + offset(t) + n + spike)))
    return pts


def _population(pts: list[tuple[float, float]], sk: dict, activity: float,
                rng: random.Random) -> list[tuple[int, int, int, int]]:
    """Per step: (holders, buyers_5m, sellers_5m, new_wallets_5m) for every point of the walk.

    A noisy sentiment (phases from the skeleton, plus AR(1) noise and random bursts) sets the buy and
    sell rates. Holders are a stock: new wallets come in, sellers who fully exit leave. The 10 s
    steps keep their own counts, so the trailing 5-minute values are sums over the last 30 steps;
    hourly steps draw the 5-minute values directly.
    """
    gauss = rng.gauss
    phases, vwin, vtrend, growth = sk["phases"], sk["vwin"], sk["vtrend"], sk["growth"]
    holders = max(1, int(rng.lognormvariate(math.log(30.0), 0.7)))
    s_noise = 0.0
    recent_b, recent_s, recent_n = deque([0] * 30, maxlen=30), deque([0] * 30, maxlen=30), deque([0] * 30, maxlen=30)
    sum_b = sum_s = sum_n = 0
    out: list[tuple[int, int, int, int]] = []
    for j, (t, _) in enumerate(pts):
        hourly = j >= N_PATH
        s, nm, boost = _phase_at(phases, t)
        phi = 0.6 if hourly else 0.95
        s_noise = phi * s_noise + 0.35 * math.sqrt(1.0 - phi * phi) * gauss(0.0, 1.0)
        s_tot = max(-1.5, min(1.5, s + s_noise))
        act = activity * _vmult(t, vwin, vtrend)
        buy5 = 8.0 * act * math.exp(0.8 * s_tot)
        sell5 = 8.0 * act * math.exp(-0.8 * s_tot) * boost
        new5 = 0.64 * act * nm + growth * activity
        if hourly:
            new_u = _poisson(rng, new5 * 12.0)
            sell_u = _poisson(rng, sell5 * 12.0)
            holders = max(0, holders + new_u - min(holders, _poisson(rng, EXIT_P * sell_u)))
            out.append((holders, _poisson(rng, buy5), _poisson(rng, sell5), _poisson(rng, new5)))
            continue
        new_u = _poisson(rng, new5 / 30.0)
        sell_u = _poisson(rng, sell5 / 30.0)
        buy_u = _poisson(rng, buy5 / 30.0)
        exits = _poisson(rng, EXIT_P * sell_u) if sell_u else 0
        holders = max(0, holders + new_u - min(holders, exits))
        sum_b += buy_u - recent_b[0]
        sum_s += sell_u - recent_s[0]
        sum_n += new_u - recent_n[0]
        recent_b.append(buy_u)
        recent_s.append(sell_u)
        recent_n.append(new_u)
        out.append((holders, sum_b, sum_s, sum_n))
    return out


def _candles(pts, pop, launch_t, liq, turnover, vwin, vtrend, rng) -> list[list[float]]:
    gauss = rng.gauss
    out: list[list[float]] = []
    idx, n_pts = 0, len(pts)
    prev_close = pts[0][1]
    last_pop = pop[0]
    for m in range(N_CANDLES):
        a = m * CANDLE_S
        b = a + CANDLE_S
        while idx < n_pts and pts[idx][0] < a:
            prev_close = pts[idx][1]
            last_pop = pop[idx]
            idx += 1
        o = prev_close
        win = []
        while idx < n_pts and pts[idx][0] < b:
            win.append(pts[idx][1])
            last_pop = pop[idx]
            idx += 1
        c = win[-1] if win else o
        if win:
            prev_close = c
        hi = max([o] + win)
        lo = min([o] + win)
        wick = 0.005 if b <= PATH_END else 0.04     # hourly points understate the wicks
        hi *= math.exp(abs(gauss(0.0, wick)))
        lo *= math.exp(-abs(gauss(0.0, wick)))
        if rng.random() < 0.04:                     # occasional fat-tailed wick
            if rng.random() < 0.5:
                hi *= math.exp(_fat(rng))
            else:
                lo *= math.exp(-_fat(rng))
        o, hi, lo, c = (x * math.exp(gauss(0.0, 0.02)) for x in (o, hi, lo, c))
        hi = max(hi, o, c)
        lo = min(lo, o, c)
        move = abs(math.log(c / o)) if o > 0 else 0.0
        vol = liq * turnover * _vmult(a + CANDLE_S / 2, vwin, vtrend) * (1.0 + 8.0 * move) * math.exp(gauss(0.0, 0.5))
        out.append([launch_t + a, o, hi, lo, c, max(vol, 0.0), last_pop[0], last_pop[1], last_pop[2]])
    return out
