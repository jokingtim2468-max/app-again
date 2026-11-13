"""The polling loop: discover -> fetch -> score -> alert -> track outcomes.

Runs on one thread. Everything the app window shows is published as `self.state`, a plain
dict replaced whole at the end of each poll, so the web server can read it without locks.
Requests from the window (add a token, change settings) arrive through `self.commands`."""
from __future__ import annotations

import dataclasses
import json
import queue
import sys
import threading
import time
from collections import deque
from pathlib import Path

from . import __version__, alerts, diagnostics, morning, signals, smart, sources, specialists, traction, watcherfeed
from .config import Config
from .tracker import Tracker
LEARN_KINDS = ("eval", "pos")   # the decision-log lines the learners read (decisions.load kinds=)
from .celebs import CelebWatch, format_celeb
from .journal import Journal
from .paper import PaperAccount
from .pnl import MIN_TOKEN_LIQ_USD, WalletBook
from .telegram import TelegramFeed
from .decisions import DecisionLog
from .traders import TraderBook, parse as trader_parse
from .twitter import XFeed
from .vip import VipWatch
from .sims import SimBank
from .mood import Mood, offset as mood_offset
from .solo import SoloBank
from . import overnight


# Calls that never take or wait for the one-coin focus: your own bags, swing trades, whale coins.
FOCUS_EXEMPT = ("MY BAG", "SWING", "CELEB")


