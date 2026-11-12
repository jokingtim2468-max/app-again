"""Scoring: turn one market snapshot (plus the previous one) into a 0-100 momentum score.

Pure functions, no I/O. A token is first run through hard safety filters; survivors get
points for the things that tend to precede a run: volume accelerating, buyers outnumbering
sellers, price starting to move, high turnover against liquidity, a fresh pair, and attention.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

from .config import Config


@dataclass
class Evaluation:
    score: float = 0.0
    reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    rejected: str = ""  # non-empty = failed a hard filter
    risky: bool = False  # RugCheck danger flags present (rug play)
    category: str = ""   # MIGRATED | BONDING | NEW PAIR | ESTABLISHED | NEWS
    top10_pct: float | None = None  # supply held by the 10 biggest non-pool wallets
    insiders: int = 0               # linked insider wallets RugCheck found
    insider_pct: float = 0.0        # % of supply those wallets hold now

    def level(self, cfg: Config) -> str:
        if self.rejected or self.score < cfg.callout_score:
            return ""
        level = "STRONG" if self.score >= cfg.strong_score else "CALLOUT"
        return f"HIGH RISK {level}" if self.risky else level


BONDING_DEXES = {"pumpfun", "launchlab", "meteoradbc", "fourmeme", "moonshot", "moonit", "boop", "heaven", "believe"}
# Launchpad mint-address suffixes: pump.fun / LetsBonk / Moonshot / Boop on Solana, four.meme on BSC.
LAUNCHPAD_SUFFIXES = {"solana": ("pump", "bonk", "moon", "boop"), "bsc": ("4444",)}

# pump.fun bonding curve: constant product on virtual reserves (30 SOL x 1.073B tokens).
PUMP_VIRTUAL_SOL, PUMP_VIRTUAL_TOKENS = 30.0, 1_073_000_000.0


def pump_progress(price_native: float, graduation_sol: float = 85.0) -> float:
    """Estimated % of the way to migration, from the token's price in SOL."""
    raised = (PUMP_VIRTUAL_SOL * PUMP_VIRTUAL_TOKENS * price_native) ** 0.5 - PUMP_VIRTUAL_SOL
    return max(0.0, min(100.0, 100 * raised / graduation_sol))


def news_theme(pair: dict, keywords: list[str]) -> str:
    """The news keyword a coin is named after, or "". Short keywords must match the whole name or
    symbol (so "gta" doesn't hit "VEGETABLE"); 5+ letter ones may appear anywhere in it."""
    base = pair.get("baseToken") or {}
    name = re.sub(r"[^a-z0-9]", "", (base.get("name") or "").lower())
    sym = re.sub(r"[^a-z0-9]", "", (base.get("symbol") or "").lower())
    for kw in keywords:
        k = re.sub(r"[^a-z0-9]", "", kw.lower())
        if k and (k in (name, sym) or (len(k) >= 4 and (name.startswith(k) or sym.startswith(k)))
                  or (len(k) >= 5 and (k in name or k in sym))):
            return kw
    return ""


def categorize(pair: dict, age_h: float, was_bonding: bool = False) -> str:
    """MIGRATED = launchpad token that graduated to a real pool (pair age = time since migration)."""
    dex = (pair.get("dexId") or "").lower()
    addr = ((pair.get("baseToken") or {}).get("address") or "").lower()
    if dex in BONDING_DEXES:
        return "BONDING"
    if was_bonding or addr.endswith(LAUNCHPAD_SUFFIXES.get(pair.get("chainId"), ("\0",))):
        return "MIGRATED"
    return "NEW PAIR" if age_h < 24 else "ESTABLISHED"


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


# A launchpad bonding curve holds SOL worth roughly 20% of market cap; counted both sides, the way
# DexScreener reports pool liquidity, that is about 40%.
CURVE_LIQ_SHARE = 0.4

