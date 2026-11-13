"""Specialist scorers: each one votes on one side of a coin, and combine() averages the votes.

Pure functions, no I/O (each coin costs microseconds; the speed test in tests/test_callout.py checks it).

- order_flow(snap): who is buying and selling - buy share over 5m and 1h, turnover against liquidity.
- chart(snap): where the price and volume are going - volume acceleration, 5m and 1h momentum.
- crowd(snap, prev): who is coming in - fresh pair, attention (boosts, socials, Dex paid), and the
  trend since the last poll (price and trade count both up).
- coinmodel_vote(p, threshold): the swing coin model's chance, when a model and a bar exist.
- safety(snap, rug, cfg): NOT a vote. It can veto a call outright, carries the soft risk penalties,
  and on an open position reports force_sell when rug signs appear. It also takes the dev share
  (dev_share), the bundle share (bundle_risk) and the sniper share (None until a timing source exists).
- smart(buyers): the smart-wallet vote, from how many top smart wallets bought the coin lately
  (smart.recent_buyers). None when there is no smart list or nobody smart bought it.

The points are the ones the bot always used (see signals.evaluate before 0.38). Each specialist owns
some components, and its vote is its points over the weight that could be measured, scaled to 100.
A specialist with nothing measurable votes None and is left out of the average (like before, when
missing data was left out of the total). combine() is the weighted average of the votes that exist.
"""
from __future__ import annotations

SPECIALISTS = ("order_flow", "chart", "crowd", "coinmodel", "smart")
DEFAULT_WEIGHTS = {name: 1 for name in SPECIALISTS}

MAX_DEV_PCT = 25.0        # veto: the creator wallet holds more than this % of supply
# Holder concentration: HIGH RISK (flag and penalty) from the HIGH RISK levels in signals/config; the
# veto only at levels where a few wallets are effectively the whole coin, so a call is never one wallet's exit.
VETO_TOP10_PCT = 80.0     # the 10 biggest non-pool wallets hold this % of supply: veto
VETO_INSIDER_PCT = 50.0   # linked insider wallets hold this % of supply: veto
INSIDER_RISKY_PCT = 20.0  # linked insiders at this % = HIGH RISK (penalty), and a sell-veto trigger on open calls
INSIDER_WARN_PCT = 5.0    # ... and a smaller penalty from this much

# Bundles and snipers. HAND-SET SAFETY FLOORS (not learned, not tuned on results). The bundle signal is
# RugCheck's funding link: insiderNetworks are wallets it ties to one common source; a bundle is a
# network of BUNDLE_MIN_WALLETS or more. Same-slot / seconds-after-launch timing is not in any source
# the bot reads, so the sniper share is never measured yet: it stays None and its veto cannot fire.
BUNDLE_MIN_WALLETS = 3
BUNDLE_VETO = 0.5         # veto: linked bundles hold this share of supply (fraction, 0-1)
BUNDLE_WARN = 0.10        # warning chip from this share
SNIPER_VETO = 0.4         # veto: early buyers hold this share of supply (fraction) - needs a timing source
SNIPER_WARN = 0.25


def _num(d: dict | None, key: str) -> float:
    try:
        return float((d or {}).get(key) or 0)
    except (TypeError, ValueError):
        return 0.0


def _scale(value: float, lo: float, hi: float, points: float) -> float:
    """0 points at lo, full points at hi, linear between."""
    if value <= lo:
        return 0.0
    return points * min(1.0, (value - lo) / (hi - lo))


def _vote(pts: float, measurable: float) -> float | None:
    return round(100 * pts / measurable, 1) if measurable > 0 else None


def _dangers(rug: dict | None) -> set[str]:
    return {r.get("name", "?") for r in (rug or {}).get("risks") or [] if r.get("level") == "danger"}


def _linked_networks(rug: dict):
    """(wallets in a linked network, % of supply it holds now) per RugCheck insider network. Networks
    that cannot be real - more wallets than the coin has holders, or more than the whole supply - are
    pool noise and skipped."""
    supply = float(((rug.get("token") or {}).get("supply")) or 0)
    holders = int(rug.get("totalHolders") or 0)
    for net in rug.get("insiderNetworks") or []:
        size = int(net.get("size") or 0)
        share = 100 * float(net.get("currentHolding") or 0) / supply if supply else 0.0
        if (holders and size > holders) or share > 100:
            continue
        yield size, share


def insider_risk(rug: dict) -> tuple[int, float]:
    """(linked insider wallets, % of supply they hold now)."""
    count, pct = 0, 0.0
    for size, share in _linked_networks(rug):
        count, pct = count + size, pct + share
    return count, round(pct, 1)


