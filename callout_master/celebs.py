"""Whale / celebrity watcher.

Watches famous accounts (free Telegram mirrors of their posts, or X accounts if you have an X API
token). For each new post it pulls out the words a coin could be named after - $TICKERS,
#hashtags, "quoted phrases", Names And Phrases, SHOUTED words - then hunts DexScreener for coins
with those names created after the post, every few seconds for 15 minutes. The first real match
for each word is alerted with the post attached, and becomes a CELEB signal: it gets its own exit
plan (bigger targets, wider stop) and the paper account trades it.

Speed matters and you will not be first: bots buy these within seconds. Most celebrity-post coins
are dead within the hour. The paper account shows whether the few big runs pay for the rest.
"""
from __future__ import annotations

import logging
import re
import time
import urllib.parse
from collections import deque

from .config import Config
from .sources import DEX, get_json
from .telegram import TelegramFeed

log = logging.getLogger("callout.celebs")

STOP = set("""a about after again against all also am an and any are as at be because been before being below
between both but by can could did do does doing down during each few for from further had has have having he
her here hers herself him himself his how i if in into is it its itself just me more most my myself no nor not
now of off on once only or other our ours out over own same she should so some such than that the their them
then there these they this those through to too under until up very was we were what when where which while who
whom why will with would you your yours yourself yes yeah ok okay lol lmao wow true great good big new one two
day today tonight tomorrow week year time people thing things way much many really very well still even make
made going get got see said says say like love need want know think look first last next back never ever always
we're it's i'm don't can't won't that's there's here's let's isn't aren't wasn't i've you're they're""".split())
SOURCE_WORDS = set("""elon musk trump donald president realdonaldtrump truth post social rt breaking just
in watcher guru news update tweet x twitter america american usa us u.s potus official
am pm jan feb mar apr may jun jul aug sep sept oct nov dec monday tuesday wednesday thursday friday saturday
sunday view image video watch photo link thread reply quote total""".split())
# Header lines the mirror channels add ("Elon Musk", "📣 Trump Truth Post – Nov 10, 1:33 PM", "RT: <link>")
HEADER_RE = re.compile(r"^\s*(elon musk|📣.*truth post.*|rt:.*|view (image|video).*|🎥 watch video.*)\s*$", re.I | re.M)
URL_RE = re.compile(r"https?://\S+|www\.\S+|t\.me/\S+")


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def keywords(text: str, limit: int = 6) -> list[str]:
    """Words and phrases from a post that a coin could be named after, most likely first."""
    text = HEADER_RE.sub("\n", text)
    text = URL_RE.sub(" ", text)
    text = re.sub(r"\bRT\b\s*@\w+\s*:?", "\n", text)   # "RT @someone :" is not part of the post
    text = re.sub(r"@\w+", " ", text)
    text = re.sub(r"[ \t]*\n[ \t\n]*", ".\n", text)       # line breaks end phrases
    found: list[str] = []

    def add(word: str) -> None:
        word = word.strip(" .,:;!?'\"()[]")
        parts = word.split()
        while len(parts) > 1 and norm(parts[0]) in STOP | SOURCE_WORDS:   # "At SpaceX" -> "SpaceX"
            parts.pop(0)
        while len(parts) > 1 and norm(parts[-1]) in STOP | SOURCE_WORDS:
            parts.pop()
        word = " ".join(parts)
        key = norm(word)
        if not 3 <= len(key) <= 24 or key in SOURCE_WORDS or key in STOP or key.isdigit():
            return
        if all(norm(w) in STOP | SOURCE_WORDS for w in word.split()):
            return
        if key not in (norm(f) for f in found):
            found.append(word)

    for m in re.findall(r"\$([A-Za-z][A-Za-z0-9]{1,11})\b", text):          # $TICKERS
        add(m)
    for m in re.findall(r"#(\w{3,24})", text):                              # hashtags
        add(m)
    for m in re.findall(r"[\"“']([^\"”']{3,30})[\"”']", text):               # "quoted phrases"
        if len(m.split()) <= 3:
            add(m)
    phrases = re.findall(r"\b([A-Z][a-zA-Z0-9]+(?:[ \t]+[A-Z][a-zA-Z0-9]+){1,2})\b", text)
    for m in sorted(phrases, key=len, reverse=True):                        # Multi Word Names
        add(m)
    for m in re.findall(r"\b([A-Z]{3,10})\b", text):                        # SHOUTED words
        add(m)
    singles = re.findall(r"(?<![.!?\n]\s)(?<![.!?\n])(?<!^)\b([A-Z][a-z]{2,15})\b", text)  # Capitalised mid-sentence
    for m in sorted(set(singles), key=len, reverse=True):
        add(m)
    return found[:limit]


def name_matches(keyword: str, pair: dict) -> bool:
    k = norm(keyword)
    base = pair.get("baseToken") or {}
    name, sym = norm(base.get("name") or ""), norm(base.get("symbol") or "")
    return k in (name, sym) or (len(k) >= 5 and (k in name or k in sym))