def snapshot(pair: dict) -> dict:
    """Flatten the DexScreener pair into the numbers we score on. Coins still on a launchpad bonding
    curve report $0 liquidity (there is no pool yet); their liquidity is estimated from market cap
    and they are marked curve=True."""
    txns, vol, chg = pair.get("txns") or {}, pair.get("volume") or {}, pair.get("priceChange") or {}
    info = pair.get("info") or {}
    created = pair.get("pairCreatedAt") or 0
    liq = _num(pair.get("liquidity"), "usd")
    mcap = _num(pair, "marketCap") or _num(pair, "fdv")
    curve = (pair.get("dexId") or "").lower() in BONDING_DEXES and liq <= 0
    return {
        "curve": curve,
        "price": _num(pair, "priceUsd"),
        "liq": mcap * CURVE_LIQ_SHARE if curve else liq,
        "mcap": mcap,
        "v5": _num(vol, "m5"), "v1h": _num(vol, "h1"), "v6h": _num(vol, "h6"),
        "v24h": max(_num(vol, "h24"), _num(vol, "h6"), _num(vol, "h1")),
        "b5": _num(txns.get("m5"), "buys"), "s5": _num(txns.get("m5"), "sells"),
        "b1h": _num(txns.get("h1"), "buys"), "s1h": _num(txns.get("h1"), "sells"),
        "c5": _num(chg, "m5"), "c1h": _num(chg, "h1"), "c6h": _num(chg, "h6"), "c24h": _num(chg, "h24"),
        # False when the source did not send the field at all (a real 0% is True with 0.0)
        "has_c5": chg.get("m5") is not None, "has_c1h": chg.get("h1") is not None,
        "age_h": (time.time() - created / 1000) / 3600 if created else 1e9,
        "boosts": _num(pair.get("boosts"), "active"),
        "socials": len(info.get("socials") or []), "websites": len(info.get("websites") or []),
        "dex_paid": bool(info.get("imageUrl") or info.get("header")),  # DexScreener profile = paid
    }


def fake_volume(v24h: float, mcap: float, age_h: float, min_pct: float) -> bool:
    """True when a coin a day or more old trades too little for its claimed market cap (fake /
    dead token). Coins under 24h are never judged by this, so fresh launches and short-term
    callouts are not ruled out just for being new."""
    if min_pct <= 0 or mcap <= 0 or age_h < 24:
        return False
    return v24h < mcap * min_pct / 100


def insider_risk(rug: dict) -> tuple[int, float]:
    """(linked insider wallets, % of supply they hold now). Networks that cannot be real - more
    wallets than the coin has holders, or more than the whole supply - are pool noise and skipped."""
    supply = float(((rug.get("token") or {}).get("supply")) or 0)
    holders = int(rug.get("totalHolders") or 0)
    count, pct = 0, 0.0
    for net in rug.get("insiderNetworks") or []:
        size = int(net.get("size") or 0)
        share = 100 * float(net.get("currentHolding") or 0) / supply if supply else 0.0
        if (holders and size > holders) or share > 100:
            continue
        count, pct = count + size, pct + share
    return count, round(pct, 1)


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