class Monitor:
    def __init__(self, cfg: Config, data_dir: Path, src=sources, xfeed: XFeed | None = None,
                 tgfeed: TelegramFeed | None = None):
        self.cfg, self.src, self.data_dir = cfg, src, data_dir
        self.tracker = Tracker(data_dir / "callouts.db")
        self.journal = Journal(data_dir / "callouts.db")
        self.traders = TraderBook(self.tracker.db)
        self.decisions = DecisionLog(data_dir / "logs")
        started = time.time()
        self.last_trader = started - cfg.trader_seconds + 30   # first trader scan 30s after start
        self.autotune_running, self.autotune_last = False, {}
        self.last_position_check = started
        from .updater import Background
        self.updates = Background()
        self.last_update_check = started - cfg.update_check_minutes * 60 + 45   # first check 45s after start
        self.last_autotune = started - cfg.learn_hours * 3600 + 600      # first training 10 minutes after start
        self.last_swing_tune = 0.0
        self._morning_retry_at = 0.0               # morning summary: earliest next look when there is nothing to send
        self._morning_done: str | None = None      # the day the morning summary was last sent (morning.json)
        self._suggest_key, self._suggest_n = None, 0   # health suggestions, recomputed only when inputs change
        self.book = WalletBook(data_dir / "callouts.db")
        self.paper = PaperAccount(data_dir / "callouts.db", cfg.paper_start_usd)
        self.shadow = Tracker(data_dir / "shadow.db")   # calls the bot did not make, traded silently
        if cfg.paper_reset_to > 0:   # an upgrade asked for a fresh paper balance
            self.paper.reset(cfg.paper_reset_to)
            cfg.paper_reset_to = 0
            cfg.save(data_dir)
        self.last_paper_snap = 0.0
        self.log_dir = data_dir / "logs"
        self.health = {"started": time.time(), "polls": 0, "poll_failures": 0, "last_poll_s": 0.0}
        self.watch_feed = watcherfeed.WatcherFeed(cfg.watcher_port)   # chain watcher, one request per scan
        self.chain_rows: dict[str, tuple[float, dict]] = {}          # mint -> (when fetched, watcher row)
        self.last_report_day = ""
        self.celeb = CelebWatch(cfg)
        self.last_swing = time.time() - cfg.swing_scan_minutes * 60 + 60   # first swing scan a minute after start
        self.swing_seen: dict[str, float] = {}      # token -> last time its chart was checked
        self.swing_view: list[dict] = []            # latest scan, for the app
        self.traction = traction.TractionBook(data_dir / "traction.db", min_volume_usd=cfg.traction_min_volume_usd,
                                              top=cfg.traction_top)   # multi-day traction + INU (traction.py)
        self.traction_view: list[dict] = []         # Multi-day traction list, for the Swing tab
        self.last_traction_scan = 0.0
        self.last_celeb = 0.0
        self.last_value = 0.0
        self.x = xfeed or XFeed(cfg)
        self.vip = VipWatch(started=time.time())   # VIP tweet alarm (vip.py)
        self.sims = SimBank(cfg, data_dir)          # ten paper sims beside the live book (sims.py)
        self.night = overnight.Night(data_dir)      # overnight mode: paper-only night, stops at the wake time (overnight.py)
        self.mood = Mood()                          # market mood from the 1h moves of coins fetched each poll (mood.py)
        self.mood_now = self.mood.view()
        self.solo = SoloBank(cfg, data_dir)         # what each voting specialist earns alone (solo.py)
        self.tg = tgfeed or TelegramFeed(cfg)
        self.watch: dict[tuple[str, str], float] = {}       # token -> watch-until time
        self.tags: dict[tuple[str, str], set[str]] = {}     # token -> how we found it
        self.last_pair: dict[str, tuple] = {}                # addr -> (chain, latest pair, when)
        self.candle_cache: dict[str, tuple] = {}             # pool -> (when, candles)
        self.mover_turn = 0                                  # which trending list to ask next
        self.prev: dict[tuple[str, str], dict] = {}         # token -> previous snapshot
        self.rug: dict[str, dict | None] = {}               # solana address -> rugcheck summary
        self.rug_base: dict[str, dict | None] = {}          # solana address -> rugcheck summary at the call
        self.rug_at: dict[str, float] = {}                  # solana address -> when its rugcheck summary was read
        self.votes_seen: dict[str, dict] = {}               # address -> latest specialist votes and reasons (bounded)
        self.dev_held: dict[str, float] = {}                # open call address -> creator wallet's % of its holding at the call (dev watch)
        self.was_bonding: set[tuple[str, str]] = set()      # seen on a launchpad curve
        self.launch_since: dict[tuple[str, str], float] = {}  # pump.fun coin -> when its launch watch began
        self.migrated_seen: set[tuple[str, str]] = set()
        self.near_alerted: set[str] = set()
        self.near: list[dict] = []                          # current about-to-migrate list
        self.migrations: deque = deque(maxlen=60)           # just-migrated events, newest first
        self.tweets: deque = deque(maxlen=80)
        self.log: deque = deque(maxlen=120)                 # every alert sent
        self.last_dev_check = self.last_gecko = self.last_x = self.last_tg = self.last_wallet = 0.0
        self.paused_until, self.pause_reason, self.guard_reset_at = 0.0, "", time.time()
        self.wallet_held: dict[str, dict[str, float]] | None = None  # wallet -> {mint: amount}
        self.new_bags: set[str] = set()     # mints you just bought, waiting for a price to record
        self.wallet_error = ""
        self.last_summary_day = time.strftime("%Y-%m-%d") if time.localtime().tm_hour >= cfg.summary_hour >= 0 else ""
        self.commands: queue.Queue = queue.Queue()
        self.stop = threading.Event()
        self.state: dict = {"version": __version__, "updated": 0, "radar": [], "near": [], "mode": cfg.mode,
                            "callouts": self.tracker.recent(100),   # show saved calls before the first scan ends
                            "terminal_url": cfg.terminal_url, "plan": {"take_profit_pct": cfg.take_profit_pct,
                                                                         "stop_loss_pct": cfg.stop_loss_pct,
                                                                         "track_hours": cfg.track_hours},
                            "migrations": [], "tweets": [], "log": [], "stats": self.tracker.stats(),
                            "watching": 0, "twitter": self._twitter_status()}

    # ---------------- discovery ----------------
    def _watch(self, chain: str, addr: str, seconds: float, tag: str, now: float) -> None:
        key = (chain, addr)
        self.watch[key] = max(self.watch.get(key, 0), now + seconds)
        self.tags.setdefault(key, set()).add(tag)

    def _launch_count(self, now: float) -> int:
        return sum(1 for k, t in self.watch.items() if t > now and k in self.launch_since)

    def _admit_launch(self, chain: str, pool: dict, now: float) -> None:
        """A pump.fun coin just launched: watch it from launch for a short look. Each coin is admitted
        once (no re-admission after its window), only with early buying, and never past max_launch_watch."""
        cfg, addr = self.cfg, pool["address"]
        key = (chain, addr)
        if key in self.launch_since:
            return
        if (pool.get("buys5") or 0) < cfg.launch_min_buys:
            self.decisions.skip(addr, "pump.fun launch: too few buys in its first 5 minutes to watch yet", now)
            return
        if self.watch.get(key, 0) <= now and self._launch_count(now) >= cfg.max_launch_watch:
            self.decisions.skip(addr, f"launch watch full ({cfg.max_launch_watch} coins): not watched", now)
            return
        self.launch_since[key] = now
        self._watch(chain, addr, cfg.launch_watch_minutes * 60, "launch", now)

    def _extend_launch(self, key: tuple[str, str], now: float) -> None:
        """A launch coin still scoring 40+ keeps its watch, up to launch_max_minutes from launch."""
        until = min(now + self.cfg.launch_watch_minutes * 60,
                    self.launch_since[key] + self.cfg.launch_max_minutes * 60)
        self.watch[key] = max(self.watch.get(key, 0), until)

    @staticmethod
    def _parallel(jobs: dict) -> dict:
        """Run independent web lookups at the same time. A lookup that fails gives None."""
        from concurrent.futures import ThreadPoolExecutor
        out = {}
        with ThreadPoolExecutor(max_workers=max(1, min(8, len(jobs)))) as pool:
            futures = {k: pool.submit(f) for k, f in jobs.items()}
            for k, fut in futures.items():
                try:
                    out[k] = fut.result()
                except Exception:
                    diagnostics.log.exception("lookup %s failed", k)
                    out[k] = None
        return out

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

        # Every source is a separate web request: ask them all at once, then use the answers.
        gecko_due = now - self.last_gecko >= cfg.gecko_seconds
        x_due = self.x.enabled and now - self.last_x >= cfg.x_poll_seconds
        tg_due = self.tg.enabled and now - self.last_tg >= cfg.tg_poll_seconds
        jobs = {"boost": lambda: self.src.discover(cfg.chains)}
        chain_due = cfg.watcher_on and "solana" in cfg.chains
        if chain_due:
            jobs["chain"] = lambda: self.watch_feed.coins(cfg.watcher_active_minutes * 60)
        if gecko_due:
            for chain in cfg.chains:
                jobs["new:" + chain] = (lambda c=chain: self.src.new_pools(c))
            jobs["movers"] = lambda: self.src.movers(self.mover_turn, cfg.chains)
        if x_due:
            jobs["x"] = lambda: self.x.poll(now)
        if tg_due:
            jobs["tg"] = lambda: self.tg.poll(now)
        got = self._parallel(jobs)

        for chain, addr in got.get("boost") or {}:
            self._watch(chain, addr, cfg.watch_hours * 3600, "boost", now)

        if chain_due:
            self.health["watcher"] = self.watch_feed.status()
            for row in got.get("chain") or []:   # None (watcher not running) adds nothing
                addr = row["mint"]
                self.chain_rows[addr] = (now, row)
                self._watch("solana", addr, cfg.watcher_watch_minutes * 60, "chain", now)
                if cfg.inu_on and traction.is_inu(row.get("name"), row.get("symbol")):
                    self.traction.mark_inu("solana", addr, row.get("symbol") or "?", now, active=True)

        if gecko_due:
            self.last_gecko = now
            for chain in cfg.chains:
                for pool in got.get("new:" + chain) or []:
                    if pool["bonding"]:
                        self.was_bonding.add((chain, pool["address"]))
                        if chain == "solana" and cfg.launch_watch:
                            self._admit_launch(chain, pool, now)
                        else:
                            if chain == "solana":
                                why = f"on its bonding curve: not watched until {cfg.near_migration_pct:g}% full"
                            else:
                                why = f"on a {chain} bonding curve: only Solana curves are tracked"
                            self.decisions.skip(pool["address"], why, now)
                    else:
                        self._watch(chain, pool["address"], cfg.new_pool_watch_minutes * 60, "new", now)
            # coins already running that nobody boosted: trending + top-volume pools, one list a tick
            chain, found = got.get("movers") or ("", [])
            self.mover_turn += 1
            for addr in found:
                self._watch(chain, addr, cfg.watch_hours * 3600, "trending", now)
            if "solana" in cfg.chains:
                sent += self._near_migration(now)

        if x_due:
            self.last_x = now
            self.tweets.extendleft(reversed(got.get("x") or []))
            sent += self._vip_alarms(got.get("x") or [], now)
        if tg_due:
            self.last_tg = now
            self.tweets.extendleft(reversed(got.get("tg") or []))
        if self.x.enabled or self.tg.enabled:
            for addr in {a for f in (self.x, self.tg) for a in f.mentions}:
                if self.mentions(addr, now) < cfg.x_min_mentions:
                    continue
                chain = "solana" if not addr.startswith("0x") else self.src.resolve_chain(addr)
                if chain in cfg.chains:
                    self._watch(chain, addr, cfg.watch_hours * 3600, "callers", now)

        if cfg.traders and now - self.last_trader >= cfg.trader_seconds:
            self.last_trader = now
            sent += self._scan_traders(now)

        if cfg.wallets and now - self.last_wallet >= cfg.wallet_seconds:
            self.last_wallet = now
            sent += self._scan_wallets(now)
        if cfg.wallets and self.wallet_held is not None and now - self.last_value >= cfg.pnl_seconds:
            self.last_value = now
            sent += self._value_wallets(now)

        self._traction_watch(now)
        for key in [k for k, t in self.watch.items() if t <= now]:
            self.decisions.skip(key[1], "watch time ran out: no longer checked", now, dedupe=False)
        self.watch = {k: t for k, t in self.watch.items() if t > now}
        if len(self.watch) > cfg.max_watch:  # keep the tokens we intend to watch longest
            keep = sorted(self.watch, key=self.watch.get, reverse=True)[: cfg.max_watch]
            for key in set(self.watch) - set(keep):
                self.decisions.skip(key[1], f"watch list full ({cfg.max_watch} coins): not checked", now)
            self.watch = {k: self.watch[k] for k in keep}
        self.tags = {k: v for k, v in self.tags.items() if k in self.watch}
        self.chain_rows = {a: v for a, v in self.chain_rows.items() if ("solana", a) in self.watch}
        self.prev = {k: v for k, v in self.prev.items() if k in self.watch}
        # kept for a day so a coin already given its launch look is not admitted again
        self.launch_since = {k: t for k, t in self.launch_since.items() if now - t < 86400}
        return sent

    def _sniper_share(self, addr: str, now: float) -> float | None:
        """Share of supply held by the coin's same-slot buyers, from the chain watcher. None when the
        watcher is not running or its row is older than two scans (so a stopped watcher changes nothing)."""
        hit = self.chain_rows.get(addr)
        if not hit or now - hit[0] > 2 * self.cfg.poll_seconds + 5:
            return None
        return hit[1].get("sniper_share")

    def _near_migration(self, now: float) -> list[str]:
        """pump.fun tokens closing in on graduation. Refreshes the list, alerts once per token."""
        cfg, sent, near = self.cfg, [], []
        for p in self.src.bonding_pools():
            p["progress"] = round(signals.pump_progress(p["price_native"], cfg.pump_graduation_sol), 1)
            self.was_bonding.add(("solana", p["address"]))
            key = ("solana", p["address"])
            if p["progress"] < 50 or p["progress"] >= 99.5 or p["v1h"] <= 0:
                why = ("curve under 50% full: not watched yet" if p["progress"] < 50 else
                       "curve already full: graduated" if p["progress"] >= 99.5 else
                       "curve with no trades in the last hour")
                self.decisions.skip(p["address"], why, now)
                continue  # early, already graduated, or nobody trading it
            if key in self.migrated_seen or "new" in self.tags.get(key, ()):
                self.decisions.skip(p["address"], "already has an open-market pool", now)
                continue  # already has an open-market pool: the old curve pool is just leftover
            p["url"] = f"https://dexscreener.com/solana/{p['address']}"
            near.append(p)
            if not (p["progress"] >= cfg.near_migration_pct and p["v1h"] >= cfg.near_migration_min_h1_volume):
                self.decisions.skip(p["address"], f"curve under {cfg.near_migration_pct:g}% full: alert not yet due", now)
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
        self.night_tick(now)   # overnight mode stops at its wake time (overnight.py)
        sent = self._discover(now)
        sent += self._loss_guard(now)  # before scoring, so no BUY slips out the cycle it trips
        dev_sold = self._dev_sellers(now)
        open_tokens = set(self.tracker.open_tokens())
        shadow_open = set(self.shadow.open_tokens())
        sim_open = self.sims.open_tokens()
        solo_open = self.solo.open_tokens()
        self.sims.prepare(cfg)
        radar, quotes, pairs_seen = [], {}, {}

        by_chain: dict[str, list[str]] = {}
        for chain, addr in set(self.watch) | open_tokens | shadow_open | sim_open | solo_open:
            by_chain.setdefault(chain, []).append(addr)

        prices = self._parallel({c: (lambda c=c, a=a: self.src.fetch_pairs(c, a)) for c, a in by_chain.items()})
        changes = []   # market mood: the 1h move of every coin fetched this poll
        for chain_pairs in prices.values():
            for p in (chain_pairs or {}).values():
                if p:
                    changes.append(signals.snapshot(p)["c1h"])
        self.mood_now = self.mood.observe(changes, now)
        for chain, addrs in by_chain.items():
            pairs = prices.get(chain) or {}
            for addr in addrs:
                key, pair = (chain, addr), pairs.get(addr)
                snap = signals.snapshot(pair) if pair else None
                if snap and snap["price"] > 0:
                    quotes[addr] = (snap["price"], self._liq(snap))
                    pairs_seen[key] = pair
                    self.last_pair[addr] = (chain, pair, now)
                if pair and snap:
                    self._observe_traction(chain, addr, pair, snap, now)

                if key in open_tokens:
                    rug_reason = self._safety_exit(addr, snap, now) if snap else ""
                    sent += self._settle(chain, addr, snap and snap["price"], now, addr in dev_sold, pop=self._pop(snap),
                                         safety=rug_reason)
                if key in shadow_open:
                    self.shadow.step(chain, addr, snap and snap["price"], cfg, now)   # silent: no alerts
                if key in sim_open:
                    self._sims_settle(chain, addr, snap, now)   # sims exit on their own settings, silently
                if key in solo_open:
                    self._solo_settle(chain, addr, snap, cfg, now)   # solo books exit on the live settings, silently
                if key not in self.watch:
                    continue
                if not pair:
                    self.decisions.skip(addr, "no pair data from DexScreener this poll", now)
                    continue

                mentions = self.mentions(addr, now)
                args = (pair, self.prev.get(key), None, cfg, key in self.was_bonding, mentions,
                        self._smart_buyers(addr, now))
                sniper = self._sniper_share(addr, now) if chain == "solana" else None
                ev = signals.evaluate(*args, sniper_share=sniper)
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
                        self.rug[addr] = self.src.rugcheck_report(addr)
                        self.rug_base[addr], self.rug_at[addr] = self.rug[addr], now
                    ev = signals.evaluate(pair, self.prev.get(key), self.rug[addr], *args[3:], sniper_share=sniper)
                    if self.rug[addr] is None:
                        ev.warnings.append("rugcheck unavailable - contract risk unchecked")
                if key in self.launch_since and ev.category == "BONDING":
                    ev.category = "LAUNCH"   # a pump.fun curve coin watched from its launch
                tag = self._traction_tag(chain, addr, now)   # INU or SESSION: its own category, judged by the learners
                if tag:
                    ev.category = tag
                self._sims_decide(chain, addr, pair, snap, ev, fresh=fresh, rug=self.rug.get(addr),
                                  prev=self.prev.get(key), mentions=mentions, was_bonding=args[4],
                                  launch=key in self.launch_since, now=now, tag=tag)
                self.prev[key] = snap
                level = level_of(ev)
                shadow = None
                if not level and not ev.rejected:
                    from .learn import shadow_kind
                    shadow = shadow_kind(ev.score, ev.category, fresh, cfg)
                if level and cfg.entry_filters:
                    from .learn import passes
                    seen = {"category": ev.category, "score": ev.score, "c1h": snap["c1h"], "liq": snap["liq"],
                            "dex_paid": snap["dex_paid"], "buyers_1h": snap["b1h"], "sellers_1h": snap["s1h"]}
                    if not passes(cfg.entry_filters, seen):
                        self.decisions.write("filtered", now, addr=addr, sym=(pair.get("baseToken") or {}).get("symbol", "?"),
                                             score=round(ev.score, 1), filters=cfg.entry_filters)
                        level = ""   # a learned filter says calls like this one have been losing
                        shadow = "filtered"
                off = mood_offset(cfg.mood_offsets, self.mood_now.get("label"))
                if level and off:   # learned per mood band (learn.run_mood): a risky market needs a higher score
                    from .learn import _line as call_line
                    if ev.score < call_line(ev.category, cfg) + off:
                        self.decisions.skip(addr, f"market {self.mood_now.get('label')}: call line +{off:g}", now)
                        level = ""
                if shadow and not self.shadow.last_callout(chain, addr) and snap["price"] > 0:
                    self.shadow.record(chain, addr, (pair.get("baseToken") or {}).get("symbol", "?"), pair.get("url", ""),
                                       ev.score, snap["price"], now, ev.category, ev.risky, callers=["shadow:" + shadow])
                    self._watch(chain, addr, cfg.track_hours * 3600, "shadow", now)

                self._remember_votes(addr, ev)
                self._solo_decide(chain, addr, pair, snap, ev, fresh=fresh, now=now)
                holders = (self.rug.get(addr) or {}).get("totalHolders") if chain == "solana" else None
                self.decisions.scored(chain, addr, (pair.get("baseToken") or {}).get("symbol", "?"), ev, level, snap,
                                      sorted(self.tags.get(key, ())), now, holders=holders, mood=self.mood_now.get("label"))
                if not level and not ev.rejected:
                    self.decisions.skip(addr, f"score under the call line ({cfg.callout_score:g})", now)
                if ev.rejected and key in self.launch_since:
                    self.decisions.skip(addr, f"launch: rejected - {ev.rejected}", now)
                if ev.score >= 40 and not ev.rejected:  # heating up: keep watching it longer
                    if key in self.launch_since:
                        self._extend_launch(key, now)   # launch coins keep the short, capped window
                    else:
                        self._watch(chain, addr, 2 * 3600, "hot", now)
                if addr in self.new_bags:  # you bought this in your own wallet
                    self.new_bags.discard(addr)
                    sent.append(self._record_bag(chain, addr, pair, snap, now))
                elif level and self._should_alert(chain, addr, ev.score, now):
                    if self.paused_until > now:
                        self.decisions.skip(addr, f"loss guard pause: {self.pause_reason}", now)
                        level = ""  # loss guard: keep scoring, stop telling you to buy
                    else:
                        creator, dev_bal = self._creator(addr, check_rug)
                        if dev_bal == 0:
                            ev.warnings.append("dev wallet already holds 0 - dev-sell trigger won't fire")
                        sized = alerts.position_size(cfg, snap["liq"])
                        self.tracker.record(chain, addr, (pair.get("baseToken") or {}).get("symbol", "?"),
                                            pair.get("url", ""), ev.score, snap["price"], now,
                                            ev.category, ev.risky, dev_bal, creator, pair.get("pairAddress"),
                                            sized and sized[0], self.callers(addr, now))
                        self.decisions.last_skip.pop(addr, None)
                        sent.append(self._buy(alerts.format_callout(level, pair, ev, snap, cfg),
                                              (pair.get("baseToken") or {}).get("symbol", "?")))
                        self.paper.on_buy(self.tracker.last_callout(chain, addr), cfg, now)
                elif level:
                    self.decisions.skip(addr, "called recently: cooldown (a re-call needs a higher score)", now)
                if not ev.rejected:
                    radar.append(self._radar_row(chain, addr, pair, snap, ev, level, mentions))

        sent += self._loss_guard(now)
        sent += self._daily_summary(now)
        self._morning_push(now)     # once a day; not a scan alert, so it stays out of the returned list
        if self.autotune_due(now):
            self.start_autotune(now)
        if now - self.last_update_check >= self.cfg.update_check_minutes * 60:
            self.check_updates(now)
        try:
            sent += self.swing_tick(now, pairs_seen)
        except Exception:
            diagnostics.log.exception("swing scan failed")
        try:
            sent += self._traction_step(now)
        except Exception:
            diagnostics.log.exception("multi-day traction failed")
        self.paper.mark(quotes)
        self._paper_fills(now, quotes)
        self._sims_step(quotes, now)
        self._solo_refresh()
        if now - self.last_paper_snap >= 300:
            self.last_paper_snap = now
            self.paper.snapshot(now)
        radar.sort(key=lambda r: r["score"], reverse=True)
        self.state = {
            "version": __version__, "updated": time.time(), "watching": len(self.watch),
            "radar": radar[:80], "callouts": [{**c, **self.card_meta(self.last_pair[c["address"]][1])} if c["address"] in self.last_pair else c
                                          for c in self.tracker.recent(100)], "near": [{**n, **self.card_meta(self.last_pair[n["address"]][1])} if n.get("address") in self.last_pair else n
                     for n in self.near[:30]],
            "migrations": [{**m, **self.card_meta(self.last_pair[m["address"]][1])} if m["address"] in self.last_pair else m
                           for m in self.migrations], "tweets": list(self.tweets), "log": list(self.log),
            "stats": self.tracker.stats(), "twitter": self._twitter_status(),
            "traders": self.trader_view(),
            "focus": (lambda r: dict(r) if r else None)(self.focus_call()),
            "update": dict(self.updates.state),
            "mood": dict(self.mood_now),
            "terminal_url": cfg.terminal_url,
            "plan": {"take_profit_pct": cfg.take_profit_pct, "stop_loss_pct": cfg.stop_loss_pct,
                     "track_hours": cfg.track_hours},
            "plans": {cat: {"take_profit_pct": c.take_profit_pct, "stop_loss_pct": c.stop_loss_pct,
                            "track_hours": c.track_hours}
                      for cat, c in (("SWING", self.swing_cfg()), ("CELEB", self.celeb_cfg()))},
            "taken": self.journal.taken_ids(),
            "whale": self.celeb.view(),
            "vip": self.vip.view(),
            "swing": self.swing_view,
            "traction": self.traction_view,
            "health": {"problems_1h": sum(p["count"] for p in diagnostics.RECORDER.recent(now - 3600)),
                       "errors_1h": sum(p["count"] for p in diagnostics.RECORDER.recent(now - 3600) if p["level"] in ("ERROR", "CRITICAL")),
                       "suggestions": self._suggestion_count(cfg)},
            "mode": cfg.mode,
            "paper": {"equity_usd": round(self.paper.equity(), 2), "pending": self.paper.pending_count()},
            "pnl_to_check": self.book.pending(),
            "guard": {"paused_until": self.paused_until if self.paused_until > now else 0, "reason": self.pause_reason},
            "wallets": {"count": len(cfg.wallets), "error": self.wallet_error,
                        "holding": sum(len(h) for h in (self.wallet_held or {}).values())},
        }
        for c in self.state["callouts"]:
            c["votes"] = self.votes_seen.get(c.get("address"))
        self._trim_memory(now)
        return sent

    # Caps for the caches that grow with every coin the bot ever saw. Entries still in use (watched, open calls)
    # are never dropped; the caps only bite on a long run. The decision log's dedupe dicts are simply restarted
    # when they get this big: the worst effect is one repeated log line per coin.
    LAST_PAIR_CAP, RUG_CAP, DEDUPE_CAP, CANDLE_TTL_S = 5000, 4000, 50_000, 3600

    def _trim_memory(self, now: float) -> None:
        in_use = {a for _, a in set(self.watch) | set(self.tracker.open_tokens())}
        if len(self.last_pair) > self.LAST_PAIR_CAP:
            for addr in [a for a in self.last_pair if a not in in_use][: len(self.last_pair) - self.LAST_PAIR_CAP]:
                del self.last_pair[addr]
        if len(self.rug) > self.RUG_CAP:
            for addr in [a for a in self.rug if a not in in_use][: len(self.rug) - self.RUG_CAP]:
                for d in (self.rug, self.rug_base, self.rug_at):
                    d.pop(addr, None)
        for pool in [p for p, (when, _) in self.candle_cache.items() if now - when > self.CANDLE_TTL_S]:
            del self.candle_cache[pool]
        for name in ("last_eval", "last_price", "last_skip"):
            d = getattr(self.decisions, name)
            if len(d) > self.DEDUPE_CAP:
                d.clear()

    def _suggestion_count(self, cfg) -> int:
        """How many setting suggestions the closed calls argue for. Recomputed only when a callout changed or a
        setting did (the same answer as recomputing it every poll)."""
        key = (self.tracker.gen, dataclasses.astuple(cfg))
        if key != self._suggest_key:
            rows = self.tracker.db.execute("SELECT * FROM callouts WHERE status!='open'").fetchall()
            self._suggest_n = len(diagnostics.suggest(cfg, rows))
            self._suggest_key = key
        return self._suggest_n

    @staticmethod
    def card_meta(pair: dict) -> dict:
        """What a coin card shows besides the numbers: picture, socials, Dex paid."""
        info = pair.get("info") or {}
        socials = [{"type": (x.get("type") or "link").lower(), "url": x.get("url", "")} for x in info.get("socials") or []]
        socials += [{"type": "web", "url": w.get("url", "")} for w in (info.get("websites") or [])[:1]]
        txns = pair.get("txns") or {}
        return {"image": info.get("imageUrl") or "", "socials": [x for x in socials if x["url"].startswith("https://")][:4],
                "dex_paid": bool(info.get("imageUrl") or info.get("header")), "dex": pair.get("dexId", ""),
                "v24h": float((pair.get("volume") or {}).get("h24") or 0),
                "c6h": float((pair.get("priceChange") or {}).get("h6") or 0),
                "c24h": float((pair.get("priceChange") or {}).get("h24") or 0),
                "b24h": int((txns.get("h24") or {}).get("buys") or 0), "s24h": int((txns.get("h24") or {}).get("sells") or 0),
                "b1h": int((txns.get("h1") or {}).get("buys") or 0), "s1h": int((txns.get("h1") or {}).get("sells") or 0)}

    def _radar_row(self, chain, addr, pair, snap, ev, level, mentions) -> dict:
        base = pair.get("baseToken") or {}
        return {**self.card_meta(pair),"chain": chain, "address": addr, "pair": pair.get("pairAddress", ""),
                "symbol": base.get("symbol", "?"), "name": base.get("name", ""), "url": pair.get("url", ""),
                "score": ev.score, "level": level, "category": ev.category, "risky": ev.risky,
                "tags": sorted(self.tags.get((chain, addr), ())), "mentions": mentions,
                "price": snap["price"], "mcap": snap["mcap"], "liq": snap["liq"], "age_h": round(snap["age_h"], 2),
                "c5": snap["c5"], "c1h": snap["c1h"], "v5": snap["v5"],
                "reasons": ev.reasons, "warnings": ev.warnings, "top10_pct": ev.top10_pct}

    def coin_overview(self, addr: str) -> dict:
        """Everything about one coin for the overview: card data, 15m chart, what the bot decided,
        every signal it gave and every paper fill - the material for the replay."""
        from . import decisions as decision_log
        chain, pair, _ = self.last_pair.get(addr, (None, None, 0))
        if pair is None:
            for ch in self.cfg.chains:
                pair = self.src.fetch_pairs(ch, [addr]).get(addr)
                if pair:
                    chain = ch
                    break
        out = {"address": addr, "chain": chain, "found": pair is not None, "candles": []}
        if pair:
            snap = signals.snapshot(pair)
            base = pair.get("baseToken") or {}
            out.update(self.card_meta(pair), symbol=base.get("symbol", "?"), name=base.get("name", ""),
                       url=pair.get("url", ""), pair=pair.get("pairAddress", ""),
                       **{k: snap[k] for k in ("price", "mcap", "liq", "age_h", "c5", "c1h", "v1h")},
                       supply=snap["mcap"] / snap["price"] if snap["price"] else 0)
            pool = pair.get("pairAddress", "")
            cached = self.candle_cache.get(pool)
            if chain == "solana" and pool and not (cached and time.time() - cached[0] < 60):
                cs = self.src.candles_15m(pool)
                if 0 < len(cs) < 48:   # young coin: minute candles show its life in detail
                    cs = self.src.candles_15m(pool, minutes=1) or cs
                if cs:
                    self.candle_cache[pool] = cached = (time.time(), cs)
            out["candles"] = cached[1] if cached else []
        out["votes"] = self.votes_seen.get(addr)
        out["signals"] = [dict(r) for r in self.tracker.db.execute(
            "SELECT * FROM callouts WHERE address=? ORDER BY called_at, id", (addr,))]
        ids = [r["id"] for r in out["signals"]]
        out["fills"] = [dict(r) for r in self.paper.db.execute(
            f"SELECT * FROM paper_fills WHERE signal_id IN ({','.join('?' * len(ids))}) ORDER BY t", ids)] if ids else []
        try:
            rows = decision_log.load(self.data_dir / "logs", days=14, contains=addr)
            out["decisions"] = [r for r in rows if r.get("addr") == addr or
                                (r["kind"] == "alert" and addr in r.get("text", ""))][-200:]
        except Exception:
            out["decisions"] = []
        return out

    # ---------------- overnight mode (overnight.py) ----------------
    def night_start(self, wake: str | None = None, mute: bool | None = None, now: float | None = None) -> dict:
        """Turn overnight mode on, or move its wake time. Paper only; learners every 2 h; swing tune at once."""
        now = now or time.time()
        if not self.night.on:
            self.last_swing_tune = 0.0                                      # swing rules + coin model run at start
            self.last_autotune = now - overnight.NIGHT_LEARN_HOURS * 3600   # first training run right away
        self.night.start(self.cfg, self.data_dir, now, wake or self.cfg.overnight_wake,
                         self.cfg.overnight_mute if mute is None else mute)
        self.state = {**self.state, "mode": self.cfg.mode}
        self._note(f"🌙 Overnight mode on: paper only, until {self.cfg.overnight_wake}.")
        return self.night.view(self.cfg, now)

    def night_stop(self, now: float | None = None) -> dict:
        """Turn overnight mode off: the settings it changed come back and the night's report is kept."""
        now = now or time.time()
        if self.night.on:
            report = overnight.build_report(self, self.night.state, now)
            self.night.stop(self.cfg, self.data_dir, now, report)
            self._note("🌅 Overnight mode off. The morning summary has the night.")
        self.state = {**self.state, "mode": self.cfg.mode}
        return self.night.view(self.cfg, now)

    def night_tick(self, now: float) -> None:
        if self.night.on and now >= self.night.state["wake_at"]:
            try:
                self.night_stop(now)
            except Exception:
                diagnostics.log.exception("overnight stop failed")

    def _night_replay(self) -> None:
        """Overnight only: after each training run, replay the last days with the new settings (replaylab.py)."""
        if not self.night.on:
            return
        try:
            from . import replaylab
            rp = replaylab.run(self.data_dir, self.cfg, write=True)["replay"]
            pct = rp.get("profit_pct_of_staked")
            self.night.note("🧪 REPLAY after training: %s trades on the last %g days, %s" % (
                rp["trades"], replaylab.DAYS, "no profit figure" if pct is None else f"{pct:+.1f}% of the stake"))
        except Exception:
            diagnostics.log.exception("replay after training failed")

    # ---------------- add-ons ----------------
    def apply_settings(self, changes: dict) -> None:
        """Settings from the app window take effect at once (the next scan picks up the rest)."""
        changes = self.night.guard(changes)   # overnight mode keeps its forced values (paper, unlimited, cadence)
        self.cfg.apply(changes)
        self.cfg.save(self.data_dir)
        self.state = {**self.state, "mode": self.cfg.mode, "terminal_url": self.cfg.terminal_url}

    # ---------------- paper trading ----------------
    def _paper_on(self, row) -> bool:
        return row["category"] != "MY BAG"  # the paper account runs in both modes

    # ---------------- celebrity coins ----------------
    def _cfg_for(self, addr: str):
        row = self.tracker.db.execute("SELECT category FROM callouts WHERE address=? AND status='open' LIMIT 1",
                                      (addr,)).fetchone()
        if row and row["category"] == "CELEB":
            return self.celeb_cfg()
        if row and row["category"] == "SWING":
            return self.swing_cfg()
        return self.cfg

    # ---------------- auto-improve ----------------
    def autotune_due(self, now: float) -> bool:
        return (self.cfg.autotune_on and self.cfg.swing_enabled and not self.autotune_running
                and now - self.last_autotune >= self.cfg.learn_hours * 3600)

    def start_autotune(self, now: float | None = None) -> bool:
        """Run auto-improve in the background (it downloads charts for a few minutes)."""
        if self.autotune_running:
            return False
        now = now or time.time()
        manual = now - self.last_autotune < self.cfg.learn_hours * 3600
        do_swing = manual or now - self.last_swing_tune >= self.cfg.autotune_hours * 3600
        self.autotune_running, self.last_autotune = True, now

        def work():
            import copy
            from . import autotune
            before = copy.deepcopy(self.cfg)                 # settings before this training run
            try:
                cfg = dataclasses.replace(self.cfg)          # tune a copy; adopt below if it wins
                res = {"adopted": False}
                if do_swing:
                    self.last_swing_tune = now
                    res = autotune.run(cfg, self.data_dir)
                    self.autotune_last = {k: v for k, v in res.items() if k != "prev"}
                    self.decisions.write("autotune", adopted=res["adopted"], best=res.get("best"),
                                         current_test=res.get("current_test"), best_test=res.get("best_test"))
                prev_all = {}
                if res["adopted"]:
                    prev_all.update(res["prev"])
                    for key in ("swing_entry", "swing_trims", "swing_stop_loss_pct", "swing_trail_drop_pct"):
                        setattr(self.cfg, key, getattr(cfg, key))
                    self.cfg.save(self.data_dir)
                    b, c = res["best_test"], res["current_test"]
                    self._say(f"🔧 AUTO-IMPROVE: swing rules updated after a backtest - {res['best']}. On charts it "
                              f"was not chosen on: {b['return_pct']:+.1f}% vs {c['return_pct']:+.1f}% for the old rules "
                              f"({b['trades']} trades). Undo in Health.")
                # Coin model (daily, with the swing backtest): adopted only if it wins on newer charts.
                if do_swing:
                    mres = self._coinmodel_step(now)
                    if mres and mres["adopted"]:
                        prev_all["coinmodel_threshold"] = self.cfg.coinmodel_threshold
                        self.cfg.coinmodel_threshold = mres["threshold"]
                        self.cfg.save(self.data_dir)
                        m, b, c = mres["model"], mres["buy_every_chance"], mres["current"]
                        self._say(f"🤖 MODEL: swing buys now need a {mres['threshold']:.0%} chance of doubling before -40% "
                                  f"(coin model). On {m['trades']} newer test trades it made {m['avg_pct']:+.1f}% a trade vs "
                                  f"{b['avg_pct']:+.1f}% buying every chance and {c['avg_pct']:+.1f}% for the previous model. "
                                  "Undo in Health.")
                # Then learn from the bot's own closed calls which ones to skip.
                from . import decisions as decision_log, learn
                calls = [dict(r) for r in self.tracker.db.execute("SELECT * FROM callouts")]
                # the learners read only eval and pos lines: load those once for the whole training run
                rows14 = decision_log.load(self.data_dir / "logs", days=14, kinds=LEARN_KINDS)
                lr = learn.run(calls, rows14, self.cfg.entry_filters, self.data_dir)
                self.decisions.write("learn", adopted=lr["adopted"], filters=lr.get("filters"), samples=lr.get("samples"))
                if lr["adopted"]:
                    prev_all["entry_filters"] = dict(self.cfg.entry_filters)
                    self.cfg.entry_filters = lr["filters"]
                    self.cfg.save(self.data_dir)
                    bt, at = lr["best_test"], lr["all_test"]
                    self._say(f"🧠 LEARNED: calls now skip coins that fail this - {lr['describe']}. On {bt['kept']} newer "
                              f"calls it kept: {bt['avg']:+.1f}% avg vs {at['avg']:+.1f}% for all of them. Undo in Health.")
                # Learn when to sell, from the real 10-second price paths of closed calls.
                er = learn.run_exits(calls, rows14, self.cfg, self.data_dir)
                self.decisions.write("learn_exits", adopted=er["adopted"], exits=er.get("exits"), samples=er.get("samples"))
                if er["adopted"]:
                    prev_all.update(er["prev"])
                    for key, value in er["exits"].items():
                        setattr(self.cfg, key, value)
                    self.cfg.save(self.data_dir)
                    self._say(f"🧠 LEARNED (selling): {er['describe']}. On newer trades it was not chosen on: "
                              f"{er['best_test']:+.1f}% a trade vs {er['current_test']:+.1f}%. Undo in Health.")
                # Learn from misses: the shadow book of coins the bot did not call.
                shadow = [dict(r) for r in self.shadow.db.execute("SELECT * FROM callouts")]
                sr = learn.run_shadow(calls, shadow, self.cfg, self.data_dir)
                self.decisions.write("learn_misses", adopted=sr["adopted"], changes=sr.get("changes"))
                if sr["adopted"]:
                    prev_all.update(sr["prev"])
                    for key, value in sr["changes"].items():
                        setattr(self.cfg, key, value)
                    self.cfg.save(self.data_dir)
                    self._say("🧠 LEARNED (misses): coins it was skipping kept doing better than its calls - "
                              + ", ".join(f"{k} now {v}" for k, v in sr["changes"].items()) + ". Undo in Health.")
                if do_swing:
                    self._smart_step(now)   # smart-wallet list: refreshed once a day, before the weights are learned
                # Learn how much each specialist counts, from the votes logged on the closed calls.
                wr = learn.run_weights(calls, rows14, self.cfg, self.data_dir, solo=self.solo.view["by_name"])
                self.decisions.write("learn_weights", adopted=wr["adopted"], weights=wr.get("weights"), samples=wr.get("samples"))
                if wr["adopted"]:
                    prev_all["specialist_weights"] = dict(self.cfg.specialist_weights)
                    self.cfg.specialist_weights = wr["weights"]
                    self.cfg.save(self.data_dir)
                    bt, ct = wr["best_test"], wr["current_test"]
                    self._say(f"🧠 LEARNED (weights): specialist votes now count as {wr['describe']}. On {bt['kept']} newer "
                              f"calls it kept: {bt['avg']:+.1f}% avg vs {ct['avg']:+.1f}% with the old weights. Undo in Health.")
                # Learn the call line per market mood, from the mood logged on the closed calls.
                mr = learn.run_mood(calls, rows14, self.cfg, self.data_dir)
                self.decisions.write("learn_mood", adopted=mr["adopted"], offsets=mr.get("offsets"), samples=mr.get("samples"))
                if mr["adopted"]:
                    prev_all["mood_offsets"] = dict(self.cfg.mood_offsets or {})
                    self.cfg.mood_offsets = mr["offsets"]
                    self.cfg.save(self.data_dir)
                    bt, ct = mr["best_test"], mr["current_test"]
                    self._say(f"🧠 LEARNED (mood): {mr['describe']}. On {bt['kept']} newer calls it kept: "
                              f"{bt['avg']:+.1f}% avg vs {ct['avg']:+.1f}% with the old offsets. Undo in Health.")
                # Learn sell rules per call type (LAUNCH, MIGRATED, NEW PAIR): adopted per type, same guard.
                if er.get("exit_by_category"):
                    prev_all["exit_by_category"] = dict(er["prev_exit_by_category"])
                    self.cfg.exit_by_category = er["exit_by_category"]
                    self.cfg.save(self.data_dir)
                    for cat, c in er["category_changes"].items():
                        self._say(f"🧠 LEARNED (selling, {cat}): {c['describe']}. On newer {cat} trades it was not chosen on: "
                                  f"{c['best_test']:+.1f}% a trade vs {c['current_test']:+.1f}%. Undo in Health.")
                # Backtest the whole bot after every training: old vs new settings together, mood offsets and
                # per-type sell rules included (they are part of the changed list, so a rollback restores them).
                v = learn.verify(calls, rows14, before, self.cfg, self.data_dir)
                self.decisions.write("check", ok=v["ok"], changed=v["changed"], before=v["before"], after=v["after"])
                self.autotune_last = {**self.autotune_last, "check": v["report"], "check_ok": v["ok"], "at": time.time()}
                if not v["ok"]:
                    for key in v["changed"]:
                        setattr(self.cfg, key, copy.deepcopy(getattr(before, key)))
                        prev_all.pop(key, None)
                    self.cfg.save(self.data_dir)
                    self._say(f"🔁 BACKTEST AFTER TRAINING: the new settings together did worse on the newest "
                              f"{v['samples']} calls ({v['after']:+.1f}% vs {v['before']:+.1f}% avg) - rolled back.")
                elif v.get("status") == "passed":     # a skipped check (too few newest calls) is only logged
                    self._say(f"✅ BACKTEST AFTER TRAINING: passed on the newest {v['samples']} calls "
                              f"({v['after']:+.1f}% vs {v['before']:+.1f}% avg before). Kept.")
                self._night_replay()   # overnight only: replay lab after each training run
                if prev_all:
                    self.cfg.autotune_prev = prev_all
                    self.cfg.save(self.data_dir)
            except Exception:
                diagnostics.log.exception("auto-improve run failed")
                self.autotune_last = {"report": "The last auto-improve run failed - see Problems.", "at": time.time()}
            finally:
                self.autotune_running = False

        threading.Thread(target=work, daemon=True, name="autotune").start()
        return True

    def _coinmodel_step(self, now: float) -> dict | None:
        """Train the coin model on cached 4h charts (downloads only what is missing or stale)."""
        from . import modeltrain
        try:
            charts = modeltrain.load_charts(self.data_dir, now)
            from . import simday                      # simulated normal days: training only, never judged on
            extra = simday.simulate_days(5, seed=int(now // 86400)) if len(charts) >= 20 else None   # only worth it with real charts to judge on
            res = modeltrain.run(charts, self.data_dir, now, self.data_dir / "models" / "coinmodel.json",
                                 extra_train=extra)
            self.decisions.write("coinmodel", now, adopted=res["adopted"], threshold=res.get("threshold"),
                                 coins=res.get("coins"))
            return res
        except Exception:
            diagnostics.log.exception("coin model run failed")
            return None

    def check_updates(self, now: float | None = None) -> None:
        """Ask GitHub for a newer release in the background (downloads it if there is one)."""
        now = now or time.time()
        self.last_update_check = now
        threading.Thread(target=self.updates.check, args=(now,), daemon=True, name="update-check").start()

    def _restored_names(self, prev: dict) -> list[str]:
        """Plain names of the settings an undo puts back (read before they are overwritten)."""
        from . import learn
        labels = {"entry_filters": "entry filters", "mood_offsets": "mood offsets",
                  "specialist_weights": "specialist weights", "coinmodel_threshold": "coin model",
                  "migration_min_score": "migration call line", "callout_score": "call line"}
        names: list[str] = []

        def add(name: str) -> None:
            if name not in names:
                names.append(name)

        for key in prev:
            if key.startswith("swing_"):
                add("swing rules")
            elif key in learn.EXIT_KEYS:
                add("global sell rules")
            elif key == "exit_by_category":
                old, now = prev[key] or {}, self.cfg.exit_by_category or {}
                cats = sorted(c for c in set(old) | set(now) if old.get(c) != now.get(c))
                add(f"sell rules ({', '.join(cats)})" if cats else "per-type sell rules")
            else:
                add(labels.get(key, key.replace("_", " ")))
        return names

    def undo_autotune(self) -> bool:
        prev = self.cfg.autotune_prev
        if not prev:
            return False
        restored = self._restored_names(prev)
        for key, value in prev.items():
            setattr(self.cfg, key, value)
        if "coinmodel_threshold" in prev:
            from . import modeltrain
            modeltrain.restore_prev(self.data_dir)      # the model that was replaced comes back too
        self.cfg.autotune_prev = {}
        self.cfg.save(self.data_dir)
        self._say(f"↩️ Auto-improve change undone. Restored: {', '.join(restored)}.")
        return True

    def swing_cfg(self):
        c = self.cfg
        return dataclasses.replace(c, trims=c.swing_trims, stop_loss_pct=c.swing_stop_loss_pct,
                                   trail_arm_pct=c.swing_trail_arm_pct, trail_drop_pct=c.swing_trail_drop_pct,
                                   track_hours=c.swing_track_hours, take_profit_pct=100, exit_on_sellers_ratio=None)

    def swing_tick(self, now: float, pairs_by_token: dict) -> list[str]:
        """Check the charts of trending and on-radar coins against the swing rules (swing.py)."""
        from . import swing
        cfg, sent = self.cfg, []
        if not cfg.swing_enabled or now - self.last_swing < cfg.swing_scan_minutes * 60:
            return sent
        self.last_swing = now
        from .autotune import rules_from_cfg
        rules = rules_from_cfg(cfg)                 # the same rules the backtests run
        cands = {t["token"]: t["pool"] for t in self.src.gecko_trending()}
        for (chain, addr), p in pairs_by_token.items():  # on the radar with a swing-sized market cap
            if chain == "solana" and rules.min_mcap <= (p.get("marketCap") or p.get("fdv") or 0):
                cands.setdefault(addr, p.get("pairAddress"))
        def heat(a):  # hottest first among coins not checked in the last 30 min, then least recently checked
            p = pairs_by_token.get(("solana", a)) or {}
            fresh = now - self.swing_seen.get(a, 0) >= 1800
            return (not fresh, -float((p.get("priceChange") or {}).get("h1") or 0), self.swing_seen.get(a, 0))
        order = sorted(cands, key=heat)[: cfg.swing_max_charts]
        view = []
        for addr in order:
            self.swing_seen[addr] = now
            pool = cands[addr]
            pair = pairs_by_token.get(("solana", addr)) or self.src.fetch_pairs("solana", [addr]).get(addr)
            if not pair or not pool:
                continue
            price, fdv = float(pair.get("priceUsd") or 0), float(pair.get("fdv") or pair.get("marketCap") or 0)
            cs = self.src.candles_15m(pool)
            if price <= 0 or fdv <= 0 or len(cs) < 30:
                continue
            ok, why = swing.entry_signal(cs, len(cs) - 1, fdv / price, rules)
            sym = (pair.get("baseToken") or {}).get("symbol", "?")
            cm = None
            if ok and cfg.coinmodel_threshold is not None:   # the coin model can only remove a call
                from . import modeltrain
                p = modeltrain.score_now(self.data_dir, self.src.candles_4h(pool), fdv / price, now)
                cm = specialists.coinmodel_vote(p, cfg.coinmodel_threshold)
                if p is not None and p < cfg.coinmodel_threshold:
                    self.decisions.write("filtered", now, addr=addr, sym=sym, model=round(p, 3),
                                         threshold=cfg.coinmodel_threshold, why="coin model")
                    ok = False
                    why = (f"coin model: {p:.0%} chance of doubling before -40%, under the "
                           f"{cfg.coinmodel_threshold:.0%} bar")
            self.decisions.write("swing", now, addr=addr, sym=sym, ok=ok, why=why, mcap=round(fdv),
                                 coinmodel=(cm or {}).get("score"))
            view.append({"symbol": sym, "address": addr, "url": pair.get("url", ""), "ok": ok, "why": why,
                         "mcap": fdv, "chg24": ((pair.get("priceChange") or {}).get("h24")), "at": now})
            if ok and not self.tracker.last_callout("solana", addr):
                snap = signals.snapshot(pair)
                scfg = self.swing_cfg()
                sized = alerts.position_size(scfg, self._liq(snap))
                self.tracker.record("solana", addr, sym, pair.get("url", ""), 0, snap["price"], now, "SWING", False,
                                    None, None, pair.get("pairAddress"), sized and sized[0])
                self._watch("solana", addr, scfg.track_hours * 3600 + 3600, "swing", now)
                theme = signals.news_theme(pair, self.cfg.news_keywords)
                if theme:
                    why += f"\n⚠️ news coin ({theme}) - these spike and fade fast; past ones mostly lost"
                text = (f"📈 SWING BUY ${sym}: {why}\n{alerts.exit_plan(scfg, snap['price'])}"
                        + (f"\nSIZE: ${sized[0]:,.2f}" if sized else "") + f"\nCA: {addr}\n{pair.get('url', '')}")
                sent.append(self._buy(text, sym))
                self.paper.on_buy(self.tracker.last_callout("solana", addr), scfg, now)
        self.swing_view = (view + self.swing_view)[:60]
        return sent

    def celeb_cfg(self):
        c = self.cfg
        from .tracker import trim_ladder
        first = trim_ladder(dataclasses.replace(c, trims=c.celeb_trims))
        return dataclasses.replace(c, trims=c.celeb_trims, stop_loss_pct=c.celeb_stop_loss_pct,
                                   trail_arm_pct=c.celeb_trail_arm_pct, trail_drop_pct=c.celeb_trail_drop_pct,
                                   track_hours=c.celeb_track_hours, take_profit_pct=first[0][0] if first else 100,
                                   risk_per_trade_pct=c.risk_per_trade_pct * c.celeb_risk_mult, exit_on_sellers_ratio=None)

    @staticmethod
    def _liq(snap: dict) -> float:
        """Pool size for fills. Launchpad curves report no liquidity: snapshot() estimates it
        (signals.CURVE_LIQ_SHARE of market cap); this is the fallback for older snapshots."""
        return snap["liq"] if snap["liq"] > 0 else snap["mcap"] * signals.CURVE_LIQ_SHARE

    def celeb_tick(self, now: float) -> None:
        """Check celebrity posts and hunt their coins (runs every few seconds between scans)."""
        if not self.celeb.enabled:
            return
        self.last_celeb = now
        for m in self.celeb.tick(now):
            pair = m["pair"]
            snap = signals.snapshot(pair)
            chain, addr = pair.get("chainId"), (pair.get("baseToken") or {}).get("address")
            if snap["price"] <= 0 or self.tracker.last_callout(chain, addr):
                continue
            ccfg = self.celeb_cfg()
            risky, creator, dev_bal = False, None, None
            if chain == "solana" and self.cfg.use_rugcheck:
                self.rug[addr] = rep = self.src.rugcheck_report(addr)
                if rep:
                    risky = any(r.get("level") == "danger" for r in rep.get("risks") or [])
                    creator, dev_bal = rep.get("creator"), rep.get("creatorBalance")
            sized = alerts.position_size(ccfg, self._liq(snap))
            self.tracker.record(chain, addr, (pair.get("baseToken") or {}).get("symbol", "?"), pair.get("url", ""),
                                0, snap["price"], now, "CELEB", risky, dev_bal, creator, pair.get("pairAddress"),
                                sized and sized[0], [f"celeb:{m['post']['user']}"])
            self._watch(chain, addr, ccfg.track_hours * 3600 + 600, "celeb", now)
            text = format_celeb(m, snap, alerts.exit_plan(ccfg, snap["price"])
                                + (f"\nSIZE: ${sized[0]:,.2f} (half a normal signal)" if sized else "")
                                + ("\n⚠️ RugCheck flags danger on this coin" if risky else ""))
            if self.cfg.celeb_alerts_always and self.cfg.mode != "real":
                alerts.send(text, self.cfg)        # the user asked for whale alerts even in Paper mode
            self._buy(text, (pair.get("baseToken") or {}).get("symbol", "?"))
            self.paper.on_buy(self.tracker.last_callout(chain, addr), ccfg, now, mult=self.cfg.celeb_risk_mult)
        self.state = {**self.state, "whale": self.celeb.view(), "log": list(self.log)}

    @staticmethod
    def _pop(snap: dict | None) -> dict | None:
        """Trader population of a coin right now: buy and sell transactions in the last 5 minutes."""
        return None if not snap else {"buyers_5m": snap["b5"], "sellers_5m": snap["s5"]}

    def _settle(self, chain: str, addr: str, price: float | None, now: float, dev_sold: bool = False,
                pop: dict | None = None, safety: str = "") -> list[str]:
        """Feed a new price to the open calls on this coin: trims, sells, paper orders, journal.
        safety = the reason the safety check wants out (rug signs appeared after the call), or ""."""
        cfg, sent = self.cfg, []
        if dev_sold:
            sent.append(self._say(f"🚨 DEV SOLD: creator wallet dumped {addr} - exit now"))
        if safety:
            sent.append(self._say(f"🚨 SAFETY: rug signs appeared on {addr} ({safety}) - exit now"))
        if price and price > 0:
            self.decisions.write("pos", now, addr=addr, price=price, dev_held_pct=self.dev_held.get(addr),
                                 **(pop or {}))   # every open-position price, for exit tuning
        trims, closed = self.tracker.step(chain, addr, price, self._cfg_for(addr), now, dev_sold, pop=pop,
                                          force_sell=bool(safety))
        loud = lambda row: not cfg.one_coin_at_a_time or row["focus"] or row["category"] == "MY BAG"
        for trim in trims:
            text = alerts.format_trim(trim)
            sent.append(self._say(text, speak=("trim", trim["row"]["symbol"])) if loud(trim["row"]) else self._note(text))
            if self._paper_on(trim["row"]):
                self.paper.on_trim(trim["row"], trim["fraction"], cfg, now)
        for row in closed:
            # the journal's exit is the blended price of all trims plus the final sell
            self.journal.close_for_signal(row["id"], row["entry_price"] * (1 + row["realized_pct"] / 100), now)
            text = alerts.format_sell(row)
            sent.append(self._say(text, speak=("sell", row["symbol"])) if loud(row) else self._note(text))
            if self._paper_on(row):
                self.paper.on_close(row, alerts.SELL_REASONS.get(row["status"], row["status"]), cfg, now)
        return sent

    def _safety_exit(self, addr: str, snap: dict, now: float) -> str:
        """Sell-veto for an open call: the reason, if RugCheck now shows signs that were not there when the
        call was made (re-read at most every 15 minutes), else "". Only calls whose call-time RugCheck
        summary is known are checked."""
        if addr not in self.rug_base or self.rug.get(addr) is None:
            return ""
        if now - self.rug_at.get(addr, 0) >= 900:
            self.rug_at[addr] = now
            fresh = self.src.rugcheck_report(addr)
            if fresh:
                self.rug[addr] = fresh
        pair = (self.last_pair.get(addr) or (None, {}, 0))[1] or {}
        sf = specialists.safety(snap, self.rug[addr], self.cfg, pair_addr=pair.get("pairAddress", ""),
                                base=self.rug_base[addr], position=True)
        if sf["force_sell"]:
            self.decisions.write("safety_exit", now, addr=addr, reason=sf["reason"])
        return sf["reason"] if sf["force_sell"] else ""

    def _remember_votes(self, addr: str, ev) -> None:
        """Keep the latest specialist votes and reasons for the call cards and the coin dialog."""
        if not ev.votes:
            self.votes_seen.pop(addr, None)
            return
        self.votes_seen.pop(addr, None)
        self.votes_seen[addr] = {"votes": {k: v for k, v in ev.votes.items() if k != "coinmodel"},
                                 "why": ev.why, "safety": ev.safety}
        while len(self.votes_seen) > 500:
            self.votes_seen.pop(next(iter(self.votes_seen)))

    def check_positions(self, now: float) -> list[str]:
        """Between scans: price only the coins with open calls and act on them at once."""
        self.last_position_check = now
        by_chain: dict[str, list[str]] = {}
        for chain, addr in self.tracker.open_tokens():
            by_chain.setdefault(chain, []).append(addr)
        sent, quotes = [], {}
        for chain, addrs in by_chain.items():
            pairs = self.src.fetch_pairs(chain, addrs)
            for addr in addrs:
                pair = pairs.get(addr)
                snap = signals.snapshot(pair) if pair else None
                if not snap or snap["price"] <= 0:
                    continue
                quotes[addr] = (snap["price"], self._liq(snap))
                sent += self._settle(chain, addr, snap["price"], now, pop=self._pop(snap))
        if quotes:
            self.paper.mark(quotes)
        return sent

    def _paper_size(self, equity: float, liq: float) -> float:
        sized = alerts.position_size(dataclasses.replace(self.cfg, bankroll_usd=equity), liq)
        return sized[0] if sized else 0.0

    def _paper_fills(self, now: float, quotes: dict) -> None:
        for line in self.paper.process(now, quotes, self.cfg, self._paper_size):
            self.log.appendleft({"time": now, "text": line})  # app only: never sent to your phone

    def fill_due(self, now: float) -> None:
        """Between scans: price just the coins with paper orders due, and fill them."""
        quotes, by_chain = {}, {}
        for chain, addr in self.paper.due_tokens(now):
            by_chain.setdefault(chain, []).append(addr)
        for chain, addrs in by_chain.items():
            for addr, pair in self.src.fetch_pairs(chain, addrs).items():
                snap = signals.snapshot(pair)
                if snap["price"] > 0:
                    quotes[addr] = (snap["price"], snap["liq"])
        self._paper_fills(now, quotes)
        self.state = {**self.state, "log": list(self.log),
                      "paper": {"equity_usd": round(self.paper.equity(), 2), "pending": len(self.paper.report()["pending"])}}

    def _creator(self, addr: str, from_report: bool) -> tuple[str | None, float | None]:
        if not (from_report and self.cfg.dev_sell_alerts):
            return None, None
        rep = self.rug.get(addr)
        if rep and rep.get("creator"):
            bal = rep.get("creatorBalance")
            return rep["creator"], float(bal) if bal is not None else None
        return self.src.creator_info(addr)

    def callers(self, addr: str, now: float) -> list[str]:
        """Who posted this coin inside the window: X accounts as @name, Telegram channels as tg:name."""
        cutoff = now - self.cfg.x_window_minutes * 60
        out = [f"@{u}" for u, t in self.x.mentions.get(addr, {}).items() if t >= cutoff]
        return out + [u for u, t in self.tg.mentions.get(addr, {}).items() if t >= cutoff]

    def _scan_wallets(self, now: float) -> list[str]:
        """Find coins that appeared in or left your wallets since the last scan."""
        held, errors = {}, []
        for wallet in self.cfg.wallets:
            tokens = self.src.wallet_tokens(self.cfg.solana_rpc, wallet)
            if tokens is None:
                errors.append(wallet[:6] + "…")
                if self.wallet_held and wallet in self.wallet_held:
                    held[wallet] = self.wallet_held[wallet]  # keep the last good view
                continue
            held[wallet] = tokens
        self.wallet_error = f"could not read wallet {', '.join(errors)} - check the Solana RPC in Settings" if errors else ""
        sent = []
        if self.wallet_held is not None:  # the first scan only learns what you already hold
            before = {m for h in self.wallet_held.values() for m in h}
            after = {m for h in held.values() for m in h}
            for mint in after - before:
                self.new_bags.add(mint)
                self._watch("solana", mint, 7 * 86400, "wallet", now)
            for mint in before - after:
                for row in self.tracker.close_bag("solana", mint, self.cfg, now):
                    self.journal.close_for_signal(row["id"], row["last_price"], now)
                    sent.append(self._say(alerts.format_sell(row)))
        self.wallet_held = held
        return sent

    def _scan_traders(self, now: float) -> list[str]:
        """Followed traders: log what they buy and sell; alert on buys by proven winners."""
        cfg, sent = self.cfg, []
        everyone = list(trader_parse(cfg.traders).items())
        # Two wallets per scan, in turn: the free Solana RPC refuses bursts (seen on Windows,
        # 2026-11-12). Eight followed traders are each checked about every 6 minutes.
        turn = getattr(self, "trader_turn", 0)
        batch = [everyone[(turn + k) % len(everyone)] for k in range(min(2, len(everyone)))] if everyone else []
        self.trader_turn = turn + len(batch)
        for wallet, name in batch:
            tokens = self.src.wallet_tokens(cfg.solana_rpc, wallet)
            if tokens is None:
                continue  # RPC hiccup: try again next scan, never treat it as "sold everything"
            if not tokens and len(self.traders.known.get(wallet, ())) > 3:
                continue  # an empty answer for a wallet that held many coins is a bad read, not a sell-off
            mints = self.traders.changes(wallet, tokens)
            pairs = self.src.fetch_pairs("solana", sorted(mints)) if mints else {}
            ok = bool(pairs) or not mints or bool(self.src.fetch_pairs("solana", [sources.WSOL]))
            buys, sells = self.traders.scan(wallet, tokens, pairs, now, lookup_ok=ok)
            rec = self.traders.record(wallet)
            proven = TraderBook.proven(rec, cfg.trader_min_trades, cfg.trader_min_win_rate)
            for b in buys:
                self.decisions.write("trader", now, wallet=wallet, name=name, side="buy", mint=b["mint"],
                                     sym=b["symbol"], usd=round(b["usd"], 2), proven=proven)
                self._watch("solana", b["mint"], cfg.watch_hours * 3600, "trader", now)
                if proven and now >= self.paused_until:
                    p = b["pair"]
                    sent.append(self._say(
                        f"👤 TRADER BUY: {name} bought ${b['symbol']} (~${b['usd']:,.0f}) - their record: "
                        f"{rec['win_rate_pct']:.0f}% wins over {rec['closed']} trades, avg {rec['avg_result_pct']:+.0f}%\n"
                        f"MC ${float(p.get('marketCap') or p.get('fdv') or 0):,.0f} | Price ${float(p.get('priceUsd') or 0):.8g}\n"
                        f"CA: {b['mint']}\n{p.get('url', '')}"))
            for row in sells:
                self.decisions.write("trader", now, wallet=wallet, name=name, side="sell", mint=row["mint"],
                                     sym=row["symbol"], result_pct=round(row["result_pct"], 1))
                if proven:
                    sent.append(self._say(f"👤 TRADER SOLD: {name} sold ${row['symbol']} "
                                          f"({row['result_pct']:+.0f}% from when they bought)"))
        return sent

    def trader_view(self) -> list[dict]:
        cfg, out = self.cfg, []
        for wallet, name in trader_parse(cfg.traders).items():
            rec = self.traders.record(wallet)
            out.append({"name": name, "wallet": wallet, **rec,
                        "proven": TraderBook.proven(rec, cfg.trader_min_trades, cfg.trader_min_win_rate)})
        return sorted(out, key=lambda r: (not r["proven"], -r["win_rate_pct"]))

    def _value_wallets(self, now: float) -> list[str]:
        """Snapshot what your wallets are worth: SOL plus every coin held, in USD."""
        sols = [self.src.sol_balance(self.cfg.solana_rpc, w) for w in self.cfg.wallets]
        if any(s is None for s in sols) or self.wallet_error:
            return []  # a partial read would look like a loss; skip this one
        held: dict[str, float] = {}
        for h in self.wallet_held.values():
            for mint, amount in h.items():
                held[mint] = held.get(mint, 0) + amount
        pairs = self.src.fetch_pairs("solana", [sources.WSOL, *held])
        sol_pair = pairs.get(sources.WSOL)
        sol_price = float((sol_pair or {}).get("priceUsd") or 0)
        if sol_price <= 0:
            return []
        tokens_usd = 0.0
        for mint, amount in held.items():
            pair = pairs.get(mint)
            if mint == sources.WSOL:
                tokens_usd += amount * sol_price  # wrapped SOL
            elif pair and ((pair.get("liquidity") or {}).get("usd") or 0) >= MIN_TOKEN_LIQ_USD:
                tokens_usd += amount * float(pair.get("priceUsd") or 0)
        # A balance move that looks like a deposit is flagged on the P&L tab only: it stays out of
        # the alert log and your phone so it never crowds the signal and caller feeds.
        self.book.record(now, sum(sols), sol_price, tokens_usd, set(held))
        return []

    def _record_bag(self, chain, addr, pair, snap, now) -> str:
        cfg = self.cfg
        if cfg.use_rugcheck and addr not in self.rug:
            self.rug[addr] = self.src.rugcheck_report(addr)
        creator, dev_bal = self._creator(addr, cfg.use_rugcheck)
        sym = (pair.get("baseToken") or {}).get("symbol", "?")
        amount = sum(h.get(addr, 0) for h in (self.wallet_held or {}).values())
        self.tracker.record(chain, addr, sym, pair.get("url", ""), 0, snap["price"], now, "MY BAG", False,
                            dev_bal, creator, pair.get("pairAddress"), None, self.callers(addr, now))
        bag = dict(self.tracker.last_callout(chain, addr))
        bag["category"] = self._setup_of(chain, addr)
        self.journal.open_wallet(bag, round(amount * snap["price"], 2) or None, cfg.round_trip_cost_pct, now)
        return self._say(f"👜 You bought ${sym} - exit plan:\n" + alerts.exit_plan(cfg, snap["price"]).replace("BUY near", "bought near")
                         + ("" if creator else " | dev wallet unknown") + f"\nCA: {addr}")

    def _setup_of(self, chain: str, addr: str) -> str:
        """The app's own read of a coin you bought yourself: its category, or 'own pick'."""
        signal = self.tracker.db.execute(
            "SELECT category FROM callouts WHERE chain=? AND address=? AND category!='MY BAG' "
            "ORDER BY called_at DESC LIMIT 1", (chain, addr)).fetchone()
        return f"signal: {signal['category']}" if signal else "own pick"

    def _loss_guard(self, now: float) -> list[str]:
        cfg = self.cfg
        if not (cfg.guard_in_paper if cfg.mode == "paper" else cfg.guard_on):
            self.paused_until, self.pause_reason = 0.0, ""   # switched off: lift any pause at once
            return []
        if self.paused_until > now:
            return []
        closed = [r for r in self.tracker.closed_since(max(self.guard_reset_at, now - 86400))
                  if r["category"] != "MY BAG"]
        streak = 0
        for r in reversed(closed):
            if r["result_pct"] >= 0:
                break
            streak += 1
        day = sum(r["result_pct"] for r in closed)
        reason = ""
        if cfg.guard_losses_in_row and streak >= cfg.guard_losses_in_row:
            reason = f"{streak} losing signals in a row"
        elif cfg.guard_day_loss_pct and day <= -cfg.guard_day_loss_pct:
            reason = f"signals down {day:.0f}% combined in the last 24h"
        if not reason:
            return []
        self.paused_until, self.pause_reason, self.guard_reset_at = now + cfg.guard_pause_hours * 3600, reason, now
        return [self._say(f"⛔ LOSS GUARD: {reason}. BUY alerts paused for {cfg.guard_pause_hours:g}h - "
                          f"the market is not paying right now. Sell alerts keep running.")]

    def _morning_push(self, now: float) -> list[str]:
        """Once a day, after MORNING_HOUR local time: the morning summary (morning.py). Logged in the app;
        in Real mode also sent to the phone with alerts.send. The day is kept in morning.json so a
        restart does not send it twice."""
        day = time.strftime("%Y-%m-%d", time.localtime(now))
        if time.localtime(now).tm_hour < morning.MORNING_HOUR or self._morning_day() == day:
            return []
        if now < self._morning_retry_at:       # built and found nothing: look again in 5 minutes, not every poll
            return []
        try:
            summary = morning.build(self, now)
            if not summary["paper"].get("trades") and not summary.get("learners"):
                self._morning_retry_at = now + 300
                return []                       # nothing happened yesterday: no message
            text = morning.phone_text(summary)
        except Exception:
            diagnostics.log.exception("morning summary failed")
            return []
        self._morning_done = day
        try:
            (self.data_dir / "morning.json").write_text(json.dumps({"day": day}), encoding="utf-8")
        except OSError:
            pass
        self._note(text)
        if self.cfg.mode == "real":
            alerts.send(text, self.cfg)
        return [text]

    def _morning_day(self) -> str:
        if self._morning_done is None:   # read the marker file once; _morning_push keeps it current
            try:
                self._morning_done = json.loads((self.data_dir / "morning.json").read_text(encoding="utf-8")).get("day", "")
            except (OSError, ValueError, AttributeError):
                self._morning_done = ""
        return self._morning_done

    def _daily_summary(self, now: float) -> list[str]:
        cfg, local = self.cfg, time.localtime(now)
        day = time.strftime("%Y-%m-%d", local)
        if cfg.summary_hour < 0 or local.tm_hour < cfg.summary_hour or self.last_summary_day == day:
            return []
        self.last_summary_day = day
        rows = self.tracker.closed_since(now - 86400)
        if not rows:
            return [self._say("📅 Daily summary: no signals closed in the last 24h.")]
        res = [r["result_pct"] for r in rows]
        wins = sum(x > 0 for x in res)
        best = max(rows, key=lambda r: r["result_pct"])
        worst = min(rows, key=lambda r: r["result_pct"])
        lines = [f"📅 Daily summary - {len(rows)} closed, {wins} won ({100 * wins / len(rows):.0f}%), "
                 f"average {sum(res) / len(res):+.1f}% after costs",
                 f"Best ${best['symbol']} {best['result_pct']:+.1f}% | worst ${worst['symbol']} {worst['result_pct']:+.1f}%"]
        for cat in sorted({r["category"] for r in rows}):
            sub = [r["result_pct"] for r in rows if r["category"] == cat]
            lines.append(f"  {cat or '?'}: {len(sub)} closed, average {sum(sub) / len(sub):+.1f}%")
        trades = [t for t in self.journal.trades() if t["status"] == "closed" and t["closed_at"] >= now - 86400]
        if trades:
            pnl = sum(t["pnl_usd"] for t in trades)
            lines.append(f"Your journal: {len(trades)} trades closed, {pnl:+,.2f} USD")
        if cfg.bankroll_usd > 0:
            sized = [r for r in rows if r["size_usd"]]
            if sized:
                lines.append(f"If you took every sized signal: {sum(r['size_usd'] * r['result_pct'] / 100 for r in sized):+,.2f} USD")
        return [self._say("\n".join(lines))]

    def mentions(self, addr: str, now: float) -> int:
        """Distinct callers (X accounts + Telegram channels) that posted this coin recently."""
        return self.x.mention_count(addr, now) + self.tg.mention_count(addr, now)

    def _twitter_status(self) -> dict:
        errors = [e for e in (self.x.error, self.tg.error) if e]
        return {"enabled": self.x.enabled or self.tg.enabled, "error": " · ".join(errors),
                "accounts": len(self.cfg.x_accounts) * self.x.enabled + len(self.cfg.tg_channels)}

    # ---------------- VIP tweet alarm ----------------
    def _vip_alarms(self, tweets: list[dict], now: float) -> list[str]:
        """New posts from VIP accounts (vip.py). Every one goes on the banner; an alarm (siren, spoken line,
        and the phone in Real mode) only when the account's rate limit allows. Never buys anything."""
        cfg = self.cfg
        if not (cfg.vip_alarm and cfg.vip_accounts):
            return []
        sent = []
        try:
            for post in self.vip.observe(tweets, cfg.vip_accounts, now):
                post["coins"] = self._vip_coins(post, now)
                names = " · ".join("$" + c["symbol"] for c in post["coins"])
                body = post["text"].replace("\n", " ")[:220]
                text = f"🚨 VIP tweet from {post['user']}: \"{body}\"" + (f"\nCoins: {names}" if names else "") + f"\n{post['url']}"
                if not post["alarm"]:
                    self._note(text)              # rate-limited: on the banner and in the log only
                    continue
                entry = {"time": now, "text": text, "vip": True}
                if cfg.speak_alerts:
                    entry["speak"] = {"side": "vip", "symbol": post["user"]}
                self.log.appendleft(entry)
                self.decisions.write("alert", text=text)
                if cfg.mode == "real":
                    alerts.send(text, cfg)
                sent.append(text)
        except Exception:
            diagnostics.log.exception("VIP alarm failed")
        return sent

    def _vip_coins(self, post: dict, now: float) -> list[dict]:
        """Coins a VIP post names: contract addresses in it, and $TICKERS matching a coin already known.
        They join the watch list (tagged vip); the normal signal rules decide, never the post."""
        cfg, found = self.cfg, []
        for addr in post.get("addresses") or []:
            chain = "solana" if not addr.startswith("0x") else self.src.resolve_chain(addr)
            if chain in cfg.chains:
                self._watch(chain, addr, cfg.watch_hours * 3600, "vip", now)
                found.append({"symbol": addr[:6], "address": addr, "chain": chain})
        wanted = {t.lower() for t in post.get("tickers") or []}
        if wanted:
            known: dict[str, tuple] = {}
            for addr, (chain, pair, _) in self.last_pair.items():
                sym = ((pair or {}).get("baseToken") or {}).get("symbol") or ""
                if sym.lower() in wanted:
                    known.setdefault(sym.lower(), (chain, addr, sym))
            for row in self.tracker.db.execute("SELECT chain, address, symbol FROM callouts ORDER BY called_at DESC, id LIMIT 2000"):
                if (row[2] or "").lower() in wanted:
                    known.setdefault(row[2].lower(), (row[0], row[1], row[2]))
            for chain, addr, sym in known.values():
                self._watch(chain, addr, cfg.watch_hours * 3600, "vip", now)
                found.append({"symbol": sym, "address": addr, "chain": chain})
        return found

    # ---------------- multi-day traction and INU (traction.py) ----------------
    def _traction_watch(self, now: float) -> None:
        """Session coins are watched from 30 min before their window to an hour after it; INU coins for as
        long as they keep trading. Both only add watch time: nothing is bought by this."""
        cfg = self.cfg
        if cfg.traction_on:
            for chain, addr, until in self.traction.watch_plan(now):
                self._watch(chain, addr, until - now, "session", now)
        if cfg.inu_on:
            for chain, addr, _symbol in self.traction.inu_keep(now, cfg.inu_idle_hours * 3600):
                self._watch(chain, addr, cfg.inu_watch_minutes * 60, "inu", now)

    def _observe_traction(self, chain: str, addr: str, pair: dict, snap: dict, now: float) -> None:
        try:
            self.traction.observe_pair(chain, addr, pair, snap, now, traction=self.cfg.traction_on, inu=self.cfg.inu_on)
        except Exception:
            diagnostics.log.exception("traction could not record %s", addr)

    def _traction_tag(self, chain: str, addr: str, now: float) -> str:
        if not (self.cfg.traction_on or self.cfg.inu_on):
            return ""
        return self.traction.tag_for(chain, addr, now, traction=self.cfg.traction_on, inu=self.cfg.inu_on)

    def _traction_step(self, now: float) -> list[str]:
        """Once per poll: write the hours, judge the patterns every traction_scan_minutes, send the heads-ups."""
        cfg, tb = self.cfg, self.traction
        if not (cfg.traction_on or cfg.inu_on):
            self.traction_view = []
            return []
        tb.top, tb.min_volume = cfg.traction_top, cfg.traction_min_volume_usd
        tb.flush(now)
        if cfg.traction_on and now - self.last_traction_scan >= cfg.traction_scan_minutes * 60:
            self.last_traction_scan = now
            tb.scan(now)
            tb.prune(now)
        self.traction_view = tb.view(now) if cfg.traction_on else []
        return [self._say(hit["text"]) for hit in tb.heads_up(now)] if cfg.traction_on else []

    # ---------------- paper sims ----------------
    def _sims_decide(self, chain: str, addr: str, pair: dict, snap: dict, ev, **kw) -> None:
        try:
            self.sims.decide(chain, addr, pair, snap, ev, **kw)
        except Exception:
            diagnostics.log.exception("paper sims could not decide on %s", addr)

    def _sims_settle(self, chain: str, addr: str, snap: dict | None, now: float) -> None:
        try:
            self.sims.settle(chain, addr, snap, now)
        except Exception:
            diagnostics.log.exception("paper sims could not settle %s", addr)

    # ---------------- solo specialist books ----------------
    def _solo_decide(self, chain: str, addr: str, pair: dict, snap: dict, ev, fresh: bool, now: float) -> None:
        try:
            self.solo.decide(chain, addr, (pair.get("baseToken") or {}).get("symbol", "?"), pair.get("url", ""),
                             ev, snap, fresh, self.cfg, now)
        except Exception:
            diagnostics.log.exception("solo books could not decide on %s", addr)

    def _solo_settle(self, chain: str, addr: str, snap: dict | None, cfg, now: float) -> None:
        try:
            self.solo.settle(chain, addr, snap, cfg, now)
        except Exception:
            diagnostics.log.exception("solo books could not settle %s", addr)

    def _solo_refresh(self) -> None:
        try:
            self.solo.refresh_view()
        except Exception:
            diagnostics.log.exception("solo books view failed")

    def _replay_new_version(self) -> None:
        """Once after an update: replay the last 14 days with this version and announce how it compares."""
        from . import replaylab
        try:
            text = replaylab.on_new_version(self.data_dir, self.cfg, __version__)
            if text:
                self._say(text)
        except Exception:
            diagnostics.log.exception("replay after the update failed")

    def _sims_step(self, quotes: dict, now: float) -> None:
        try:
            self.sims.pay(quotes, now)
            self.sims.refresh_view()
        except Exception:
            diagnostics.log.exception("paper sims failed")

    def _dev_sellers(self, now: float) -> set[str]:
        """Addresses of open callouts whose creator wallet dumped since we called them."""
        cfg, sold = self.cfg, set()
        if not cfg.dev_sell_alerts or now - self.last_dev_check < cfg.dev_check_seconds:
            return sold
        self.last_dev_check = now
        self.dev_held = {}
        for row in self.tracker.open_rows():
            if row["chain"] != "solana" or not row["dev_balance"]:
                continue
            bal = self.src.creator_balance(row["address"])
            if bal is not None:
                self.dev_held[row["address"]] = round(100 * bal / row["dev_balance"], 1)   # logged on the pos lines
            if bal is not None and bal <= row["dev_balance"] * (1 - cfg.dev_sell_drop):
                sold.add(row["address"])
        return sold

    def _smart_buyers(self, addr: str, now: float) -> int | None:
        """How many top smart wallets bought this coin lately (smart.py). None when there is no list yet."""
        top = getattr(self, "smart_top", None)
        if top is None:
            top = self.smart_top = smart.top_wallets(self.data_dir)
        return smart.recent_buyers(self.traders.db, addr, top, now) if top else None

    def _coin_books(self) -> dict:
        """{mint: peak / entry} from the bot's own calls and shadow book: the fallback outcome for smart labels."""
        books: dict[str, float] = {}
        for db in (self.tracker.db, self.shadow.db):
            for addr, entry, peak in db.execute("SELECT address, entry_price, peak_price FROM callouts WHERE entry_price > 0"):
                books[addr] = max(books.get(addr, 0.0), (peak or 0.0) / entry)
        return books

    def _smart_step(self, now: float) -> None:
        """Daily (with the swing training): rebuild the smart-wallet list from the followed traders' early buys."""
        try:
            doc = smart.build(self.traders.db, now, books=self._coin_books(), candles=self.src.candles_15m)
            smart.save(self.data_dir, doc)
            self.smart_top = list(doc["wallets"])
            self.decisions.write("smart", now, early_buys=doc["early_buys"], labelled=doc["labelled"],
                                 wallets=len(doc["wallets"]))
        except Exception:
            diagnostics.log.exception("smart wallet refresh failed")

    def _should_alert(self, chain: str, addr: str, score: float, now: float) -> bool:
        last = self.tracker.last_callout(chain, addr)
        if not last:
            return True
        if now - last["called_at"] >= self.cfg.cooldown_minutes * 60:
            return True
        return score >= last["score"] + self.cfg.recall_score_jump

    def focus_call(self):
        """The open fast call you are trading (the one alerts are about), or None. Swing and whale
        (CELEB) calls are held for days or hours by their own rules, so they never hold the focus."""
        return self.tracker.db.execute("SELECT * FROM callouts WHERE status='open' AND focus=1 "
                                       f"AND category NOT IN {FOCUS_EXEMPT} ORDER BY called_at LIMIT 1").fetchone()

    def _buy(self, text: str, speak_symbol: str) -> str:
        """Announce the call just recorded - unless you are already in another trade, in which case
        it is tracked and paper-traded silently (focus=0) so you only ever act on one coin."""
        row = self.tracker.db.execute("SELECT * FROM callouts ORDER BY id DESC LIMIT 1").fetchone()
        busy = self.cfg.one_coin_at_a_time and row["category"] not in FOCUS_EXEMPT and self.tracker.db.execute(
            f"SELECT 1 FROM callouts WHERE status='open' AND focus=1 AND category NOT IN {FOCUS_EXEMPT} AND id!=?",
            (row["id"],)).fetchone()
        if busy:
            self.tracker.db.execute("UPDATE callouts SET focus=0 WHERE id=?", (row["id"],))
            self.tracker.db.commit()
            self.tracker.gen += 1
            return self._note("🔕 Tracked quietly (you are in another trade): " + text.splitlines()[0])
        return self._say(text, speak=("buy", speak_symbol))

    def _note(self, text: str) -> str:
        """In the app's log only: no phone, no sound."""
        self.log.appendleft({"time": time.time(), "text": text, "quiet": True})
        self.decisions.write("alert", text=text, quiet=True)
        return text

    def _say(self, text: str, speak: tuple | None = None) -> str:
        entry = {"time": time.time(), "text": text}
        if speak and self.cfg.speak_alerts:
            entry["speak"] = {"side": speak[0], "symbol": speak[1]}
        self.log.appendleft(entry)
        self.decisions.write("alert", text=text)
        self.night.note(text)   # overnight: learner lines go into the morning report
        if self.cfg.mode == "real":  # paper mode: everything stays inside the app
            alerts.send(text, self.cfg)
        return text

    def run_forever(self) -> None:
        log = diagnostics.log
        log.info("engine %s started, mode %s, watching %s", __version__, self.cfg.mode, ", ".join(self.cfg.chains))
        threading.Thread(target=self._replay_new_version, daemon=True, name="replay").start()
        while not self.stop.is_set():
            started = time.time()
            try:
                self.poll()
                self.health["polls"] += 1
            except Exception:  # keep the monitor alive through any single bad cycle
                self.health["poll_failures"] += 1
                log.exception("scan failed")
            self.health["last_poll_s"] = time.time() - started
            if self.health["last_poll_s"] > self.cfg.poll_seconds:
                log.warning("scan took %.0fs, longer than the %ss interval (watching %s coins)",
                            self.health["last_poll_s"], self.cfg.poll_seconds, len(self.watch))
            day = time.strftime("%Y-%m-%d")
            if day != self.last_report_day and self.health["polls"] > 0:
                self.last_report_day = day
                try:
                    diagnostics.save_report(self)
                except Exception:
                    log.exception("daily report could not be saved")
            next_scan = started + self.cfg.poll_seconds
            # Paper orders fill when their reaction delay is up, not at the next scan.
            while not self.stop.is_set() and time.time() < next_scan:
                due = self.paper.next_due()
                wake = min(next_scan, max(due, time.time() + 1)) if due else next_scan
                if self.tracker.open_tokens():
                    wake = min(wake, self.last_position_check + self.cfg.position_check_seconds)
                if self.celeb.enabled:
                    wake = min(wake, self.last_celeb + 5)
                self.stop.wait(max(0.5, wake - time.time()))
                if time.time() - self.last_position_check >= self.cfg.position_check_seconds and self.tracker.open_tokens():
                    try:
                        self.check_positions(time.time())
                    except Exception:
                        diagnostics.log.exception("position check failed")
                if self.celeb.enabled and time.time() - self.last_celeb >= 5:
                    try:
                        self.celeb_tick(time.time())
                    except Exception:
                        diagnostics.log.exception("celebrity watcher failed")
                if due and time.time() >= due:
                    try:
                        self.fill_due(time.time())
                    except Exception:
                        diagnostics.log.exception("paper fill failed")
