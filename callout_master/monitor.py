"""The polling loop: discover -> fetch -> score -> alert -> track outcomes.

Runs on one thread. Everything the app window shows is published as `self.state`, a plain
dict replaced whole at the end of each poll, so the web server can read it without locks.
Requests from the window (add a token, change settings) arrive through `self.commands`."""
from __future__ import annotations

import queue
import sys
import threading
import time
from collections import deque
from pathlib import Path

from . import __version__, alerts, signals, sources
from .config import Config
from .tracker import Tracker
from .telegram import TelegramFeed
from .twitter import XFeed


class Monitor:
    def __init__(self, cfg: Config, data_dir: Path, src=sources, xfeed: XFeed | None = None,
                 tgfeed: TelegramFeed | None = None):
        self.cfg, self.src, self.data_dir = cfg, src, data_dir
        self.tracker = Tracker(data_dir / "callouts.db")
        self.x = xfeed or XFeed(cfg)
        self.tg = tgfeed or TelegramFeed(cfg)
        self.watch: dict[tuple[str, str], float] = {}       # token -> watch-until time
        self.tags: dict[tuple[str, str], set[str]] = {}     # token -> how we found it
        self.prev: dict[tuple[str, str], dict] = {}         # token -> previous snapshot
        self.rug: dict[str, dict | None] = {}               # solana address -> rugcheck summary
        self.was_bonding: set[tuple[str, str]] = set()      # seen on a launchpad curve
        self.migrated_seen: set[tuple[str, str]] = set()
        self.near_alerted: set[str] = set()
        self.near: list[dict] = []                          # current about-to-migrate list
        self.migrations: deque = deque(maxlen=60)           # just-migrated events, newest first
        self.tweets: deque = deque(maxlen=80)
        self.log: deque = deque(maxlen=120)                 # every alert sent
        self.last_dev_check = self.last_gecko = self.last_x = self.last_tg = 0.0
        self.commands: queue.Queue = queue.Queue()
        self.stop = threading.Event()
        self.state: dict = {"version": __version__, "updated": 0, "radar": [], "callouts": [], "near": [],
                            "migrations": [], "tweets": [], "log": [], "stats": self.tracker.stats(),
                            "watching": 0, "twitter": self._twitter_status()}

    # ---------------- discovery ----------------
    def _watch(self, chain: str, addr: str, seconds: float, tag: str, now: float) -> None:
        key = (chain, addr)
        self.watch[key] = max(self.watch.get(key, 0), now + seconds)
        self.tags.setdefault(key, set()).add(tag)

    def _discover(self, now: float) -> list[str]:
        cfg, sent = self.cfg, []
        while True:
            try:
                kind, payload = self.commands.get_nowait()
            except queue.Empty:
                break
            if kind == "watch":
                addr = payload["address"]
                chain = payload.get("chain") or ("solana" if not addr.startswith("0x") else self.src.resolve_chain(addr))
                if chain:
                    self._watch(chain, addr, 7 * 86400, "manual", now)
            elif kind == "config":
                cfg.apply(payload)
                cfg.save(self.data_dir)

        for chain, addr in self.src.discover(cfg.chains):
            self._watch(chain, addr, cfg.watch_hours * 3600, "boost", now)

        if now - self.last_gecko >= cfg.gecko_seconds:
            self.last_gecko = now
            for chain in cfg.chains:
                for pool in self.src.new_pools(chain):
                    if pool["bonding"]:
                        self.was_bonding.add((chain, pool["address"]))  # watched via the curve list instead
                    else:
                        self._watch(chain, pool["address"], cfg.new_pool_watch_minutes * 60, "new", now)
            if "solana" in cfg.chains:
                sent += self._near_migration(now)

        if self.x.enabled and now - self.last_x >= cfg.x_poll_seconds:
            self.last_x = now
            self.tweets.extendleft(reversed(self.x.poll(now)))
        if self.tg.enabled and now - self.last_tg >= cfg.tg_poll_seconds:
            self.last_tg = now
            self.tweets.extendleft(reversed(self.tg.poll(now)))
        if self.x.enabled or self.tg.enabled:
            for addr in {a for f in (self.x, self.tg) for a in f.mentions}:
                if self.mentions(addr, now) < cfg.x_min_mentions:
                    continue
                chain = "solana" if not addr.startswith("0x") else self.src.resolve_chain(addr)
                if chain in cfg.chains:
                    self._watch(chain, addr, cfg.watch_hours * 3600, "callers", now)

        self.watch = {k: t for k, t in self.watch.items() if t > now}
        if len(self.watch) > cfg.max_watch:  # keep the tokens we intend to watch longest
            keep = sorted(self.watch, key=self.watch.get, reverse=True)[: cfg.max_watch]
            self.watch = {k: self.watch[k] for k in keep}
        self.tags = {k: v for k, v in self.tags.items() if k in self.watch}
        self.prev = {k: v for k, v in self.prev.items() if k in self.watch}
        return sent

    def _near_migration(self, now: float) -> list[str]:
        """pump.fun tokens closing in on graduation. Refreshes the list, alerts once per token."""
        cfg, sent, near = self.cfg, [], []
        for p in self.src.bonding_pools():
            p["progress"] = round(signals.pump_progress(p["price_native"], cfg.pump_graduation_sol), 1)
            self.was_bonding.add(("solana", p["address"]))
            if p["progress"] < 50 or p["progress"] >= 99.5 or p["v1h"] <= 0:
                continue  # early, already graduated, or nobody trading it
            p["url"] = f"https://dexscreener.com/solana/{p['address']}"
            near.append(p)
            if (p["progress"] >= cfg.near_migration_pct and p["v1h"] >= cfg.near_migration_min_h1_volume
                    and p["address"] not in self.near_alerted):
                self.near_alerted.add(p["address"])
                self._watch("solana", p["address"], 3 * 3600, "bonding", now)
                sent.append(self._say(
                    f"⏳ ABOUT TO MIGRATE: ${p['symbol']} is ~{p['progress']:.0f}% through its pump.fun curve | "
                    f"MCap ${p['mcap']:,.0f} | 1h vol ${p['v1h']:,.0f} ({p['buys1h']} buys / {p['sells1h']} sells)\n"
                    f"CA: {p['address']}\n{p['url']}"))
        self.near = sorted(near, key=lambda p: p["progress"], reverse=True)
        return sent

    # ---------------- one cycle ----------------
    def poll(self) -> list[str]:
        """One cycle. Returns the alert messages it sent."""
        cfg, now = self.cfg, time.time()
        sent = self._discover(now)
        dev_sold = self._dev_sellers(now)
        open_tokens = set(self.tracker.open_tokens())
        radar = []

        by_chain: dict[str, list[str]] = {}
        for chain, addr in set(self.watch) | open_tokens:
            by_chain.setdefault(chain, []).append(addr)

        for chain, addrs in by_chain.items():
            pairs = self.src.fetch_pairs(chain, addrs)
            for addr in addrs:
                key, pair = (chain, addr), pairs.get(addr)
                snap = signals.snapshot(pair) if pair else None

                if key in open_tokens:
                    if addr in dev_sold:
                        sent.append(self._say(f"🚨 DEV SOLD: creator wallet dumped {addr} - exit now"))
                    for row in self.tracker.update(chain, addr, snap and snap["price"], cfg, now, addr in dev_sold):
                        sent.append(self._say(alerts.format_sell(row)))
                if not pair or key not in self.watch:
                    continue

                mentions = self.mentions(addr, now)
                args = (pair, self.prev.get(key), None, cfg, key in self.was_bonding, mentions)
                ev = signals.evaluate(*args)
                if ev.category == "BONDING":
                    self.was_bonding.add(key)

                # A token that graduated its launchpad inside the window is a migration play.
                fresh = ev.category == "MIGRATED" and snap["age_h"] * 60 <= cfg.migration_window_minutes
                if fresh and key not in self.migrated_seen:
                    self.migrated_seen.add(key)
                    self.migrations.appendleft({
                        "time": now, "chain": chain, "address": addr, "pair": pair.get("pairAddress", ""),
                        "symbol": (pair.get("baseToken") or {}).get("symbol", "?"), "dex": pair.get("dexId", ""),
                        "mcap": snap["mcap"], "liq": snap["liq"], "age_min": round(snap["age_h"] * 60),
                        "url": pair.get("url", ""), "note": ev.rejected or f"score {ev.score:.0f}"})

                def level_of(e):
                    if e.level(cfg):
                        return e.level(cfg)
                    if fresh and not e.rejected and e.score >= cfg.migration_min_score:
                        return "HIGH RISK MIGRATION" if e.risky else "MIGRATION"
                    return ""

                check_rug = bool(level_of(ev)) and chain == "solana" and cfg.use_rugcheck
                if check_rug:
                    # Only spend RugCheck calls on tokens about to be called.
                    if addr not in self.rug:
                        self.rug[addr] = self.src.rugcheck_summary(addr)
                    ev = signals.evaluate(pair, self.prev.get(key), self.rug[addr], *args[3:])
                    if self.rug[addr] is None:
                        ev.warnings.append("rugcheck unavailable - contract risk unchecked")
                self.prev[key] = snap
                level = level_of(ev)

                if ev.score >= 40 and not ev.rejected:  # heating up: keep watching it longer
                    self._watch(chain, addr, 2 * 3600, "hot", now)
                if level and self._should_alert(chain, addr, ev.score, now):
                    creator, dev_bal = (self.src.creator_info(addr) if check_rug and cfg.dev_sell_alerts
                                        else (None, None))
                    if dev_bal == 0:
                        ev.warnings.append("dev wallet already holds 0 - dev-sell trigger won't fire")
                    self.tracker.record(chain, addr, (pair.get("baseToken") or {}).get("symbol", "?"),
                                        pair.get("url", ""), ev.score, snap["price"], now,
                                        ev.category, ev.risky, dev_bal, creator, pair.get("pairAddress"))
                    sent.append(self._say(alerts.format_callout(level, pair, ev, snap, cfg)))
                if not ev.rejected:
                    radar.append(self._radar_row(chain, addr, pair, snap, ev, level, mentions))

        radar.sort(key=lambda r: r["score"], reverse=True)
        self.state = {
            "version": __version__, "updated": time.time(), "watching": len(self.watch),
            "radar": radar[:80], "callouts": self.tracker.recent(100), "near": self.near[:30],
            "migrations": list(self.migrations), "tweets": list(self.tweets), "log": list(self.log),
            "stats": self.tracker.stats(), "twitter": self._twitter_status(),
            "terminal_url": cfg.terminal_url,
            "plan": {"take_profit_pct": cfg.take_profit_pct, "stop_loss_pct": cfg.stop_loss_pct,
                     "track_hours": cfg.track_hours},
        }
        return sent

    def _radar_row(self, chain, addr, pair, snap, ev, level, mentions) -> dict:
        base = pair.get("baseToken") or {}
        return {"chain": chain, "address": addr, "pair": pair.get("pairAddress", ""),
                "symbol": base.get("symbol", "?"), "name": base.get("name", ""), "url": pair.get("url", ""),
                "score": ev.score, "level": level, "category": ev.category, "risky": ev.risky,
                "tags": sorted(self.tags.get((chain, addr), ())), "mentions": mentions,
                "price": snap["price"], "mcap": snap["mcap"], "liq": snap["liq"], "age_h": round(snap["age_h"], 2),
                "c5": snap["c5"], "c1h": snap["c1h"], "v5": snap["v5"],
                "reasons": ev.reasons, "warnings": ev.warnings}

    def mentions(self, addr: str, now: float) -> int:
        """Distinct callers (X accounts + Telegram channels) that posted this coin recently."""
        return self.x.mention_count(addr, now) + self.tg.mention_count(addr, now)

    def _twitter_status(self) -> dict:
        errors = [e for e in (self.x.error, self.tg.error) if e]
        return {"enabled": self.x.enabled or self.tg.enabled, "error": " · ".join(errors),
                "accounts": len(self.cfg.x_accounts) * self.x.enabled + len(self.cfg.tg_channels)}

    def _dev_sellers(self, now: float) -> set[str]:
        """Addresses of open callouts whose creator wallet dumped since we called them."""
        cfg, sold = self.cfg, set()
        if not cfg.dev_sell_alerts or now - self.last_dev_check < cfg.dev_check_seconds:
            return sold
        self.last_dev_check = now
        for row in self.tracker.open_rows():
            if row["chain"] != "solana" or not row["dev_balance"]:
                continue
            bal = self.src.creator_balance(row["address"])
            if bal is not None and bal <= row["dev_balance"] * (1 - cfg.dev_sell_drop):
                sold.add(row["address"])
        return sold

    def _should_alert(self, chain: str, addr: str, score: float, now: float) -> bool:
        last = self.tracker.last_callout(chain, addr)
        if not last:
            return True
        if now - last["called_at"] >= self.cfg.cooldown_minutes * 60:
            return True
        return score >= last["score"] + self.cfg.recall_score_jump

    def _say(self, text: str) -> str:
        self.log.appendleft({"time": time.time(), "text": text})
        alerts.send(text, self.cfg)
        return text

    def run_forever(self) -> None:
        print(f"Watching {', '.join(self.cfg.chains)} every {self.cfg.poll_seconds}s.", flush=True)
        while not self.stop.is_set():
            started = time.time()
            try:
                self.poll()
                print(f"[{time.strftime('%H:%M:%S')}] watching {len(self.watch)} tokens", flush=True)
            except Exception as exc:  # keep the monitor alive through any single bad cycle
                print(f"[warn] poll failed: {exc!r}", file=sys.stderr)
            self.stop.wait(max(1.0, self.cfg.poll_seconds - (time.time() - started)))
