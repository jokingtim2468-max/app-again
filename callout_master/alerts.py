"""Deliver callouts: console always, Discord webhook and Telegram when configured."""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.parse
import urllib.request

from .config import Config


def format_callout(level: str, pair: dict, ev, snap: dict) -> str:
    base = pair.get("baseToken") or {}
    lines = [
        f"{'⚠️' if ev.risky else '🎓' if 'MIGRATION' in level else '🚀🚀' if 'STRONG' in level else '🚀'} {level} [{ev.category}]: ${base.get('symbol', '?')} ({base.get('name', '?')}) "
        f"on {pair.get('chainId')} - score {ev.score:.0f}/100",
        f"Price ${snap['price']:.10g} | MCap ${snap['mcap']:,.0f} | Liq ${snap['liq']:,.0f} | Age {snap['age_h']:.1f}h",
    ]
    lines += [f"  + {r}" for r in ev.reasons]
    lines += [f"  ! {w}" for w in ev.warnings]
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