def bundle_risk(rug: dict | None) -> tuple[float | None, int]:
    """(share of supply, 0-1, held by bundles: linked networks of BUNDLE_MIN_WALLETS+ wallets funded from
    one source; wallets in them). None when there is no RugCheck report."""
    if not rug:
        return None, 0
    count, pct = 0, 0.0
    for size, share in _linked_networks(rug):
        if size >= BUNDLE_MIN_WALLETS:
            count, pct = count + size, pct + share
    return round(pct / 100, 4), count


def dev_share(rug: dict | None) -> float | None:
    """The creator wallet's share of supply, in %: its balance over the token supply (both raw amounts
    in the RugCheck report). None when the report does not carry them."""
    if not rug:
        return None
    bal = rug.get("creatorBalance")
    supply = float((rug.get("token") or {}).get("supply") or 0)
    if bal is None or supply <= 0:
        return None
    return round(100 * float(bal) / supply, 2)


def holder_risk(rug: dict, pair_address: str = "") -> tuple[float | None, int, float]:
    """(% of supply in the 10 biggest non-pool wallets, linked insiders, % of supply they hold)."""
    insiders, insider_pct = insider_risk(rug)
    holders = rug.get("topHolders")
    if not holders:
        return None, insiders, insider_pct
    skip = set((rug.get("knownAccounts") or {}).keys()) | {m.get("pubkey") for m in rug.get("markets") or []}
    skip.add(pair_address)
    real = [h for h in holders if h.get("owner") not in skip and h.get("address") not in skip]
    return round(sum(float(h.get("pct") or 0) for h in real[:10]), 1), insiders, insider_pct


def order_flow(s: dict) -> dict:
    """Buy share over 5m and 1h (20 points) and turnover against pool liquidity (10 points)."""
    b5, s5 = s["b5"], s["s5"]
    r5 = b5 / (b5 + s5) if b5 + s5 else 0.5
    r1h = s["b1h"] / (s["b1h"] + s["s1h"]) if s["b1h"] + s["s1h"] else 0.5
    buy = _scale(r5, 0.5, 0.75, 12) + _scale(r1h, 0.5, 0.65, 8)
    turnover = s["v1h"] / s["liq"] if s["liq"] > 0 else 0.0
    turn = _scale(turnover, 0.2, 2.0, 10)
    reasons = []
    if buy >= 5:
        reasons.append(f"buy pressure: {r5:.0%} of 5m trades are buys ({b5:.0f} vs {s5:.0f} sells)")
    if turn >= 4:
        reasons.append(f"hot turnover: 1h volume is {turnover:.1f}x pool liquidity")
    return {"score": _vote(buy + turn, 30.0), "pts": buy + turn, "max": 30.0,
            "why": f"{r5:.0%} of 5m trades buys, {b5 + s5:.0f} trades in 5m, {turnover:.1f}x liquidity traded in 1h",
            "reasons": reasons, "warnings": []}


def chart(s: dict) -> dict:
    """Volume acceleration (25 points: 5m pace against its recent average, 1h against the 6h average)
    and momentum (20 points: 5m and 1h price change). Parts that cannot be measured yet are left out
    of the scale, not counted as zero."""
    age_min = s["age_h"] * 60
    has_history = age_min >= 10       # under 10 minutes there is no 5m baseline
    avg5 = s["v1h"] / min(12.0, max(age_min / 5, 1.0))
    accel5 = s["v5"] / avg5 if has_history and avg5 > 0 else 0
    avg1h = s["v6h"] / min(6.0, max(s["age_h"], 1.0))
    accel1h = s["v1h"] / avg1h if s["age_h"] >= 1.5 and avg1h > 0 else 0
    measurable = 45.0
    if not has_history:
        measurable -= 17
    if s["age_h"] < 1.5:
        measurable -= 8
    vol = _scale(accel5, 1.0, 3.0, 17) + _scale(accel1h, 1.0, 2.5, 8)
    mom = 0.0
    if s["has_c5"]:
        mom += _scale(s["c5"], 0, 15, 10)
    else:
        measurable -= 10
    if s["has_c1h"]:
        mom += _scale(s["c1h"], 0, 50, 10)
    else:
        measurable -= 10
    reasons, warnings = [], []
    if vol >= 5:
        reasons.append(f"volume accelerating: 5m pace is {accel5:.1f}x its recent average")
    if mom >= 5 and s["c5"] >= 0:
        reasons.append(f"price moving: {s['c5']:+.1f}% in 5m, {s['c1h']:+.1f}% in 1h")
    if not has_history:
        warnings.append(f"only {age_min:.0f}m old - no volume baseline yet, so volume acceleration is not scored")
    return {"score": _vote(vol + mom, measurable), "pts": vol + mom, "max": measurable,
            "why": f"5m {s['c5']:+.0f}%, 1h {s['c1h']:+.0f}%, 5m volume pace {accel5:.1f}x",
            "reasons": reasons, "warnings": warnings}