def evaluate(pair: dict, prev: dict | None, rug: dict | None, cfg: Config,
             was_bonding: bool = False, mentions: int = 0) -> Evaluation:
    """prev = snapshot() of this token from the previous poll, if any."""
    s, ev = snapshot(pair), Evaluation()
    ev.category = categorize(pair, s["age_h"], was_bonding)
    theme = news_theme(pair, cfg.news_keywords)
    if theme:
        if ev.category in ("NEW PAIR", "ESTABLISHED"):  # launchpad categories keep their own logic
            ev.category = "NEWS"
        ev.warnings.append(f"news coin ({theme}) - these spike and fade fast; past ones mostly lost")

    # ---- hard safety filters ----
    if s["price"] <= 0:
        ev.rejected = "no price"
    elif s["liq"] < cfg.min_liquidity_usd and not s["curve"]:
        ev.rejected = f"liquidity ${s['liq']:,.0f} too low"
    elif not (cfg.min_market_cap_usd <= s["mcap"] or (s["curve"] and s["mcap"] > 0)) \
            or s["mcap"] > cfg.max_market_cap_usd:
        # A pump.fun curve coin starts far below the floor (a fresh launch is ~$4k-$12k), so curve
        # coins are exempt from the minimum; the maximum still applies.
        ev.rejected = f"market cap ${s['mcap']:,.0f} out of range"
    elif fake_volume(s["v24h"], s["mcap"], s["age_h"], cfg.min_daily_volume_pct_of_mcap):
        ev.rejected = (f"fake-looking: ${s['v24h']:,.0f} daily volume on "
                       f"${s['mcap']:,.0f} market cap")
    elif s["b5"] + s["s5"] < cfg.min_m5_txns:
        ev.rejected = "not enough trades in last 5m"
    elif s["c24h"] <= cfg.max_h24_drop_pct:
        ev.rejected = f"already dumped {s['c24h']:.0f}% in 24h"
    elif s["b1h"] >= 20 and s["s1h"] == 0:
        ev.rejected = "nobody can sell (honeypot pattern)"
    elif prev and prev["liq"] > 0 and not s["curve"] and s["liq"] < prev["liq"] * cfg.liquidity_pull_ratio:
        ev.rejected = "liquidity being pulled"
    else:
        dangers = [r.get("name", "?") for r in (rug or {}).get("risks") or [] if r.get("level") == "danger"]
        if dangers and cfg.rug_mode == "reject":
            ev.rejected = "rugcheck danger: " + ", ".join(dangers)
        elif dangers:
            ev.risky = True
            ev.warnings.append("RUG RISK: " + ", ".join(dangers) + " - set sell-on-dev-sell and size small")
    if ev.rejected:
        return ev
    if s["curve"]:
        ev.warnings.append(f"still on its bonding curve (liquidity ~${s['liq']:,.0f} estimated) - "
                           "very early and very risky; it can stall before migrating")

    # Missing data is not zero. A figure that cannot be measured yet is left out of the total, and the
    # component points are scaled up over the weight that could be measured (see `unmeasured` below).
    # Before this, a coin under 10 minutes old had its volume and momentum points forced to 0, so it
    # could never score above 55 and never reached the 65 callout line, however strong its launch was.
    comp, unmeasured = 0.0, 0.0   # component points earned; weight of the components not measurable yet

    # ---- volume acceleration (25) ----
    # Averages are taken over the pair's real lifetime: for a 20-minute-old pair the "1h" volume
    # is only 20 minutes of trading. Under 10 minutes there is no 5m baseline to compare against.
    age_min = s["age_h"] * 60
    has_history = age_min >= 10
    avg5 = s["v1h"] / min(12.0, max(age_min / 5, 1.0))
    accel5 = s["v5"] / avg5 if has_history and avg5 > 0 else 0
    avg1h = s["v6h"] / min(6.0, max(s["age_h"], 1.0))
    accel1h = s["v1h"] / avg1h if s["age_h"] >= 1.5 and avg1h > 0 else 0
    if not has_history:
        unmeasured += 17      # no 5m baseline yet
    if s["age_h"] < 1.5:
        unmeasured += 8       # no 1h baseline yet
    pts = _scale(accel5, 1.0, 3.0, 17) + _scale(accel1h, 1.0, 2.5, 8)
    if pts >= 5:
        ev.reasons.append(f"volume accelerating: 5m pace is {accel5:.1f}x its recent average")
    comp += pts

    # ---- buy pressure (20) ----
    r5 = s["b5"] / (s["b5"] + s["s5"]) if s["b5"] + s["s5"] else 0.5
    r1h = s["b1h"] / (s["b1h"] + s["s1h"]) if s["b1h"] + s["s1h"] else 0.5
    pts = _scale(r5, 0.5, 0.75, 12) + _scale(r1h, 0.5, 0.65, 8)
    if pts >= 5:
        ev.reasons.append(f"buy pressure: {r5:.0%} of 5m trades are buys ({s['b5']:.0f} vs {s['s5']:.0f} sells)")
    comp += pts

    # ---- price momentum (20), minus a penalty for being late ----
    # The 5m and 1h changes are measured from the launch price, so they count from the first poll.
    # Only a change the source did not send at all is left out.
    pts = 0.0
    if s["has_c5"]:
        pts += _scale(s["c5"], 0, 15, 10)
    else:
        unmeasured += 10
    if s["has_c1h"]:
        pts += _scale(s["c1h"], 0, 50, 10)
    else:
        unmeasured += 10
    if not has_history:
        ev.warnings.append(f"only {age_min:.0f}m old - no volume baseline yet, so volume acceleration is not scored")
    if pts >= 5 and s["c5"] >= 0:
        ev.reasons.append(f"price moving: {s['c5']:+.1f}% in 5m, {s['c1h']:+.1f}% in 1h")
    comp += pts
    if s["c5"] >= cfg.pumped_5m_pct:
        ev.score -= 25
        ev.warnings.append(f"already pumped {s['c5']:+.0f}% in 5m - buying here is usually buying the top")
    elif s["c1h"] > 200 or s["c6h"] > 500:
        ev.score -= 10
        ev.warnings.append(f"already ran hard (+{s['c1h']:.0f}% 1h, +{s['c6h']:.0f}% 6h) - late entry risk")

    # ---- turnover vs liquidity (10) ----
    turnover = s["v1h"] / s["liq"] if s["liq"] > 0 else 0.0
    pts = _scale(turnover, 0.2, 2.0, 10)
    if pts >= 4:
        ev.reasons.append(f"hot turnover: 1h volume is {turnover:.1f}x pool liquidity")
    comp += pts

    # ---- freshness (10) ----
    age = s["age_h"]
    pts = 10 if age < 6 else 7 if age < 24 else 4 if age < 72 else 0
    if pts >= 7:
        ev.reasons.append(f"fresh pair: {age:.1f}h old")
    comp += pts

    # ---- fresh migration bonus ----
    if ev.category == "MIGRATED" and age < 6:
        ev.score += cfg.migrated_bonus
        ev.reasons.append(f"just migrated from its launchpad {age:.1f}h ago")

    # ---- twitter callers ----
    if mentions >= cfg.x_min_mentions:
        ev.score += cfg.x_mention_bonus
        ev.reasons.append(f"{mentions} followed callers posted it in the last {cfg.x_window_minutes:.0f}m")

    # ---- attention (10) ----
    pts = _scale(s["boosts"], 0, 100, 5) + (3 if s["socials"] else 0) + (2 if prev and s["boosts"] > prev["boosts"] else 0)
    if s["boosts"]:
        ev.reasons.append(f"{s['boosts']:.0f} active DexScreener boosts")
    if s["dex_paid"]:
        ev.reasons.append("Dex paid (DexScreener profile) - dev is investing in it")
    elif not s["socials"] and not s["websites"]:
        ev.warnings.append("not Dex paid yet and no socials listed - normal early (big coins often pay "
                           "late), check before sizing up")
    comp += min(pts, 10)

    # ---- poll-over-poll trend (5) ----
    if prev and s["price"] > prev["price"] and s["b1h"] + s["s1h"] > prev["b1h"] + prev["s1h"]:
        comp += 5
        ev.reasons.append("price and trade count both up since last check")

    # The component points, scaled to 100 over the weight that could be measured (unchanged when
    # nothing was missing, which is every coin older than 1.5 hours with its price changes sent).
    ev.score += comp * 100 / (100 - unmeasured)

    # ---- risk penalties ----
    if s["liq"] / s["mcap"] < 0.03:
        ev.score -= 5
        ev.warnings.append("thin liquidity vs market cap - hard to exit size")
    if rug:
        warns = [r.get("name", "?") for r in rug.get("risks") or [] if r.get("level") == "warn"]
        if warns:
            ev.score -= min(9, 3 * len(warns))
            ev.warnings.append("rugcheck: " + ", ".join(warns))
        ev.top10_pct, ev.insiders, ev.insider_pct = holder_risk(rug, pair.get("pairAddress", ""))
        if ev.top10_pct is not None and ev.top10_pct >= cfg.max_top10_pct:
            ev.score -= 10
            ev.risky = True
            ev.warnings.append(f"top 10 wallets hold {ev.top10_pct:.0f}% of supply - they can dump on you")
        elif ev.top10_pct is not None and ev.top10_pct >= cfg.warn_top10_pct:
            ev.score -= 5
            ev.warnings.append(f"top 10 wallets hold {ev.top10_pct:.0f}% of supply")
        if ev.insider_pct >= 20:
            ev.score -= 10
            ev.risky = True
            ev.warnings.append(f"{ev.insiders} linked insider wallets hold {ev.insider_pct:.0f}% of supply - coordinated dump risk")
        elif ev.insider_pct >= 5:
            ev.score -= 5
            ev.warnings.append(f"{ev.insiders} linked insider wallets hold {ev.insider_pct:.0f}% of supply")
        locked = rug.get("lpLockedPct")
        if locked is not None and locked < 50:
            ev.score -= 5
            ev.warnings.append(f"only {locked:.0f}% of LP locked")

    ev.score = max(0.0, min(100.0, round(ev.score, 1)))
    return ev
