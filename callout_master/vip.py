"""VIP tweet alarm: a NEW post from a VIP account rings the app's alarm (distinct siren, a spoken
"VIP tweet from <name>", a red banner at the top of Bot Calls; to your phone in Real mode).

Posts come through the same X feed as the caller accounts (twitter.py). Rules:
- a post is alarmed once (dedupe by post id), and posts from before the app started are skipped,
- at most one alarm per account every COOLDOWN_S seconds (later posts still show on the banner, silently),
- a VIP post never buys anything: coins it names are only added to the watch list, and the normal
  signal rules decide.
"""
from __future__ import annotations

import re
from collections import deque
from datetime import datetime

TICKER_RE = re.compile(r"\$([A-Za-z][A-Za-z0-9]{1,11})\b")
COOLDOWN_S = 120       # one alarm per account per this many seconds
SEEN_MAX = 5000        # post ids remembered for dedupe
BANNER_MAX = 12        # posts kept for the banner


def parse_time(text: str | None) -> float | None:
    """X timestamps (ISO 8601, 'Z' suffix) as epoch seconds; None when missing or unreadable."""
    if not text:
        return None
    try:
        return datetime.fromisoformat(str(text).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def tickers(text: str | None) -> list[str]:
    """$TICKERS in a post, in order, without repeats (case kept, matching is case-insensitive)."""
    return list(dict.fromkeys(m for m in TICKER_RE.findall(text or "")))


class VipWatch:
    def __init__(self, started: float):
        self.started = started
        self._seen: dict[str, None] = {}          # post ids, oldest first (bounded)
        self.last_alarm: dict[str, float] = {}     # account -> when its last alarm sounded
        self.posts: deque = deque(maxlen=BANNER_MAX)  # newest first, for the banner

    def observe(self, tweets: list[dict], accounts: list[str], now: float) -> list[dict]:
        """New VIP posts in this batch of tweets (newest first). Each post dict has alarm=True when it
        may sound the alarm now; the others are only shown on the banner."""
        vips = {a.lower() for a in accounts if a}
        out = []
        for t in tweets or []:
            user = str(t.get("user") or "")
            if not vips or user.lower() not in vips:
                continue
            pid = str(t.get("id") or "")
            if not pid or pid in self._seen:
                continue
            self._seen[pid] = None
            while len(self._seen) > SEEN_MAX:
                self._seen.pop(next(iter(self._seen)))
            created = parse_time(t.get("time"))
            if created is not None and created < self.started:
                continue                           # posted before the app started: history, not news
            key = user.lower()
            alarm = now - self.last_alarm.get(key, float("-inf")) >= COOLDOWN_S
            if alarm:
                self.last_alarm[key] = now
            text = str(t.get("text") or "")
            post = {"id": pid, "user": user, "text": text, "url": t.get("url") or f"https://x.com/{user}/status/{pid}",
                    "time": t.get("time") or "", "seen_at": now, "alarm": alarm,
                    "addresses": list(t.get("addresses") or []), "tickers": tickers(text), "coins": []}
            self.posts.appendleft(post)
            out.append(post)
        return out

    def view(self) -> list[dict]:
        return [dict(p) for p in self.posts]
