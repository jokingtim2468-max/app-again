"""Scoring: turn one market snapshot (plus the previous one) into a 0-100 momentum score.

Pure functions, no I/O. A token is first run through hard safety filters. The survivors are then
scored by the specialists in specialists.py (order flow, chart, crowd), which each vote and are
combined by a weighted average (cfg.specialist_weights). The safety checks can veto a call outright
or take points off. With cfg.specialists_on False the score is the plain sum of the same points, as
before the specialists existed.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

from . import specialists
from .config import Config
from .specialists import _num, _scale, holder_risk, insider_risk  # noqa: F401  (holder_risk/insider_risk re-exported)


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
    votes: dict = field(default_factory=dict)   # specialist name -> 0-100 vote or None (specialists on only)
    why: dict = field(default_factory=dict)     # specialist name -> short text (specialists on only)
    vote_adj: float = 0.0                       # points added or taken off after the vote (bonuses, penalties)
    safety: str = "ok"                          # ok | risk (HIGH RISK flags) | veto
    bundle_share: float | None = None           # share of supply in linked bundles (0-1), None = no RugCheck
    sniper_share: float | None = None           # share held by early snipers (0-1); None = not measurable yet
    dev_pct: float | None = None                # creator wallet's share of supply, % (None = not measured)
    smart_buyers: int | None = None             # top smart wallets that bought it lately (None = no list)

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
    curve = (pair.get("dexId") or "").lower() in BONDING_DEXES and (liq <= 0 or (mcap > 0 and liq < mcap * 0.01))
    # Report 2026-11-13: curve coins sometimes report a tiny nonzero liquidity ($23 on a $500k coin),
    # which skipped them as "liquidity too low". Under 1% of market cap is not a real pool.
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


def evaluate(pair: dict, prev: dict | None, rug: dict | None, cfg: Config,
             was_bonding: bool = False, mentions: int = 0, smart_buyers: int | None = None,
             sniper_share: float | None = None, memo: dict | None = None) -> Evaluation:
    """prev = snapshot() of this token from the previous poll, if any. smart_buyers = how many top smart
    wallets bought this coin lately (smart.recent_buyers), None when there is no smart list.
    memo = a dict shared by every evaluation of the same coin in one poll (the paper sims): it holds the snapshot,
    the news match and the votes that do not depend on the settings, so they are computed once."""
    memo = {} if memo is None else memo
    if "snap" not in memo:
        memo["snap"] = snapshot(pair)
    s, ev = memo["snap"], Evaluation()
    ev.category = categorize(pair, s["age_h"], was_bonding)
    tkey = ("theme", tuple(cfg.news_keywords))
    if tkey not in memo:
        memo[tkey] = news_theme(pair, cfg.news_keywords)
    theme = memo[tkey]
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

    # ---- the specialists: each one votes on one side of the coin (specialists.py) ----
    # Missing data is not zero: a specialist whose inputs cannot be measured yet votes None and is left
    # out of the average (the points it could not earn are not counted against the coin).
    pkey = ("parts", id(prev), smart_buyers)   # the votes read only the snapshot, prev and smart_buyers
    if pkey not in memo:
        memo[pkey] = {"order_flow": specialists.order_flow(s), "chart": specialists.chart(s),
                      "crowd": specialists.crowd(s, prev), "smart": specialists.smart(smart_buyers)}
    parts = memo[pkey]
    sf = specialists.safety(s, rug, cfg, pair_addr=pair.get("pairAddress", ""),
                            dev_pct=specialists.dev_share(rug), sniper_share=sniper_share)
    if cfg.specialists_on and sf["veto"]:
        ev.rejected = "safety: " + sf["reason"]
        return ev
    for part in parts.values():
        ev.reasons += part["reasons"]
        ev.warnings += part["warnings"]
    ev.warnings += sf["warnings"]
    ev.risky = ev.risky or sf["risky"]
    ev.safety = "risk" if ev.risky else "ok"   # the card's safety chip shows the HIGH RISK flag (RugCheck danger or holders)
    if sf["holders"]:
        ev.top10_pct, ev.insiders, ev.insider_pct = sf["holders"]
    ev.bundle_share, ev.sniper_share, ev.dev_pct = sf["bundle_share"], sf["sniper_share"], sf["dev_pct"]
    ev.smart_buyers = smart_buyers

    # ---- bonuses and penalties that sit on top of the vote (unchanged from before the specialists) ----
    adj = 0.0
    age = s["age_h"]
    if ev.category == "MIGRATED" and age < 6:
        adj += cfg.migrated_bonus
        ev.reasons.append(f"just migrated from its launchpad {age:.1f}h ago")
    if mentions >= cfg.x_min_mentions:
        adj += cfg.x_mention_bonus
        ev.reasons.append(f"{mentions} followed callers posted it in the last {cfg.x_window_minutes:.0f}m")
    if s["c5"] >= cfg.pumped_5m_pct:
        adj -= 25
        ev.warnings.append(f"already pumped {s['c5']:+.0f}% in 5m - buying here is usually buying the top")
    elif s["c1h"] > 200 or s["c6h"] > 500:
        adj -= 10
        ev.warnings.append(f"already ran hard (+{s['c1h']:.0f}% 1h, +{s['c6h']:.0f}% 6h) - late entry risk")
    adj -= sf["penalty"]   # soft risk penalties from the safety checks (thin liquidity, rug warnings, concentration)

    # ---- the score ----
    if cfg.specialists_on:
        votes = {name: part["score"] for name, part in parts.items()}
        votes["coinmodel"] = None   # the coin model votes only on swing coins (swing_tick), not here
        base = specialists.combine(votes, cfg.specialist_weights) or 0.0
        ev.votes = votes
        ev.why = {name: part["why"] for name, part in parts.items()}
        ev.why["safety"] = sf["reason"] or ("HIGH RISK flags" if sf["risky"] else "ok")
        ev.vote_adj = round(adj, 2)
    else:
        pts = sum(part["pts"] for part in parts.values())
        measurable = sum(part["max"] for part in parts.values())
        base = pts * 100 / measurable if measurable > 0 else 0.0
    ev.score = max(0.0, min(100.0, round(base + adj, 1)))
    return ev