def crowd(s: dict, prev: dict | None = None) -> dict:
    """Freshness (10 points), attention (10: boosts, socials, rising boosts) and the poll-over-poll
    trend (5: price and trade count both up). Attention is capped at 10 points."""
    age = s["age_h"]
    fresh = 10 if age < 6 else 7 if age < 24 else 4 if age < 72 else 0
    attention = min(10.0, _scale(s["boosts"], 0, 100, 5) + (3 if s["socials"] else 0)
                    + (2 if prev and s["boosts"] > prev["boosts"] else 0))
    trend = 5 if prev and s["price"] > prev["price"] and s["b1h"] + s["s1h"] > prev["b1h"] + prev["s1h"] else 0
    reasons, warnings = [], []
    if fresh >= 7:
        reasons.append(f"fresh pair: {age:.1f}h old")
    if s["boosts"]:
        reasons.append(f"{s['boosts']:.0f} active DexScreener boosts")
    if s["dex_paid"]:
        reasons.append("Dex paid (DexScreener profile) - dev is investing in it")
    elif not s["socials"] and not s["websites"]:
        warnings.append("not Dex paid yet and no socials listed - normal early (big coins often pay "
                        "late), check before sizing up")
    if trend:
        reasons.append("price and trade count both up since last check")
    pts = fresh + attention + trend
    return {"score": _vote(pts, 25.0), "pts": pts, "max": 25.0,
            "why": f"{age:.1f}h old, {s['boosts']:.0f} boosts, trades {'up' if trend else 'flat'} since last check",
            "reasons": reasons, "warnings": warnings}


def coinmodel_vote(p: float | None, threshold: float | None) -> dict:
    """The coin model's chance of doubling before -40%, as a vote: the bar maps to 50, certain to 100,
    nothing to 0. None when there is no model or no bar (the caller reads p from modeltrain.score_now)."""
    if p is None or threshold is None:
        return {"score": None, "why": "no coin model yet"}
    bar = min(max(float(threshold), 1e-6), 1.0 - 1e-6)
    score = 50 * p / bar if p < bar else 50 + 50 * min(1.0, (p - bar) / (1.0 - bar))
    return {"score": round(score, 1), "why": f"{p:.0%} chance of doubling before -40% (bar {bar:.0%})"}


def smart(buyers: int | None) -> dict:
    """Smart-wallet vote: how many of the top smart wallets bought this coin lately (smart.recent_buyers).
    1 buyer = 50, 2 = 75, 3 or more = 100. None (no vote) when there is no smart list or none of them
    bought it: a coin nobody smart touched is not a bad coin, so it is left out of the average.
    pts/max stay 0 so the legacy point sum (specialists_on False) is unchanged."""
    if not buyers:
        return {"score": None, "pts": 0.0, "max": 0.0, "why": "no smart wallet bought it",
                "reasons": [], "warnings": []}
    n = int(buyers)
    return {"score": float(50 + 25 * (min(n, 3) - 1)), "pts": 0.0, "max": 0.0,
            "why": f"{n} smart wallet{'s' if n != 1 else ''} bought it lately",
            "reasons": [f"{n} smart wallet{'s' if n != 1 else ''} bought it lately"], "warnings": []}


