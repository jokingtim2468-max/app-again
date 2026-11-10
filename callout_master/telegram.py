"""Telegram caller feed. Free: reads each public channel's web preview page
(https://t.me/s/<channel>), no account or API key. Only public channels have that page."""
from __future__ import annotations

import html
import logging
import re
import time
import urllib.error
import urllib.request

from .config import Config
from .twitter import extract_addresses

POST_RE = re.compile(r'<div class="tgme_widget_message_wrap.*?(?=<div class="tgme_widget_message_wrap|\Z)', re.S)
log = logging.getLogger("callout.telegram")
NAME_RE = re.compile(r"^[A-Za-z0-9_]{4,64}$")


def fetch_page(channel: str) -> str:
    req = urllib.request.Request(f"https://t.me/s/{channel}", headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.read().decode("utf-8", "replace")


def parse_posts(page: str) -> list[dict]:
    """[{id, time, text, links}] for every post on a channel page, oldest first."""
    posts = []
    for block in POST_RE.findall(page):
        post = re.search(r'data-post="([^"/]+)/(\d+)"', block)
        if not post:
            continue
        body = re.search(r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', block, re.S)
        raw = body.group(1) if body else ""
        text = html.unescape(re.sub(r"<[^>]+>", " ", raw.replace("<br/>", "\n")))
        links = " ".join(html.unescape(h) for h in re.findall(r'href="([^"]+)"', raw))
        when = re.search(r'<time datetime="([^"]+)"', block)
        posts.append({"channel": post.group(1), "id": int(post.group(2)), "time": when.group(1) if when else "",
                      "text": re.sub(r"[ \t]+", " ", text).strip(), "links": links})
    return posts


class TelegramFeed:
    """Same interface as XFeed: poll(), mention_count(), hot(), mentions, error, enabled."""

    def __init__(self, cfg: Config, fetch=fetch_page):
        self.cfg, self.fetch = cfg, fetch
        self.last_id: dict[str, int] = {}
        self.mentions: dict[str, dict[str, float]] = {}  # address -> {"tg:channel": last time posted}
        self.error = ""

    @property
    def enabled(self) -> bool:
        return bool(self.cfg.tg_channels)

    def poll(self, now: float | None = None) -> list[dict]:
        now = now or time.time()
        items, failed = [], []
        for channel in self.cfg.tg_channels:
            if not NAME_RE.match(channel):
                failed.append(channel)
                continue
            try:
                posts = parse_posts(self.fetch(channel))
            except (urllib.error.URLError, TimeoutError, ValueError) as exc:
                log.warning("t.me/s/%s failed: %s", channel, getattr(exc, "reason", exc))
                failed.append(channel)
                continue
            if not posts and channel not in self.last_id:
                log.warning("Telegram channel %s has no public page (private, renamed or deleted)", channel)
                failed.append(channel)  # private channel, wrong name, or preview disabled
                continue
            first_look = channel not in self.last_id
            seen = self.last_id.get(channel, 0)
            for p in posts:
                if p["id"] <= seen:
                    continue
                addresses = extract_addresses(p["text"] + " " + p["links"])
                if not first_look:  # history already on the page at startup is shown but not counted
                    for addr in addresses:
                        self.mentions.setdefault(addr, {})[f"tg:{channel}"] = now
                items.append({"id": f"tg{channel}{p['id']}", "sort": p["time"], "time": p["time"], "history": first_look,
                              "user": channel, "source": "telegram", "text": p["text"][:600],
                              "url": f"https://t.me/{channel}/{p['id']}", "addresses": addresses})
            if posts:
                self.last_id[channel] = max(seen, max(p["id"] for p in posts))
        self.error = f"Telegram channels not readable: {', '.join(failed)}" if failed else ""
        return sorted(items, key=lambda t: t["sort"], reverse=True)[:40]

    def mention_count(self, address: str, now: float | None = None) -> int:
        cutoff = (now or time.time()) - self.cfg.x_window_minutes * 60
        return sum(ts >= cutoff for ts in self.mentions.get(address, {}).values())
