"""Deliver callouts: console always, Discord webhook and Telegram when configured."""
from __future__ import annotations

import json
import logging
import sys
import urllib.error
import urllib.parse
import urllib.request

from .config import Config


SELL_REASONS = {"tp": "TAKE PROFIT hit", "trail": "TRAILING STOP - dropped off its high", "sl": "STOP LOSS hit",
                "dev": "DEV SOLD", "expired": "TIME UP - max hold reached", "you": "you sold it",
                "sellers": "SELLERS OUTNUMBER BUYERS (5m)", "safety": "SAFETY - rug signs appeared after the call"}


def position_size(cfg: Config, liq_usd: float) -> tuple[float, str] | None:
    """(USD to put in, what limited it) or None when sizing is off."""
    liq_cap = (liq_usd * cfg.max_liq_pct / 100, f"{cfg.max_liq_pct:g}% of pool liquidity, so you can get out")
    if getattr(cfg, "trade_usd", 0) > 0:
        size, why = min([(cfg.trade_usd, "fixed size per trade"), liq_cap], key=lambda c: c[0])
        return round(size, 2), why
    if cfg.bankroll_usd <= 0:
        return None
    by_risk = cfg.bankroll_usd * cfg.risk_per_trade_pct / 100 / (abs(cfg.stop_loss_pct) / 100)
    caps = [(by_risk, f"stop loss costs {cfg.risk_per_trade_pct:g}% of bankroll"),
            (cfg.bankroll_usd * cfg.max_position_pct / 100, f"max {cfg.max_position_pct:g}% of bankroll"),
            (liq_usd * cfg.max_liq_pct / 100, f"{cfg.max_liq_pct:g}% of pool liquidity, so you can get out")]
    size, why = min(caps, key=lambda c: c[0])
    return round(size, 2), why


def exit_plan(cfg: Config, p: float) -> str:
    from .tracker import trim_ladder
    ladder = trim_ladder(cfg)
    if ladder:
        steps = " | ".join(f"TRIM {share * 100:g}% at ${p * (1 + gain / 100):.10g} (+{gain:g}%)" for gain, share in ladder)
        rest = 1 - sum(share for _, share in ladder)
        targets = f"BUY near ${p:.10g} | {steps}" + (f" | rest {rest * 100:g}% rides" if rest > 1e-9 else "")
    else:
        targets = f"BUY near ${p:.10g} | SELL at ${p * (1 + cfg.take_profit_pct / 100):.10g} (+{cfg.take_profit_pct:g}%)"
    stop = f"STOP ${p * (1 + cfg.stop_loss_pct / 100):.10g} ({cfg.stop_loss_pct:g}%)"
    if ladder and cfg.breakeven_after_trim:
        stop += ", moves to break-even after the first trim"
    return (f"{targets} | {stop} | trailing {cfg.trail_drop_pct:g}% once +{cfg.trail_arm_pct:g}% | "
            f"max hold {cfg.track_hours * 60:g}m")


def format_trim(trim) -> str:
    row = trim["row"]
    left = (row["remaining"] or 0) * 100
    return (f"✂️ TRIM ${row['symbol']}: sell {trim['fraction'] * 100:g}% of your original position now "
            f"(+{trim['pct']:.1f}%, price ${row['last_price']:.10g}). {left:g}% left"
            + (", stop now at break-even." if left > 0 else ".") + f"\nCA: {row['address']}")


def format_sell(row) -> str:
    peak = (row["peak_price"] / row["entry_price"] - 1) * 100
    if row["status"] == "you":
        return (f"✅ You sold ${row['symbol']}: about {row['result_pct']:+.1f}% after costs (high was {peak:+.0f}%)\n"
                f"CA: {row['address']}")
    return (f"🔴 SELL ${row['symbol']} NOW - {SELL_REASONS.get(row['status'], row['status'])}\n"
            f"Price ${row['last_price']:.10g} (bought near ${row['entry_price']:.10g}) | "
            f"{row['result_pct']:+.1f}% after costs | high was {peak:+.0f}%\n"
            f"CA: {row['address']}")


def format_callout(level: str, pair: dict, ev, snap: dict, cfg: Config) -> str:
    base = pair.get("baseToken") or {}
    lines = [
        f"🟢 BUY {'⚠️' if ev.risky else '🎓' if 'MIGRATION' in level else '🚀🚀' if 'STRONG' in level else '🚀'} {level} [{ev.category}]: ${base.get('symbol', '?')} ({base.get('name', '?')}) "
        f"on {pair.get('chainId')} - score {ev.score:.0f}/100",
        f"Price ${snap['price']:.10g} | MCap ${snap['mcap']:,.0f} | Liq ${snap['liq']:,.0f} | Age {snap['age_h']:.1f}h",
    ]
    lines += [f"  + {r}" for r in ev.reasons]
    lines += [f"  ! {w}" for w in ev.warnings]
    lines.append(exit_plan(cfg, snap["price"]))
    sized = position_size(cfg, snap["liq"])
    if sized:
        lines.append(f"SIZE: ${sized[0]:,.2f} ({sized[1]})")
    lines.append(f"CA: {base.get('address')}")
    lines.append(pair.get("url") or "")
    return "\n".join(lines)


def _post(url: str, payload: dict) -> None:
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json", "User-Agent": "callout-master"}
    )
    urllib.request.urlopen(req, timeout=10).close()


def send(text: str, cfg: Config) -> None:
    try:
        print(text + "\n", flush=True)
    except UnicodeEncodeError:  # legacy Windows consoles
        print(text.encode("ascii", "replace").decode() + "\n", flush=True)
    for name, url, payload in (
        ("discord", cfg.discord_webhook_url, {"content": text[:1900]}),
        ("telegram",
         cfg.telegram_bot_token and cfg.telegram_chat_id
         and f"https://api.telegram.org/bot{cfg.telegram_bot_token}/sendMessage",
         {"chat_id": cfg.telegram_chat_id, "text": text[:4000], "disable_web_page_preview": True}),
    ):
        if not url:
            continue
        try:
            _post(url, payload)
        except (urllib.error.URLError, TimeoutError) as exc:
            logging.getLogger("callout.alerts").warning("%s alert not delivered: %s", name, getattr(exc, "reason", exc))