def safety(s: dict, rug: dict | None, cfg, *, pair_addr: str = "", base: dict | None = None,
           position: bool = False, dev_pct: float | None = None, sniper_share: float | None = None) -> dict:
    """Safety checks. Returns:
      veto        - block the call (only when the coin fails a hard check: holder or insider
                    concentration at the HIGH RISK level, a liquidity floor, a dev wallet too big,
                    a bundle or sniper share at its floor)
      reason      - why it is vetoed
      penalty     - points taken off the score (soft risk: thin liquidity, rug warnings, concentration)
      warnings    - texts for the card; risky - the HIGH RISK flag
      holders     - (top10 %, insiders, insider %) when RugCheck data exists
      bundle_share, sniper_share, dev_pct - the numbers behind the bundle/sniper/dev checks, for the log
      force_sell  - position mode only: rug signs appeared since the call (base = the report at the call)
    dev_pct is the creator's share of supply (%) when the caller knows it; None = not measured, no check.
    sniper_share (0-1) is None until a timing source exists, so its veto cannot fire yet."""
    out = {"veto": False, "reason": "", "penalty": 0.0, "warnings": [], "risky": False,
           "holders": None, "force_sell": False, "status": "ok", "bundle_share": None,
           "sniper_share": sniper_share, "dev_pct": dev_pct}
    veto, penalty = [], 0.0
    if s["mcap"] > 0 and s["liq"] / s["mcap"] < 0.03:
        penalty += 5
        out["warnings"].append("thin liquidity vs market cap - hard to exit size")
    if not s["curve"] and s["liq"] < cfg.min_liquidity_usd:
        veto.append(f"liquidity ${s['liq']:,.0f} too low")
    if dev_pct is not None and dev_pct >= MAX_DEV_PCT:
        veto.append(f"dev wallet holds {dev_pct:.0f}% of supply")
    if sniper_share is not None:
        if sniper_share >= SNIPER_VETO:
            veto.append(f"snipers hold {sniper_share:.0%} of supply")
        elif sniper_share >= SNIPER_WARN:
            out["warnings"].append(f"snipers hold {sniper_share:.0%} of supply")
    top10 = insiders = insider_pct = None
    if rug:
        bundle, bwallets = bundle_risk(rug)
        out["bundle_share"] = bundle
        if bundle >= BUNDLE_VETO:
            veto.append(f"bundle: {bwallets} linked wallets funded together hold {bundle:.0%} of supply")
        elif bundle >= BUNDLE_WARN:
            out["warnings"].append(f"bundle: {bwallets} linked wallets funded together hold {bundle:.0%} of supply")
        warns = [r.get("name", "?") for r in rug.get("risks") or [] if r.get("level") == "warn"]
        if warns:
            penalty += min(9, 3 * len(warns))
            out["warnings"].append("rugcheck: " + ", ".join(warns))
        top10, insiders, insider_pct = holder_risk(rug, pair_addr)
        out["holders"] = (top10, insiders, insider_pct)
        if top10 is not None and top10 >= cfg.max_top10_pct:
            penalty += 10
            out["risky"] = True
            out["warnings"].append(f"top 10 wallets hold {top10:.0f}% of supply - they can dump on you")
        elif top10 is not None and top10 >= cfg.warn_top10_pct:
            penalty += 5
            out["warnings"].append(f"top 10 wallets hold {top10:.0f}% of supply")
        if top10 is not None and top10 >= VETO_TOP10_PCT:
            veto.append(f"top 10 wallets hold {top10:.0f}% of supply")
        if insider_pct >= INSIDER_RISKY_PCT:
            penalty += 10
            out["risky"] = True
            out["warnings"].append(f"{insiders} linked insider wallets hold {insider_pct:.0f}% of supply - coordinated dump risk")
        elif insider_pct >= INSIDER_WARN_PCT:
            penalty += 5
            out["warnings"].append(f"{insiders} linked insider wallets hold {insider_pct:.0f}% of supply")
        if insider_pct >= VETO_INSIDER_PCT:
            veto.append(f"{insiders} linked insider wallets hold {insider_pct:.0f}% of supply")
        locked = rug.get("lpLockedPct")
        if locked is not None and locked < 50:
            penalty += 5
            out["warnings"].append(f"only {locked:.0f}% of LP locked")
    if position and rug:
        # Sell-veto for an open call: only signs that appeared after the call count
        reasons = []
        new = _dangers(rug) - _dangers(base)
        if new:
            reasons.append("new rug signs: " + ", ".join(sorted(new)))
        if insider_pct is not None and insider_pct >= INSIDER_RISKY_PCT:
            bins = holder_risk(base, pair_addr)[2] if base else 0.0
            if bins < INSIDER_RISKY_PCT:
                reasons.append(f"{insiders} linked insider wallets now hold {insider_pct:.0f}%")
        if top10 is not None and top10 >= cfg.max_top10_pct:
            btop = holder_risk(base, pair_addr)[0] if base else None
            if btop is None or btop < cfg.max_top10_pct:
                reasons.append(f"top 10 wallets now hold {top10:.0f}%")
        out["force_sell"] = bool(reasons)
        out["reason"] = "; ".join(reasons)
    out["penalty"] = penalty
    out["veto"] = bool(veto) and not position
    out["reason"] = "; ".join(veto) if veto and not position else out["reason"]
    out["status"] = "veto" if out["veto"] else "risk" if out["risky"] else "ok"
    return out


def combine(votes: dict, weights: dict | None = None) -> float | None:
    """Weighted average (0-100) of the votes that exist. None votes are left out; a weight of 0 switches
    a specialist off. Returns None when nothing was measurable. The safety veto is not part of this."""
    weights = DEFAULT_WEIGHTS if weights is None else weights
    num = den = 0.0
    for name, score in votes.items():
        if score is None:
            continue
        w = float(weights.get(name, 1.0))
        if w <= 0:
            continue
        num += w * score
        den += w
    return round(num / den, 1) if den else None