class CelebWatch:
    def __init__(self, cfg: Config, fetch=get_json, feed: TelegramFeed | None = None):
        self.cfg, self.fetch = cfg, fetch
        self.feed = feed or TelegramFeed(_FeedCfg(cfg))
        self.posts: deque = deque(maxlen=60)     # newest first
        self.alerted: set[str] = set()           # token addresses already alerted
        self.last_poll = 0.0

    @property
    def enabled(self) -> bool:
        return bool(self.cfg.celeb_channels)

    def tick(self, now: float) -> list[dict]:
        """Poll the post sources when due, then hunt for coins. Returns new matches to alert."""
        if self.enabled and now - self.last_poll >= self.cfg.celeb_poll_seconds:
            self.last_poll = now
            for item in reversed(self.feed.poll(now)):
                kws = keywords(item["text"])
                old = item.get("history")  # already on the channel at start-up: show it, don't hunt it
                seen = now - self.cfg.celeb_hunt_minutes * 60 - 1 if old else now
                post = {**item, "seen_at": seen, "keywords": kws, "matches": [], "searched": {}, "done": set()}
                self.posts.appendleft(post)
                if kws and not old:
                    log.info("celebrity post from %s, hunting coins for: %s", item["user"], ", ".join(kws))
        return self._hunt(now)

    def _hunt(self, now: float) -> list[dict]:
        found, budget = [], self.cfg.celeb_max_searches
        for post in self.posts:
            if now - post["seen_at"] > self.cfg.celeb_hunt_minutes * 60:
                continue
            for kw in post["keywords"]:
                if kw in post["done"] or budget <= 0:
                    continue
                if now - post["searched"].get(kw, 0) < self.cfg.celeb_search_seconds:
                    continue
                post["searched"][kw] = now
                budget -= 1
                try:
                    pairs = (self.fetch(f"{DEX}/latest/dex/search?q={urllib.parse.quote(kw)}") or {}).get("pairs") or []
                except Exception:
                    continue  # logged by get_json; try again next round
                born_after = post["seen_at"] - self.cfg.celeb_lookback_seconds
                fresh = [p for p in pairs if p.get("chainId") in self.cfg.chains and name_matches(kw, p)
                         and (p.get("pairCreatedAt") or 0) / 1000 >= born_after]
                active = [p for p in fresh if sum(((p.get("txns") or {}).get("m5") or {}).values() or [0]) >= self.cfg.celeb_min_trades]
                if not active:
                    continue
                active.sort(key=lambda p: (((p.get("volume") or {}).get("m5") or 0), -(p.get("pairCreatedAt") or 0)), reverse=True)
                best = active[0]
                addr = (best.get("baseToken") or {}).get("address")
                post["done"].add(kw)
                if not addr or addr in self.alerted:
                    continue
                self.alerted.add(addr)
                match = {"keyword": kw, "pair": best, "copycats": len(fresh) - 1,
                         "after_post_s": round((best.get("pairCreatedAt") or 0) / 1000 - post["seen_at"]),
                         "post": {k: post[k] for k in ("user", "text", "url", "time", "source")}}
                post["matches"].append({"keyword": kw, "address": addr, "symbol": best["baseToken"].get("symbol"),
                                        "name": best["baseToken"].get("name"), "url": best.get("url"),
                                        "pair": best.get("pairAddress"), "chain": best.get("chainId"),
                                        "mcap": best.get("marketCap") or best.get("fdv"), "copycats": match["copycats"],
                                        "after_post_s": match["after_post_s"], "at": now})
                found.append(match)
        return found

    def view(self) -> list[dict]:
        return [{k: p[k] for k in ("user", "text", "url", "time", "seen_at", "keywords", "matches")} for p in self.posts]


class _FeedCfg:
    """TelegramFeed reads tg_channels and x_window_minutes; point it at the celebrity list."""

    def __init__(self, cfg: Config):
        self._cfg = cfg

    def __getattr__(self, name):
        if name == "tg_channels":
            return self._cfg.celeb_channels
        return getattr(self._cfg, name)


def format_celeb(match: dict, snap: dict, cfg_exit_plan: str) -> str:
    post, base = match["post"], match["pair"].get("baseToken") or {}
    lag = match["after_post_s"]
    when = f"{lag}s after the post" if lag >= 0 else f"{-lag}s before the post was mirrored"
    text = post["text"].replace("\n", " ")
    return (f"🐋 CELEB COIN: {post['user']} posted: \"{text[:220]}{'…' if len(text) > 220 else ''}\"\n"
            f"→ ${base.get('symbol')} ({base.get('name')}) launched {when} on {match['pair'].get('dexId')}"
            f" ({match['pair'].get('chainId')}) for \"{match['keyword']}\" | MC ${snap['mcap']:,.0f} | Liq ${snap['liq']:,.0f}"
            f" | 5m {snap['b5']:.0f} buys / {snap['s5']:.0f} sells"
            + (f" | {match['copycats']} copycats with the same name" if match["copycats"] else "") + "\n"
            f"{cfg_exit_plan}\nCA: {base.get('address')}\n{match['pair'].get('url', '')}\nPost: {post['url']}")
