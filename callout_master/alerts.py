"""Deliver callouts: console always, Discord webhook and Telegram when configured."""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.parse
import urllib.request

from .config import Config


SELL_REASONS = {"tp": "TAKE PROFIT hit", "trail": "TRAILING STOP - dropped off its high", "sl": "STOP LOSS hit",
                "dev": "DEV SOLD", "expired": "TIME UP - max hold reached", "you": "you sold it"}


def position_size(cfg: Config, liq_usd: float) -> tuple[float, str] | None:
    """(USD to put in, what limited it) or None when sizing is off."""
    if cfg.bankroll_usd <= 0:
        return None
    by_risk = cfg.bankroll_usd * cfg.risk_per_trade_pct / 100 / (abs(cfg.stop_loss_pct) / 100)
    caps = [(by_risk, f"stop loss costs {cfg.risk_per_trade_pct:g}% of bankroll"),
            (cfg.bankroll_usd * cfg.max_position_pct / 100, f"max {cfg.max_position_pct:g}% of bankroll"),
            (liq_usd * cfg.max_liq_pct / 100, f"{cfg.max_liq_pct:g}% of pool liquidity, so you can get out")]
    size, why = min(caps, key=lambda c: c[0])
    return round(size, 2), why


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
    p = snap["price"]
    lines.append(f"BUY near ${p:.10g} | SELL at ${p * (1 + cfg.take_profit_pct / 100):.10g} (+{cfg.take_profit_pct:g}%) "
                 f"| STOP ${p * (1 + cfg.stop_loss_pct / 100):.10g} ({cfg.stop_loss_pct:g}%) "
                 f"| trailing {cfg.trail_drop_pct:g}% once +{cfg.trail_arm_pct:g}% | max hold {cfg.track_hours * 60:g}m")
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
            print(f"[warn] {name} alert failed: {exc}", file=sys.stderr)
