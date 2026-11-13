"""Twitter / X caller feed: follow a list of caller accounts, pull the contract addresses
they post, and count how many distinct callers posted each coin recently.

Uses the official X API v2 recent-search endpoint, which needs a paid bearer token."""
from __future__ import annotations

import re
import time
import urllib.error
import urllib.parse

from .config import Config
from .sources import get_json

SEARCH = "https://api.x.com/2/tweets/search/recent"
SOLANA_RE = re.compile(r"(?<![1-9A-HJ-NP-Za-km-z])[1-9A-HJ-NP-Za-km-z]{32,44}(?![1-9A-HJ-NP-Za-km-z])")
EVM_RE = re.compile(r"\b0x[a-fA-F0-9]{40}\b")


def extract_addresses(text: str) -> list[str]:
    """Contract addresses in a tweet (Solana base58 mints and 0x addresses), in order."""
    found = EVM_RE.findall(text)
    found += [m for m in SOLANA_RE.findall(EVM_RE.sub(" ", text)) if re.search(r"\d", m) and not m.islower()]
    return list(dict.fromkeys(found))


class XFeed:
    def __init__(self, cfg: Config, fetch=get_json):
        self.cfg, self.fetch = cfg, fetch
        self.since_id: str | None = None
        self.mentions: dict[str, dict[str, float]] = {}  # address -> {caller: last time posted}
        self.error = ""

    @property
    def enabled(self) -> bool:
        return bool(self.cfg.x_bearer_token and (self.cfg.x_accounts or self._vip_follow()))

    def _vip_follow(self) -> list[str]:
        """VIP accounts are read too (for the VIP alarm) when the alarm is on."""
        return list(self.cfg.vip_accounts or []) if getattr(self.cfg, "vip_alarm", False) else []

    def _follow(self) -> list[str]:
        """Every account in the search: callers first, then VIP accounts not already in the list."""
        seen, out = set(), []
        for acct in [*self.cfg.x_accounts, *self._vip_follow()]:
            if acct.lower() not in seen:
                seen.add(acct.lower())
                out.append(acct)
        return out

    def _queries(self) -> list[str]:
        """Split the account list so each query fits X's 512-character limit."""
        queries, current = [], []
        for acct in self._follow():
            if len(" OR ".join(current + [f"from:{acct}"])) > 440:
                queries.append(current)
                current = []
            current.append(f"from:{acct}")
        if current:
            queries.append(current)
        return [f"({' OR '.join(q)}) -is:retweet" for q in queries]

    def poll(self, now: float | None = None) -> list[dict]:
        """New tweets since the last poll, newest first."""
        now = now or time.time()
        if not self.enabled:
            return []
        tweets, newest = [], self.since_id
        for query in self._queries():
            params = {"query": query, "max_results": "50", "tweet.fields": "created_at,entities",
                      "expansions": "author_id", "user.fields": "username"}
            if self.since_id:
                params["since_id"] = self.since_id
            try:
                resp = self.fetch(SEARCH + "?" + urllib.parse.urlencode(params),
                                  headers={"Authorization": f"Bearer {self.cfg.x_bearer_token}"})
                self.error = ""
            except urllib.error.HTTPError as exc:
                self.error = {401: "X token rejected", 403: "X plan does not allow search",
                              429: "X rate limit reached"}.get(exc.code, f"X API error {exc.code}")
                continue
            except (urllib.error.URLError, TimeoutError, ValueError) as exc:
                self.error = f"X unreachable: {exc}"
                continue
            users = {u["id"]: u["username"] for u in (resp.get("includes") or {}).get("users") or []}
            for t in resp.get("data") or []:
                user = users.get(t.get("author_id"), "?")
                urls = " ".join(u.get("expanded_url", "") for u in (t.get("entities") or {}).get("urls") or [])
                addresses = extract_addresses(t.get("text", "") + " " + urls)
                is_caller = user.lower() in {a.lower() for a in self.cfg.x_accounts}
                for addr in (addresses if is_caller else []):   # VIP-only accounts are not callers
                    self.mentions.setdefault(addr, {})[user] = now
                tweets.append({"id": t["id"], "time": t.get("created_at", ""), "user": user, "source": "x",
                               "text": t.get("text", ""), "url": f"https://x.com/{user}/status/{t['id']}",
                               "addresses": addresses})
                if newest is None or int(t["id"]) > int(newest):
                    newest = t["id"]
        self.since_id = newest
        return sorted(tweets, key=lambda t: int(t["id"]), reverse=True)

    def mention_count(self, address: str, now: float | None = None) -> int:
        cutoff = (now or time.time()) - self.cfg.x_window_minutes * 60
        return sum(ts >= cutoff for ts in self.mentions.get(address, {}).values())

    def hot(self, now: float | None = None) -> list[str]:
        """Addresses posted by enough distinct callers inside the window."""
        return [a for a in self.mentions if self.mention_count(a, now) >= self.cfg.x_min_mentions]
