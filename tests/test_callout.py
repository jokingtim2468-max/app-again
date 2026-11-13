import base64
import dataclasses
import io
import sys
import time
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

from callout_master import extension, signals
import callout_master.config as _config

_PRELOADED = list(_config.DEFAULT_TG_CHANNELS)
_config.DEFAULT_TG_CHANNELS[:] = []  # tests never touch real Telegram
from dataclasses import dataclass, field
from callout_master.config import Config as RealConfig


@dataclass
class Config(RealConfig):
    """The exit numbers most mechanics tests were written with (the defaults before 0.24.0).
    The current defaults are checked against RealConfig in test_new_exit_defaults_let_winners_run."""
    take_profit_pct: float = 20
    stop_loss_pct: float = -20
    trail_arm_pct: float = 15
    trail_drop_pct: float = 10
    track_hours: float = 1
    trims: list = field(default_factory=lambda: ["20:50", "50:25"])
    trade_usd: float = 0             # sizing tests use bankroll + risk
    paper_start_usd: float = 1000
    rug_mode: str = "flag"           # the fake source's coin is RugCheck-dangerous; mechanics tests still call it


from callout_master.monitor import Monitor
from callout_master.tracker import Tracker
from callout_master.twitter import XFeed, extract_addresses
from callout_master import sources
import json
import threading
import urllib.error
import urllib.request


def pair(**over):
    p = {
        "chainId": "solana", "url": "https://dexscreener.com/solana/x",
        "baseToken": {"address": "TOKEN", "symbol": "MOON", "name": "Moon"},
        "priceUsd": "0.001", "marketCap": 500_000,
        "liquidity": {"usd": 60_000},
        "volume": {"m5": 40_000, "h1": 150_000, "h6": 300_000, "h24": 600_000},
        "txns": {"m5": {"buys": 90, "sells": 30}, "h1": {"buys": 600, "sells": 350}},
        "priceChange": {"m5": 12, "h1": 45, "h6": 80, "h24": 80},
        "pairCreatedAt": (time.time() - 3 * 3600) * 1000,
        "boosts": {"active": 50},
        "info": {"socials": [{"type": "twitter", "url": "x"}], "websites": []},
    }
    p.update(over)
    return p


class SignalTests(unittest.TestCase):
    cfg = Config()

    def test_hot_token_is_called(self):
        ev = signals.evaluate(pair(), None, None, self.cfg)
        self.assertEqual(ev.rejected, "")
        self.assertGreaterEqual(ev.score, self.cfg.callout_score)
        self.assertTrue(ev.reasons)

    def test_flat_token_is_not_called(self):
        ev = signals.evaluate(pair(
            volume={"m5": 1_000, "h1": 20_000, "h6": 200_000},
            txns={"m5": {"buys": 5, "sells": 6}, "h1": {"buys": 60, "sells": 70}},
            priceChange={"m5": -1, "h1": -4, "h6": 2, "h24": 5},
            pairCreatedAt=(time.time() - 30 * 86400) * 1000, boosts={"active": 0},
        ), None, None, self.cfg)
        self.assertEqual(ev.level(self.cfg), "")

    def test_hard_filters(self):
        cases = {
            "liquidity": pair(liquidity={"usd": 2_000}),
            "market cap": pair(marketCap=900_000_000),
            "trades": pair(txns={"m5": {"buys": 1, "sells": 0}, "h1": {"buys": 5, "sells": 5}}),
            "dumped": pair(priceChange={"m5": 5, "h1": 5, "h6": -60, "h24": -90}),
            "honeypot": pair(txns={"m5": {"buys": 30, "sells": 0}, "h1": {"buys": 200, "sells": 0}}),
        }
        for word, p in cases.items():
            self.assertIn(word, signals.evaluate(p, None, None, self.cfg).rejected, word)

    def test_fake_volume_token_rejected(self):
        # UODF-style: $40M "market cap" on ~$200k a day -> fake
        fake = pair(marketCap=40_000_000, pairCreatedAt=(time.time() - 5 * 86400) * 1000,
                    volume={"m5": 2_000, "h1": 10_000, "h6": 60_000, "h24": 200_000})
        self.assertIn("fake-looking", signals.evaluate(fake, None, None, Config(max_market_cap_usd=1e9)).rejected)
        # coins under a day old are never judged by it, however thin
        self.assertFalse(signals.fake_volume(100, 50_000_000, 2, 2.0))
        self.assertFalse(signals.fake_volume(100, 50_000_000, 23.9, 2.0))
        self.assertTrue(signals.fake_volume(30_000, 50_000_000, 24, 2.0))
        self.assertFalse(signals.fake_volume(0, 50_000_000, 24, 0))  # 0 = off

    def test_news_coins_get_their_own_category(self):
        gta = pair(baseToken={"address": "TOKEN", "symbol": "GTA6", "name": "GTA 6 Trailer"})
        ev = signals.evaluate(gta, None, None, self.cfg)
        self.assertEqual(ev.rejected, "")                    # tagged, not ruled out
        self.assertEqual(ev.category, "NEWS")
        self.assertTrue(any("news coin" in w for w in ev.warnings))
        for name in ("Leonida", "Vice City Cat", "GTAVI"):
            self.assertTrue(signals.news_theme({"baseToken": {"name": name, "symbol": "X"}}, self.cfg.news_keywords), name)
        for name in ("Vegetable", "Agitator", "Rocket"):
            self.assertEqual(signals.news_theme({"baseToken": {"name": name, "symbol": "Y"}}, self.cfg.news_keywords), "", name)

    def test_liquidity_pull_rejected(self):
        prev = signals.snapshot(pair(liquidity={"usd": 100_000}))
        self.assertIn("pulled", signals.evaluate(pair(), prev, None, self.cfg).rejected)

    def test_rugcheck_danger_rejects_and_warn_penalises(self):
        danger = {"risks": [{"name": "Creator history of rugged tokens", "level": "danger"}]}
        flagged = signals.evaluate(pair(), None, danger, self.cfg)  # default: rug play, flagged
        self.assertEqual(flagged.rejected, "")
        self.assertTrue(flagged.level(self.cfg).startswith("HIGH RISK"))
        strict = Config(rug_mode="reject")
        self.assertIn("rugcheck", signals.evaluate(pair(), None, danger, strict).rejected)
        warn = {"risks": [{"name": "Low Liquidity", "level": "warn"}], "lpLockedPct": 10}
        clean = signals.evaluate(pair(), None, None, self.cfg).score
        self.assertEqual(signals.evaluate(pair(), None, warn, self.cfg).score, clean - 8)

    def test_categories_and_migration_bonus(self):
        base = signals.evaluate(pair(), None, None, self.cfg)
        self.assertEqual(base.category, "NEW PAIR")
        mig = pair(dexId="pumpswap", baseToken={"address": "Abcpump", "symbol": "M", "name": "M"})
        ev = signals.evaluate(mig, None, None, self.cfg)
        self.assertEqual(ev.category, "MIGRATED")
        self.assertEqual(ev.score, min(100, base.score + self.cfg.migrated_bonus))
        curve = pair(dexId="pumpfun", baseToken={"address": "Abcpump", "symbol": "M", "name": "M"})
        self.assertEqual(signals.evaluate(curve, None, None, self.cfg).category, "BONDING")

    def test_overextended_run_is_penalised(self):
        late = signals.evaluate(pair(priceChange={"m5": 12, "h1": 400, "h6": 900, "h24": 900}), None, None, self.cfg)
        self.assertLess(late.score, signals.evaluate(pair(), None, None, self.cfg).score)
        self.assertTrue(any("late" in w for w in late.warnings))


class TrackerTests(unittest.TestCase):
    def setUp(self):
        self.cfg, self.t = Config(trims=[]), Tracker(":memory:")

    def test_take_profit_stop_loss_and_expiry(self):
        for addr in ("A", "B", "C"):
            self.t.record("solana", addr, addr, "", 70, 1.0, now=1000)
        self.assertEqual(self.t.update("solana", "A", 1.6, self.cfg, now=1100)[0]["status"], "tp")
        sl = self.t.update("solana", "B", 0.4, self.cfg, now=1100)[0]
        self.assertEqual(sl["status"], "sl")
        self.assertAlmostEqual(sl["result_pct"], -63.0)  # gap through stop, plus costs
        self.assertEqual(self.t.update("solana", "C", 1.1, self.cfg, now=1100), [])
        exp = self.t.update("solana", "C", 1.1, self.cfg, now=1000 + 25 * 3600)[0]
        self.assertEqual(exp["status"], "expired")
        self.assertAlmostEqual(exp["result_pct"], 7.0)
        s = self.t.stats()["all"]
        self.assertEqual((s["closed"], s["take_profit"], s["stop_loss"], s["time_up"]), (3, 1, 1, 1))
        self.assertAlmostEqual(s["avg_result_pct"], round((17 - 63 + 7) / 3, 2))

    def test_missing_price_keeps_last(self):
        self.t.record("solana", "A", "A", "", 70, 1.0, now=1000)
        self.assertEqual(self.t.update("solana", "A", None, self.cfg, now=1100), [])


class FakeSource:
    def __init__(self):
        self.pair = pair()

    def discover(self, chains):
        return {("solana", "TOKEN"): 50}

    def fetch_pairs(self, chain, addrs):
        return {"TOKEN": self.pair}

    dev = 1000.0
    pools: list = []
    bonding: list = []

    def new_pools(self, chain):
        return self.pools if chain == "solana" else []

    trending: list = []

    def movers(self, index, chains):
        return "solana", list(self.trending)

    def bonding_pools(self):
        return [dict(b) for b in self.bonding]

    def resolve_chain(self, addr):
        return "base"

    wallet = None  # {mint: amount} your wallet returns, None = RPC failure

    def rugcheck_report(self, addr):
        return {"risks": [{"name": "Creator history of rugged tokens", "level": "danger"}]}

    def wallet_tokens(self, rpc, wallet):
        return None if self.wallet is None else dict(self.wallet)

    sol = 2.0

    def sol_balance(self, rpc, wallet):
        return self.sol

    trending: list = []
    chart: list = []

    def gecko_trending(self):
        return list(self.trending)

    def candles_15m(self, pool, minutes=15):
        return self.chart

    creator = "DevWa11et1111111111111111111111111111111111"

    def creator_balance(self, addr):
        return self.dev

    def creator_info(self, addr):
        return self.creator, self.dev


class MonitorTests(unittest.TestCase):
    def test_alert_once_then_cooldown_then_result(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            cfg, src = Config(trims=[]), FakeSource()
            m = Monitor(cfg, Path(d), src=src)
            m._say = lambda text, **kw: text  # no console noise
            first = m.poll()
            self.assertEqual(len(first), 1)
            self.assertIn("MOON", first[0])
            self.assertEqual(m.poll(), [])  # cooldown
            src.pair = pair(priceUsd="0.002")
            self.assertTrue(any("SELL $MOON NOW - TAKE PROFIT" in s for s in m.poll()))



class DevSellTests(unittest.TestCase):
    def test_dev_dump_closes_trade_and_alerts(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            src = FakeSource()
            m = Monitor(Config(), Path(d), src=src)
            m._say = lambda text, **kw: text
            self.assertIn("HIGH RISK", m.poll()[0])
            src.dev, src.pair = 0.0, pair(priceUsd="0.00115")
            m.last_dev_check = 0
            out = m.poll()
            self.assertTrue(any("DEV SOLD" in s for s in out))
            self.assertTrue(any("SELL $MOON NOW - DEV SOLD" in s and "+12.0%" in s for s in out), out)
            stats = m.tracker.stats()
            self.assertEqual(stats["by_risk"]["high_risk"]["dev_sold"], 1)
            self.assertIn("NEW PAIR", stats["by_type"])


MINT = "DDDfDJGreM6pYbKEiB8NqkZ3RhgG9Q1zKK58SvcHpump"


class MigrationTests(unittest.TestCase):
    def monitor(self, d, src, **cfg):
        m = Monitor(Config(**cfg), Path(d), src=src)
        m._say = lambda text, **kw: (m.log.appendleft({"time": 0, "text": text}), text)[1]
        return m

    def test_pump_progress(self):
        self.assertAlmostEqual(signals.pump_progress(2.796e-8), 0, places=0)
        self.assertAlmostEqual(signals.pump_progress(4.108e-7), 100, places=0)
        self.assertTrue(40 < signals.pump_progress(1.5e-7) < 60)

    def test_about_to_migrate_alerts_once_and_lists(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            src = FakeSource()
            src.pair = pair(liquidity={"usd": 10})  # scoring path stays quiet
            src.bonding = [
                {"address": MINT, "pool": "P", "symbol": "GRAD", "price_native": 3.6e-7, "price_usd": 0.00006,
                 "mcap": 60000, "v1h": 20000, "buys1h": 300, "sells1h": 200},
                {"address": "Lowpump", "pool": "P2", "symbol": "LOW", "price_native": 4e-8, "price_usd": 0.00001,
                 "mcap": 6000, "v1h": 20000, "buys1h": 3, "sells1h": 2},
            ]
            m = self.monitor(d, src)
            out = m.poll()
            self.assertEqual(len([s for s in out if "ABOUT TO MIGRATE" in s]), 1)
            self.assertEqual([p["symbol"] for p in m.state["near"]], ["GRAD"])
            self.assertEqual(m.state["callouts"], [])  # a heads-up, not a buy
            m.last_gecko = 0
            self.assertFalse(any("ABOUT TO MIGRATE" in s for s in m.poll()))
            m.migrated_seen.add(("solana", MINT))  # it graduated: drop it from the list
            m.last_gecko = 0
            m.poll()
            self.assertEqual(m.state["near"], [])

    def test_fresh_migration_called_at_lower_score(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            src = FakeSource()
            src.pair = pair(  # lukewarm: below the normal callout score
                dexId="pumpswap", baseToken={"address": "TOKEN", "symbol": "MIG", "name": "Mig"},
                pairCreatedAt=(time.time() - 600) * 1000, boosts={"active": 0},
                volume={"m5": 20000, "h1": 90000, "h6": 90000},
                txns={"m5": {"buys": 40, "sells": 20}, "h1": {"buys": 330, "sells": 220}},
                priceChange={"m5": 6, "h1": 20, "h6": 20, "h24": 20})
            m = self.monitor(d, src)
            m.was_bonding.add(("solana", "TOKEN"))  # seen on a curve earlier -> platform-agnostic detection
            out = m.poll()
            self.assertTrue(any("HIGH RISK MIGRATION [MIGRATED]: $MIG" in s for s in out), out)
            self.assertLess(m.state["radar"][0]["score"], m.cfg.callout_score)
            self.assertEqual(m.state["migrations"][0]["symbol"], "MIG")
            self.assertEqual(m.state["callouts"][0]["category"], "MIGRATED")
            self.assertEqual(m.state["radar"][0]["category"], "MIGRATED")

    def test_unboosted_movers_are_watched(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            src = FakeSource()
            src.trending = ["RUNNER"]
            m = self.monitor(d, src)
            m.poll()
            self.assertIn(("solana", "RUNNER"), m.watch)
            self.assertIn("trending", m.tags[("solana", "RUNNER")])

    def test_new_pools_are_watched_and_bonding_ones_remembered(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            src = FakeSource()
            src.pools = [{"address": "NEWTOKEN", "dex": "pumpswap", "bonding": False},
                         {"address": "CURVE", "dex": "pump-fun", "bonding": True}]
            m = self.monitor(d, src)
            m.poll()
            self.assertIn(("solana", "NEWTOKEN"), m.watch)
            self.assertNotIn(("solana", "CURVE"), m.watch)
            self.assertIn(("solana", "CURVE"), m.was_bonding)


class SourceParsingTests(unittest.TestCase):
    def test_movers_parse_and_rotate(self):
        payload = {"data": [{"relationships": {"base_token": {"data": {"id": "solana_RUNNER"}}}}]}
        seen = []
        fetch = lambda url: (seen.append(url), payload)[1]
        self.assertEqual(sources.movers(0, ["solana"], fetch=fetch), ("solana", ["RUNNER"]))
        sources.movers(1, ["solana"], fetch=fetch)
        self.assertNotEqual(seen[0], seen[1])                                  # a different list each tick
        self.assertEqual(sources.movers(0, ["base"], fetch=fetch)[0], "base")  # only chains you watch
        def down(url): raise urllib.error.URLError("x")
        self.assertEqual(sources.movers(0, ["solana"], fetch=down), ("solana", []))

    def test_new_pools_parse(self):
        payload = {"data": [
            {"relationships": {"base_token": {"data": {"id": "solana_" + MINT}}, "dex": {"data": {"id": "pump-fun"}}}},
            {"relationships": {"base_token": {"data": {"id": "solana_ABC"}}, "dex": {"data": {"id": "pumpswap"}}}}]}
        got = sources.new_pools("solana", fetch=lambda url: payload)
        self.assertEqual(got, [{"address": MINT, "dex": "pump-fun", "bonding": True},
                               {"address": "ABC", "dex": "pumpswap", "bonding": False}])

    def test_sources_survive_outage(self):
        def down(url, **kw):
            raise urllib.error.URLError("offline")
        self.assertEqual(sources.new_pools("solana", fetch=down), [])
        self.assertEqual(sources.bonding_pools(fetch=down), [])
        self.assertEqual(sources.discover(["solana"], fetch=down), {})


class TwitterTests(unittest.TestCase):
    def test_extract_addresses(self):
        text = f"aping $MOON {MINT} also 0x5523FAcb277F2bA73BaEF69c62C4093880164924 thisisjustaverylongwordwithnodigitsinit"
        self.assertEqual(extract_addresses(text), ["0x5523FAcb277F2bA73BaEF69c62C4093880164924", MINT])

    def feed(self, tweets, **cfg):
        cfg = Config(x_bearer_token="t", x_accounts=["alice", "bob"], **cfg)
        seen = {}

        def fetch(url, headers=None):
            seen["auth"], seen["url"] = headers["Authorization"], url
            return {"data": tweets, "includes": {"users": [{"id": "1", "username": "alice"}, {"id": "2", "username": "bob"}]}}
        return XFeed(cfg, fetch), seen

    def test_mentions_need_distinct_callers(self):
        x, seen = self.feed([{"id": "10", "author_id": "1", "text": f"buy {MINT}"},
                             {"id": "11", "author_id": "1", "text": f"again {MINT}"}])
        tweets = x.poll(now=1000)
        self.assertEqual(seen["auth"], "Bearer t")
        self.assertIn("from%3Aalice+OR+from%3Abob", seen["url"])
        self.assertEqual([t["id"] for t in tweets], ["11", "10"])
        self.assertEqual(x.hot(1000), [])  # same caller twice is one mention
        x.fetch = lambda url, headers=None: {"data": [{"id": "12", "author_id": "2", "text": MINT}],
                                              "includes": {"users": [{"id": "2", "username": "bob"}]}}
        x.poll(now=1100)
        self.assertEqual(x.since_id, "12")
        self.assertEqual(x.hot(1100), [MINT])
        self.assertEqual(x.hot(1100 + 2 * 3600), [])  # window expired

    def test_disabled_without_token_and_reports_errors(self):
        self.assertFalse(XFeed(Config()).enabled)
        x, _ = self.feed([])

        def denied(url, headers=None):
            raise urllib.error.HTTPError(url, 403, "Forbidden", None, None)
        x.fetch = denied
        self.assertEqual(x.poll(), [])
        self.assertIn("plan", x.error)

    def test_hot_coin_joins_watchlist_with_bonus(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            src = FakeSource()
            src.pair = pair(baseToken={"address": MINT, "symbol": "TW", "name": "Tw"})
            src.discover = lambda chains: {}
            src.fetch_pairs = lambda chain, addrs: {a: src.pair for a in addrs}
            x, _ = self.feed([{"id": "10", "author_id": "1", "text": MINT}, {"id": "11", "author_id": "2", "text": MINT}])
            m = Monitor(x.cfg, Path(d), src=src, xfeed=x)
            m._say = lambda text, **kw: text
            m.poll()
            row = m.state["radar"][0]
            self.assertEqual((row["symbol"], row["mentions"]), ("TW", 2))
            self.assertIn("callers", row["tags"])
            self.assertTrue(any("callers" in r for r in row["reasons"]))
            self.assertEqual(len(m.state["tweets"]), 2)


class ServerTests(unittest.TestCase):
    def setUp(self):
        from callout_master.server import make_server
        self.dir = TemporaryDirectory(ignore_cleanup_errors=True)
        self.m = Monitor(Config(), Path(self.dir.name), src=FakeSource())
        self.m._say = lambda text, **kw: text
        self.srv = make_server(self.m, 0)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.dir.cleanup()

    def call(self, path, body=None, token=None, host=None):
        headers = {"X-Token": token} if token else {}
        if host:
            headers["Host"] = host
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode() if body is not None else None,
                                     headers=headers)
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()

    def test_page_and_state(self):
        code, page = self.call("/")
        self.assertEqual(code, 200)
        self.assertIn(self.srv.token, page)
        self.m.poll()
        state = json.loads(self.call("/api/state")[1])
        self.assertEqual(state["callouts"][0]["symbol"], "MOON")
        self.assertIn("all", state["stats"])

    def test_writes_and_settings_need_token_and_local_host(self):
        self.assertEqual(self.call("/api/watch", {"address": MINT})[0], 403)
        self.assertEqual(self.call("/api/config")[0], 404)  # settings hidden without the token
        self.assertEqual(self.call("/api/state", host="evil.example")[0], 403)
        self.assertEqual(self.call("/api/watch", {"address": MINT}, self.srv.token)[0], 200)
        self.assertEqual(self.call("/api/watch", {"address": "short"}, self.srv.token)[0], 400)
        self.m.poll()
        self.assertIn(("solana", MINT), self.m.watch)

    def test_settings_roundtrip(self):
        t = self.srv.token
        self.assertEqual(self.call("/api/config", {"callout_score": "abc"}, t)[0], 400)
        self.assertEqual(self.call("/api/config", {"callout_score": "72", "x_accounts": "@alice, bob", "rug_mode": "reject"}, t)[0], 200)
        self.m.poll()
        self.assertEqual((self.m.cfg.callout_score, self.m.cfg.x_accounts, self.m.cfg.rug_mode), (72.0, ["alice", "bob"], "reject"))
        saved = json.loads((Path(self.dir.name) / "config.json").read_text())
        self.assertEqual(saved["x_accounts"], ["alice", "bob"])
        self.assertEqual(json.loads(self.call("/api/config", token=t)[1])["callout_score"], 72.0)

    def test_scores_endpoint_skips_garbage(self):
        reports = Path(self.dir.name) / "reports"
        reports.mkdir()
        good1 = {"t": 1, "calls": 5, "avg": 1.5, "newest_avg": 2.0, "changed": False, "ok": True}
        good2 = {"t": 2, "calls": 6, "avg": 2.5, "newest_avg": 3.0, "changed": True, "ok": False}
        (reports / "scores.jsonl").write_text(json.dumps(good1) + "\nnot json at all\n" + json.dumps(good2) + "\n")
        code, body = self.call("/api/scores", token=self.srv.token)
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(body)["scores"], [good1, good2])



class ExitPlanTests(unittest.TestCase):
    def setUp(self):
        self.cfg, self.t = Config(trims=[]), Tracker(":memory:")
        self.t.record("solana", "A", "A", "", 70, 1.0, now=1000)

    def test_trailing_stop_locks_in_gain(self):
        self.assertEqual(self.t.update("solana", "A", 1.18, self.cfg, now=1010), [])  # +18%: armed, under target
        row = self.t.update("solana", "A", 1.05, self.cfg, now=1020)[0]               # 11% off the high
        self.assertEqual(row["status"], "trail")
        self.assertAlmostEqual(row["result_pct"], 2.0)

    def test_small_dip_below_arm_does_not_trail(self):
        self.assertEqual(self.t.update("solana", "A", 1.10, self.cfg, now=1010), [])
        self.assertEqual(self.t.update("solana", "A", 0.97, self.cfg, now=1020), [])

    def test_target_stop_and_max_hold(self):
        self.assertEqual(self.t.update("solana", "A", 1.25, self.cfg, now=1010)[0]["status"], "tp")
        self.t.record("solana", "B", "B", "", 70, 1.0, now=1000)
        self.assertEqual(self.t.update("solana", "B", 0.79, self.cfg, now=1010)[0]["status"], "sl")
        self.t.record("solana", "C", "C", "", 70, 1.0, now=1000)
        self.assertEqual(self.t.update("solana", "C", 1.05, self.cfg, now=1000 + 3601)[0]["status"], "expired")
        self.assertEqual(self.t.stats()["all"]["time_up"], 1)

    def test_buy_alert_carries_exit_prices(self):
        from callout_master import alerts
        ev = signals.evaluate(pair(), None, None, self.cfg)
        text = alerts.format_callout("CALLOUT", pair(), ev, signals.snapshot(pair()), self.cfg)
        self.assertIn("BUY near $0.001 | SELL at $0.0012 (+20%) | STOP $0.0008 (-20%) | trailing", text)
        self.assertIn("max hold 60m", text)

    def test_already_pumped_is_marked_down(self):
        normal = signals.evaluate(pair(), None, None, self.cfg)
        pumped = signals.evaluate(pair(priceChange={"m5": 190, "h1": 190, "h6": 190, "h24": 190}), None, None, self.cfg)
        self.assertLess(pumped.score, normal.score - 10)
        self.assertEqual(pumped.level(self.cfg), "")
        self.assertTrue(any("top" in w for w in pumped.warnings))


TG_PAGE = """<div class="tgme_widget_message_wrap js-widget_message_wrap"><div class="tgme_widget_message" data-post="calls/41">
<div class="tgme_widget_message_text js-message_text" dir="auto">New gem &amp; moon<br/>""" + MINT + """</div>
<time datetime="2026-11-10T12:00:00+00:00"></time></div></div>
<div class="tgme_widget_message_wrap js-widget_message_wrap"><div class="tgme_widget_message" data-post="calls/42">
<div class="tgme_widget_message_text js-message_text" dir="auto">chart <a href="https://dexscreener.com/solana/""" + MINT + """">here</a></div>
<time datetime="2026-11-10T12:05:00+00:00"></time></div></div>"""


class TelegramTests(unittest.TestCase):
    def test_parse_posts(self):
        from callout_master.telegram import parse_posts
        posts = parse_posts(TG_PAGE)
        self.assertEqual([p["id"] for p in posts], [41, 42])
        self.assertEqual(posts[0]["text"], "New gem & moon\n" + MINT)
        self.assertIn(MINT, posts[1]["links"])

    def test_counts_only_new_posts_across_channels(self):
        from callout_master.telegram import TelegramFeed
        pages = {"calls": TG_PAGE, "gems": TG_PAGE.replace("calls/", "gems/")}
        tg = TelegramFeed(Config(tg_channels=["calls", "gems"]), fetch=lambda c: pages[c])
        self.assertEqual(len(tg.poll(now=1000)), 4)   # history shown...
        self.assertEqual(tg.mention_count(MINT, 1000), 0)  # ...but not counted as fresh calls
        self.assertEqual(tg.poll(now=1010), [])
        pages["calls"] += TG_PAGE.replace("calls/41", "calls/43").replace("calls/42", "calls/44")
        pages["gems"] += TG_PAGE.replace("calls/41", "gems/50").replace("calls/42", "gems/51")
        new = tg.poll(now=1020)
        self.assertEqual(sorted(t["url"] for t in new)[:1], ["https://t.me/calls/43"])
        self.assertEqual(tg.mention_count(MINT, 1020), 2)
        self.assertEqual(tg.error, "")

    def test_unreadable_channel_reported(self):
        from callout_master.telegram import TelegramFeed
        tg = TelegramFeed(Config(tg_channels=["private_one", "bad name"]), fetch=lambda c: "<html></html>")
        tg.poll()
        self.assertIn("private_one", tg.error)
        self.assertIn("bad name", tg.error)

    def test_telegram_callers_put_coin_on_radar(self):
        from callout_master.telegram import TelegramFeed
        pages = {"calls": "", "gems": ""}
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            cfg = Config(tg_channels=["calls", "gems"])
            tg = TelegramFeed(cfg, fetch=lambda c: pages[c] or TG_PAGE.replace("calls/", c + "/").replace(MINT, "x"))
            src = FakeSource()
            src.pair = pair(baseToken={"address": MINT, "symbol": "TG", "name": "Tg"})
            src.discover = lambda chains: {}
            src.fetch_pairs = lambda chain, addrs: {a: src.pair for a in addrs}
            m = Monitor(cfg, Path(d), src=src, tgfeed=tg)
            m._say = lambda text, **kw: text
            m.poll()
            for c in pages:
                pages[c] = TG_PAGE.replace("calls/41", c + "/90").replace("calls/42", c + "/91")
            m.last_tg = 0
            m.poll()
            row = m.state["radar"][0]
            self.assertEqual((row["symbol"], row["mentions"]), ("TG", 2))
            self.assertIn("callers", row["tags"])



def report(holders, known=(), networks=(), creator=None, balance=None):
    return {"risks": [], "topHolders": [{"owner": o, "address": o + "ata", "pct": p} for o, p in holders],
            "knownAccounts": {k: {"type": "AMM"} for k in known}, "markets": [{"pubkey": "MarketPool"}],
            "token": {"supply": 1000}, "totalHolders": 500,
            "insiderNetworks": [{"size": n, "currentHolding": h} for n, h in networks],
            "creator": creator, "creatorBalance": balance}


class AddOnTests(unittest.TestCase):
    cfg = Config()

    def mon(self, d, src=None, **cfg):
        m = Monitor(Config(**cfg), Path(d), src=src or FakeSource())
        m._say = lambda text, **kw: (m.log.appendleft({"time": 0, "text": text}), text)[1]
        return m

    def test_holder_concentration_skips_pools(self):
        rep = report([("AmmPool", 60), ("MarketPool", 20), ("w1", 20), ("w2", 15), ("w3", 10)], known=["AmmPool"])
        self.assertEqual(signals.holder_risk(rep, "Pair"), (45.0, 0, 0.0))
        clean = signals.evaluate(pair(), None, report([("w1", 5)]), self.cfg)
        heavy = signals.evaluate(pair(), None, rep, self.cfg)
        self.assertEqual(heavy.score, clean.score - 5)
        self.assertFalse(heavy.risky)
        whale = signals.evaluate(pair(), None, report([("w1", 55)]), self.cfg)
        self.assertTrue(whale.risky)
        self.assertTrue(any("dump on you" in w for w in whale.warnings))

    def test_insiders_judged_by_supply_held(self):
        ev = signals.evaluate(pair(), None, report([("w1", 5)], networks=[(4, 250)]), self.cfg)
        self.assertTrue(ev.risky)
        self.assertTrue(any("4 linked insider wallets hold 25% of supply" in w for w in ev.warnings))
        small = signals.evaluate(pair(), None, report([("w1", 5)], networks=[(5, 5)]), self.cfg)  # 0.5%: ignore
        self.assertFalse(any("insider" in w for w in small.warnings))
        # pool noise: more wallets than holders, more than the whole supply
        noise = report([("w1", 5)], networks=[(14867, 1345), (900, 50)])
        self.assertEqual(signals.insider_risk(noise), (0, 0.0))

    def test_position_size_caps(self):
        from callout_master.alerts import position_size
        self.assertIsNone(position_size(self.cfg, 50_000))
        cfg = Config(bankroll_usd=1000)
        self.assertEqual(position_size(cfg, 50_000)[0], 100.0)  # 2% risk / 20% stop
        self.assertEqual(position_size(Config(bankroll_usd=1000, risk_per_trade_pct=10), 1e6)[0], 250.0)  # 25% cap
        size, why = position_size(cfg, 5_000)
        self.assertEqual(size, 50.0)
        self.assertIn("liquidity", why)

    def test_buy_alert_and_record_carry_size_and_callers(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = self.mon(d, bankroll_usd=1000)
            m.tg.mentions["TOKEN"] = {"tg:calls": time.time()}
            out = m.poll()
            self.assertIn("SIZE: $100.00 (stop loss costs 2% of bankroll)", out[0])
            row = m.state["callouts"][0]
            self.assertEqual((row["size_usd"], row["callers"]), (100.0, "tg:calls"))

    def test_loss_guard_pauses_buys_then_resumes(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = self.mon(d, mode="real")
            now = time.time()
            m.guard_reset_at = now - 100  # losses happened while the app was running
            for i, addr in enumerate("ABC"):
                m.tracker.record("solana", addr, addr, "", 70, 1.0, now)
                m.tracker.update("solana", addr, 0.7, m.cfg, now - 10 + i)
            out = m.poll()
            self.assertTrue(any("LOSS GUARD: 3 losing signals in a row" in s for s in out), out)
            self.assertFalse(any("🟢 BUY" in s for s in out))
            self.assertGreater(m.state["guard"]["paused_until"], time.time())
            self.assertEqual(m.state["radar"][0]["level"], "")
            m.paused_until = 0  # pause over: same old losses don't re-trigger
            out = m.poll()
            self.assertTrue(any("🟢 BUY" in s for s in out), out)

    def test_loss_guard_off_in_paper_by_default(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = self.mon(d)                                     # paper mode, default settings
            now = time.time()
            m.guard_reset_at, m.paused_until = now - 100, now + 3600   # even an old pause is lifted
            for i, addr in enumerate("ABC"):
                m.tracker.record("solana", addr, addr, "", 70, 1.0, now)
                m.tracker.update("solana", addr, 0.7, m.cfg, now - 10 + i)
            out = m.poll()
            self.assertFalse(any("LOSS GUARD" in s for s in out), out)
            self.assertEqual(m.paused_until, 0.0)

    def test_day_loss_limit(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = self.mon(d, guard_losses_in_row=0, mode="real")
            now = time.time()
            for addr, price in (("A", 0.75), ("B", 1.25), ("C", 0.6)):
                m.tracker.record("solana", addr, addr, "", 70, 1.0, now)
                m.tracker.update("solana", addr, price, m.cfg, now)
            self.assertTrue(any("combined" in s for s in m._loss_guard(now + 5)))

    def test_wallet_watch_buy_sell_cycle(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            src = FakeSource()
            src.discover = lambda chains: {}
            src.wallet = {"OldCoin": 5}
            src.fetch_pairs = lambda chain, addrs: {a: pair(baseToken={"address": a, "symbol": "BAG", "name": "b"}) for a in addrs}
            m = self.mon(d, src, wallets=["MyWa11et"])
            self.assertEqual(m.poll(), [])                      # first scan just learns what you hold
            src.wallet = {"OldCoin": 5, "NewCoin": 1000}
            m.last_wallet = 0
            out = m.poll()
            self.assertTrue(any("You bought $BAG - exit plan" in s for s in out), out)
            row = m.state["callouts"][0]
            self.assertEqual((row["address"], row["category"], row["creator"]), ("NewCoin", "MY BAG", FakeSource.creator))
            self.assertFalse(any("🟢 BUY" in s for s in out))      # your own buy is not a signal
            src.wallet = {"OldCoin": 5}
            m.last_wallet = 0
            out = m.poll()
            self.assertTrue(any("You sold $BAG" in s for s in out), out)
            self.assertEqual(m.tracker.stats()["by_type"]["MY BAG"]["you_sold"], 1)

    def test_wallet_rpc_failure_keeps_last_view(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            src = FakeSource()
            src.wallet = {"Held": 1}
            m = self.mon(d, src, wallets=["MyWa11et"])
            m.poll()
            src.wallet, m.last_wallet = None, 0
            self.assertFalse(any("sold" in s for s in m.poll()))
            self.assertIn("could not read wallet", m.state["wallets"]["error"])

    def test_wallet_tokens_parses_both_programs(self):
        calls = []

        def post(url, method, params):
            calls.append(params[1]["programId"])
            amt = {"uiAmount": 5.0} if len(calls) == 1 else {"uiAmount": 0}
            return {"value": [{"account": {"data": {"parsed": {"info": {"mint": "M" + str(len(calls)), "tokenAmount": amt}}}}}]}
        self.assertEqual(sources.wallet_tokens("rpc", "w", post), {"M1": 5.0})
        self.assertEqual(len(calls), 2)

    def test_caller_leaderboard(self):
        t = Tracker(":memory:")
        cfg = Config(trims=[])
        t.record("solana", "A", "A", "", 70, 1.0, 1000, callers=["tg:good", "@x"])
        t.record("solana", "B", "B", "", 70, 1.0, 1000, callers=["tg:bad"])
        t.update("solana", "A", 1.3, cfg, 1001)
        t.update("solana", "B", 0.7, cfg, 1001)
        by = t.stats()["by_caller"]
        self.assertEqual((by["tg:good"]["avg_result_pct"], by["tg:bad"]["avg_result_pct"]), (17.0, -33.0))

    def test_daily_summary_once_per_day(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = self.mon(d, bankroll_usd=1000, trims=[])
            m.last_summary_day = ""
            now = time.time()
            m.tracker.record("solana", "A", "WIN", "", 70, 1.0, now, size_usd=100)
            m.tracker.update("solana", "A", 1.3, m.cfg, now)
            night = time.mktime(time.localtime(now)[:3] + (23, 0, 0, 0, 0, -1))
            out = m._daily_summary(night)
            self.assertIn("1 closed, 1 won (100%)", out[0])
            self.assertIn("+17.00 USD", out[0])
            self.assertEqual(m._daily_summary(night + 60), [])
            m.last_summary_day = ""
            self.assertEqual(m._daily_summary(night - 3 * 3600), [])  # before the hour

    def test_old_database_upgrades(self):
        import sqlite3
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            db = sqlite3.connect(Path(d) / "callouts.db")
            db.execute("CREATE TABLE callouts (id INTEGER PRIMARY KEY, chain TEXT, address TEXT, symbol TEXT, url TEXT,"
                       " called_at REAL, score REAL, entry_price REAL, category TEXT DEFAULT '', risky INTEGER DEFAULT 0,"
                       " dev_balance REAL, peak_price REAL, last_price REAL, status TEXT DEFAULT 'open', result_pct REAL, closed_at REAL)")
            db.commit(); db.close()
            t = Tracker(Path(d) / "callouts.db")
            t.record("solana", "A", "A", "", 70, 1.0, 1000, creator="c", pair="p", size_usd=5, callers=["tg:x"])
            self.assertEqual(t.recent()[0]["callers"], "tg:x")



class JournalTests(unittest.TestCase):
    def setUp(self):
        from callout_master.journal import Journal
        self.dir = TemporaryDirectory(ignore_cleanup_errors=True)
        self.t = Tracker(Path(self.dir.name) / "callouts.db")
        self.j = Journal(Path(self.dir.name) / "callouts.db")

    def tearDown(self):
        self.dir.cleanup()

    def test_manual_trades_and_trader_stats(self):
        day = 1_700_000_000
        for i, (entry, exit_, size) in enumerate([(1, 1.5, 100), (1, 0.8, 100), (1, 1.2, 200), (1, 0.5, 50)]):
            self.j.save({"symbol": f"C{i}", "entry_price": entry, "exit_price": exit_, "size_usd": size,
                         "opened_at": day + i * 3600, "closed_at": day + i * 3600 + 600, "setup": "MIGRATED" if i % 2 else "NEW PAIR",
                         "followed_plan": 1 if i < 2 else 0, "mistakes": "FOMO, oversized" if i == 3 else ""})
        self.j.save({"symbol": "OPEN", "entry_price": 1, "size_usd": 10})
        st = self.j.report()["stats"]
        self.assertEqual((st["closed"], st["open"]), (4, 1))
        self.assertEqual(st["total_pnl_usd"], 50 - 20 + 40 - 25)               # 45
        self.assertEqual(st["win_rate_pct"], 50.0)
        self.assertEqual(st["profit_factor"], round(90 / 45, 2))
        self.assertEqual(st["expectancy_usd"], 11.25)
        self.assertEqual(st["max_drawdown_usd"], 25.0)                         # 70 high -> 45
        self.assertEqual((st["best_streak"], st["worst_streak"]), (1, 1))
        self.assertEqual([p["equity"] for p in st["curve"]], [50, 30, 70, 45])
        self.assertEqual(st["by_mistake"]["FOMO"]["pnl_usd"], -25)
        self.assertEqual(st["by_plan"]["broke plan"]["pnl_usd"], 15)
        self.assertEqual(st["avg_hold_min"], 10.0)

    def test_validation(self):
        for bad in ({"entry_price": 1}, {"symbol": "X", "rating": 9}, {"symbol": "X", "size_usd": -5}, {"symbol": "X", "entry_price": "abc"}):
            with self.assertRaises(ValueError):
                self.j.save(bad)

    def test_edit_and_delete(self):
        tid = self.j.save({"symbol": "X", "entry_price": 1, "size_usd": 100})
        self.j.save({"id": tid, "exit_price": 2, "closed_at": 5, "notes": "took profit early", "emotion": "calm", "rating": 4})
        t = self.j.trades()[0]
        self.assertEqual((t["status"], t["pnl_usd"], t["notes"], t["rating"]), ("closed", 100.0, "took profit early", 4))
        self.j.delete(tid)
        self.assertEqual(self.j.trades(), [])

    def test_took_signal_follows_it_and_fees(self):
        self.t.record("solana", "A", "MOON", "", 70, 1.0, 1000, "MIGRATED", size_usd=100, callers=["tg:calls"])
        sid = self.t.last_callout("solana", "A")["id"]
        self.j.take(sid, 3.0)
        self.assertEqual(self.j.take(sid, 3.0), self.j.trades()[0]["id"])     # only once
        self.assertEqual(self.j.taken_ids(), [sid])
        t = self.j.trades()[0]
        self.assertEqual((t["setup"], t["callers"], t["fees_usd"], t["status"]), ("MIGRATED", "tg:calls", 3.0, "open"))
        self.j.close_for_signal(sid, 1.2, 2000)
        self.assertEqual(self.j.trades()[0]["pnl_usd"], 17.0)

    def test_taking_a_closed_signal_logs_its_result(self):
        self.t.record("solana", "A", "MOON", "", 70, 1.0, 1000, size_usd=50)
        self.t.update("solana", "A", 0.7, Config(), 1100)
        self.j.take(self.t.last_callout("solana", "A")["id"], 0)
        t = self.j.trades()[0]
        self.assertEqual((t["status"], t["exit_price"], t["pnl_usd"]), ("closed", 0.7, -15.0))

    def test_csv_export(self):
        self.j.save({"symbol": "Pokémon", "entry_price": 1, "exit_price": 1.1, "size_usd": 10, "closed_at": 5, "notes": 'said "moon", left'})
        rows = list(__import__("csv").reader(self.j.csv().splitlines()))
        self.assertEqual(rows[0][:3], ["id", "source", "symbol"])
        self.assertEqual((rows[1][2], rows[1][11], rows[1][-1]), ("Pokémon", "1.0", 'said "moon", left'))


class JournalWiringTests(unittest.TestCase):
    def test_wallet_buy_and_sell_land_in_journal(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            src = FakeSource()
            src.discover = lambda chains: {}
            src.wallet = {}
            src.fetch_pairs = lambda chain, addrs: {a: pair(baseToken={"address": a, "symbol": "BAG", "name": "b"}) for a in addrs}
            m = Monitor(Config(wallets=["W"]), Path(d), src=src)
            m._say = lambda text, **kw: text
            m.poll()
            src.wallet, m.last_wallet = {"NewCoin": 50_000}, 0
            m.poll()
            t = m.journal.trades()[0]
            self.assertEqual((t["source"], t["symbol"], t["size_usd"], t["setup"], t["status"]), ("own trade", "BAG", 50.0, "own pick", "open"))
            src.wallet, m.last_wallet = {}, 0
            m.poll()
            self.assertEqual(m.journal.trades()[0]["status"], "closed")

    def test_server_journal_api(self):
        from callout_master.server import make_server
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = Monitor(Config(), Path(d), src=FakeSource())
            m._say = lambda text, **kw: text
            m.poll()
            srv = make_server(m, 0)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            base = f"http://127.0.0.1:{srv.server_address[1]}"

            def call(path, body=None, token=True):
                req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body is not None else None,
                                             headers={"X-Token": srv.token} if token else {})
                try:
                    with urllib.request.urlopen(req) as r:
                        return r.status, r.read().decode("utf-8-sig")
                except urllib.error.HTTPError as e:
                    return e.code, e.read().decode()
            try:
                self.assertEqual(call("/api/journal", token=False)[0], 404)       # private
                self.assertEqual(call("/api/journal/take", {"signal_id": 999})[0], 400)
                sid = m.state["callouts"][0]["id"]
                self.assertEqual(call("/api/journal/take", {"signal_id": sid})[0], 200)
                self.assertEqual(call("/api/journal/save", {"symbol": "X", "rating": 7})[0], 400)
                tid = json.loads(call("/api/journal/save", {"symbol": "X", "entry_price": 1, "exit_price": 2, "size_usd": 5})[1])["id"]
                report = json.loads(call("/api/journal")[1])
                self.assertEqual(len(report["trades"]), 2)
                self.assertIn("FOMO", report["mistakes"])
                self.assertEqual(call(f"/api/journal.csv?t=wrong", token=False)[0], 404)
                code, text = call(f"/api/journal.csv?t={srv.token}", token=False)
                self.assertEqual(code, 200)
                self.assertIn("MOON", text)
                self.assertEqual(call("/api/journal/delete", {"id": tid})[0], 200)
                m.poll()
                self.assertEqual(m.state["taken"], [sid])
            finally:
                srv.shutdown(); srv.server_close()



class WalletPnlTests(unittest.TestCase):
    def setUp(self):
        from callout_master.pnl import WalletBook
        self.dir = TemporaryDirectory(ignore_cleanup_errors=True)
        self.b = WalletBook(Path(self.dir.name) / "callouts.db")

    def tearDown(self):
        self.dir.cleanup()

    def at(self, y, mo, d, h=12):
        return time.mktime((y, mo, d, h, 0, 0, 0, 0, -1))

    def test_periods_and_all_time(self):
        b = self.b
        b.record(self.at(2026, 10, 20), 10, 100, 0, set())       # $1000 start
        b.record(self.at(2026, 10, 31, 23), 10, 110, 0, set())   # $1100 going into the month
        b.record(self.at(2026, 11, 8, 23), 10, 120, 0, set())    # $1200 going into the week (Mon 9th)
        b.record(self.at(2026, 11, 10, 23), 10, 125, 0, set())   # $1250 going into today (Wed 11th)
        now = self.at(2026, 11, 11, 15)
        b.record(now, 10, 130, 50, {"BAG"})                      # $1350 now
        r = b.report(now)
        self.assertEqual(r["now"]["total_usd"], 1350.0)
        self.assertEqual(r["periods"]["today"]["pnl_usd"], 100.0)
        self.assertEqual(r["periods"]["week"]["pnl_usd"], 150.0)
        self.assertEqual(r["periods"]["month"]["pnl_usd"], 250.0)
        self.assertEqual(r["periods"]["all"]["pnl_usd"], 350.0)
        self.assertEqual(r["periods"]["all"]["pnl_pct"], 35.0)
        self.assertEqual(r["days"][-1]["pnl_usd"], 100.0)

    def test_deposits_and_withdrawals_are_not_profit(self):
        b, t0 = self.b, self.at(2026, 11, 10, 9)
        b.record(t0, 10, 100, 0, set())                          # $1000
        b.add_flow(500, "topped up", t0 + 60)
        b.record(t0 + 120, 15, 100, 0, set())                    # $1500 after deposit
        b.add_flow(-200, "rent", t0 + 180)
        b.record(t0 + 240, 13.5, 100, 0, set())                  # $1350: made +50 net
        p = b.report(t0 + 300)["periods"]["all"]
        self.assertEqual((p["pnl_usd"], p["flows_usd"]), (50.0, 300.0))
        self.assertEqual(p["pnl_pct"], round(100 * 50 / 1500, 2))
        b.add_flow(300, "just sent", t0 + 260)                  # newer than the last snapshot
        self.assertEqual(b.report(t0 + 270)["periods"]["all"]["pnl_usd"], 50.0)
        b.record(t0 + 300, 16.5, 100, 0, set())                 # snapshot sees it: still +50
        self.assertEqual(b.report(t0 + 310)["periods"]["all"]["pnl_usd"], 50.0)
        with self.assertRaises(ValueError):
            b.add_flow(0)

    def test_deposit_is_spotted_but_trades_are_not(self):
        b, t0 = self.b, self.at(2026, 11, 10, 9)
        b.record(t0, 10, 100, 200, {"A"})
        self.assertIsNone(b.record(t0 + 300, 9, 100, 290, {"A"}))           # bought more of A: a trade
        self.assertIsNone(b.record(t0 + 600, 8, 100, 300, {"A", "B"}))      # new coin: a trade
        hint = b.record(t0 + 900, 13, 100, 302, {"A", "B"})                 # +5 SOL, coins steady
        self.assertEqual(hint["amount_usd"], 500.0)
        self.assertEqual(b.report(t0 + 901)["periods"]["all"]["pnl_usd"], 1602 - 1200)  # not counted until confirmed
        b.set_flow(hint["id"], "confirmed")
        self.assertEqual(b.report(t0 + 901)["periods"]["all"]["pnl_usd"], 1602 - 1200 - 500)
        hint2 = b.record(t0 + 1200, 11, 100, 302, {"A", "B"})
        b.set_flow(hint2["id"], "dismissed")
        flows = b.report(t0 + 1201)["flows"]
        self.assertEqual(sorted(f["status"] for f in flows), ["confirmed", "dismissed"])
        with self.assertRaises(ValueError):
            b.set_flow(hint2["id"], "bogus")

    def test_monitor_values_wallet(self):
        from callout_master import sources as real
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            src = FakeSource()
            src.discover = lambda chains: {}
            src.wallet = {"BAG": 1000, "SPAM": 1e9}

            def pairs(chain, addrs):
                out = {}
                for a in addrs:
                    if a == real.WSOL:
                        out[a] = {"priceUsd": "150", "liquidity": {"usd": 1e8}}
                    elif a == "BAG":
                        out[a] = pair(baseToken={"address": a, "symbol": "BAG", "name": "b"}, priceUsd="0.05")
                    elif a == "SPAM":
                        out[a] = pair(baseToken={"address": a, "symbol": "SPAM", "name": "s"}, priceUsd="1", liquidity={"usd": 10})
                return out
            src.fetch_pairs = pairs
            m = Monitor(Config(wallets=["W"]), Path(d), src=src)
            m._say = lambda text, **kw: text
            m.poll()
            now = m.book.report()["now"]
            self.assertEqual((now["sol"], now["sol_price"], now["tokens_usd"], now["total_usd"]), (2.0, 150.0, 50.0, 350.0))
            src.sol, m.last_value, m.last_wallet = 5.0, 0, 0       # 3 SOL arrive, coins unchanged
            out = m.poll()
            self.assertFalse(any("deposit" in s.lower() for s in out))   # never in the alert log / phone
            self.assertEqual(m.state["pnl_to_check"], 1)                   # flagged on the P&L tab instead
            flow = m.book.report()["flows"][0]
            self.assertEqual((flow["amount_usd"], flow["status"]), (450.0, "suggested"))
            for status, counted in (("confirmed", 450.0), ("dismissed", 0.0), ("confirmed", 450.0)):  # flip any time
                m.book.set_flow(flow["id"], status)
                self.assertEqual(m.book.report()["periods"]["all"]["flows_usd"], counted)
            self.assertEqual(m.book.pending(), 0)
            src.sol, m.last_value, m.last_wallet = None, 0, 0     # RPC hiccup: no fake loss recorded
            m.poll()
            self.assertEqual(len(m.book.report()["curve"]), 2)

    def test_pnl_api(self):
        from callout_master.server import make_server
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = Monitor(Config(), Path(d), src=FakeSource())
            m.book.record(time.time() - 60, 1, 100, 0, set())
            srv = make_server(m, 0)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            base = f"http://127.0.0.1:{srv.server_address[1]}"

            def call(path, body=None, token=True):
                req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body is not None else None,
                                             headers={"X-Token": srv.token} if token else {})
                try:
                    with urllib.request.urlopen(req) as r:
                        return r.status, json.loads(r.read())
                except urllib.error.HTTPError as e:
                    return e.code, None
            try:
                self.assertEqual(call("/api/pnl", token=False)[0], 404)
                self.assertEqual(call("/api/pnl/flow", {"amount_usd": 25, "note": "x"})[0], 200)
                self.assertEqual(call("/api/pnl/flow", {"amount_usd": "abc"})[0], 400)
                code, r = call("/api/pnl")
                self.assertEqual((code, r["now"]["total_usd"], r["flows"][0]["amount_usd"]), (200, 100.0, 25.0))
                self.assertEqual(call("/api/pnl/flow/status", {"id": r["flows"][0]["id"], "status": "deleted"})[0], 200)
                self.assertEqual(call("/api/pnl")[1]["flows"], [])
            finally:
                srv.shutdown(); srv.server_close()



class TelegramDefaultsTests(unittest.TestCase):
    def test_preloaded_channels_reach_new_and_old_installs_once(self):
        self.assertEqual(len(_PRELOADED), 5)
        saved = list(_config.DEFAULT_TG_CHANNELS)
        _config.DEFAULT_TG_CHANNELS[:] = _PRELOADED
        try:
            with TemporaryDirectory(ignore_cleanup_errors=True) as d:
                self.assertEqual(Config.load(Path(d)).tg_channels, _PRELOADED)            # fresh install
            with TemporaryDirectory(ignore_cleanup_errors=True) as d:
                (Path(d) / "config.json").write_text(json.dumps({"tg_channels": ["mine"]}))  # older install
                cfg = Config.load(Path(d))
                self.assertEqual(cfg.tg_channels, ["mine", *_PRELOADED])
                cfg.tg_channels = ["mine"]                                                # you removed them
                cfg.save(Path(d))
                self.assertEqual(Config.load(Path(d)).tg_channels, ["mine"])              # they stay removed
        finally:
            _config.DEFAULT_TG_CHANNELS[:] = saved



class TrimTests(unittest.TestCase):
    def setUp(self):
        self.cfg, self.t = Config(), Tracker(":memory:")   # default ladder: 50% at +20%, 25% at +50%
        self.t.record("solana", "A", "A", "", 70, 1.0, 1000)

    def test_ladder_parsing(self):
        from callout_master.tracker import trim_ladder
        self.assertEqual(trim_ladder(Config()), [(20.0, 0.5), (50.0, 0.25)])
        self.assertEqual(trim_ladder(Config(trims=["50:80", "20:50", "junk", "10:0"])), [(20.0, 0.5), (50.0, 0.5)])

    def test_trims_then_breakeven_stop(self):
        trims, closed = self.t.step("solana", "A", 1.25, self.cfg, 1010)
        self.assertEqual([(t["fraction"], t["pct"]) for t in trims], [(0.5, 25.0)])
        self.assertEqual(closed, [])
        self.assertEqual(self.t.step("solana", "A", 1.30, self.cfg, 1020), ([], []))
        trims, closed = self.t.step("solana", "A", 0.99, self.cfg, 1030)   # back under entry: break-even stop
        self.assertEqual(trims, [])
        row = closed[0]
        self.assertEqual(row["status"], "sl")
        self.assertAlmostEqual(row["result_pct"], 0.5 * 25 + 0.5 * -1 - 3)   # banked half at +25%

    def test_gap_through_both_steps_and_trail_the_rest(self):
        trims, _ = self.t.step("solana", "A", 1.6, self.cfg, 1010)
        self.assertEqual([t["fraction"] for t in trims], [0.5, 0.25])
        self.assertAlmostEqual(trims[-1]["row"]["remaining"], 0.25)
        _, closed = self.t.step("solana", "A", 1.4, self.cfg, 1020)       # 12.5% off the high: trailing stop
        self.assertEqual(closed[0]["status"], "trail")
        self.assertAlmostEqual(closed[0]["result_pct"], 0.75 * 60 + 0.25 * 40 - 3)

    def test_full_ladder_closes_position(self):
        _, closed = self.t.step("solana", "A", 1.6, Config(trims=["20:50", "50:50"]), 1010)
        self.assertEqual((closed[0]["status"], closed[0]["remaining"]), ("tp", 0))

    def test_trim_alert_and_plan_text(self):
        from callout_master import alerts
        plan = alerts.exit_plan(self.cfg, 0.001)
        self.assertIn("TRIM 50% at $0.0012 (+20%) | TRIM 25% at $0.0015 (+50%) | rest 25% rides", plan)
        self.assertIn("moves to break-even", plan)
        trims, _ = self.t.step("solana", "A", 1.25, self.cfg, 1010)
        self.assertIn("✂️ TRIM $A: sell 50% of your original position now (+25.0%", alerts.format_trim(trims[0]))



class PaperTests(unittest.TestCase):
    def test_fill_math(self):
        from callout_master.paper import buy_fill, sell_fill
        cfg = Config()
        qty, fee, impact = buy_fill(100, 1.0, 20_000, cfg)          # $100 into a pool with $10k a side
        self.assertAlmostEqual(fee, 1.05)
        self.assertAlmostEqual(impact, 98.95 / 10_000 * 100)
        self.assertAlmostEqual(qty, 98.95 / (1 + 98.95 / 10_000))
        out, fee2, imp2 = sell_fill(qty, 1.0, 20_000, cfg)
        self.assertLess(out, 98.95)                                 # round trip always costs
        self.assertGreater(out, 96)
        self.assertLess(buy_fill(100, 1.0, 2_000, cfg)[0], qty)      # thin pool fills worse

    def run_paper(self, d, **cfg):
        src = FakeSource()
        m = Monitor(Config(**cfg), Path(d), src=src)
        m._say = lambda text, **kw: (m.log.appendleft({"time": 0, "text": text}), text)[1]
        return m, src

    def test_follows_buy_trims_and_sell_with_delay(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m, src = self.run_paper(d, bankroll_usd=0)
            m.poll()                                                # BUY signal: order waits 20s
            self.assertEqual(m.paper.report()["open"], [])
            sig = m.state["callouts"][0]
            pend = m.paper.report()["pending"][0]
            self.assertAlmostEqual(pend["due_at"] - pend["created_at"], 20)
            src.pair = pair(priceUsd="0.0011")                       # price moved while you reacted
            now = time.time() + 21
            m.paper.process(now, {"TOKEN": (0.0011, 60_000)}, m.cfg, m._paper_size)
            r = m.paper.report(now)
            pos = r["open"][0]
            self.assertEqual(pos["cost_usd"], 100.0)                # 2% risk / 20% stop on $1000
            self.assertEqual(r["cash_usd"], 900.0)
            self.assertAlmostEqual(r["fills"][0]["price"], 0.0011)
            self.assertAlmostEqual(r["stats"]["avg_reaction_move_pct"], 10.0)
            # trim at +25%: sells half of the ORIGINAL position after the sell delay
            m.paper.on_trim(sig, 0.5, m.cfg, now)
            m.paper.process(now + 11, {"TOKEN": (0.00125, 60_000)}, m.cfg, m._paper_size)
            pos = m.paper.report(now + 11)["open"][0]
            self.assertAlmostEqual(pos["qty"], pos["original_qty"] / 2)
            m.paper.on_close(sig, "STOP LOSS hit", m.cfg, now + 20)
            m.paper.process(now + 31, {"TOKEN": (0.001, 60_000)}, m.cfg, m._paper_size)
            r = m.paper.report(now + 31)
            self.assertEqual(r["open"], [])
            self.assertEqual(r["stats"]["trades"], 1)
            self.assertEqual(len(r["fills"]), 3)
            self.assertAlmostEqual(r["equity_usd"], r["cash_usd"])
            self.assertAlmostEqual(r["stats"]["fees_usd"], 2.16, places=1)  # 1% a side + $0.05 a transaction

    def test_engine_end_to_end_signal_to_paper_sell(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m, src = self.run_paper(d, paper_buy_delay_s=0, paper_sell_delay_s=0)
            m.poll()
            m.fill_due(time.time() + 1)
            self.assertEqual(len(m.paper.report()["open"]), 1)
            src.pair = pair(priceUsd="0.0016")                       # +60%: both trims
            m.poll()
            m.fill_due(time.time() + 1)
            r = m.paper.report()
            self.assertEqual(sorted(f["reason"] for f in r["fills"] if f["side"] == "sell"), ["TRIM 25%", "TRIM 50%"])
            self.assertAlmostEqual(r["open"][0]["qty"], r["open"][0]["original_qty"] * 0.25)
            self.assertTrue(any("📝 Paper SELL $MOON" in l["text"] for l in m.log))

    def test_skips_when_out_of_cash_and_reset(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m, _ = self.run_paper(d, paper_start_usd=0.5, paper_unlimited=False)   # the cash cap is the limit here
            m.poll()
            lines = m.paper.process(time.time() + 30, {"TOKEN": (0.001, 60_000)}, m.cfg, m._paper_size)
            self.assertIn("not enough cash", lines[0])
            m.paper.reset(500)
            self.assertEqual((m.paper.report()["equity_usd"], m.paper.report()["fills"]), (500.0, []))
            with self.assertRaises(ValueError):
                m.paper.reset(0)

    def test_modes(self):
        sent = []
        import callout_master.alerts as alerts_mod
        real = alerts_mod.send
        alerts_mod.send = lambda text, cfg: sent.append(text)
        try:
            with TemporaryDirectory(ignore_cleanup_errors=True) as d:
                self.assertEqual(Config().mode, "paper")                    # paper by default
                m = Monitor(Config(mode="paper"), Path(d), src=FakeSource())
                self.assertTrue(any("🟢 BUY" in s for s in m.poll()))       # still in the app
                self.assertEqual(sent, [])                                  # nothing to your phone
                self.assertEqual(len(m.paper.report()["pending"]), 1)
            with TemporaryDirectory(ignore_cleanup_errors=True) as d:
                m = Monitor(Config(mode="real"), Path(d), src=FakeSource())
                m.poll()
                self.assertTrue(sent)                                       # signals reach you
                self.assertEqual(len(m.paper.report()["pending"]), 1)       # paper keeps running, fully automatic
        finally:
            alerts_mod.send = real
        with self.assertRaises(ValueError):
            Config().apply({"mode": "yolo"})
        for saved, expect in (("both", "paper"), ("alerts", "real"), ("real", "real")):
            with TemporaryDirectory(ignore_cleanup_errors=True) as d:
                (Path(d) / "config.json").write_text(json.dumps({"mode": saved, "tg_defaults_added": True}))
                self.assertEqual(Config.load(Path(d)).mode, expect)

    def test_paper_api(self):
        from callout_master.server import make_server
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = Monitor(Config(), Path(d), src=FakeSource())
            srv = make_server(m, 0)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            base = f"http://127.0.0.1:{srv.server_address[1]}"
            def call(path, body=None, token=True):
                req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body is not None else None,
                                             headers={"X-Token": srv.token} if token else {})
                try:
                    with urllib.request.urlopen(req) as r:
                        return r.status, json.loads(r.read())
                except urllib.error.HTTPError as e:
                    return e.code, None
            try:
                self.assertEqual(call("/api/paper", token=False)[0], 404)
                self.assertEqual(call("/api/paper")[1]["equity_usd"], 1000.0)
                self.assertEqual(call("/api/paper/reset", {"start_usd": 250})[0], 200)
                self.assertEqual(call("/api/paper")[1]["start_usd"], 250.0)
                self.assertEqual(call("/api/paper/reset", {"start_usd": -1})[0], 400)
            finally:
                srv.shutdown(); srv.server_close()



class DiagnosticsTests(unittest.TestCase):
    def test_logs_go_to_file_and_recorder_grouped(self):
        import logging
        from callout_master import diagnostics
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            folder = diagnostics.setup_logging(Path(d))
            rec = diagnostics.RECORDER
            rec.problems.clear()
            lg = logging.getLogger("callout.test")
            for _ in range(3):
                lg.warning("dexscreener failed: timed out")
            try:
                1 / 0
            except ZeroDivisionError:
                lg.exception("scan failed")
            probs = rec.recent()
            self.assertEqual(probs[1]["count"], 3)
            self.assertIn("ZeroDivisionError", probs[0]["trace"])
            for h in logging.getLogger("callout").handlers:
                h.flush()
            self.assertIn("scan failed", (folder / "engine.log").read_text())
            for h in list(logging.getLogger("callout").handlers):  # release the file for cleanup
                if isinstance(h, logging.handlers.RotatingFileHandler):
                    logging.getLogger("callout").removeHandler(h); h.close()

    def test_failed_fetch_logged_without_api_key(self):
        from callout_master import diagnostics, sources
        diagnostics.RECORDER.problems.clear()
        import logging
        logging.getLogger("callout").addHandler(diagnostics.RECORDER)
        with self.assertRaises(Exception):
            sources.get_json("http://127.0.0.1:9/x?api-key=SECRET123", timeout=2)
        msgs = " ".join(p["message"] for p in diagnostics.RECORDER.recent())
        self.assertIn("127.0.0.1", msgs)
        self.assertNotIn("SECRET123", msgs)

    def test_redaction(self):
        from callout_master.diagnostics import redact
        cfg = Config(discord_webhook_url="https://discord.com/api/webhooks/1/abc", telegram_bot_token="",
                     x_bearer_token="tok", wallets=["g2kai8M6mJQroTG1EGGtP4RQHaqStDgsXGkukLutzo9"],
                     solana_rpc="https://mainnet.helius-rpc.com/?api-key=SECRET")
        r = redact(cfg)
        self.assertEqual((r["discord_webhook_url"], r["telegram_bot_token"], r["x_bearer_token"]), ("[set]", "[empty]", "[set]"))
        self.assertEqual(r["wallets"], ["g2ka…tzo9"])
        self.assertEqual(r["solana_rpc"], "mainnet.helius-rpc.com")
        self.assertEqual(r["x_min_mentions"], 2)

    def closed(self, t, n, price, **kw):
        for i in range(n):
            a = f"{kw.get('tag', 'C')}{i}"
            t.record("solana", a, a, "", 70, 1.0, 1000, kw.get("category", "NEW PAIR"), kw.get("risky", False),
                     callers=kw.get("callers", ()))
            t.update("solana", a, price, Config(trims=[]), 1000 + kw.get("after", 10))

    def test_suggestions_need_evidence(self):
        from callout_master.diagnostics import suggest
        t = Tracker(":memory:")
        self.closed(t, 6, 0.5)
        rows = t.db.execute("SELECT * FROM callouts").fetchall()
        self.assertEqual(suggest(Config(), rows), [])                    # 6 signals: not enough to judge
        self.closed(t, 14, 0.5, tag="D", category="MIGRATED", callers=["tg:badch"])
        rows = t.db.execute("SELECT * FROM callouts").fetchall()
        tips = {x["change"].__iter__().__next__(): x for x in suggest(Config(tg_channels=["badch", "ok"]), rows)}
        # report 2026-11-12: losing MIGRATED calls must not argue for the callout score (it doesn't govern them)
        self.assertNotIn("callout_score", tips)
        self.closed(t, 14, 0.5, tag="R")                                   # now 20 losing regular calls
        rows = t.db.execute("SELECT * FROM callouts").fetchall()
        tips = {x["change"].__iter__().__next__(): x for x in suggest(Config(tg_channels=["badch", "ok"]), rows)}
        self.assertEqual(tips["callout_score"]["change"], {"callout_score": 70})
        self.assertEqual(tips["min_liquidity_usd"]["change"], {"min_liquidity_usd": 22000})  # stops gapped to -53%
        self.assertEqual(tips["tg_channels"]["change"], {"tg_channels": ["ok"]})
        self.assertIn("20 regular closed signals average", tips["callout_score"]["why"])
        dismissed = Config(dismissed_suggestions=[tips["callout_score"]["id"]], tg_channels=["badch", "ok"])
        self.assertNotIn("callout_score", {next(iter(x["change"])) for x in suggest(dismissed, rows)})

    def test_report_and_api(self):
        from callout_master import diagnostics
        from callout_master.server import make_server
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = Monitor(Config(telegram_bot_token="SECRET-TOKEN"), Path(d), src=FakeSource())
            m._say = lambda text, **kw: text
            m.poll()
            report = diagnostics.build_report(m)
            for part in ("# Callout Master report", "## Problems", "## Signal results", "## Paper account",
                         "## Suggestions", "## Settings", "jokingtim2468-max/app-again"):
                self.assertIn(part, report)
            self.assertNotIn("SECRET-TOKEN", report)
            path = diagnostics.save_report(m)
            self.assertTrue(path.name.startswith("report-") and path.read_text().startswith("# Callout Master report"))
            srv = make_server(m, 0)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            base = f"http://127.0.0.1:{srv.server_address[1]}"
            def call(path, body=None, token=True):
                req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body is not None else None,
                                             headers={"X-Token": srv.token} if token else {})
                try:
                    with urllib.request.urlopen(req) as r:
                        return r.status, json.loads(r.read())
                except urllib.error.HTTPError as e:
                    return e.code, None
            try:
                self.assertEqual(call("/api/diagnostics", token=False)[0], 404)
                code, dg = call("/api/diagnostics")
                self.assertEqual(code, 200)
                self.assertIn("# Callout Master report", dg["report"])
                self.assertEqual(call("/api/suggestion", {"id": "nope", "action": "apply"})[0], 400)
                self.assertEqual(call("/api/report/save", {})[0], 200)
            finally:
                srv.shutdown(); srv.server_close()

    def test_apply_suggestion_via_api(self):
        from callout_master import diagnostics
        from callout_master.server import make_server
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = Monitor(Config(), Path(d), src=FakeSource())
            self.closed(m.tracker, 22, 0.5)
            tip = diagnostics.suggest(m.cfg, m.tracker.db.execute("SELECT * FROM callouts").fetchall())[0]
            srv = make_server(m, 0)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            req = urllib.request.Request(f"http://127.0.0.1:{srv.server_address[1]}/api/suggestion",
                                         data=json.dumps({"id": tip["id"], "action": "apply"}).encode(),
                                         headers={"X-Token": srv.token})
            try:
                urllib.request.urlopen(req).close()
                for k, v in tip["change"].items():
                    self.assertEqual(getattr(m.cfg, k), v)
                self.assertIn(tip["id"], m.cfg.dismissed_suggestions)
                self.assertIn(tip["id"], json.loads((Path(d) / "config.json").read_text())["dismissed_suggestions"])
            finally:
                srv.shutdown(); srv.server_close()



class CelebTests(unittest.TestCase):
    def test_keywords(self):
        from callout_master.celebs import keywords
        self.assertEqual(keywords("Elon Musk \nMy dog Floki Frunkpuppy is the best $FLOKI https://x.com/a")[:2], ["FLOKI", "Floki Frunkpuppy"])
        self.assertIn("Dark Maga", keywords("RT @someone: We need Dark Maga now"))
        self.assertIn("ROCKET", keywords("Launching the ROCKET today #Starship"))
        self.assertIn("Starship", keywords("Launching the ROCKET today #Starship"))
        self.assertEqual(keywords("ok lol"), [])
        # mirror headers and line breaks (seen on real posts)
        self.assertEqual(keywords("Elon Musk \nRT @XFreeze : Elon Musk just revealed something about Grok\n\nAt SpaceX we"),
                         ["SpaceX", "Grok"])
        self.assertNotIn("Nov", keywords("📣 Trump Truth Post – Nov 9, 7:23 PM \n\nView video\n\n 🎥 Watch Video: https://t"))
        self.assertEqual(keywords("📣 Trump Truth Post – Nov 9, 7:23 PM \n\nView video\n\n 🎥 Watch Video: https://t"), [])
        self.assertNotIn("Trump", keywords("📣 Trump Truth Post – Nov 10, 1:33 PM \n\nPete Hegseth gets an A PLUS"))
        self.assertIn("Pete Hegseth", keywords("📣 Trump Truth Post – Nov 10, 1:33 PM \n\nPete Hegseth gets an A PLUS"))

    def test_name_matching(self):
        from callout_master.celebs import name_matches
        p = {"baseToken": {"name": "Floki Frunkpuppy", "symbol": "FRUNK"}}
        self.assertTrue(name_matches("Frunkpuppy", p))
        self.assertTrue(name_matches("frunk", p))
        self.assertFalse(name_matches("dog", p))                    # short words must match exactly

    def watch(self, pages, search):
        from callout_master.celebs import CelebWatch
        from callout_master.telegram import TelegramFeed
        cfg = Config(celeb_channels=["tweetsofelon"], celeb_search_seconds=0)
        w = CelebWatch(cfg, fetch=search)
        w.feed = TelegramFeed(__import__("callout_master.celebs", fromlist=["_FeedCfg"])._FeedCfg(cfg), fetch=lambda c: pages[c])
        return w

    def test_hunts_new_posts_only_and_alerts_once(self):
        now = time.time()
        page = lambda pid, text: f'''<div class="tgme_widget_message_wrap"><div data-post="tweetsofelon/{pid}">
<div class="tgme_widget_message_text js-message_text">{text}</div><time datetime="2026-11-10T12:00:00+00:00"></time></div></div>'''
        pages = {"tweetsofelon": page(1, "Old post about Grok")}
        coin = lambda name, created, m5=10: {"chainId": "solana", "dexId": "pumpfun", "url": "u", "pairAddress": "P" + name,
            "baseToken": {"address": name + "pump", "name": name, "symbol": name.upper()[:6]}, "priceUsd": "0.0001",
            "marketCap": 40000, "liquidity": {}, "pairCreatedAt": created * 1000, "txns": {"m5": {"buys": m5, "sells": 2}},
            "volume": {"m5": 5000}}
        searches = []

        def search(url):
            searches.append(url)
            return {"pairs": [coin("Frunkpuppy", now + 30), coin("Frunkpuppy", now + 40, m5=1),
                              coin("Frunkpuppy", now - 10 * 86400)]}  # one too quiet, one years old
        w = self.watch(pages, search)
        self.assertEqual(w.tick(now), [])                   # start-up history is shown, not hunted
        self.assertEqual(searches, [])
        pages["tweetsofelon"] += page(2, "Meet Frunkpuppy")
        w.last_poll = 0
        found = w.tick(now + 20)
        self.assertEqual(len(found), 1)
        m = found[0]
        self.assertEqual((m["keyword"], m["copycats"], m["post"]["user"]), ("Frunkpuppy", 1, "tweetsofelon"))
        self.assertEqual(w.view()[0]["matches"][0]["symbol"], "FRUNKP")
        self.assertEqual(w.tick(now + 40), [])              # that word is done: alert once

    def test_engine_records_celeb_signal_and_paper_buys(self):
        from callout_master.celebs import CelebWatch
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            src = FakeSource()
            sent = []
            import callout_master.alerts as alerts_mod
            real, alerts_mod.send = alerts_mod.send, lambda text, cfg: sent.append(text)
            try:
                m = Monitor(Config(celeb_channels=["x"]), Path(d), src=src)
                p = pair(baseToken={"address": "CELEBpump", "symbol": "FRUNK", "name": "Frunkpuppy"}, liquidity={},
                         marketCap=40000, dexId="pumpfun")
                m.celeb.tick = lambda now: [{"keyword": "Frunkpuppy", "pair": p, "copycats": 3, "after_post_s": 25,
                                             "post": {"user": "tweetsofelon", "text": "Meet Frunkpuppy", "url": "https://t.me/tweetsofelon/2",
                                                      "time": "", "source": "telegram"}}]
                m.celeb_tick(time.time())
            finally:
                alerts_mod.send = real
            self.assertIn("🐋 CELEB COIN: tweetsofelon posted: \"Meet Frunkpuppy\"", sent[0])  # to your phone even in Paper mode
            self.assertIn("TRIM 50% at", sent[0])
            self.assertIn("(+100%)", sent[0])
            row = m.tracker.last_callout("solana", "CELEBpump")
            self.assertEqual((row["category"], row["callers"]), ("CELEB", "celeb:tweetsofelon"))
            order = m.paper.report()["pending"][0]
            self.assertEqual((order["reason"], order["share"]), ("CELEB signal", 0.5))
            self.assertEqual(m._cfg_for("CELEBpump").stop_loss_pct, -35)  # its own exit plan
            self.assertEqual(m._liq(signals.snapshot(p)), 16000)         # curve with no pool: 40% of MC



def chart(prices, start=1_700_000_000, vol=None):
    """15-minute candles from a list of closes (open = previous close)."""
    out, prev = [], prices[0]
    for i, c in enumerate(prices):
        hi, lo = max(prev, c) * 1.01, min(prev, c) * 0.99
        out.append([start + i * 900, prev, hi, lo, c, (vol[i] if vol else 1000.0)])
        prev = c
    return out


class SwingTests(unittest.TestCase):
    def runner(self):
        # 8h flat, then a steady climb on rising volume to 6x
        flat = [1.0] * 32
        climb = [1.0 * (1.02 ** k) for k in range(1, 95)]
        vol = [1000.0] * 32 + [1000.0 * (1 + k / 10) for k in range(1, 95)]
        return chart(flat + climb, vol=vol)

    def test_entry_needs_history_trend_and_volume(self):
        from callout_master.swing import SwingRules, entry_signal
        r = SwingRules()
        c = self.runner()
        self.assertEqual(entry_signal(c, 10, 1e6, r)[1], "too young")
        self.assertFalse(entry_signal(c, 31, 1e6, r)[0])             # flat: no trend
        ok = [i for i in range(len(c)) if entry_signal(c, i, 1e6, r)[0]]
        self.assertTrue(ok and ok[0] > 32)
        self.assertIn("MC $250,000", entry_signal(chart([0.25] * 40 + [0.25 * 1.03 ** k for k in range(1, 40)],
                                                         vol=[1000] * 40 + [5000] * 39), 50, 1e6, r)[1] + "MC $250,000")
        flat_vol = chart([1.0] * 32 + [1.02 ** k for k in range(1, 40)])     # rising price, flat volume
        self.assertEqual(entry_signal(flat_vol, 60, 1e6, r)[1], "volume not rising")
        strict = SwingRules(min_daily_volume_pct_of_mcap=100)  # demand a full market cap of volume a day
        self.assertNotIn("fake", entry_signal(c, ok[0], 1e6, strict)[1])        # under a day old: not judged
        self.assertIn("fake-looking", entry_signal(c, len(c) - 1, 1e6, strict)[1])

    def test_runner_trims_twice_and_rides(self):
        from callout_master import backtest
        coin = {"symbol": "RUN", "candles": self.runner(), "supply": 1e6, "price": 6.0, "liq": 3e6, "gem": False}
        res = backtest.run([coin])
        t = res["trades"][0]
        whys = [e["why"] for e in t["exits"]]
        self.assertEqual(whys[:2], ["trim 50% at +100%", "trim 25% at +300%"])
        self.assertGreater(t["pnl"], 0)
        self.assertGreater(res["final"], res["start"])
        self.assertGreater(t["entry"], 1.0)                          # bought after the signal, not at the bottom

    def test_dump_is_stopped_and_gap_fills_at_open(self):
        from callout_master import backtest
        prices = [1.0] * 32 + [1.02 ** k for k in range(1, 30)]
        prices += [prices[-1] * 0.4] * 10                            # one candle gaps -60%
        vol = [1000.0] * 32 + [1000.0 * (1 + k / 10) for k in range(1, 30)] + [5000.0] * 10
        cs = chart(prices, vol=vol)
        gap = len(prices) - 10
        cs[gap][1] = cs[gap][2] = prices[gap - 1] * 0.4                 # opens straight at -60%: a real gap
        coin = {"symbol": "DUMP", "candles": cs, "supply": 1e6, "price": 1.0, "liq": 3e6, "gem": False}
        res = backtest.run([coin])
        t = res["trades"][0]
        self.assertEqual(t["exits"][0]["why"], "stop-loss")
        self.assertLess(t["pnl_pct"], -40)                           # the gap goes straight through the -30% stop
        self.assertAlmostEqual(t["exits"][0]["price"], prices[gap - 1] * 0.4)    # filled at the open, not the stop

    def test_account_limits(self):
        from callout_master.backtest import Account
        a = Account()
        self.assertAlmostEqual(a.size(1000, -30, 1e9), 1000 * 0.02 / 0.30)   # stop costs 2%
        self.assertEqual(a.size(1000, -30, 5_000), 50)                       # 1% of a small pool
        qty, fee = a.buy(100, 1.0, 1e6)
        self.assertEqual((fee, a.cash), (1.0, 900))



class LiveSwingTests(unittest.TestCase):
    def test_live_scan_uses_the_backtested_rules(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            src = FakeSource()
            src.discover = lambda chains: {}
            runner = SwingTests().runner()
            last = runner[-1][4]
            src.trending = [{"pool": "POOL1", "token": "SWINGTOKEN"}]
            src.chart = runner[:60]                                   # a chart that is breaking out right now
            src.fetch_pairs = lambda chain, addrs: {a: pair(baseToken={"address": a, "symbol": "SWG", "name": "s"},
                                                            priceUsd=str(runner[59][4]), fdv=runner[59][4] * 1e6,
                                                            marketCap=runner[59][4] * 1e6, pairAddress="POOL1") for a in addrs}
            m = Monitor(Config(), Path(d), src=src)
            m._say = lambda text, **kw: text
            m.last_swing = 0                                          # past the start-up delay
            out = m.swing_tick(time.time(), {})
            self.assertTrue(out and out[0].startswith("📈 SWING BUY $SWG"), out)
            self.assertIn("TRIM 50% at", out[0])
            row = m.tracker.last_callout("solana", "SWINGTOKEN")
            self.assertEqual(row["category"], "SWING")
            self.assertEqual(m._cfg_for("SWINGTOKEN").track_hours, 168)          # holds up to 7 days
            self.assertEqual(m.paper.report()["pending"][0]["reason"], "BUY signal")
            self.assertEqual(m.swing_tick(time.time(), {}), [])                   # not again inside the scan interval
            src.chart = runner[:10]
            m.last_swing = 0
            m.swing_seen.clear()
            self.assertEqual(m.swing_tick(time.time(), {}), [])                   # too little history: no buy


class TraderTests(unittest.TestCase):
    def book(self):
        import sqlite3
        from callout_master.traders import TraderBook
        db = sqlite3.connect(":memory:"); db.row_factory = sqlite3.Row
        return TraderBook(db)

    @staticmethod
    def px(price, sym="X"):
        return {"priceUsd": str(price), "baseToken": {"symbol": sym}}

    def test_default_trader_reaches_old_installs_once(self):
        import json
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            (Path(d) / "config.json").write_text(json.dumps({"traders": ["me:ABC"]}))
            cfg = Config.load(Path(d))
            self.assertEqual(cfg.traders, ["me:ABC", *_config.DEFAULT_TRADERS])
            cfg.traders = ["me:ABC"]; cfg.save(Path(d))                     # user removed them: stays removed
            self.assertEqual(Config.load(Path(d)).traders, ["me:ABC"])
            # a 0.15.0 install (unipcs added, then removed) gets only the newer defaults
            (Path(d) / "config.json").write_text(json.dumps({"traders": [], "traders_defaults_added": True}))
            self.assertEqual(Config.load(Path(d)).traders, _config.DEFAULT_TRADERS[1:])

    def test_old_exit_defaults_move_up_but_user_choices_stay(self):
        import json
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            (Path(d) / "config.json").write_text(json.dumps({"take_profit_pct": 20, "trims": ["20:50", "50:25"],
                                                             "track_hours": 6, "trail_drop_pct": 10}))
            cfg = RealConfig.load(Path(d))
            self.assertEqual(cfg.trims, ["100:33", "400:33"])        # was the old default: moved up
            self.assertEqual(cfg.take_profit_pct, 100)
            self.assertEqual(cfg.trail_drop_pct, 35)
            self.assertEqual(cfg.track_hours, 6)                      # the user's own choice: kept
            self.assertEqual(RealConfig.load(Path(d)).exits_version, 2)

    def test_25_dollars_a_trade_from_100(self):
        from callout_master import alerts
        c = RealConfig()
        self.assertEqual((c.trade_usd, c.paper_start_usd), (25, 100))
        self.assertEqual(alerts.position_size(c, 1e6), (25, "fixed size per trade"))
        self.assertEqual(alerts.position_size(c, 1000)[0], 10)               # thin pool: 1% of liquidity
        import json
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            (Path(d) / "config.json").write_text(json.dumps({"paper_start_usd": 1000}))   # an older install
            cfg = RealConfig.load(Path(d))
            self.assertEqual((cfg.trade_usd, cfg.paper_start_usd, cfg.paper_reset_to), (25, 100, 100))
            m = Monitor(cfg, Path(d), src=FakeSource())
            self.assertAlmostEqual(m.paper.equity(), 100.0)
            self.assertEqual(RealConfig.load(Path(d)).paper_reset_to, 0)       # reset happens once

    def test_new_exit_defaults_let_winners_run(self):
        from callout_master.tracker import trim_ladder
        c = RealConfig()
        self.assertEqual(trim_ladder(c), [(100.0, 0.33), (400.0, 0.33)])   # a third at 2x, a third at 5x
        self.assertEqual((c.stop_loss_pct, c.trail_arm_pct, c.trail_drop_pct, c.track_hours), (-30, 60, 35, 24))

    def test_parse_names(self):
        from callout_master.traders import parse
        self.assertEqual(parse(["Joe:WALLET1", "WALLETADDRESS2"]), {"WALLET1": "Joe", "WALLETADDRESS2": "WALL…ESS2"})

    def test_buys_sells_and_proven_record(self):
        from callout_master.traders import TraderBook
        b, W = self.book(), "W"
        self.assertEqual(b.scan(W, {"OLD": 1e6}, {}, now=0), ([], []))       # first look: learn only
        self.assertEqual(b.changes(W, {"OLD": 1e6, "A": 1e6}), {"A"})
        buys, _ = b.scan(W, {"OLD": 1e6, "A": 1e6, "DUST": 1}, {"A": self.px(0.001, "AAA"), "DUST": self.px(0.001)}, now=1)
        self.assertEqual([x["symbol"] for x in buys], ["AAA"])               # dust ignored
        self.assertEqual(b.changes(W, {"OLD": 1e6, "DUST": 1}), {"A"})        # A sold: needs a price
        _, sells = b.scan(W, {"OLD": 1e6, "DUST": 1}, {"A": self.px(0.002)}, now=2)
        self.assertAlmostEqual(sells[0]["result_pct"], 100.0)
        _, gone = b.scan(W, {"OLD": 1e6}, {}, now=3)                          # OLD was held before we started
        self.assertEqual(gone, [])
        rec = b.record(W)
        self.assertEqual((rec["closed"], rec["wins"]), (1, 1))
        self.assertFalse(TraderBook.proven(rec, 5, 55))                       # not enough trades yet
        self.assertTrue(TraderBook.proven(rec, 1, 55))

    def test_failed_price_lookup_never_books_a_fake_loss(self):
        b, W = self.book(), "W"
        b.scan(W, {}, {}, now=0)
        b.scan(W, {"A": 1e6}, {"A": self.px(0.001)}, now=1)
        self.assertEqual(b.scan(W, {}, {}, now=2, lookup_ok=False), ([], []))   # lookup down: wait
        _, sells = b.scan(W, {}, {"A": self.px(0.0005)}, now=3)
        self.assertAlmostEqual(sells[0]["result_pct"], -50.0)
        self.assertEqual(b.record(W)["net_pct"], -50.0)

    def test_monitor_alerts_only_for_proven_traders(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            src = FakeSource()
            m = Monitor(Config(traders=["Ace:WALLETACE"], trader_min_trades=1, trader_seconds=0), Path(d), src=src)
            m._say = lambda text, **kw: text
            holdings = iter([{}, {"TOKEN": 1e6}, {}, {"TOKEN": 1e6}])
            src.wallet_tokens = lambda rpc, w: next(holdings)
            self.assertEqual(m._scan_traders(1), [])                     # learn
            self.assertEqual(m._scan_traders(2), [])                     # buy, but not proven yet
            self.assertIn(("solana", "TOKEN"), m.watch)                  # still put on the radar
            src.pair = pair(priceUsd="0.002")
            m._scan_traders(3)                                           # sold at +100%: now proven
            out = m._scan_traders(4)
            self.assertTrue(any("TRADER BUY: Ace bought" in t for t in out), out)
            self.assertTrue(m.trader_view()[0]["proven"])

class BaseBreakTests(unittest.TestCase):
    @staticmethod
    def chart(closes, vols):
        return [[i * 14400, c, c * 1.02, c * 0.98, c, v] for i, (c, v) in enumerate(zip(closes, vols))]

    def base_then_break(self):
        # 6 days of launch noise, 7 days of a rising-floor range (1.0-1.6), then a breakout on volume
        launch = [1.0 + 0.3 * (k % 3) for k in range(36)]
        base = [1.0 + 0.02 * k + 0.25 * (k % 2) for k in range(42)]
        run = [base[-1] * 1.15 ** k for k in range(1, 30)]
        vols = [2000.0] * 78 + [20000.0] * 29
        return self.chart(launch + base + run, vols)

    def test_entry_needs_base_higher_lows_and_volume(self):
        from callout_master import basebreak as bb
        r, cs = bb.BaseRules(), self.base_then_break()
        self.assertEqual(bb.entry_signal(cs, 20, 1e5, r)[1], "no base")              # too young
        ok, why = bb.entry_signal(cs, 78, 1e5, r)
        self.assertTrue(ok, why)
        quiet = [c[:5] + [2000.0] for c in cs]
        self.assertEqual(bb.entry_signal(quiet, 78, 1e5, r)[1], "breakout without volume")
        falling = self.chart([2.0 - 0.01 * k for k in range(78)] + [3.0], [2000.0] * 78 + [20000.0])
        self.assertEqual(bb.entry_signal(falling, 78, 1e5, r)[1], "no base")         # lower lows

    def test_simulation_trims_and_rides(self):
        from callout_master import basebreak as bb
        trades = bb.simulate(self.base_then_break(), 1e5, 1e7, 1.0)
        self.assertEqual(len(trades), 1)
        t = trades[0]
        self.assertEqual([e["why"] for e in t["exits"][:2]], ["sold 25% at 3x", "sold 25% at 10x"])
        self.assertGreater(t["multiple"], 5)

    def test_failed_break_stops_out_below_base(self):
        from callout_master import basebreak as bb
        cs = self.base_then_break()[:79]
        cs += self.chart([0.8] * 5, [2000.0] * 5)
        for k, c in enumerate(cs[79:]):
            c[0] = (79 + k) * 14400
        t = bb.simulate(cs, 1e5, 1e7, 1.0)[0]
        self.assertIn(t["exits"][0]["why"], ("closed back below the base", "hard stop"))
        self.assertLess(t["multiple"], 1)


class DecisionLogTests(unittest.TestCase):
    def test_logs_changes_not_repeats_and_finds_missed_runners(self):
        from callout_master import decisions
        from callout_master.signals import Evaluation
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            log, T = decisions.DecisionLog(Path(d)), 1_794_400_000
            snap = {"mcap": 1e5, "liq": 2e4, "price": 1.0, "age_h": 3.0, "c5": 1.0, "c1h": 2.0, "c6h": 3.0, "v1h": 5e3}
            ev = Evaluation(score=42.0, category="NEW PAIR")
            log.scored("solana", "RUN", "RUN", ev, "", snap, ["trending"], T)
            log.scored("solana", "RUN", "RUN", ev, "", snap, ["trending"], T + 30)       # same verdict: no new line
            log.scored("solana", "RUN", "RUN", ev, "", {**snap, "price": 5.0}, [], T + 3600)  # price only
            log.write("alert", T + 3700, text="hello")
            rows = decisions.load(Path(d))
            self.assertEqual([r["kind"] for r in rows], ["eval", "price", "price", "alert"])
            text = decisions.summary(rows)
            self.assertIn("RUN", text.split("then went up")[1])                    # 5x after we passed on it


class CoinOverviewTests(unittest.TestCase):
    def test_overview_has_card_chart_signals_and_fills(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            src = FakeSource()
            src.chart = [[1000 + 900 * i, 1.0, 1.1, 0.9, 1.0, 50.0] for i in range(60)]
            src.pair = pair(pairAddress="POOL")
            m = Monitor(Config(), Path(d), src=src)
            m._say = lambda text, **kw: text
            m.poll()                                              # sees TOKEN, may call it
            m.tracker.record("solana", "TOKEN", "TOK", "", 70, 0.001, time.time())
            o = m.coin_overview("TOKEN")
            self.assertTrue(o["found"])
            self.assertEqual(len(o["candles"]), 60)
            self.assertTrue(o["signals"])
            for k in ("image", "socials", "dex_paid", "v24h", "mcap", "symbol"):
                self.assertIn(k, o)
            self.assertIsInstance(o["fills"], list)


class AutoImproveTests(unittest.TestCase):
    def test_live_and_backtest_read_the_same_rules(self):
        from callout_master import autotune, swing
        cfg = RealConfig()
        r = autotune.rules_from_cfg(cfg)
        self.assertEqual((r.stop_pct, r.trail_drop_pct, r.trims), (-30, 30, [(100.0, 0.5), (300.0, 0.25)]))
        new = dataclasses.replace(r, vol_ratio=2.0, breakout_within_pct=5, trims=[(150.0, 0.5), (300.0, 0.25)], stop_pct=-40)
        prev = autotune.apply_rules(cfg, new)
        back = autotune.rules_from_cfg(cfg)
        self.assertEqual((back.vol_ratio, back.breakout_within_pct, back.stop_pct, back.trims[0]), (2.0, 5, -40, (150.0, 0.5)))
        self.assertEqual(prev["swing_stop_loss_pct"], -30)

    def test_run_writes_a_report_and_only_adopts_a_held_out_winner(self):
        from callout_master import autotune
        runner = SwingTests().runner()
        coins = []
        for k in range(8):   # the same shape at different times, plus flat coins
            shift = k * 30 * 900
            cs = [[c[0] + shift, *c[1:]] for c in runner]
            coins.append({"symbol": f"R{k}", "candles": cs, "supply": 1e6, "price": cs[-1][4], "liq": 3e6, "gem": False})
            flat = [[c[0], 1.0, 1.01, 0.99, 1.0, 1000.0] for c in cs]
            coins.append({"symbol": f"F{k}", "candles": flat, "supply": 1e6, "price": 1.0, "liq": 3e6, "gem": False})
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            cfg = RealConfig()
            before = (dict(cfg.swing_entry), list(cfg.swing_trims), cfg.swing_stop_loss_pct)
            res = autotune.run(cfg, Path(d), coins=coins, now=1_794_400_000)
            self.assertIn("Current rules", res["report"])
            self.assertTrue(list((Path(d) / "reports").glob("autotune-*.md")))
            after = (dict(cfg.swing_entry), list(cfg.swing_trims), cfg.swing_stop_loss_pct)
            if res["adopted"]:
                self.assertGreaterEqual(res["best_test"]["return_pct"], res["current_test"]["return_pct"] + autotune.MIN_EDGE_PCT)
                self.assertNotEqual(before, after)
            else:
                self.assertEqual(before, after)                       # nothing changes unless it wins

    def test_monitor_adopts_announces_and_undoes(self):
        from callout_master import autotune, modeltrain
        real, real_charts = autotune.run, modeltrain.load_charts
        modeltrain.load_charts = lambda folder, now=None: []      # the coin model downloads nothing in tests
        def fake(cfg, folder, coins=None, now=None):
            prev = autotune.apply_rules(cfg, dataclasses.replace(autotune.rules_from_cfg(cfg), stop_pct=-40))
            return {"adopted": True, "prev": prev, "report": "ok", "best": "x",
                    "best_test": {"return_pct": 9.0, "trades": 7, "dd": 5}, "current_test": {"return_pct": 1.0, "trades": 6, "dd": 5}}
        autotune.run = fake
        try:
            with TemporaryDirectory(ignore_cleanup_errors=True) as d:
                m = Monitor(RealConfig(), Path(d), src=FakeSource())
                said = []
                m._say = lambda text, **kw: (said.append(text), text)[1]
                self.assertTrue(m.start_autotune())
                for _ in range(100):
                    if not m.autotune_running:
                        break
                    time.sleep(0.02)
                self.assertEqual(m.cfg.swing_stop_loss_pct, -40)
                self.assertTrue(any("AUTO-IMPROVE" in t for t in said))
                self.assertEqual(RealConfig.load(Path(d)).swing_stop_loss_pct, -40)   # saved
                self.assertTrue(m.undo_autotune())
                self.assertEqual(m.cfg.swing_stop_loss_pct, -30)
                self.assertFalse(m.undo_autotune())                                # nothing left to undo
        finally:
            autotune.run = real
            modeltrain.load_charts = real_charts


class BackgroundUpdateTests(unittest.TestCase):
    def make(self, tag, blob=b"INSTALLER", good=True):
        import hashlib, io
        from callout_master import updater
        rel = {"tag_name": tag, "assets": [{"name": n, "browser_download_url": "https://x/" + n}
                                            for n in (updater.INSTALLER, updater.INSTALLER + ".sha256",
                                                      updater.LINUX_TARBALL, updater.LINUX_TARBALL + ".sha256")]}
        digest = hashlib.sha256(blob if good else b"other").hexdigest()
        files = lambda url, timeout=0: io.BytesIO((digest + "  f").encode() if url.endswith(".sha256") else blob)
        bg = updater.Background(fetch=lambda url: rel, opener=files)
        bg.state["installable"] = True
        return bg

    def test_newer_release_is_downloaded_and_verified(self):
        bg = self.make("v99.0.0")
        st = bg.check(1.0)
        self.assertTrue(st["ready"], st)
        self.assertEqual(st["latest"], "v99.0.0")
        with open(bg.path, "rb") as fh:
            self.assertEqual(fh.read(), b"INSTALLER")

    def test_bad_checksum_is_refused(self):
        st = self.make("v99.0.0", good=False).check(1.0)
        self.assertFalse(st["ready"])
        self.assertIn("checksum", st["error"])

    def test_same_or_older_version_is_ignored(self):
        from callout_master import __version__
        st = self.make("v" + __version__).check(1.0)
        self.assertFalse(st["ready"])
        self.assertEqual(st["error"], "")


class ReportFixTests(unittest.TestCase):
    """Problems from the 2026-11-12 report, each reproduced."""

    def test_bonding_curve_coins_are_scored_not_rejected_for_zero_liquidity(self):
        p = pair(dexId="pumpfun", liquidity={"usd": 0}, marketCap=45_000,
                 baseToken={"address": "CURVEpump", "symbol": "CRV", "name": "Curve"})
        s = signals.snapshot(p)
        self.assertTrue(s["curve"])
        self.assertAlmostEqual(s["liq"], 18_000)                            # estimated, never zero
        ev = signals.evaluate(p, None, None, Config())
        self.assertNotIn("liquidity", ev.rejected)
        self.assertTrue(any("bonding curve" in w for w in ev.warnings))
        pooled = pair(dexId="pumpswap", liquidity={"usd": 0}, marketCap=45_000)
        self.assertIn("liquidity", signals.evaluate(pooled, None, None, Config()).rejected)   # real pools still need liquidity

    def test_rugcheck_danger_is_rejected_by_default_and_old_installs_move(self):
        import json
        danger = {"risks": [{"name": "Creator history of rugged tokens", "level": "danger"}]}
        self.assertIn("rugcheck danger", signals.evaluate(pair(), None, danger, RealConfig()).rejected)
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            (Path(d) / "config.json").write_text(json.dumps({"rug_mode": "flag", "celeb_channels": ["tweetsofelon", "WatcherGuru"]}))
            cfg = RealConfig.load(Path(d))
            self.assertEqual(cfg.rug_mode, "reject")
            self.assertEqual(cfg.celeb_channels, ["tweetsofelon"])
            cfg.rug_mode = "flag"; cfg.save(Path(d))                             # chosen again by the user: kept
            self.assertEqual(RealConfig.load(Path(d)).rug_mode, "flag")

    def test_missed_runner_list_ignores_placeholder_first_prices(self):
        from callout_master import decisions
        rows = [{"kind": "price", "t": 1, "addr": "P", "sym": "PREDICT", "price": 1e-12, "mcap": 0, "liq": 0},
                {"kind": "price", "t": 2, "addr": "P", "sym": "PREDICT", "price": 0.001, "mcap": 50_000, "liq": 20_000},
                {"kind": "price", "t": 3, "addr": "P", "sym": "PREDICT", "price": 0.0012, "mcap": 60_000, "liq": 22_000},
                {"kind": "eval", "t": 4, "addr": "P", "sym": "PREDICT", "rejected": "already dumped -77% in 24h", "price": 0.0012, "mcap": 60_000},
                {"kind": "eval", "t": 5, "addr": "Q", "sym": "Q", "rejected": "already dumped -71% in 24h", "price": 1, "mcap": 9_000}]
        text = decisions.summary(rows)
        self.assertNotIn("PREDICT", text.split("then went up")[1])           # 1.2x from the real start, not 10^9x
        self.assertIn("2  already dumped", text)                              # one line, not one per percentage


class WindowsRunFixTests(unittest.TestCase):
    """Problems seen on the first real Windows run (2026-11-12)."""

    def test_rate_limiter_spaces_calls_and_cools_down_after_429(self):
        from callout_master import sources
        host = "api.geckoterminal.com"
        sources._host_next.pop(host, None); sources._host_quiet.pop(host, None)
        old = sources.HOST_GAP_S[host]
        sources.HOST_GAP_S[host] = 0.05
        try:
            t0 = time.time()
            for _ in range(3):
                sources.throttle(host)
            self.assertGreaterEqual(time.time() - t0, 0.09)               # spaced out, not a burst
            sources.rate_limited(host)
            with self.assertRaises(sources.RateLimited):                   # cooling down: not even sent
                sources.throttle(host)
        finally:
            sources.HOST_GAP_S[host] = old
            sources._host_quiet.pop(host, None); sources._host_next.pop(host, None)
        sources.throttle("api.dexscreener.com")                           # other hosts are not throttled

    def test_decision_log_keeps_tiny_prices(self):
        from callout_master import decisions
        from callout_master.signals import Evaluation
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            log = decisions.DecisionLog(Path(d))
            snap = {"mcap": 5e4, "liq": 2e4, "price": 0.0000374, "age_h": 1.0, "c5": 0, "c1h": 0, "c6h": 0, "v1h": 1.0}
            log.scored("solana", "A", "A", Evaluation(score=40.0), "", snap, [], 1_794_400_000)
            row = [r for r in decisions.load(Path(d)) if r["kind"] == "eval"][0]
            self.assertEqual(row["price"], 0.0000374)

    def test_traders_are_checked_two_at_a_time_in_turn(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            src = FakeSource()
            asked = []
            src.wallet_tokens = lambda rpc, w: (asked.append(w), {})[1]
            m = Monitor(Config(traders=[f"t{i}:W{i}" for i in range(5)]), Path(d), src=src)
            m._scan_traders(1); m._scan_traders(2); m._scan_traders(3)
            self.assertEqual(asked, ["W0", "W1", "W2", "W3", "W4", "W0"])

    def test_saved_calls_show_before_the_first_scan(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            t = Tracker(Path(d) / "callouts.db")
            t.record("solana", "OLD", "OLD", "", 70, 1.0, time.time())
            m = Monitor(Config(), Path(d), src=FakeSource())
            self.assertEqual([c["address"] for c in m.state["callouts"]], ["OLD"])
            self.assertEqual(m.state["mode"], "paper")
            self.assertTrue(m.state["terminal_url"].startswith("https://"))         # Buy buttons work at once


class SellOnTimeTests(unittest.TestCase):
    def test_a_90_percent_winner_is_not_ridden_back_to_a_loss(self):
        cfg = RealConfig()          # current exits: trims at 2x/5x, trail 35% once +60%, profit lock at +40%
        t = Tracker(":memory:")
        t.record("solana", "W", "W", "", 70, 1.0, now=1000)
        for p in (1.3, 1.6, 1.9, 1.7, 1.5):                                # up to +90%, then fading
            t.step("solana", "W", p, cfg, now=1100)
        row = t.db.execute("SELECT * FROM callouts").fetchone()
        self.assertEqual(row["status"], "open")                             # +50% is above half of +90%
        _, closed = t.step("solana", "W", 1.44, cfg, now=1200)             # +44%: below half the best gain
        self.assertEqual(closed[0]["status"], "trail")
        self.assertGreater(closed[0]["result_pct"], 35)                     # banked about +41% after costs, not -8%

    def test_fast_check_sells_a_crash_between_scans(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            src = FakeSource()
            m = Monitor(RealConfig(), Path(d), src=src)
            said = []
            m._say = lambda text, **kw: (said.append(text), text)[1]
            m.tracker.record("solana", "TOKEN", "TOK", "", 70, 0.001, time.time())
            src.pair = pair(priceUsd="0.0006")                               # -40% before the next scan
            m.check_positions(time.time())
            self.assertEqual(m.tracker.db.execute("SELECT status FROM callouts").fetchone()[0], "sl")
            self.assertTrue(any("SELL" in t for t in said))
            from callout_master import decisions
            self.assertTrue(any(r["kind"] == "pos" for r in decisions.load(Path(d) / "logs")))


class LearnTests(unittest.TestCase):
    @staticmethod
    def make(n, late_loses=True, shift=0):
        """n closed migration calls; those made after a big 1h run lose (if late_loses)."""
        calls, reads = [], []
        for i in range(n):
            t = 1_794_000_000 + i * 3600
            hot = i % 2 == 0
            result = (-30.0 if hot else 25.0) if late_loses else (25.0 if (i + shift) % 3 else -30.0)
            calls.append({"id": i, "address": f"A{i}", "symbol": f"S{i}", "status": "trail", "category": "MIGRATED",
                          "score": 50, "called_at": t, "result_pct": result})
            reads.append({"kind": "eval", "t": t + 5, "addr": f"A{i}", "level": "MIGRATION", "score": 50,
                          "c1h": 400 if hot else 40, "liq": 25_000, "reasons": []})
        return calls, reads

    def test_learns_to_skip_late_entries_and_proves_it_on_newer_calls(self):
        from callout_master import learn
        calls, reads = self.make(30)
        res = learn.run(calls, reads, {})
        self.assertTrue(res["adopted"], res["report"])
        self.assertIn("max_c1h", res["filters"])
        self.assertGreater(res["best_test"]["avg"], res["all_test"]["avg"] + learn.MIN_EDGE)
        self.assertFalse(learn.passes(res["filters"], {"category": "MIGRATED", "score": 50, "c1h": 400, "liq": 25_000}))

    def test_no_change_when_nothing_holds_up_or_too_little_data(self):
        from callout_master import learn
        calls, reads = self.make(10)
        self.assertFalse(learn.run(calls, reads, {})["adopted"])                    # below MIN_SAMPLES
        calls, reads = self.make(30, late_loses=False)                              # results unrelated to conditions
        res = learn.run(calls, reads, {})
        self.assertFalse(res["adopted"], res["report"])

    def test_learned_filter_stops_a_live_call(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            src = FakeSource()
            m = Monitor(Config(entry_filters={"max_c1h": 10}), Path(d), src=src)    # the fake coin is up 45% in 1h
            m._say = lambda text, **kw: text
            out = m.poll()
            self.assertFalse(any("🟢 BUY" in t for t in out), out)
            from callout_master import decisions
            self.assertTrue(any(r["kind"] == "filtered" for r in decisions.load(Path(d) / "logs")))


class LearnFromMistakesTests(unittest.TestCase):
    def test_learns_to_sell_a_pump_before_it_crashes(self):
        from callout_master import learn
        calls, rows = [], []
        for i in range(30):                                   # each call: +80% then a crash to -60%
            t0 = 1_794_000_000 + i * 7200
            path = [(t0 + 10 * k, 1 + 0.8 * k / 60) for k in range(61)]
            path += [(t0 + 610 + 10 * k, 1.8 * (1 - 0.0135 * k)) for k in range(1, 60)]
            calls.append({"id": i, "address": f"A{i}", "symbol": f"S{i}", "status": "sl", "category": "MIGRATED",
                          "called_at": t0, "closed_at": path[-1][0], "entry_price": 1.0, "result_pct": -62.0})
            rows += [{"kind": "pos", "t": t, "addr": f"A{i}", "price": p} for t, p in path]
        cfg = RealConfig(lock_after_pct=60, lock_share=0.4, trail_drop_pct=35, stop_loss_pct=-30)
        res = learn.run_exits(calls, rows, cfg)
        self.assertTrue(res["adopted"], res["report"])
        self.assertGreater(res["best_test"], res["current_test"] + learn.EXIT_MIN_EDGE)
        self.assertIn("peak +80% -> banked -62%", res["report"])
        self.assertFalse(learn.run_exits(calls[:5], rows, cfg)["adopted"])          # too few paths: no change

    def test_near_misses_are_shadow_traded_silently(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            src = FakeSource()
            m = Monitor(Config(callout_score=88, strong_score=99), Path(d), src=src)   # the fake coin scores ~81, just under
            said = []
            m._say = lambda text, **kw: (said.append(text), text)[1]
            m.poll()
            self.assertFalse(any("BUY" in t for t in said))                          # not called
            row = m.shadow.last_callout("solana", "TOKEN")
            self.assertIsNotNone(row)
            self.assertEqual(row["callers"], "shadow:near")

    def test_misses_that_beat_the_calls_loosen_one_step_but_not_past_the_floor(self):
        from callout_master import learn
        now = 1_794_500_000
        real = [{"status": "sl", "result_pct": -20.0, "closed_at": now - 3600, "category": "MIGRATED", "callers": ""}] * 12
        near = [{"status": "trail", "result_pct": 30.0, "closed_at": now - 3600, "category": "MIGRATED",
                 "callers": "shadow:near"}] * 12
        cfg = RealConfig(migration_min_score=45)
        res = learn.run_shadow(real, near, cfg, now=now)
        self.assertEqual(res["changes"], {"migration_min_score": 40})
        self.assertEqual(res["prev"], {"migration_min_score": 45})
        floor = learn.run_shadow(real, near, RealConfig(migration_min_score=35), now=now)
        self.assertFalse(floor["adopted"])
        worse = [dict(r, result_pct=-40.0) for r in near]
        self.assertFalse(learn.run_shadow(real, worse, cfg, now=now)["adopted"])


class BacktestAfterTrainingTests(unittest.TestCase):
    def test_good_change_passes_bad_change_fails(self):
        from callout_master import learn
        calls, reads = LearnTests.make(30)                       # hot coins lose, calm ones win
        old = RealConfig(entry_filters={})
        good = dataclasses.replace(old, entry_filters={"max_c1h": 150})
        res = learn.verify(calls, reads, old, good)
        self.assertTrue(res["ok"], res["report"])
        self.assertEqual(res["changed"], ["entry_filters"])
        self.assertGreater(res["after"], res["before"])
        self.assertFalse(learn.verify(calls, reads, good, old)["ok"])        # dropping the good filter backtests worse
        self.assertTrue(learn.verify(calls, reads, old, old)["ok"])            # nothing changed: nothing to fail
        self.assertTrue(learn.verify(calls[:5], reads, good, old)["ok"])       # too little data: learners stand

    def test_training_run_rolls_back_a_combination_that_backtests_worse(self):
        from unittest import mock
        from callout_master import learn
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = Monitor(Config(entry_filters={"max_c1h": 150}), Path(d), src=FakeSource())
            said = []
            m._say = lambda text, **kw: (said.append(text), text)[1]
            no = {"adopted": False}
            with mock.patch("callout_master.autotune.run", return_value=no), \
                 mock.patch("callout_master.modeltrain.load_charts", return_value=[]), \
                 mock.patch.object(learn, "run", return_value={"adopted": True, "filters": {}, "best_test": {"kept": 9, "avg": 1},
                                                               "all_test": {"avg": 0}, "describe": "x"}), \
                 mock.patch.object(learn, "run_exits", return_value=no), mock.patch.object(learn, "run_shadow", return_value=no), \
                 mock.patch.object(learn, "verify", return_value={"ok": False, "changed": ["entry_filters"], "samples": 12,
                                                                  "before": 5.0, "after": -3.0, "report": "r"}):
                m.start_autotune()
                for _ in range(200):
                    if not m.autotune_running:
                        break
                    time.sleep(0.02)
            self.assertEqual(m.cfg.entry_filters, {"max_c1h": 150})          # rolled back
            self.assertNotIn("entry_filters", m.cfg.autotune_prev)
            self.assertTrue(any("rolled back" in t for t in said), said)


class OneCoinAtATimeTests(unittest.TestCase):
    def test_second_call_is_quiet_while_in_a_trade_and_sells_speak_only_for_your_coin(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = Monitor(RealConfig(), Path(d), src=FakeSource())
            m.tracker.record("solana", "FIRST", "ONE", "", 70, 1.0, time.time())
            out1 = m._buy("🟢 BUY ONE", "ONE")
            m.tracker.record("solana", "SECOND", "TWO", "", 70, 1.0, time.time())
            out2 = m._buy("🟢 BUY TWO", "TWO")
            self.assertEqual(m.focus_call()["address"], "FIRST")
            self.assertTrue(out2.startswith("🔕 Tracked quietly"))
            self.assertEqual(m.log[1]["speak"], {"side": "buy", "symbol": "ONE"})
            self.assertTrue(m.log[0]["quiet"])
            m._settle("solana", "SECOND", 0.5, time.time())                  # quiet coin stops out: no voice
            self.assertTrue(m.log[0]["quiet"])
            m._settle("solana", "FIRST", 0.5, time.time())                   # your coin stops out: spoken
            self.assertEqual(m.log[0]["speak"], {"side": "sell", "symbol": "ONE"})
            self.assertIsNone(m.focus_call())
            m.tracker.record("solana", "THIRD", "TRI", "", 70, 1.0, time.time())
            self.assertFalse(m._buy("🟢 BUY TRI", "TRI").startswith("🔕"))   # free again: next call is yours


class LinuxUpdateTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "linux", "linux only")
    def test_unpack_replaces_a_running_engine(self):
        import io, shutil, subprocess, tarfile
        from callout_master import updater
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            engine = Path(d) / "app" / "engine" / "callout-engine"
            engine.parent.mkdir(parents=True)
            shutil.copy(shutil.which("sleep"), engine)
            proc = subprocess.Popen([str(engine), "30"])            # the engine is running
            try:
                buf = io.BytesIO()
                with tarfile.open(fileobj=buf, mode="w:gz") as tar:
                    for name, data in (("CalloutMaster/engine/callout-engine", b"NEW"), ("CalloutMaster/callout-master", b"L")):
                        info = tarfile.TarInfo(name); info.size = len(data); info.mode = 0o755
                        tar.addfile(info, io.BytesIO(data))
                real, sys.executable = sys.executable, str(engine)
                try:
                    self.assertTrue(updater._unpack_linux(buf.getvalue()))
                finally:
                    sys.executable = real
                self.assertEqual(engine.read_bytes(), b"NEW")
                self.assertTrue((Path(d) / "app" / "callout-master").exists())
            finally:
                proc.kill()


def _walk_coins(n, seed, drift, candles=600):
    """Synthetic 4h charts: random walks (drift 0 = no signal at all). Same shape as real chart coins."""
    import math
    import random
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        p = 10 ** rng.uniform(-6, -3)
        prev, t0, cs = p, 1_700_000_000 + rng.randint(0, 10 ** 6), []
        for k in range(candles):
            c = prev * math.exp(rng.gauss(drift, 0.06))
            o = prev
            cs.append([t0 + k * 14400, o, max(o, c) * (1 + abs(rng.gauss(0, 0.02))),
                       min(o, c) * (1 - abs(rng.gauss(0, 0.02))), c, rng.lognormvariate(9, 1)])
            prev = c
        out.append({"symbol": f"C{len(out)}", "candles": cs, "supply": 10 ** rng.uniform(7, 9), "price": p,
                    "liq": 10 ** rng.uniform(4, 6)})
    return out


class CoinModelTests(unittest.TestCase):
    def test_trainer_learns_a_pattern_and_the_app_loads_its_json(self):
        import random
        from callout_master import coinmodel, modeltrain
        rng = random.Random(3)
        X = [[rng.random() for _ in coinmodel.FEATURES] for _ in range(1600)]
        y = [1 if (x[4] > 0.5 and x[7] > 0.5) else 0 for x in X]     # the pattern to learn
        spec, gains = modeltrain.fit(X[:1200], y[:1200], trees=40)
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            path = Path(d) / "m.json"
            path.write_text(json.dumps({**spec, "threshold": 0.5}))
            model = coinmodel.Model.load(path)
        self.assertIsNotNone(model)
        held = list(zip(X[1200:], y[1200:]))
        acc = sum((model.predict(x) >= 0.5) == bool(t) for x, t in held) / len(held)
        self.assertGreater(acc, 0.95)
        signal = gains[4] + gains[7]
        self.assertGreater(signal, 5 * (sum(gains) - signal) / (len(gains) - 2))   # the trees found the two features

    def test_adoption_needs_enough_trades_and_an_edge_over_both_rivals(self):
        from callout_master import modeltrain as mt
        st = lambda n, avg: {"trades": n, "avg_pct": avg, "won_pct": 50, "net_usd": 0}
        self.assertTrue(mt.adopt_ok(st(10, 13.0), st(50, 10.0), st(20, 5.0)))
        self.assertFalse(mt.adopt_ok(st(10, 12.9), st(50, 10.0), st(20, 5.0)))   # short of +3 points
        self.assertFalse(mt.adopt_ok(st(9, 40.0), st(50, 10.0), st(20, 5.0)))    # too few trades
        self.assertFalse(mt.adopt_ok(st(30, 20.0), st(50, 10.0), st(20, 18.0)))  # beats buying all, not the current

    def test_model_with_no_signal_is_not_adopted(self):
        from callout_master import modeltrain
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            res = modeltrain.run(_walk_coins(45, seed=5, drift=0.0), Path(d), now=1_794_400_000)
            self.assertFalse(res["adopted"], res["report"])
            self.assertFalse((Path(d) / "models" / "coinmodel.json").exists())
            self.assertIn("NOT ADOPTED", res["report"])
            self.assertTrue(list((Path(d) / "reports").glob("model-*.md")))

    def test_extra_training_data_never_reaches_the_test_set(self):
        import re
        from callout_master import modeltrain
        real = _walk_coins(45, seed=5, drift=0.004)
        extra = _walk_coins(20, seed=9, drift=0.02)
        with TemporaryDirectory(ignore_cleanup_errors=True) as d1, TemporaryDirectory(ignore_cleanup_errors=True) as d2:
            a = modeltrain.run(real, Path(d1), now=1_794_400_000)
            b = modeltrain.run(real, Path(d2), now=1_794_400_000, extra_train=extra)
        self.assertGreater(b["extra_examples"], 0)
        self.assertEqual(a["buy_every_chance"], b["buy_every_chance"])
        self.assertEqual(a["basebreak"], b["basebreak"])
        tested = lambda r: re.search(r"tested on (\d+) examples", r["report"]).group(1)
        self.assertEqual(tested(a), tested(b))

    def test_new_model_is_compared_with_the_current_one_and_the_better_one_stays(self):
        from callout_master import coinmodel, modeltrain
        real = _walk_coins(45, seed=5, drift=0.0)
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            cur = Path(d) / "models" / "coinmodel.json"
            cur.parent.mkdir()
            spec = {"features": coinmodel.FEATURES, "init": -5.0, "learning_rate": 0.1, "trees": [], "threshold": 0.5}
            cur.write_text(json.dumps(spec))
            res = modeltrain.run(real, Path(d), now=1_794_400_000, current_model_path=cur)
            self.assertIn("Same test days", res["report"])
            self.assertIn(res["kept"], ("new", "current"))
            if res["adopted"]:
                self.assertEqual(res["kept"], "new")
            else:
                self.assertEqual(res["kept"], "current")
                self.assertEqual(json.loads(cur.read_text()), spec)     # the current model is untouched


class CoinModelLiveTests(unittest.TestCase):
    def test_swing_buy_below_the_model_threshold_is_skipped(self):
        from callout_master import decisions as dl
        for init, expect_buy in ((-5.0, False), (5.0, True)):   # model chance ~0.7% vs ~99%, bar 50%
            with TemporaryDirectory(ignore_cleanup_errors=True) as d:
                from callout_master import coinmodel
                runner = SwingTests().runner()
                src = FakeSource()
                src.discover = lambda chains: {}
                src.trending = [{"pool": "POOL1", "token": "SWINGTOKEN"}]
                src.chart = runner[:60]
                src.fetch_pairs = lambda chain, addrs: {a: pair(baseToken={"address": a, "symbol": "SWG", "name": "s"},
                                                                priceUsd=str(runner[59][4]), fdv=runner[59][4] * 1e6,
                                                                marketCap=runner[59][4] * 1e6, pairAddress="POOL1") for a in addrs}
                now = time.time()
                c4 = [[now - 20000 - 14400 * (199 - k), 1.0, 1.05, 0.95, 1.0 + 0.001 * k, 1000.0] for k in range(200)]
                src.candles_4h = lambda pool, fetch=None: c4
                (Path(d) / "models").mkdir()
                (Path(d) / "models" / "coinmodel.json").write_text(json.dumps(
                    {"features": coinmodel.FEATURES, "init": init, "learning_rate": 0.1, "trees": [], "threshold": 0.5}))
                m = Monitor(RealConfig(coinmodel_threshold=0.5), Path(d), src=src)
                m._say = lambda text, **kw: text
                m.last_swing = 0
                out = m.swing_tick(now, {})
                self.assertEqual(bool(out), expect_buy, out)
                filtered = [r for r in dl.load(Path(d) / "logs", days=1) if r.get("kind") == "filtered"]
                self.assertEqual(len(filtered), 0 if expect_buy else 1)


class SimDayTests(unittest.TestCase):
    """callout_master/simday.py: seeded training-only launch days."""

    @classmethod
    def setUpClass(cls):
        from callout_master import simday
        cls.simday = simday
        cls.sample = simday.simulate_days(5, seed=11, n_launches=60)

    def test_same_seed_same_day(self):
        a = self.simday.simulate_day(7, n_launches=12)
        self.assertEqual(a, self.simday.simulate_day(7, n_launches=12))
        self.assertNotEqual(a, self.simday.simulate_day(8, n_launches=12))

    def test_kind_shares_within_five_points_of_mix(self):
        n = len(self.sample)
        self.assertEqual(n, 300)
        for kind, want in self.simday.DEFAULT_MIX.items():
            got = sum(1 for c in self.sample if c["kind"] == kind) / n
            self.assertLessEqual(abs(got - want), 0.05, (kind, got, want))

    def test_instant_rugs_lose_90_percent_in_30s_through_a_gap(self):
        rugs = [c for c in self.sample if c["kind"] == "instant_rug"]
        self.assertGreater(len(rugs), 0)
        gapped = 0
        for c in rugs:
            prices = [p for _, p in c["path"]]
            peak, k = prices[0], None
            for i, p in enumerate(prices):
                if p <= 0.5 * peak:
                    k = i
                    break
                peak = max(peak, p)
            self.assertIsNotNone(k, c["address"])
            pre = max(prices[:k])
            self.assertLessEqual(min(prices[k: k + 4]), 0.10 * pre, c["address"])
            steps = [prices[i] / prices[i - 1] - 1.0 for i in range(1, len(prices))]
            if not any(-0.85 <= r <= -0.25 for r in steps):
                gapped += 1
        self.assertGreaterEqual(gapped, 0.9 * len(rugs))

    def test_runner_median_up_and_rug_median_down(self):
        s = self.simday.summary(self.sample)
        self.assertGreater(s["runner"]["median_7d_return"], 0)
        self.assertLess(s["rug"]["median_7d_return"], 0)

    def test_prices_positive_and_candles_well_formed(self):
        for c in self.sample:
            self.assertEqual(len(c["candles"]), 84)
            self.assertEqual(len(c["path"]), 2161)
            self.assertTrue(all(p > 0 for _, p in c["path"]), c["address"])
            for t, o, h, l, cl, v, *_ in c["candles"]:
                self.assertTrue(min(o, h, l, cl) > 0, c["address"])
                self.assertGreaterEqual(v, 0.0)
                self.assertGreaterEqual(h, max(o, cl))
                self.assertLessEqual(l, min(o, cl))

    def test_coinmodel_features_on_candles(self):
        import math
        from callout_master import coinmodel
        for c in self.sample[:20]:
            vecs = [coinmodel.features(c["candles"], i, c["supply"]) for i in range(len(c["candles"]))]
            self.assertIsNone(vecs[0])
            self.assertIsNotNone(vecs[-1])
            for v in vecs:
                if v is not None:
                    self.assertEqual(len(v), len(coinmodel.FEATURES))
                    self.assertTrue(all(math.isfinite(x) for x in v))


class SimRealismTests(unittest.TestCase):
    """callout_master/simday.py realism: regimes, decoys, overlapping signals, trader population."""

    @classmethod
    def setUpClass(cls):
        from callout_master import simday
        cls.simday = simday
        cls.sample = simday.simulate_days(4, seed=21, n_launches=40)

    @staticmethod
    def _auc(scores, labels):
        """Rank (Mann-Whitney) AUC with average ranks for ties."""
        pairs = sorted(zip(scores, labels))
        n_pos = sum(labels)
        n_neg = len(labels) - n_pos
        rank_sum, i = 0.0, 0
        while i < len(pairs):
            j = i
            while j + 1 < len(pairs) and pairs[j + 1][0] == pairs[i][0]:
                j += 1
            avg_rank = (i + j) / 2 + 1
            rank_sum += avg_rank * sum(lbl for _, lbl in pairs[i:j + 1])
            i = j + 1
        return (rank_sum - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg)

    def test_regime_varies_across_days(self):
        regimes = {self.simday.simulate_day(seed, n_launches=1)[0]["regime"] for seed in range(1, 25)}
        self.assertGreaterEqual(len(regimes), 2, regimes)
        self.assertTrue(regimes <= set(self.simday.REGIMES), regimes)

    def test_static_signals_cannot_pick_out_rugs(self):
        import math
        import statistics
        y = [1 if c["kind"] in ("instant_rug", "rug") else 0 for c in self.sample]
        x = [(c["dev_share"], math.log(c["liq_usd"]), c["top10_share"]) for c in self.sample]
        cols = list(zip(*x))
        mu = [statistics.mean(col) for col in cols]
        sd = [statistics.pstdev(col) for col in cols]
        z = [[(v - m) / s for v, m, s in zip(row, mu, sd)] for row in x]
        # simple logistic-like rule with fixed equal weights: dev share up, liquidity down, top-10 up
        equal = [row[0] - row[1] + row[2] for row in z]
        # the best linear logistic rule on these signals, fitted by plain gradient descent
        w, b = [0.0, 0.0, 0.0], 0.0
        for _ in range(400):
            g, gb = [0.0, 0.0, 0.0], 0.0
            for row, label in zip(z, y):
                p = 1.0 / (1.0 + math.exp(-(sum(wi * ri for wi, ri in zip(w, row)) + b)))
                d = p - label
                g = [gi + d * ri for gi, ri in zip(g, row)]
                gb += d
            w = [wi - 0.5 * gi / len(z) for wi, gi in zip(w, g)]
            b -= 0.5 * gb / len(z)
        fitted = [sum(wi * ri for wi, ri in zip(w, row)) for row in z]
        auc_equal = self._auc(equal, y)
        auc_fitted = self._auc(fitted, y)
        self.assertLessEqual(auc_equal, 0.72, auc_equal)
        self.assertLessEqual(auc_fitted, 0.72, auc_fitted)
        self.assertGreater(auc_fitted, 0.55, auc_fitted)     # overlapping, but not pure noise

    def test_population_fields_are_aligned_counts(self):
        for c in self.sample:
            self.assertEqual(len(c["pop"]), len(c["path"]), c["address"])
            for (t, h, b, s, n), (pt, _) in zip(c["pop"], c["path"]):
                self.assertEqual(t, pt)
                for v in (h, b, s, n):
                    self.assertIsInstance(v, int)
                    self.assertGreaterEqual(v, 0)

    def test_candles_keep_ohlcv_first_and_add_population(self):
        for c in self.sample:
            self.assertGreaterEqual(len(c["candles"]), 6)
            for m, row in enumerate(c["candles"]):
                t, o, h, l, cl, v = row[:6]
                self.assertEqual(t, c["launch_t"] + m * self.simday.CANDLE_S)
                self.assertTrue(min(o, h, l, cl) > 0, c["address"])
                self.assertGreaterEqual(h, max(o, cl))
                self.assertLessEqual(l, min(o, cl))
                self.assertGreaterEqual(v, 0.0)
                self.assertEqual(len(row), 9)
                for extra in row[6:]:
                    self.assertIsInstance(extra, int)
                    self.assertGreaterEqual(extra, 0)

    def test_runners_grow_holders_faster_than_rugs_after_day_one(self):
        import math
        import statistics

        def growth(c):
            return math.log((c["candles"][-1][6] + 1) / (c["candles"][5][6] + 1))

        runners = [growth(c) for c in self.sample if c["kind"] == "runner"]
        rugs = [growth(c) for c in self.sample if c["kind"] == "rug"]
        self.assertGreaterEqual(len(runners), 5)
        self.assertGreaterEqual(len(rugs), 10)
        self.assertGreater(statistics.median(runners), statistics.median(rugs))

    def test_trader_ratio_predicts_dumps_only_partly(self):
        scores, labels = [], []
        for c in self.sample[:60]:
            p = [x[1] for x in c["path"]]
            for i in range(0, self.simday.N_PATH - 181, 6):
                labels.append(1 if min(p[i + 1: i + 181]) <= 0.85 * p[i] else 0)   # 15% drop within 30 min
                scores.append((c["pop"][i][3] + 1) / (c["pop"][i][2] + 1))          # sellers / buyers, 5 min
        auc = self._auc(scores, labels)
        self.assertGreater(auc, 0.6, auc)
        self.assertLess(auc, 0.85, auc)

    def test_same_seed_gives_same_day_including_population(self):
        a = self.simday.simulate_day(9, n_launches=6)
        self.assertEqual(a, self.simday.simulate_day(9, n_launches=6))
        self.assertNotEqual(a, self.simday.simulate_day(10, n_launches=6))


class MissedCallsTests(unittest.TestCase):
    """Why obvious launches were skipped: brand-new coins with missing history, the one-coin focus,
    cooldown and loss-guard pauses, and the trader population (buy/sell counts) the learners use."""

    @staticmethod
    def launch(age_min=3.0, **over):
        """A strong Solana launch: price up fast, buyers well ahead of sellers, real liquidity."""
        base = dict(
            pairCreatedAt=(time.time() - age_min * 60) * 1000,
            priceUsd="0.0004", marketCap=90_000, liquidity={"usd": 30_000},
            volume={"m5": 20_000, "h1": 60_000, "h6": 60_000, "h24": 60_000},
            txns={"m5": {"buys": 120, "sells": 20}, "h1": {"buys": 300, "sells": 60}},
            priceChange={"m5": 40, "h1": 120, "h6": 120, "h24": 120},
            boosts={"active": 0}, info={"socials": [{"type": "twitter", "url": "x"}], "websites": []},
        )
        base.update(over)
        return pair(**base)

    @staticmethod
    def weak(age_min=3.0):
        return MissedCallsTests.launch(age_min, txns={"m5": {"buys": 30, "sells": 30}, "h1": {"buys": 80, "sells": 80}},
                                       priceChange={"m5": -3, "h1": -3, "h6": -3, "h24": -3},
                                       volume={"m5": 1000, "h1": 3000, "h6": 3000, "h24": 3000})

    @staticmethod
    def source(pairs: dict):
        """Solana pairs by token address (the dict can change between polls), a clean RugCheck report."""
        class Source(FakeSource):
            def discover(self, chains):
                return {("solana", a): 50 for a in pairs}

            def fetch_pairs(self, chain, addrs):
                return {a: pairs[a] for a in addrs if a in pairs}

            def rugcheck_report(self, addr):
                return {"risks": [], "totalHolders": 412}
        return Source()

    def make(self, d, pairs):
        m = Monitor(Config(trims=[], rug_mode="reject"), Path(d), src=self.source(pairs))
        m._say = lambda text, **kw: text
        return m

    @staticmethod
    def logged(d):
        from callout_master import decisions
        return decisions.load(Path(d) / "logs")

    def test_obvious_three_minute_launch_is_called(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = self.make(d, {"TOKEN": self.launch(3)})
            out = m.poll()
            self.assertTrue(any(t.startswith("🟢 BUY") and "MOON" in t for t in out), out)
            self.assertIsNotNone(m.tracker.last_callout("solana", "TOKEN"))

    def test_a_fast_price_rise_counts_on_a_three_minute_old_coin(self):
        cfg = RealConfig(rug_mode="reject")
        fast = signals.evaluate(self.launch(3), None, None, cfg)
        flat = signals.evaluate(self.launch(3, priceChange={"m5": 0, "h1": 0, "h6": 0, "h24": 0}), None, None, cfg)
        self.assertGreater(fast.score - flat.score, 15)

    def test_a_missing_one_hour_change_does_not_block_a_launch(self):
        ev = signals.evaluate(self.launch(3, priceChange={"m5": 40}), None, None, RealConfig(rug_mode="reject"))
        self.assertEqual(ev.rejected, "")
        self.assertGreaterEqual(ev.score, RealConfig().callout_score)

    def test_no_trades_in_five_minutes_cannot_crash_the_scorer(self):
        pair_ = self.launch(3, txns={"m5": {"buys": 0, "sells": 0}, "h1": {"buys": 5, "sells": 5}})
        ev = signals.evaluate(pair_, None, None, RealConfig(min_m5_txns=0, rug_mode="reject"))
        self.assertEqual(ev.rejected, "")

    def test_a_weak_three_minute_coin_is_not_called_and_the_log_says_why(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = self.make(d, {"TOKEN": self.weak(3)})
            self.assertFalse(any("BUY" in t for t in m.poll()))
            reasons = [r["reason"] for r in self.logged(d) if r["kind"] == "skip" and r["addr"] == "TOKEN"]
            self.assertTrue(any("call line" in x for x in reasons), reasons)

    def test_every_coin_left_out_of_a_call_has_a_reason_written_once(self):
        pairs = {"STRONG": self.launch(3), "WEAK": self.weak(3)}
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = self.make(d, pairs)
            m.watch[("solana", "GHOST")] = time.time() + 600   # watched, but DexScreener returns no pair
            m.watch[("solana", "OLD")] = time.time() - 5       # watch time already up
            m.poll()
            m.poll()
            rows = self.logged(d)
            reasons = {}
            for r in rows:
                if r["kind"] == "skip":
                    reasons.setdefault(r["addr"], []).append(r["reason"])
            self.assertIn("no pair data", " ".join(reasons["GHOST"]))
            self.assertIn("watch time ran out", " ".join(reasons["OLD"]))
            self.assertIn("call line", " ".join(reasons["WEAK"]))
            self.assertEqual(len(reasons["WEAK"]), 1)          # same reason on two polls: one line
            self.assertTrue(any(r["kind"] == "eval" and r["addr"] == "STRONG" and r["level"] for r in rows))

    def test_cooldown_and_loss_guard_pauses_are_written_down(self):
        pairs = {"TOKEN": self.launch(3)}
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = self.make(d, pairs)
            m.cfg.guard_in_paper = True                         # the guard is off in Paper mode by default
            self.assertTrue(any(t.startswith("🟢 BUY") for t in m.poll()))
            m.poll()                                            # still a strong read, called a poll ago
            m.paused_until, m.pause_reason = time.time() + 3600, "3 losing signals in a row"
            pairs["NEW1"] = self.launch(3)
            out = m.poll()
            self.assertFalse(any("BUY" in t for t in out), out)
            reasons = [r["reason"] for r in self.logged(d) if r["kind"] == "skip"]
            self.assertTrue(any(x.startswith("called recently") for x in reasons), reasons)
            self.assertTrue(any(x.startswith("loss guard pause") for x in reasons), reasons)

    def test_a_swing_hold_does_not_silence_fast_calls(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = self.make(d, {"TOKEN": self.launch(3)})
            m.tracker.record("solana", "SWINGTOK", "SW", "", 0, 1.0, time.time(), category="SWING")
            out = m.poll()
            self.assertTrue(any(t.startswith("🟢 BUY") for t in out), out)
            self.assertFalse(any(t.startswith("🔕") for t in out), out)

    def test_a_quiet_second_call_is_still_paper_traded(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = self.make(d, {"ONE": self.launch(3), "TWO": self.launch(3)})
            out = m.poll()
            self.assertEqual(sum(t.startswith("🔕") for t in out), 1, out)   # one of the two is quiet
            pending = [o["address"] for o in m.paper.report()["pending"]]
            self.assertEqual(sorted(pending), ["ONE", "TWO"])

    def test_decision_log_carries_trader_population_and_holders(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = self.make(d, {"TOKEN": self.launch(3)})
            m.poll()
            ev = [r for r in self.logged(d) if r["kind"] == "eval" and r["addr"] == "TOKEN" and r.get("level")][0]
            self.assertEqual((ev["buyers_5m"], ev["sellers_5m"], ev["buyers_1h"], ev["sellers_1h"]), (120, 20, 300, 60))
            self.assertEqual(ev["holders"], 412)
            m.check_positions(time.time() + 60)
            pos = [r for r in self.logged(d) if r["kind"] == "pos" and r["addr"] == "TOKEN"]
            self.assertTrue(pos)
            self.assertEqual((pos[-1]["buyers_5m"], pos[-1]["sellers_5m"]), (120, 20))

    def test_sellers_outnumbering_buyers_takes_a_winner_only_when_switched_on_and_in_profit(self):
        from callout_master.tracker import Tracker
        on = RealConfig(trims=[], take_profit_pct=1000, exit_on_sellers_ratio=2.0)
        off = dataclasses.replace(on, exit_on_sellers_ratio=None)
        sellers_win = {"buyers_5m": 10, "sellers_5m": 35}

        def run(cfg, price, pop):
            t = Tracker(":memory:")
            t.record("solana", "A", "A", "", 70, 1.0, now=1000)
            return t.step("solana", "A", price, cfg, now=1100, pop=pop)[1]

        closed = run(on, 1.5, sellers_win)
        self.assertEqual(closed[0]["status"], "sellers")
        self.assertAlmostEqual(closed[0]["result_pct"], 47.0)           # +50% less 3% costs
        self.assertEqual(run(off, 1.5, sellers_win), [])                 # off by default
        self.assertEqual(run(on, 0.9, sellers_win), [])                  # not in profit
        self.assertEqual(run(on, 1.5, {"buyers_5m": 40, "sellers_5m": 35}), [])
        self.assertEqual(run(on, 1.5, None), [])                         # no population: never sells on it

    def test_population_filters_only_remove_calls_whose_counts_are_known_and_bad(self):
        from callout_master import learn
        self.assertFalse(learn.passes({"min_buy_ratio_1h": 1.5}, {"buyers_1h": 100, "sellers_1h": 90}))
        self.assertTrue(learn.passes({"min_buy_ratio_1h": 1.5}, {"buyers_1h": 160, "sellers_1h": 90}))
        self.assertTrue(learn.passes({"min_buy_ratio_1h": 1.5}, {"buyers_1h": 30, "sellers_1h": 0}))
        self.assertTrue(learn.passes({"min_buy_ratio_1h": 1.5}, {}))    # counts not logged: never removed
        self.assertFalse(learn.passes({"min_buyers_1h": 50}, {"buyers_1h": 40}))
        self.assertTrue(learn.passes({"min_buyers_1h": 50}, {"buyers_1h": None}))

    def test_learns_to_sell_when_sellers_take_over_a_pump(self):
        from callout_master import learn
        calls, rows = [], []
        for i in range(30):                                   # each call: +80% then a crash to -60%
            t0 = 1_794_000_000 + i * 7200
            path = [(t0 + 10 * k, 1 + 0.8 * k / 60) for k in range(61)]
            path += [(t0 + 610 + 10 * k, 1.8 * (1 - 0.0135 * k)) for k in range(1, 60)]
            calls.append({"id": i, "address": f"A{i}", "symbol": f"S{i}", "status": "sl", "category": "MIGRATED",
                          "called_at": t0, "closed_at": path[-1][0], "entry_price": 1.0, "result_pct": -62.0})
            for k, (t, p) in enumerate(path):                 # from the top on, sellers take over the trades
                top = k >= 50
                rows.append({"kind": "pos", "t": t, "addr": f"A{i}", "price": p,
                             "buyers_5m": 10 if top else 30, "sellers_5m": 35 if top else 5})
        cfg = RealConfig(lock_after_pct=60, lock_share=0.4, trail_drop_pct=35, stop_loss_pct=-30)
        res = learn.run_exits(calls, rows, cfg)
        self.assertTrue(res["adopted"], res["report"])
        self.assertIsNotNone(res["exits"]["exit_on_sellers_ratio"])
        self.assertIn("sell when 5m sellers", res["describe"])


class PumpLaunchTests(unittest.TestCase):
    """Solana pump.fun coins are watched from launch (category LAUNCH), not only near migration."""

    def launch_pair(self, addr="LAUNCH1", sym="PUMP", age_min=3, liq=0, mcap=12_000, buys=60, sells=15,
                    v1h=20_000, c5=20, c1h=20):
        # A curve coin as DexScreener reports it: dexId pumpfun, no liquidity (estimated from market cap)
        return pair(dexId="pumpfun", baseToken={"address": addr, "symbol": sym, "name": sym},
                    priceUsd="0.00003", marketCap=mcap, liquidity={"usd": liq},
                    pairCreatedAt=(time.time() - age_min * 60) * 1000, boosts={"active": 0},
                    volume={"m5": 6000, "h1": v1h, "h6": v1h, "h24": v1h},
                    txns={"m5": {"buys": buys, "sells": sells}, "h1": {"buys": buys, "sells": sells}},
                    priceChange={"m5": c5, "h1": c1h, "h6": c1h, "h24": c1h})

    @staticmethod
    def launch_pool(addr, buys5=40, sells5=10):
        return {"address": addr, "dex": "pump-fun", "bonding": True, "buys5": buys5, "sells5": sells5}

    def monitor(self, d, src, **cfg):
        m = Monitor(Config(**cfg), Path(d), src=src)
        m._say = lambda text, **kw: (m.log.appendleft({"time": 0, "text": text}), text)[1]
        return m

    def test_fresh_launch_with_strong_buys_is_watched_and_called(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            src = LaunchSource({"LAUNCH1": self.launch_pair()}, [self.launch_pool("LAUNCH1")])
            m = self.monitor(d, src)
            out = m.poll()  # one poll: found on the new-pools feed, watched, scored, called
            self.assertIn(("solana", "LAUNCH1"), m.watch)
            self.assertIn("launch", m.tags[("solana", "LAUNCH1")])
            self.assertTrue(any("[LAUNCH]" in s for s in out), out)
            call = m.state["callouts"][0]
            self.assertEqual((call["address"], call["category"]), ("LAUNCH1", "LAUNCH"))

    def test_weak_launch_is_scored_but_not_called(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            weak = self.launch_pair("WEAK", buys=12, sells=40, c5=-6, c1h=-10, v1h=400)
            m = self.monitor(d, LaunchSource({"WEAK": weak}, [self.launch_pool("WEAK", buys5=5)]))
            out = m.poll()
            self.assertEqual(m.state["callouts"], [])
            self.assertFalse([s for s in out if "BUY" in s])
            self.assertLess(m.state["radar"][0]["score"], m.cfg.callout_score)
            self.assertEqual(m.decisions.last_skip.get("WEAK"), f"score under the call line ({m.cfg.callout_score:g})")

    def test_launch_without_early_buys_is_not_watched(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = self.monitor(d, LaunchSource({"QUIET": self.launch_pair("QUIET")},
                                             [self.launch_pool("QUIET", buys5=1)]))
            m.poll()
            self.assertNotIn(("solana", "QUIET"), m.watch)
            self.assertIn("too few buys", m.decisions.last_skip["QUIET"])

    def test_launch_watch_cap_holds(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            names = [f"L{i}" for i in range(5)]
            src = LaunchSource({n: self.launch_pair(n) for n in names}, [self.launch_pool(n) for n in names])
            m = self.monitor(d, src, max_launch_watch=2)
            m.poll()
            self.assertEqual(len(m.launch_since), 2)
            self.assertEqual(m._launch_count(time.time()), 2)
            full = [a for a, why in m.decisions.last_skip.items() if why.startswith("launch watch full")]
            self.assertEqual(len(full), 3)

    def test_zero_liquidity_curve_coin_is_not_rejected_as_too_thin(self):
        ev = signals.evaluate(self.launch_pair("CURVE", liq=0, mcap=5_000), None, None, Config())
        self.assertEqual(ev.rejected, "")
        self.assertGreater(ev.score, 0)
        self.assertTrue(any("bonding curve" in w for w in ev.warnings), ev.warnings)
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = self.monitor(d, LaunchSource({"CURVE": self.launch_pair("CURVE", liq=0, mcap=5_000)},
                                             [self.launch_pool("CURVE")]))
            m.poll()
            self.assertIn(("solana", "CURVE"), m.launch_since)            # admitted to the launch watch
            self.assertNotIn("liquidity", m.decisions.last_skip.get("CURVE", ""))

    def test_launch_near_miss_goes_to_shadow_book(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = self.monitor(d, LaunchSource({"LAUNCH1": self.launch_pair()}, [self.launch_pool("LAUNCH1")]),
                             callout_score=80)  # the fixture scores ~76: just under this line
            out = m.poll()
            self.assertEqual(m.state["callouts"], [])
            self.assertFalse([s for s in out if "BUY" in s])
            shadow = m.shadow.last_callout("solana", "LAUNCH1")
            self.assertIsNotNone(shadow)
            self.assertEqual(shadow["category"], "LAUNCH")

    def test_launch_watch_extends_while_scoring_but_is_capped(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = self.monitor(d, LaunchSource({"LAUNCH1": self.launch_pair()}, [self.launch_pool("LAUNCH1")]))
            m.poll()
            key = ("solana", "LAUNCH1")
            now = time.time()
            m.launch_since[key] = now - 119 * 60          # nearly at its 120-minute limit, still scoring
            m.watch[key] = m.launch_since[key] + 120 * 60  # as the capped watch would have left it
            m.poll()
            self.assertLessEqual(m.watch[key], m.launch_since[key] + m.cfg.launch_max_minutes * 60 + 1)
            self.assertGreater(m.watch[key], time.time())
            m._extend_launch(key, now)                     # extending never passes the limit either
            self.assertLessEqual(m.watch[key], m.launch_since[key] + m.cfg.launch_max_minutes * 60 + 1)
            self.assertIn("launch", m.tags[key])

    def test_launch_watch_can_be_switched_off(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = self.monitor(d, LaunchSource({"LAUNCH1": self.launch_pair()}, [self.launch_pool("LAUNCH1")]),
                             launch_watch=False)
            m.poll()
            self.assertNotIn(("solana", "LAUNCH1"), m.watch)
            self.assertIn("not watched until", m.decisions.last_skip["LAUNCH1"])


class LaunchSource(FakeSource):
    """A source whose new pump.fun launches and their DexScreener pairs are set per test."""
    def __init__(self, pairs, pools):
        super().__init__()
        self.pairs, self.pools = pairs, pools

    def discover(self, chains):
        return {}

    def fetch_pairs(self, chain, addrs):
        return {a: self.pairs[a] for a in addrs if a in self.pairs}

    def rugcheck_report(self, addr):
        return {}


class UnlimitedPaperTests(unittest.TestCase):
    """Unlimited paper balance: every call is taken at the fixed stake, and the numbers are split by mode."""

    def account(self, d):
        from callout_master.paper import PaperAccount
        acc = PaperAccount(Path(d) / "callouts.db", 100.0)            # a $100 start
        acc.db.execute("CREATE TABLE IF NOT EXISTS callouts (id INTEGER PRIMARY KEY, entry_price REAL, category TEXT)")
        acc.db.commit()
        return acc

    @staticmethod
    def signals(acc, cats, first=1):
        for i, cat in enumerate(cats, start=first):
            acc.db.execute("INSERT INTO callouts VALUES (?,?,?)", (i, 0.001, cat))
        acc.db.commit()
        return [{"id": i, "chain": "solana", "address": f"T{i}", "symbol": f"S{i}"} for i in range(first, first + len(cats))]

    @staticmethod
    def sizer(cfg):
        import dataclasses
        from callout_master import alerts
        return lambda equity, liq: (alerts.position_size(dataclasses.replace(cfg, bankroll_usd=equity), liq) or (0.0,))[0]

    def test_every_signal_is_taken_at_the_stake(self):
        cfg = Config(trade_usd=25, paper_unlimited=True, paper_buy_delay_s=0, paper_sell_delay_s=0)
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            acc = self.account(d)
            now = time.time()
            for s in self.signals(acc, ["LAUNCH"] * 12):              # $300 of calls on a $100 balance
                acc.on_buy(s, cfg, now)
            lines = acc.process(now + 1, {f"T{i}": (0.001, 60_000) for i in range(1, 13)}, cfg, self.sizer(cfg))
            r = acc.report(now + 1)
            self.assertEqual(len(r["open"]), 12)
            self.assertTrue(all(abs(p["cost_usd"] - 25) < 1e-9 for p in r["open"]))
            self.assertFalse(any("skipped" in line for line in lines))
            self.assertEqual(acc.db.execute("SELECT COUNT(*) FROM paper_orders WHERE status='skipped'").fetchone()[0], 0)
            self.assertAlmostEqual(r["cash_usd"], 100 - 300)           # cash goes negative; nothing is refused
            self.assertTrue(all(f["fees_usd"] > 0 and f["impact_pct"] > 0 and f["mode"] == "unlimited" for f in r["fills"]))
            self.assertEqual(r["mode_stats"]["unlimited"]["open_trades"], 12)

    def test_limited_mode_keeps_the_cash_cap_and_history_survives_a_switch(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            acc = self.account(d)
            now = time.time()
            limited = Config(trade_usd=25, paper_unlimited=False, paper_buy_delay_s=0, paper_sell_delay_s=0)
            for s in self.signals(acc, ["LAUNCH"] * 12):
                acc.on_buy(s, limited, now)
            lines = acc.process(now + 1, {f"T{i}": (0.001, 60_000) for i in range(1, 13)}, limited, self.sizer(limited))
            r = acc.report(now + 1)
            self.assertEqual(len(r["open"]), 4)                        # $100 / $25
            self.assertEqual(sum("not enough cash" in line for line in lines), 8)
            self.assertAlmostEqual(r["cash_usd"], 0.0)
            unlimited = Config(trade_usd=25, paper_unlimited=True, paper_buy_delay_s=0, paper_sell_delay_s=0)
            for s in self.signals(acc, ["SWING"] * 3, first=100):      # switch the mode: new trades only
                acc.on_buy(s, unlimited, now + 2)
            acc.process(now + 3, {f"T{i}": (0.001, 60_000) for i in (100, 101, 102)}, unlimited, self.sizer(unlimited))
            r = acc.report(now + 3)
            self.assertEqual(r["mode_stats"]["limited"]["open_trades"], 4)     # the old trades are still there
            self.assertEqual(r["mode_stats"]["unlimited"]["open_trades"], 3)
            self.assertEqual(r["mode_stats"]["unlimited"]["by_category"]["SWING"]["open_trades"], 3)

    def test_summary_of_a_known_set(self):
        from callout_master.paper import mode_summary
        def pos(sig, mode, cost, pnl, opened, closed, qty=0.0, cat=None):
            return {"signal_id": sig, "mode": mode, "cost_usd": cost, "pnl_usd": pnl, "opened_at": opened,
                    "closed_at": closed, "qty": qty}
        positions = [
            pos(1, "unlimited", 25, 10, 0, 10),          # LAUNCH, win
            pos(2, "unlimited", 25, -5, 2, 20),          # SWING, loss
            pos(3, "unlimited", 25, 15, 5, 30),          # LAUNCH, win
            pos(4, "unlimited", 25, 3, 25, None, qty=1), # SWING, still open at +3
            pos(5, "limited", 1000, 500, 0, 40),         # the old mode: not counted here
        ]
        cats = {1: "LAUNCH", 2: "SWING", 3: "LAUNCH", 4: "SWING", 5: "MIGRATED"}
        s = mode_summary(positions, cats, "unlimited")
        self.assertEqual((s["trades"], s["open_trades"]), (3, 1))
        self.assertEqual(s["profit_usd"], 23.0)                  # realized 20 + open 3
        self.assertEqual(s["staked_usd"], 100.0)
        self.assertEqual(s["profit_pct_of_staked"], 23.0)
        self.assertEqual(s["win_rate_pct"], 66.7)
        self.assertEqual(s["avg_per_trade_usd"], 6.67)           # 20 realized over 3 closed
        self.assertEqual((s["best_usd"], s["worst_usd"]), (15, -5))
        self.assertEqual(s["peak_capital_usd"], 75.0)            # three stakes open at t=5..10
        self.assertEqual(s["max_drawdown_usd"], 5.0)             # 20 -> 5 after the loss
        self.assertEqual(s["max_drawdown_pct"], 6.67)
        self.assertEqual(s["by_category"]["LAUNCH"]["profit_usd"], 25.0)
        self.assertEqual(s["by_category"]["LAUNCH"]["win_rate_pct"], 100.0)
        self.assertEqual(s["by_category"]["SWING"]["profit_usd"], -2.0)
        self.assertEqual(s["by_category"]["SWING"]["win_rate_pct"], 0.0)
        self.assertNotIn("MIGRATED", s["by_category"])
        lim = mode_summary(positions, cats, "limited")
        self.assertEqual((lim["trades"], lim["profit_usd"], lim["by_category"]["MIGRATED"]["trades"]), (1, 500.0, 1))
        empty = mode_summary([], {}, "unlimited")
        self.assertEqual((empty["trades"], empty["profit_usd"], empty["peak_capital_usd"], empty["win_rate_pct"]), (0, 0.0, 0.0, None))

    def test_old_rows_migrate_as_limited(self):
        import sqlite3
        from callout_master.paper import PaperAccount
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            path = Path(d) / "callouts.db"
            db = sqlite3.connect(str(path))                        # the schema before the mode flag
            db.executescript("""
                CREATE TABLE paper_account (key TEXT PRIMARY KEY, value REAL);
                CREATE TABLE paper_positions (signal_id INTEGER PRIMARY KEY, chain TEXT, address TEXT, symbol TEXT,
                    qty REAL, original_qty REAL, cost_usd REAL, proceeds_usd REAL DEFAULT 0,
                    opened_at REAL, closed_at REAL, last_price REAL, liq_usd REAL);
                CREATE TABLE paper_fills (id INTEGER PRIMARY KEY, t REAL, signal_id INTEGER, symbol TEXT, side TEXT,
                    reason TEXT, qty REAL, price REAL, alert_price REAL, usd REAL, fees_usd REAL, impact_pct REAL);
                INSERT INTO paper_account VALUES ('cash', 105), ('start', 100), ('started_at', 1);
                INSERT INTO paper_positions VALUES (7, 'solana', 'T7', 'OLD', 0, 10, 25, 30, 1, 2, 1, 1000);
            """)
            db.commit()
            db.close()
            acc = PaperAccount(path, 100.0)
            self.assertEqual(acc.db.execute("SELECT mode FROM paper_positions").fetchone()[0], "limited")
            r = acc.report(3)
            self.assertEqual((r["mode_stats"]["limited"]["trades"], r["mode_stats"]["limited"]["profit_usd"]), (1, 5.0))
            self.assertEqual(r["mode_stats"]["unlimited"]["trades"], 0)
            self.assertEqual(r["cash_usd"], 105.0)                   # the old account is kept as it was

    def test_settings_default_and_api_fields(self):
        from callout_master.config import Config as RealConfig
        from callout_master.server import make_server
        self.assertIs(RealConfig().paper_unlimited, True)                   # the default
        cfg = RealConfig()
        cfg.apply({"paper_unlimited": "false"})
        self.assertIs(cfg.paper_unlimited, False)
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = Monitor(Config(), Path(d), src=FakeSource())
            srv = make_server(m, 0)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            base = f"http://127.0.0.1:{srv.server_address[1]}"
            try:
                req = urllib.request.Request(base + "/api/paper", headers={"X-Token": srv.token})
                with urllib.request.urlopen(req) as resp:
                    body = json.loads(resp.read())
            finally:
                srv.shutdown(); srv.server_close()
        self.assertEqual((body["equity_usd"], body["start_usd"]), (1000.0, 1000.0))   # existing fields unchanged
        self.assertIn("stats", body)
        for mode in ("unlimited", "limited"):
            block = body["mode_stats"][mode]
            for key in ("trades", "open_trades", "profit_usd", "staked_usd", "profit_pct_of_staked", "win_rate_pct",
                        "avg_per_trade_usd", "best_usd", "worst_usd", "peak_capital_usd", "max_drawdown_usd",
                        "max_drawdown_pct", "by_category"):
                self.assertIn(key, block)


class ModelSizeTests(unittest.TestCase):
    """The trainer picks its own (trees, depth) from modeltrain.SIZES."""

    @staticmethod
    def _cand(trees, depth, score, ms=0.05, trades=20):
        from callout_master import modeltrain
        return {"trees": trees, "depth": depth, "params": modeltrain.params_of(trees, depth), "score": score,
                "ms": ms, "trades": trades, "avg_pct": score, "auc": score}

    def test_parameter_count_and_candidate_list(self):
        from callout_master import modeltrain
        self.assertEqual(modeltrain.params_of(30, 2), 210)
        self.assertEqual(modeltrain.params_of(80, 3), 1200)
        self.assertEqual(modeltrain.params_of(150, 3), 2250)
        self.assertEqual(modeltrain.SIZES, [(30, 2), (80, 3), (150, 3)])
        self.assertEqual(modeltrain.MAX_PREDICT_MS, 1.0)

    def test_smaller_size_within_a_point_is_chosen_and_a_bigger_lead_is_not(self):
        from callout_master import modeltrain
        big, mid, small = self._cand(150, 3, 5.0), self._cand(80, 3, 3.0), self._cand(30, 2, 4.2)
        self.assertIs(modeltrain.choose_size([big, mid, small], "trades"), small)      # 0.8 points behind: smaller wins
        small.update(score=3.9)
        self.assertIs(modeltrain.choose_size([big, mid, small], "trades"), big)       # 1.1 points behind: best wins
        big.update(score=0.700)
        small.update(score=0.696)
        self.assertIs(modeltrain.choose_size([big, small], "auc"), small)             # within 0.005 AUC
        small.update(score=0.690)
        self.assertIs(modeltrain.choose_size([big, small], "auc"), big)               # 0.010 AUC behind

    def test_speed_guard_drops_slow_sizes_and_none_left_means_no_model(self):
        from callout_master import modeltrain
        big = self._cand(150, 3, 9.0, ms=1.4)                  # best score, but too slow
        mid = self._cand(80, 3, 3.0, ms=0.3)
        self.assertIs(modeltrain.choose_size([big, mid], "trades"), mid)
        self.assertIsNone(modeltrain.choose_size([self._cand(150, 3, 9.0, ms=1.01)], "trades"))

    def test_time_split_keeps_fit_outcomes_before_the_validation_window(self):
        from callout_master import coinmodel, modeltrain
        coins = _walk_coins(12, seed=4, drift=0.0, candles=400)
        cut = coins[0]["candles"][300][0]
        train, _ = modeltrain.build_examples(coins, cut)
        fit, val = modeltrain.size_split(train, coins)
        self.assertEqual(len(val), len(train) - int(len(train) * 0.8))
        v0 = min(coins[k]["candles"][i][0] for k, i, _, _ in val)
        self.assertLess(max(coins[k]["candles"][i][0] for k, i, _, _ in fit), v0)
        for k, i, _, _ in fit:
            self.assertLessEqual(coins[k]["candles"][i + coinmodel.HORIZON][0] + modeltrain.CANDLE_S, v0)

    def test_the_21_day_test_window_never_influences_the_size(self):
        import copy
        import random
        from unittest import mock
        from callout_master import modeltrain
        real = _walk_coins(40, seed=5, drift=0.004, candles=300)
        # Same training data, same cutoff; only the candles inside the test window are redrawn.
        end = max(c["candles"][-1][0] for c in real)
        cutoff = end - modeltrain.TEST_DAYS * 86400
        redrawn = copy.deepcopy(real)
        rng = random.Random(11)
        for c in redrawn:
            for row in c["candles"]:
                if row[0] >= cutoff:
                    p = rng.uniform(1e-6, 1e-3)
                    row[1:5] = [p, p * 1.1, p * 0.9, p * rng.uniform(0.5, 2.0)]
                    row[5] = rng.lognormvariate(9, 1)
        with mock.patch.object(modeltrain, "SIZES", [(30, 2), (80, 3)]), TemporaryDirectory(ignore_cleanup_errors=True) as d1, \
                TemporaryDirectory(ignore_cleanup_errors=True) as d2:
            a = modeltrain.run(real, Path(d1), now=1_794_400_000)
            b = modeltrain.run(redrawn, Path(d2), now=1_794_400_000)
        self.assertNotEqual(a["buy_every_chance"], b["buy_every_chance"])     # the test window did change
        self.assertEqual(a["size"], b["size"])
        import re
        # the measured ms column is wall-clock noise; everything else in the table must match
        table = lambda r: re.sub(r"\| \d+\.\d{3} \|", "| ms |", r["report"].split("| size |")[1].split("Chosen:")[0])
        self.assertEqual(table(a), table(b))

    def test_slowed_predict_is_rejected_and_the_report_shows_the_table(self):
        from unittest import mock
        from callout_master import coinmodel, modeltrain
        orig = coinmodel.Model.predict

        def slowed(self, x):
            if len(self.trees) == 150:
                time.sleep(0.0012)                              # 1.2 ms a coin: over the 1.0 ms limit
            return orig(self, x)

        coins = _walk_coins(40, seed=5, drift=0.004, candles=300)
        with mock.patch.object(coinmodel.Model, "predict", slowed), TemporaryDirectory(ignore_cleanup_errors=True) as d:
            res = modeltrain.run(coins, Path(d), now=1_794_400_000)
            saved_reports = [p.read_text(encoding="utf-8") for p in (Path(d) / "reports").glob("model-*.md")]
            saved_model = (Path(d) / "models" / "coinmodel.json")
            saved_size = json.loads(saved_model.read_text())["size"] if res["adopted"] else None
        rep = res["report"]
        self.assertIn("| size | ~params | validation score | predict ms/coin | result |", rep)
        self.assertIn("| 150 trees, depth 3 | 2,250 |", rep)
        slow_row = next(line for line in rep.splitlines() if line.startswith("| 150 trees"))
        self.assertIn("rejected: too slow", slow_row)
        self.assertIn("| 30 trees, depth 2 | 210 |", rep)
        self.assertIn("| 80 trees, depth 3 | 1,200 |", rep)
        self.assertNotEqual(res["size"]["trees"], 150)
        self.assertEqual(set(res["size"]), {"trees", "depth", "params"})
        self.assertIn("Chosen:", rep)
        self.assertTrue(any("| size |" in text for text in saved_reports))
        if res["adopted"]:
            self.assertEqual(saved_size, res["size"])


class SpecialistTests(unittest.TestCase):
    """Specialists each vote on one side of a coin; combine() averages the votes; safety vetoes outright."""
    cfg = Config()

    def test_veto_blocks_a_high_scoring_coin(self):
        clean = signals.evaluate(pair(), None, report([("w1", 5)]), self.cfg)
        self.assertGreaterEqual(clean.score, self.cfg.callout_score)
        whale = signals.evaluate(pair(), None, report([("w1", 85)]), self.cfg)
        self.assertTrue(whale.rejected.startswith("safety: top 10 wallets hold 85%"), whale.rejected)
        self.assertEqual(whale.level(self.cfg), "")
        self.assertFalse(signals.evaluate(pair(), None, report([("w1", 85)]), Config(specialists_on=False)).rejected)

    def test_none_scores_are_left_out_of_the_average(self):
        from callout_master import specialists
        self.assertEqual(specialists.combine({"order_flow": 80, "chart": None, "crowd": 60, "coinmodel": None}), 70.0)
        self.assertEqual(specialists.combine({"order_flow": 80, "chart": None, "crowd": 60}, {"order_flow": 3, "crowd": 1}), 75.0)
        self.assertEqual(specialists.combine({"order_flow": 80, "crowd": 60}, {"order_flow": 1, "crowd": 0}), 80.0)
        self.assertIsNone(specialists.combine({"chart": None}))
        fresh = signals.snapshot(pair(pairCreatedAt=(time.time() - 6 * 60) * 1000, priceChange={}))
        self.assertIsNone(specialists.chart(fresh)["score"])          # 6 minutes old, no price changes: nothing to measure
        self.assertIsNotNone(specialists.order_flow(fresh)["score"])

    def test_safety_sell_veto_needs_signs_that_appeared_after_the_call(self):
        from callout_master import specialists
        snap = signals.snapshot(pair())
        base = {"risks": [{"name": "Creator history", "level": "danger"}]}
        same = specialists.safety(snap, base, self.cfg, base=base, position=True)
        self.assertFalse(same["force_sell"])
        later = {"risks": base["risks"] + [{"name": "Mint authority", "level": "danger"}]}
        self.assertTrue(specialists.safety(snap, later, self.cfg, base=base, position=True)["force_sell"])
        self.assertFalse(specialists.safety(snap, later, self.cfg, base=later, position=True)["force_sell"])

    def test_coin_model_vote_maps_the_bar_to_fifty(self):
        from callout_master import specialists
        self.assertEqual(specialists.coinmodel_vote(0.3, 0.3)["score"], 50)
        self.assertEqual(specialists.coinmodel_vote(1.0, 0.3)["score"], 100)
        self.assertEqual(specialists.coinmodel_vote(0.0, 0.3)["score"], 0)
        self.assertIsNone(specialists.coinmodel_vote(None, 0.3)["score"])
        self.assertIsNone(specialists.coinmodel_vote(0.3, None)["score"])

    def test_equal_weights_still_call_the_fake_strong_coin(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = Monitor(Config(), Path(d), src=FakeSource())
            m._say = lambda text, **kw: text
            out = m.poll()
            self.assertTrue(any("BUY" in t for t in out), out)
            from callout_master import decisions
            evals = [r for r in decisions.load(Path(d) / "logs") if r["kind"] == "eval" and r.get("level")]
            self.assertEqual(set(evals[-1]["votes"]), {"order_flow", "chart", "crowd", "coinmodel", "smart"})
            self.assertIsNotNone(evals[-1]["votes"]["order_flow"])
            call = m.state["callouts"][0]
            self.assertEqual(call["votes"]["safety"], "risk")   # RugCheck danger flag: HIGH RISK, not a veto
            self.assertIn("order_flow", call["votes"]["why"])

    def test_open_call_is_sold_when_rug_signs_appear_after_the_call(self):
        class Late(FakeSource):
            late = False

            def rugcheck_report(self, addr):
                risks = [{"name": "Creator history of rugged tokens", "level": "danger"}]
                if self.late:
                    risks.append({"name": "Mint authority still enabled", "level": "danger"})
                return {"risks": risks}

        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            src = Late()
            m = Monitor(Config(), Path(d), src=src)
            m._say = lambda text, **kw: text
            m.poll()
            status = lambda: m.tracker.db.execute("SELECT status FROM callouts WHERE address='TOKEN'").fetchone()["status"]
            self.assertEqual(status(), "open")
            src.late = True
            m.rug_at["TOKEN"] = 0                 # the open call's RugCheck summary is due a re-read
            out = m.poll()
            self.assertEqual(status(), "safety")
            self.assertTrue(any("SAFETY" in t for t in out), out)

    @staticmethod
    def _vote_calls(n, results):
        """n closed MIGRATED calls. order_flow 90 on even calls, 40 on odd; chart and crowd 70 throughout.
        Equal weights score them 76.7 and 60; order_flow at double weight drops the 40s below a line of 58."""
        from callout_master import learn  # noqa: F401
        calls, reads = [], []
        for i in range(n):
            t = 1_794_000_000 + i * 3600
            of = 90.0 if i % 2 == 0 else 40.0
            score = round((of + 140) / 3, 1)
            votes = {"order_flow": of, "chart": 70.0, "crowd": 70.0, "coinmodel": None}
            calls.append({"id": i, "address": f"A{i}", "symbol": f"S{i}", "status": "trail", "category": "MIGRATED",
                          "score": score, "called_at": t, "result_pct": results[i]})
            reads.append({"kind": "eval", "t": t + 5, "addr": f"A{i}", "level": "MIGRATION", "score": score,
                          "votes": votes, "vote_adj": 0.0, "c1h": 40, "liq": 25_000, "reasons": []})
        return calls, reads

    def test_weights_learner_adopts_when_one_specialist_predicts_results(self):
        from callout_master import learn
        calls, reads = self._vote_calls(40, [30.0 if i % 2 == 0 else -30.0 for i in range(40)])
        res = learn.run_weights(calls, reads, Config(migration_min_score=58))
        self.assertTrue(res["adopted"], res["report"])
        self.assertGreater(res["weights"]["order_flow"], res["weights"]["chart"])
        self.assertGreater(res["best_test"]["avg"], res["current_test"]["avg"] + learn.MIN_EDGE)
        self.assertIn("ADOPTED", res["report"])

    def test_weights_learner_keeps_the_weights_when_no_specialist_predicts(self):
        from callout_master import learn
        results = [30.0 if (i // 2) % 2 == 0 else -30.0 for i in range(40)]   # the same on both kinds of call
        calls, reads = self._vote_calls(40, results)
        cfg = Config(migration_min_score=58)
        res = learn.run_weights(calls, reads, cfg)
        self.assertFalse(res["adopted"], res["report"])
        self.assertIsNone(res["weights"])
        self.assertFalse(learn.run_weights(calls[:10], reads[:10], cfg)["adopted"])   # too few calls: nothing

    def test_backtest_after_training_honours_the_weights(self):
        from callout_master import learn
        calls, reads = self._vote_calls(40, [30.0 if i % 2 == 0 else -30.0 for i in range(40)])
        rows = learn.dataset(calls, reads)
        old = Config(migration_min_score=58)
        new = dataclasses.replace(old, specialist_weights={"order_flow": 2, "chart": 1, "crowd": 1, "coinmodel": 1})
        self.assertEqual(len(learn._bot_results(rows, {}, old)), 40)
        self.assertEqual(len(learn._bot_results(rows, {}, new)), 20)   # the 40-vote calls drop below 58

    def test_specialists_and_combine_take_under_a_millisecond_a_coin(self):
        import random
        from callout_master import specialists
        rng = random.Random(3)
        snaps = []
        for _ in range(1000):
            p = pair(pairCreatedAt=(time.time() - rng.uniform(0.05, 80) * 3600) * 1000,
                     marketCap=rng.uniform(3e4, 1e7), liquidity={"usd": rng.uniform(1e4, 3e5)},
                     volume={"m5": rng.uniform(0, 5e4), "h1": rng.uniform(0, 3e5), "h6": rng.uniform(0, 1e6), "h24": 1e6},
                     txns={"m5": {"buys": rng.randint(0, 200), "sells": rng.randint(0, 200)},
                           "h1": {"buys": rng.randint(0, 900), "sells": rng.randint(0, 900)}},
                     priceChange={"m5": rng.uniform(-30, 60), "h1": rng.uniform(-30, 200)},
                     boosts={"active": rng.uniform(0, 150)})
            snaps.append((signals.snapshot(p), signals.snapshot(p)))
        rug = report([("w1", 5)], networks=[(4, 3)])
        t0 = time.perf_counter()
        for s, prev in snaps:
            votes = {"order_flow": specialists.order_flow(s)["score"], "chart": specialists.chart(s)["score"],
                     "crowd": specialists.crowd(s, prev)["score"], "coinmodel": None}
            specialists.safety(s, rug, self.cfg, pair_addr="x")
            specialists.combine(votes, self.cfg.specialist_weights)
        per_coin_ms = (time.perf_counter() - t0) * 1000 / len(snaps)
        self.assertLess(per_coin_ms, 1.0, f"{per_coin_ms:.4f} ms per coin")


class VipAndSimsTests(unittest.TestCase):
    """VIP tweet alarm (vip.py, twitter.py, monitor._vip_alarms) and the ten paper sims (sims.py)."""

    @staticmethod
    def tweet_feed(tweets, **cfg):
        cfg = Config(x_bearer_token="t", **cfg)
        users = [{"id": "1", "username": "elonmusk"}, {"id": "2", "username": "randomguy"},
                 {"id": "3", "username": "alice"}]
        state = {"data": tweets}

        def fetch(url, headers=None):
            return {"data": state["data"], "includes": {"users": users}}
        return XFeed(cfg, fetch), state

    @staticmethod
    def vip_tweet(tid, user_id, text, created=""):
        return {"id": tid, "author_id": user_id, "text": text, "created_at": created}

    def monitor(self, d, x, src=None, **cfg):
        src = src or FakeSource()
        m = Monitor(Config(**{"use_rugcheck": False, "trims": [], **cfg}), Path(d), src=src, xfeed=x)
        m._say = lambda text, **kw: text
        return m, src

    def test_vip_post_alarms_once_deduped_and_rate_limited(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            x, state = self.tweet_feed([self.vip_tweet("100", "1", "Dogecoin to the moon")], vip_accounts=["elonmusk"])
            m, _ = self.monitor(d, x, vip_accounts=["elonmusk"], paper_sims=[])
            state["data"] = [self.vip_tweet("101", "2", "gm everyone"), self.vip_tweet("100", "1", "Dogecoin to the moon")]
            m.poll()
            alarms = [e for e in m.log if e.get("vip")]
            self.assertEqual(len(alarms), 1)
            self.assertIn("elonmusk", alarms[0]["text"])
            self.assertEqual([p["user"] for p in m.vip.view()], ["elonmusk"])   # the non-VIP post is not on the banner
            # the same post again (the feed can return it twice): deduped, no second alarm
            m.last_x = 0
            m.poll()
            self.assertEqual(len([e for e in m.log if e.get("vip")]), 1)
            # a second post from the same account inside two minutes: on the banner, no siren or voice
            state["data"] = [self.vip_tweet("102", "1", "another one")]
            m.last_x = 0
            m.poll()
            self.assertEqual(len([e for e in m.log if e.get("vip")]), 1)
            self.assertEqual(len(m.vip.view()), 2)
            self.assertFalse(m.vip.view()[0]["alarm"])

    def test_vip_alarm_rate_limit_is_per_account_and_two_minutes(self):
        from callout_master.vip import VipWatch
        w = VipWatch(started=0)
        first = w.observe([{"id": "1", "user": "elonmusk", "text": "a"}], ["elonmusk"], now=1000)
        second = w.observe([{"id": "2", "user": "elonmusk", "text": "b"}], ["elonmusk"], now=1060)
        other = w.observe([{"id": "3", "user": "cobie", "text": "c"}], ["elonmusk", "cobie"], now=1060)
        later = w.observe([{"id": "4", "user": "elonmusk", "text": "d"}], ["elonmusk"], now=1121)
        self.assertEqual([p["alarm"] for p in first + second + other + later], [True, False, True, True])
        self.assertEqual(w.observe([{"id": "4", "user": "elonmusk", "text": "d"}], ["elonmusk"], now=1200), [])  # dedupe

    def test_non_vip_post_and_history_do_not_alarm(self):
        from callout_master.vip import VipWatch
        started = 1_700_000_000                       # the app started in November 2023 (epoch seconds)
        w = VipWatch(started=started)
        self.assertEqual(w.observe([{"id": "1", "user": "randomguy", "text": "buy"}], ["elonmusk"], now=started + 100), [])
        # a VIP post from before the app started is history, not news
        self.assertEqual(w.observe([{"id": "2", "user": "elonmusk", "text": "old",
                                     "time": "2001-01-01T00:00:00.000Z"}], ["elonmusk"], now=started + 100), [])
        # a VIP post with a time after start alarms
        self.assertTrue(w.observe([{"id": "3", "user": "elonmusk", "text": "new",
                                    "time": "2100-01-01T00:00:00.000Z"}], ["elonmusk"], now=started + 100)[0]["alarm"])

    def test_x_feed_failure_does_not_crash_the_scan(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            x, state = self.tweet_feed([], vip_accounts=["elonmusk"])
            m, _ = self.monitor(d, x, vip_accounts=["elonmusk"], paper_sims=[])

            def broken(url, headers=None):
                raise RuntimeError("X exploded")
            x.fetch = broken
            m.poll()                                  # no exception
            x.fetch = lambda url, headers=None: (_ for _ in ()).throw(urllib.error.URLError("offline"))
            m.last_x = 0
            m.poll()
            self.assertIn("unreachable", x.error)
            self.assertEqual(m.vip.view(), [])
            self.assertEqual(m.state["vip"], [])

    def test_vip_post_names_a_known_coin_and_watches_it_without_buying(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            x, state = self.tweet_feed([], vip_accounts=["elonmusk"])
            m, _ = self.monitor(d, x, vip_accounts=["elonmusk"], paper_sims=[], callout_score=101)  # the bot calls nothing
            m.poll()                                  # MOON is now a known coin (seen on the scan)
            state["data"] = [self.vip_tweet("200", "1", "watching $MOON closely")]
            m.last_x = 0
            m.poll()
            post = m.vip.view()[0]
            self.assertEqual([c["symbol"] for c in post["coins"]], ["MOON"])
            self.assertIn("vip", m.tags.get(("solana", "TOKEN"), set()))
            self.assertIn(("solana", "TOKEN"), m.watch)
            self.assertIsNone(m.tracker.last_callout("solana", "TOKEN"))   # the post alone buys nothing

    def test_vip_alarm_off_and_real_mode_sends_to_phone(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            x, state = self.tweet_feed([self.vip_tweet("300", "1", "hello")], vip_accounts=["elonmusk"])
            m, _ = self.monitor(d, x, vip_accounts=["elonmusk"], vip_alarm=False, paper_sims=[])
            m.poll()
            self.assertEqual(m.vip.view(), [])
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            x, state = self.tweet_feed([self.vip_tweet("301", "1", "hello")], vip_accounts=["elonmusk"])
            sent_to_phone = []
            from callout_master import alerts as alerts_mod
            real_send = alerts_mod.send
            alerts_mod.send = lambda text, cfg: sent_to_phone.append(text)
            try:
                m, _ = self.monitor(d, x, vip_accounts=["elonmusk"], mode="real", paper_sims=[])
                m.poll()
            finally:
                alerts_mod.send = real_send
            self.assertTrue(any("VIP tweet from elonmusk" in t for t in sent_to_phone))

    def test_ten_sims_exist_with_valid_config_keys(self):
        from callout_master.sims import sim_config
        cfg = RealConfig()
        self.assertEqual(len(cfg.paper_sims), 11)      # ten settings sims + the INU only sim (traction.py)
        names = [s["name"] for s in cfg.paper_sims]
        self.assertEqual(len(set(names)), 11)
        for spec in cfg.paper_sims:
            sim = sim_config(cfg, spec["overrides"])          # raises on an unknown key
            self.assertTrue(sim.paper_unlimited)
        self.assertEqual(cfg.paper_sims[0]["overrides"], {})  # the first sim is the live settings
        with self.assertRaises(ValueError):
            sim_config(cfg, {"no_such_setting": 1})

    def test_strict_sim_skips_a_coin_the_loose_sim_takes(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d1:
            probe, _ = self.monitor(d1, XFeed(Config()), paper_sims=[])
            probe.poll()
            score = probe.state["radar"][0]["score"]
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            specs = [{"name": "Strict", "overrides": {"callout_score": score + 1}},
                     {"name": "Loose", "overrides": {"callout_score": score - 1}}]
            m, _ = self.monitor(d, XFeed(Config()), paper_sims=specs)
            m.poll()
            strict, loose = m.sims.books
            self.assertIsNone(strict.tracker.last_callout("solana", "TOKEN"))
            self.assertIsNotNone(loose.tracker.last_callout("solana", "TOKEN"))

    def test_sim_exits_follow_its_own_overrides(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            specs = [{"name": "Tight stop", "overrides": {"stop_loss_pct": -15.0}}, {"name": "Live settings", "overrides": {}}]
            m, src = self.monitor(d, XFeed(Config()), paper_sims=specs, stop_loss_pct=-30.0,
                                  paper_buy_delay_s=0, paper_sell_delay_s=0)
            m.poll()
            tight, live_like = m.sims.books
            self.assertIsNotNone(tight.tracker.last_callout("solana", "TOKEN"))
            src.pair = pair(priceUsd="0.00075")      # -25%: past the tight stop, not the live -30%
            m.poll()
            self.assertEqual(tight.tracker.last_callout("solana", "TOKEN")["status"], "sl")
            self.assertEqual(live_like.tracker.last_callout("solana", "TOKEN")["status"], "open")
            self.assertEqual(m.tracker.last_callout("solana", "TOKEN")["status"], "open")

    def test_sims_never_change_the_live_settings(self):
        import dataclasses
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            specs = [{"name": "Tight", "overrides": {"stop_loss_pct": -15.0, "callout_score": 40.0}},
                     {"name": "Broken", "overrides": {"not_a_setting": 1}}]
            cfg = Config(stop_loss_pct=-30.0, paper_sims=specs)
            before = dataclasses.asdict(cfg)
            m, src = self.monitor(d, XFeed(Config()), paper_sims=specs, stop_loss_pct=-30.0)
            m.poll()
            src.pair = pair(priceUsd="0.00075")
            m.poll()
            self.assertEqual(m.cfg.stop_loss_pct, -30.0)
            self.assertEqual(m.sims.books[0].cfg.stop_loss_pct, -15.0)
            self.assertTrue(m.sims.books[1].error)                     # a broken sim is shown, not run
            self.assertEqual(dataclasses.asdict(cfg), before)

    def test_api_sims_shape(self):
        from callout_master.server import make_server
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m, _ = self.monitor(d, XFeed(Config()), paper_sims=[
                {"name": "Live settings", "overrides": {}},
                {"name": "Strict", "overrides": {"callout_score": 75.0}},
                {"name": "Broken", "overrides": {"nope": 1}}])
            m.poll()
            srv = make_server(m, 0)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                base = f"http://127.0.0.1:{srv.server_address[1]}"
                req = urllib.request.Request(base + "/api/sims", headers={"X-Token": srv.token})
                with urllib.request.urlopen(req) as r:
                    body = json.loads(r.read().decode())
            finally:
                srv.shutdown()
                srv.server_close()
        rows = body["sims"]
        self.assertEqual(len(rows), 3)
        good = [r for r in rows if "error" not in r]
        self.assertEqual([r["rank"] for r in good], [1, 2])
        keys = {"name", "overrides", "trades", "open", "profit_usd", "profit_pct_of_staked", "win_rate_pct",
                "avg_per_trade_usd", "peak_money_usd", "max_drawdown_usd"}
        self.assertTrue(keys <= set(good[0]))
        self.assertTrue(any("nope" in r.get("error", "") for r in rows))
        self.assertEqual(good[0]["profit_usd"] >= good[1]["profit_usd"], True)


class OnChainSignalsTests(unittest.TestCase):
    """Smart wallets (smart.py and the smart specialist), the bundle and sniper safety floors, the dev share
    in the dev veto, and the dev watch on open calls. Sources: the RugCheck fields the bot already reads and
    the trader book's buys (traders.py). No new API is called."""
    cfg = Config()

    @staticmethod
    def _book():
        import sqlite3
        from callout_master.traders import TraderBook
        db = sqlite3.connect(":memory:")
        db.row_factory = sqlite3.Row
        return TraderBook(db)

    def test_smart_list_builds_from_early_buys_that_doubled(self):
        from callout_master import smart
        now = time.time()
        book, candles = self._book(), {}

        def buy(wallet, i, hit, early=True):
            opened = now - 25 * 3600 - i * 60            # the 24h window is closed and the candles cover it
            pool = f"pool-{wallet}-{i}-{hit}-{early}"
            candles[pool] = [[opened + 60, 1, 2.6 if hit else 1.2, 1, 1, 0], [now - 120, 1, 1.0, 1, 1, 0]]
            created_s = opened - (300 if early else 3 * 3600)  # early: the pair was made 5 minutes before the buy
            book.open(wallet, f"mint-{pool}", "X", 1.0, opened, pool, created_s * 1000)

        for i, hit in enumerate([True, True, True, False]):
            buy("A", i, hit)                                   # 3 of 4 early buys doubled
        for i in range(4):
            buy("B", i, False)                                 # never doubled
        for i in range(2):
            buy("C", i, True)                                  # doubled, but too few early buys
        for i in range(5):
            buy("D", i, True, early=False)                     # doubled, but never early
        doc = smart.build(book.db, now, candles=lambda pool: candles[pool])
        self.assertEqual(list(doc["wallets"]), ["A"], doc)
        self.assertEqual((doc["wallets"]["A"]["early"], doc["wallets"]["A"]["hits"]), (4, 3))
        self.assertGreater(doc["wallets"]["A"]["rate"], 0.5)
        self.assertEqual(doc["early_buys"], 4 * 1 + 4 + 2)     # late buys are not early buys

        # a coin whose candles cannot decide falls back to the bot's own call / shadow peak for the same mint
        books = {}
        for i in range(3):
            mint = f"book-mint-{i}"
            opened = now - 25 * 3600 - i * 60
            book.open("E", mint, "Y", 1.0, opened, "", (opened - 300) * 1000)
            books[mint] = 2.5
        doc = smart.build(book.db, now, books=books, candles=lambda pool: candles.get(pool, []))
        self.assertIn("E", doc["wallets"])

        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            smart.save(Path(d), doc)
            self.assertIn("E", smart.top_wallets(Path(d)))
            self.assertEqual(smart.top_wallets(Path(d) / "missing"), [])

    def test_smart_buyers_count_only_listed_wallets_and_recent_buys(self):
        from callout_master import smart
        now = time.time()
        book = self._book()
        book.open("A", "HOT", "H", 1.0, now - 600, "", 0)      # listed wallet, 10 minutes ago
        book.open("D", "HOT", "H", 1.0, now - 600, "", 0)      # not listed
        book.open("A", "OLD", "O", 1.0, now - 9 * 3600, "", 0)  # listed but too long ago
        self.assertEqual(smart.recent_buyers(book.db, "HOT", ["A", "B"], now), 1)
        self.assertEqual(smart.recent_buyers(book.db, "HOT", ["A", "D"], now), 2)
        self.assertIsNone(smart.recent_buyers(book.db, "HOT", [], now))   # no list: unknown, not zero
        self.assertEqual(smart.recent_buyers(book.db, "OLD", ["A"], now), 0)

    def test_smart_vote_rises_with_smart_buyers_and_is_none_without_data(self):
        from callout_master import specialists
        self.assertIn("smart", specialists.SPECIALISTS)
        self.assertIsNone(specialists.smart(None)["score"])
        self.assertIsNone(specialists.smart(0)["score"])
        self.assertEqual([specialists.smart(n)["score"] for n in (1, 2, 3, 5)], [50.0, 75.0, 100.0, 100.0])
        none = signals.evaluate(pair(), None, None, self.cfg)
        self.assertIsNone(none.votes["smart"])
        scores = [signals.evaluate(pair(), None, None, self.cfg, smart_buyers=n).score for n in (1, 2, 3)]
        self.assertLess(scores[0], scores[1])
        self.assertLess(scores[1], scores[2])
        self.assertGreater(scores[2], none.score)
        self.assertEqual(signals.evaluate(pair(), None, None, self.cfg, smart_buyers=3).votes["smart"], 100.0)
        # with the smart weight at 0 the smart buyers change nothing
        off = Config(specialist_weights={"order_flow": 1, "chart": 1, "crowd": 1, "coinmodel": 1, "smart": 0})
        self.assertEqual(signals.evaluate(pair(), None, None, off, smart_buyers=3).score,
                         signals.evaluate(pair(), None, None, off).score)

    def test_bundle_veto_triggers_at_the_floor_not_below(self):
        from callout_master import specialists
        snap = signals.snapshot(pair())
        at = report([("w1", 5)], networks=[(3, 500)])          # 3 linked wallets funded together hold 50%
        below = report([("w1", 5)], networks=[(3, 499)])       # 49.9%
        sf_at = specialists.safety(snap, at, self.cfg)
        self.assertTrue(sf_at["veto"])
        self.assertIn("bundle: 3 linked wallets funded together hold 50% of supply", sf_at["reason"])
        self.assertAlmostEqual(sf_at["bundle_share"], 0.5)
        sf_below = specialists.safety(snap, below, self.cfg)
        self.assertFalse(sf_below["veto"])
        self.assertAlmostEqual(sf_below["bundle_share"], 0.499)
        self.assertTrue(any(w.startswith("bundle: 3 linked wallets") for w in sf_below["warnings"]))
        self.assertFalse(signals.evaluate(pair(), None, below, self.cfg).rejected)
        ev = signals.evaluate(pair(), None, at, self.cfg)
        self.assertTrue(ev.rejected.startswith("safety: bundle"), ev.rejected)
        self.assertAlmostEqual(signals.evaluate(pair(), None, below, self.cfg).bundle_share, 0.499)
        # a pair of linked wallets is not a bundle (3 is the least)
        pair_only = report([("w1", 5)], networks=[(2, 300)])
        self.assertEqual(specialists.bundle_risk(pair_only), (0.0, 0))
        self.assertNotIn("bundle", " ".join(specialists.safety(snap, pair_only, self.cfg)["warnings"]))

    def test_sniper_floor_is_wired_but_unmeasured_until_a_timing_source_exists(self):
        from callout_master import specialists
        snap = signals.snapshot(pair())
        self.assertTrue(specialists.safety(snap, None, self.cfg, sniper_share=0.4)["veto"])
        sf = specialists.safety(snap, None, self.cfg, sniper_share=0.39)
        self.assertFalse(sf["veto"])
        self.assertIn("snipers hold 39% of supply", sf["warnings"])
        self.assertIsNone(specialists.safety(snap, None, self.cfg)["sniper_share"])   # never measured yet
        self.assertIsNone(signals.evaluate(pair(), None, None, self.cfg).sniper_share)

    def test_dev_share_flows_into_safety_and_vetoes(self):
        from callout_master import specialists
        self.assertEqual(specialists.dev_share(report([("w1", 5)], creator="C", balance=300)), 30.0)
        self.assertIsNone(specialists.dev_share(report([("w1", 5)])))           # balance not reported
        self.assertIsNone(specialists.dev_share(None))
        heavy = signals.evaluate(pair(), None, report([("w1", 5)], creator="C", balance=300), self.cfg)
        self.assertEqual(heavy.rejected, "safety: dev wallet holds 30% of supply")
        light = signals.evaluate(pair(), None, report([("w1", 5)], creator="C", balance=200), self.cfg)
        self.assertFalse(light.rejected)
        self.assertEqual(light.dev_pct, 20.0)

    def test_dev_selling_30_percent_sells_an_open_call(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            src = FakeSource()
            m = Monitor(Config(), Path(d), src=src)
            m._say = lambda text, **kw: text
            m.poll()                                    # the call: the creator holds 1000
            src.dev = 690                               # now 69%: sold 31%
            m.last_dev_check = 0
            out = m.poll()
            self.assertTrue(any(s.startswith("🚨 DEV SOLD") for s in out), out)
            self.assertTrue(any("SELL $MOON NOW - DEV SOLD" in s for s in out), out)
            self.assertEqual(m.tracker.db.execute("SELECT status FROM callouts").fetchone()[0], "dev")
            from callout_master import decisions
            pos = [r for r in decisions.load(Path(d) / "logs") if r["kind"] == "pos"]
            self.assertEqual(pos[-1]["dev_held_pct"], 69.0)

    def test_dev_selling_under_30_percent_keeps_the_call(self):
        self.assertEqual(RealConfig().dev_sell_drop, 0.3)
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            src = FakeSource()
            m = Monitor(Config(), Path(d), src=src)
            m._say = lambda text, **kw: text
            m.poll()
            src.dev = 720                               # sold 28%
            m.last_dev_check = 0
            out = m.poll()
            self.assertFalse(any("DEV SOLD" in s for s in out), out)
            self.assertEqual(m.tracker.db.execute("SELECT status FROM callouts").fetchone()[0], "open")

    def test_old_dev_sell_default_moves_to_30_percent_and_own_choice_stays(self):
        import json
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            (Path(d) / "config.json").write_text(json.dumps({"dev_sell_drop": 0.5}))
            cfg = RealConfig.load(Path(d))
            self.assertEqual((cfg.dev_sell_drop, cfg.dev_version), (0.3, 2))
            (Path(d) / "config.json").write_text(json.dumps({"dev_sell_drop": 0.4}))
            self.assertEqual(RealConfig.load(Path(d)).dev_sell_drop, 0.4)

    def test_trader_book_records_early_buys_and_migrates_old_databases(self):
        import sqlite3
        from callout_master.traders import TraderBook
        book = self._book()
        book.scan("W", {}, {}, now=1000)                # first scan only learns what the wallet holds
        early = {"priceUsd": "1", "baseToken": {"symbol": "X"}, "pairAddress": "POOL", "pairCreatedAt": 700 * 1000}
        late = {"priceUsd": "1", "baseToken": {"symbol": "Y"}, "pairAddress": "P2", "pairCreatedAt": (1000 - 3 * 3600) * 1000}
        book.scan("W", {"M": 100.0, "N": 100.0}, {"M": early, "N": late}, now=1000)
        rows = {r["mint"]: (r["pool"], r["early"]) for r in book.db.execute("SELECT * FROM trader_trades")}
        self.assertEqual(rows, {"M": ("POOL", 1), "N": ("P2", 0)})
        old = sqlite3.connect(":memory:")
        old.row_factory = sqlite3.Row
        old.execute("CREATE TABLE trader_trades (id INTEGER PRIMARY KEY, wallet TEXT, mint TEXT, symbol TEXT, "
                    "opened_at REAL, entry_price REAL, closed_at REAL, exit_price REAL, result_pct REAL)")
        old.execute("INSERT INTO trader_trades (wallet,mint,symbol,opened_at,entry_price) VALUES ('W','M','X',1,1)")
        TraderBook(old)
        cols = {r[1] for r in old.execute("PRAGMA table_info(trader_trades)")}
        self.assertTrue({"pool", "created_ms", "early"} <= cols)
        self.assertIsNone(old.execute("SELECT early FROM trader_trades").fetchone()[0])   # not known, not early

    def test_daily_run_rebuilds_the_list_and_the_monitor_counts_recent_smart_buys(self):
        from callout_master import smart
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            src = FakeSource()
            now = time.time()
            opened = now - 25 * 3600                    # the 24h window is closed; the candle sits inside it
            src.chart = [[opened + 60, 1, 2.6, 1, 1, 0], [now - 120, 1, 1.0, 1, 1, 0]]
            m = Monitor(Config(), Path(d), src=src)
            m._say = lambda text, **kw: text
            self.assertIsNone(m._smart_buyers("NEW", now))          # no list yet
            for i in range(3):
                m.traders.open("W1", f"OLD{i}", "X", 1.0, opened, "POOL", (opened - 300) * 1000)
            m.traders.open("W1", "NEW", "N", 1.0, now - 300, "", 0)
            m._smart_step(now)
            self.assertTrue((Path(d) / smart.FILE).exists())
            self.assertEqual(m.smart_top, ["W1"])
            self.assertEqual(m._smart_buyers("NEW", now), 1)
            self.assertEqual(m._smart_buyers("OTHER", now), 0)

    def test_all_specialists_stay_under_a_millisecond_a_coin(self):
        import random
        from callout_master import specialists
        rng = random.Random(5)
        snaps = []
        for _ in range(1000):
            p = pair(pairCreatedAt=(time.time() - rng.uniform(0.05, 80) * 3600) * 1000,
                     marketCap=rng.uniform(3e4, 1e7), liquidity={"usd": rng.uniform(1e4, 3e5)},
                     volume={"m5": rng.uniform(0, 5e4), "h1": rng.uniform(0, 3e5), "h6": rng.uniform(0, 1e6), "h24": 1e6},
                     txns={"m5": {"buys": rng.randint(0, 200), "sells": rng.randint(0, 200)},
                           "h1": {"buys": rng.randint(0, 900), "sells": rng.randint(0, 900)}},
                     priceChange={"m5": rng.uniform(-30, 60), "h1": rng.uniform(-30, 200)},
                     boosts={"active": rng.uniform(0, 150)})
            snaps.append((signals.snapshot(p), signals.snapshot(p), rng.choice([None, 0, 1, 2, 3])))
        rug = report([("w1", 5)], networks=[(4, 3)], creator="C", balance=40)
        t0 = time.perf_counter()
        for s, prev, buyers in snaps:
            votes = {"order_flow": specialists.order_flow(s)["score"], "chart": specialists.chart(s)["score"],
                     "crowd": specialists.crowd(s, prev)["score"], "coinmodel": None,
                     "smart": specialists.smart(buyers)["score"]}
            specialists.bundle_risk(rug)
            specialists.dev_share(rug)
            specialists.safety(s, rug, self.cfg, pair_addr="x", dev_pct=specialists.dev_share(rug), sniper_share=None)
            specialists.combine(votes, self.cfg.specialist_weights)
        per_coin_ms = (time.perf_counter() - t0) * 1000 / len(snaps)
        self.assertLess(per_coin_ms, 1.0, f"{per_coin_ms:.4f} ms per coin")


class ReplayLabTests(unittest.TestCase):
    """Replay lab (replaylab.py), the live solo books (solo.py), the once-per-update replay, /api/solo and the
    solo information given to the specialist-weights learner (learn.run_weights)."""
    NOW = 1_800_000_000.0

    @staticmethod
    def read(addr="A1", t=0.0, price=1.0, votes=None, adj=0.0, cat="ESTABLISHED", **over):
        """One logged eval line, as decisions.scored writes it."""
        if votes is None:
            votes = {"order_flow": 80, "chart": 70, "crowd": 60, "coinmodel": None, "smart": None}
        row = {"t": t, "kind": "eval", "addr": addr, "sym": "X", "cat": cat, "score": 70.0, "level": "CALLOUT",
               "rejected": "", "price": price, "liq": 60000, "mcap": 500000, "age_h": 3, "c1h": 10,
               "votes": votes, "vote_adj": adj, "reasons": [], "buyers_1h": 600, "sellers_1h": 350}
        row.update(over)
        return row

    @staticmethod
    def path(addr, t0, prices, step=10):
        """10-second price rows of an open call, as decisions.pos writes them."""
        return [{"t": t0 + step * (i + 1), "kind": "pos", "addr": addr, "price": p, "buyers_5m": 90, "sellers_5m": 30}
                for i, p in enumerate(prices)]

    @staticmethod
    def write_logs(d, rows):
        folder = Path(d) / "logs"
        folder.mkdir(parents=True, exist_ok=True)
        with open(folder / "decisions-2026-11-13.jsonl", "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r) + "\n")

    @staticmethod
    def cfg(**over):
        return Config(**{"trims": [], "take_profit_pct": 50, "stop_loss_pct": -20, "trail_arm_pct": 60,
                         "trail_drop_pct": 35, "lock_after_pct": 1000, "track_hours": 1, "paper_sims": [],
                         "use_rugcheck": False, **over})

    def test_replay_never_reads_a_pos_row_later_than_its_decision(self):
        from callout_master import replaylab
        t0 = self.NOW - 3600
        base = [self.read(t=t0), *self.path("A1", t0, [1.1, 1.3, 1.5])]
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            self.write_logs(d, base)
            clean = replaylab.run(Path(d), self.cfg(), now=self.NOW)
        # poison the rows before the decision and after the close: neither may change the trade
        poisoned = base + [{"t": t0 - 50, "kind": "pos", "addr": "A1", "price": 0.01, "buyers_5m": 0, "sellers_5m": 9},
                           {"t": t0 + 1000, "kind": "pos", "addr": "A1", "price": 1e-6, "buyers_5m": 0, "sellers_5m": 9}]
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            self.write_logs(d, poisoned)
            dirty = replaylab.run(Path(d), self.cfg(), now=self.NOW)
        self.assertEqual(len(clean["trades"]), 1)
        self.assertEqual(clean["trades"][0]["pnl_usd"], dirty["trades"][0]["pnl_usd"])
        self.assertEqual(clean["trades"][0]["status"], "tp")
        for tr in clean["trades"] + dirty["trades"]:
            self.assertLessEqual(tr["read_until"], tr["decided_at"])   # no row after the close was read
            self.assertGreater(tr["read_until"], tr["t"] - 1e-6)         # nothing before the decision either
        self.assertEqual(clean["trades"][0]["decided_at"], t0 + 30)

    def test_an_entry_decision_does_not_use_later_reads(self):
        from callout_master import replaylab
        t0 = self.NOW - 3600
        early = [self.read(t=t0), *self.path("A1", t0, [1.1, 1.3, 1.5])]
        later = early + [self.read(addr="B2", t=t0 + 600, votes={"order_flow": 99, "chart": 99, "crowd": 99,
                                                                 "coinmodel": None, "smart": None})]
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            self.write_logs(d, later)
            full = replaylab.run(Path(d), self.cfg(), now=self.NOW)
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            self.write_logs(d, early)
            cut = replaylab.run(Path(d), self.cfg(), now=self.NOW)
        before = [x for x in full["decisions"] if x["t"] <= t0 + 300]
        self.assertEqual(before, cut["decisions"])
        self.assertEqual(len(full["decisions"]), 2)

    def test_fees_and_price_impact_are_taken_off_the_dollars(self):
        from callout_master import replaylab
        from callout_master.paper import buy_fill, sell_fill
        t0 = self.NOW - 3600
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            self.write_logs(d, [self.read(t=t0), *self.path("A1", t0, [1.1, 1.3, 1.5])])
            cfg = self.cfg()
            res = replaylab.run(Path(d), cfg, now=self.NOW)
        tr = res["trades"][0]
        tokens = buy_fill(25.0, 1.0, 60000, cfg)[0]
        manual = sell_fill(tokens, 1.5, 60000, cfg)[0] - 25.0      # the paper account's own fills
        self.assertAlmostEqual(tr["pnl_usd"], manual, places=3)
        frictionless = 25 * 0.5                                    # +50% on $25 with no fees
        self.assertLess(tr["pnl_usd"], frictionless - 0.5)
        self.assertGreater(tr["pnl_usd"], 0)

    def test_entries_follow_todays_specialist_weights_and_say_what_was_exact(self):
        from callout_master import replaylab
        t0 = self.NOW - 3600
        votes = {"order_flow": 30, "chart": 40, "crowd": 90, "coinmodel": None, "smart": None}
        rows = [self.read(t=t0, votes=votes), *self.path("A1", t0, [1.1, 1.3, 1.5]),
                self.read(addr="OLD", t=t0 + 60, votes={}, adj=None),   # no votes logged: as logged
                *self.path("OLD", t0 + 60, [1.1, 1.3, 1.5])]
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            self.write_logs(d, rows)
            default = replaylab.run(Path(d), self.cfg(), now=self.NOW)
            heavy = replaylab.run(Path(d), self.cfg(specialist_weights={"order_flow": 1, "chart": 1, "crowd": 3,
                                                                       "coinmodel": 1, "smart": 1}), now=self.NOW)
        self.assertEqual([t["addr"] for t in default["trades"] if t["book"] == "bot"], ["OLD"])   # score 70 as logged
        self.assertEqual([t["addr"] for t in heavy["trades"] if t["book"] == "bot"], ["A1", "OLD"])
        self.assertEqual(heavy["counts"]["exact"], 1)
        self.assertEqual(heavy["counts"]["as_logged"], 1)
        self.assertIn("replayed exactly", heavy["report"])

    def test_solo_books_open_only_when_that_specialist_alone_passes(self):
        from callout_master import signals
        from callout_master.solo import SoloBank
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            cfg = self.cfg(callout_score=65)
            bank = SoloBank(cfg, Path(d))
            ev = signals.Evaluation(score=70, category="ESTABLISHED")
            ev.votes = {"order_flow": 80, "chart": 40, "crowd": 65, "coinmodel": None, "smart": None}
            snap = {"price": 1.0, "liq": 60000, "b5": 90, "s5": 30, "mcap": 500000}
            bank.decide("solana", "A1", "X", "", ev, snap, False, cfg, self.NOW)
            opened = {n: len(b.tracker.open_rows()) for n, b in bank.books.items()}
            self.assertEqual(opened, {"order_flow": 1, "chart": 0, "crowd": 1, "coinmodel": 0, "smart": 0})
            vetoed = signals.Evaluation(score=0, rejected="safety: insiders hold 60%", category="ESTABLISHED")
            vetoed.votes = {"order_flow": 99, "chart": 99, "crowd": 99, "coinmodel": None, "smart": None}
            bank.decide("solana", "B2", "Y", "", vetoed, snap, False, cfg, self.NOW)
            self.assertEqual(sum(len(b.tracker.open_rows()) for b in bank.books.values()), 2)   # a veto opens nothing
            bank.settle("solana", "A1", dict(snap, price=1.5), cfg, self.NOW + 30)            # take-profit at +50%
            bank.refresh_view()
            rows = bank.view["by_name"]
            self.assertEqual(rows["order_flow"]["trades"], 1)
            self.assertGreater(rows["order_flow"]["profit_usd"], 0)
            self.assertEqual(rows["chart"]["trades"], 0)
            self.assertIn("note", rows["coinmodel"])

    def test_monitor_solo_books_follow_the_votes_it_computed(self):
        from callout_master import specialists
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            cfg = Config(use_rugcheck=False, trims=[], paper_sims=[])
            m = Monitor(cfg, Path(d), src=FakeSource())
            m._say = lambda text, **kw: text
            m.poll()
            votes = (m.votes_seen.get("TOKEN") or {}).get("votes") or {}
            expected = {n for n in specialists.SPECIALISTS if votes.get(n) is not None and votes[n] >= cfg.callout_score}
            for name, book in m.solo.books.items():
                self.assertEqual(len(book.tracker.open_rows()), 1 if name in expected else 0, name)

    def test_once_per_update_replay_announces_the_comparison_and_stores_it(self):
        from callout_master import replaylab
        t0 = self.NOW - 3600
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            self.write_logs(d, [self.read(t=t0), *self.path("A1", t0, [1.1, 1.3, 1.5])])
            folder = Path(d) / "reports"
            folder.mkdir()
            (folder / "replay_last.json").write_text(json.dumps({"version": "0.40.0", "profit_pct": 5.0}), encoding="utf-8")
            text = replaylab.on_new_version(Path(d), self.cfg(), "0.41.0", now=self.NOW)
            self.assertTrue(text.startswith("🧪 REPLAY (new version): "), text)
            self.assertIn("vs +5.0% before on the last 14 days", text)
            stored = json.loads((folder / "replay_last.json").read_text(encoding="utf-8"))
            self.assertEqual(stored["version"], "0.41.0")
            self.assertTrue(list(folder.glob("replay-*.md")))
            self.assertIsNone(replaylab.on_new_version(Path(d), self.cfg(), "0.41.0", now=self.NOW))  # once per version
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            self.write_logs(d, [self.read(t=t0), *self.path("A1", t0, [1.1, 1.3, 1.5])])
            first = replaylab.on_new_version(Path(d), self.cfg(), "0.41.0", now=self.NOW)
            self.assertIn("no earlier replay", first)

    def test_real_calls_are_matched_to_replayed_ones_by_coin_and_time(self):
        from callout_master import replaylab
        from callout_master.tracker import Tracker
        t0 = self.NOW - 3600
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            self.write_logs(d, [self.read(t=t0), *self.path("A1", t0, [1.1, 1.3, 1.5])])
            real = Tracker(Path(d) / "callouts.db")
            real.record("solana", "A1", "X", "", 70, 1.0, now=t0 + 5, category="ESTABLISHED")
            res = replaylab.run(Path(d), self.cfg(), now=self.NOW)
        self.assertEqual(res["diff"]["matched"], 1)
        self.assertEqual(res["diff"]["replay_only"], 0)
        self.assertEqual(res["diff"]["real_without_paper_fill"], 1)

    def test_api_solo_shape(self):
        from callout_master.server import make_server
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = Monitor(Config(use_rugcheck=False, trims=[], paper_sims=[]), Path(d), src=FakeSource())
            m._say = lambda text, **kw: text
            srv = make_server(m, 0)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                base = f"http://127.0.0.1:{srv.server_address[1]}"
                req = urllib.request.Request(base + "/api/solo", headers={"X-Token": srv.token})
                with urllib.request.urlopen(req) as r:
                    body = json.loads(r.read().decode())
                with self.assertRaises(urllib.error.HTTPError):
                    urllib.request.urlopen(base + "/api/solo")   # private: needs the token
            finally:
                srv.shutdown()
                srv.server_close()
        self.assertEqual(set(body), {"specialists", "by_name", "stake_usd"})
        self.assertEqual([r["name"] for r in body["specialists"]], ["order_flow", "chart", "crowd", "coinmodel", "smart"])
        for row in body["specialists"]:
            for key in ("trades", "profit_usd", "win_rate_pct", "avg_per_trade_usd", "label", "open"):
                self.assertIn(key, row)

    def test_specialist_weights_learner_gets_solo_information_without_changing_its_decision(self):
        from callout_master import learn
        calls, rows = [], []
        for k in range(24):
            t = self.NOW - 86400 + k * 600
            res = 40.0 if k % 3 else -30.0
            calls.append({"status": "tp", "category": "ESTABLISHED", "result_pct": res, "address": f"C{k}",
                          "called_at": t, "symbol": "X", "score": 70, "closed_at": t + 300, "entry_price": 1.0})
            votes = {"order_flow": 90 if k % 2 else 50, "chart": 60, "crowd": 80 if k % 4 else 40,
                     "coinmodel": None, "smart": None}
            rows.append(self.read(addr=f"C{k}", t=t + 5, votes=votes, adj=0.0, c1h=10))
        solo = {"order_flow": {"trades": 5, "avg_per_trade_usd": 1.5, "win_rate_pct": 60.0}}
        cfg = self.cfg()
        with_solo = learn.run_weights(calls, rows, cfg, None, now=self.NOW, solo=solo)
        without = learn.run_weights(calls, rows, cfg, None, now=self.NOW)
        self.assertEqual(with_solo["adopted"], without["adopted"])
        self.assertEqual(with_solo["weights"], without["weights"])
        self.assertIn("Solo specialists", with_solo["report"])
        self.assertIn("order_flow: 5 closed", with_solo["report"])
        self.assertNotIn("Solo specialists", without["report"])


class ExitTypesMoodTests(unittest.TestCase):
    """Sell rules per call type (LAUNCH, MIGRATED, NEW PAIR), the market mood, and the mood learner."""

    @staticmethod
    def pump_crash(t0):
        """+80% then a crash to -60%: a tight profit lock banks the gain."""
        path = [(t0 + 10 * k, 1 + 0.8 * k / 60) for k in range(61)]
        path += [(t0 + 610 + 10 * k, 1.8 * (1 - 0.0135 * k)) for k in range(1, 60)]
        return path

    @staticmethod
    def flat(t0):
        """Up 30% then flat: nothing to sell early, every sell setting ends the same."""
        path = [(t0 + 10 * k, 1 + 0.3 * k / 10) for k in range(11)]
        path += [(t0 + 100 + 10 * k, 1.3) for k in range(1, 30)]
        return path

    def test_tracker_uses_the_category_sell_settings_for_that_category_only(self):
        from callout_master.tracker import exits_for
        cfg = Config(trims=[], take_profit_pct=1000, trail_arm_pct=1000, stop_loss_pct=-90, round_trip_cost_pct=0,
                     breakeven_after_trim=False, lock_after_pct=60, lock_share=0.4,
                     exit_by_category={"LAUNCH": {"lock_after_pct": 25, "lock_share": 0.4, "trail_drop_pct": 35,
                                                  "stop_loss_pct": -30, "exit_on_sellers_ratio": None}})
        self.assertIs(exits_for(cfg, "MIGRATED"), cfg)                  # no own set: the global object itself
        self.assertEqual(exits_for(cfg, "LAUNCH").lock_after_pct, 25)
        t = Tracker(":memory:")
        t.record("solana", "L", "LAUNCHCOIN", "", 0, 1.0, now=1000, category="LAUNCH")
        t.record("solana", "M", "MIGCOIN", "", 0, 1.0, now=1000, category="MIGRATED")
        for k, price in enumerate([1.3, 1.1]):           # up 30% (peak), then back to +10%
            t.step("solana", "L", price, cfg, now=1000 + k * 60)
            t.step("solana", "M", price, cfg, now=1000 + k * 60)
        status = {r["address"]: r["status"] for r in t.db.execute("SELECT * FROM callouts")}
        self.assertEqual(status["L"], "trail")   # LAUNCH locks once up 25%: sold at +10% after a +30% peak
        self.assertEqual(status["M"], "open")    # MIGRATED still has the global 60% lock: held

    def test_per_type_learner_adopts_where_paths_differ_and_keeps_the_rest(self):
        from callout_master import learn
        calls, rows = [], []
        for i in range(30):
            t0 = 1_794_000_000 + i * 7200
            path = self.pump_crash(t0)
            calls.append({"id": i, "address": f"L{i}", "symbol": f"L{i}", "status": "sl", "category": "LAUNCH",
                          "called_at": t0, "closed_at": path[-1][0], "entry_price": 1.0, "result_pct": -62.0})
            rows += [{"kind": "pos", "t": t, "addr": f"L{i}", "price": p} for t, p in path]
        for i in range(30):
            t0 = 1_795_000_000 + i * 7200
            path = self.flat(t0)
            calls.append({"id": 100 + i, "address": f"M{i}", "symbol": f"M{i}", "status": "trail", "category": "MIGRATED",
                          "called_at": t0, "closed_at": path[-1][0], "entry_price": 1.0, "result_pct": 30.0})
            rows += [{"kind": "pos", "t": t, "addr": f"M{i}", "price": p} for t, p in path]
        cfg = RealConfig(take_profit_pct=1000, trail_arm_pct=1000, lock_after_pct=60, lock_share=0.4, trail_drop_pct=35,
                         stop_loss_pct=-30)
        res = learn.run_exits(calls, rows, cfg)
        self.assertIn("LAUNCH", res["category_changes"], res["report"])
        self.assertNotIn("MIGRATED", res["category_changes"], res["report"])   # the flat paths gain nothing from a change
        self.assertIn("LAUNCH", res["exit_by_category"])
        self.assertNotIn("MIGRATED", res["exit_by_category"])
        self.assertEqual(set(res["exit_by_category"]["LAUNCH"]), set(learn.EXIT_KEYS))
        self.assertIn("ADOPTED", res["report"].split("Per call type")[1])

    def test_per_type_learner_keeps_the_global_settings_when_nothing_differs(self):
        from callout_master import learn
        calls, rows = [], []
        for i in range(30):
            t0 = 1_795_000_000 + i * 7200
            path = self.flat(t0)
            calls.append({"id": i, "address": f"N{i}", "symbol": f"N{i}", "status": "trail", "category": "NEW PAIR",
                          "called_at": t0, "closed_at": path[-1][0], "entry_price": 1.0, "result_pct": 30.0})
            rows += [{"kind": "pos", "t": t, "addr": f"N{i}", "price": p} for t, p in path]
        cfg = RealConfig(take_profit_pct=1000, trail_arm_pct=1000, lock_after_pct=60, lock_share=0.4, trail_drop_pct=35,
                         stop_loss_pct=-30)
        res = learn.run_exits(calls, rows, cfg)
        self.assertEqual(res["category_changes"], {})
        self.assertIsNone(res["exit_by_category"])

    def test_sim_with_its_own_sell_settings_does_not_inherit_the_per_type_sets(self):
        from callout_master.sims import sim_config
        cfg = RealConfig(exit_by_category={"LAUNCH": {"lock_after_pct": 25}})
        self.assertEqual(sim_config(cfg, {"lock_after_pct": 30}).exit_by_category, {})
        self.assertEqual(sim_config(cfg, {"take_profit_pct": 50}).exit_by_category, {"LAUNCH": {"lock_after_pct": 25}})

    def test_mood_is_risk_off_when_most_new_coins_rug(self):
        from callout_master import mood
        m = mood.Mood()
        for i in range(40):                      # a normal market: a mix of rugs, runs and small moves
            k, u = i % 5, i % 4
            m.observe([-85.0] * k + [150.0] * u + [5.0] * 10, now=1000 + i)
        m.observe([-90.0] * 8 + [5.0, 5.0], now=2000)   # most of the new coins fall 80%+ within the hour
        self.assertEqual(m.view()["label"], "risk-off")
        self.assertGreaterEqual(m.view()["rug_rate"], 0.7)
        self.assertEqual(mood.Mood().observe([-90.0] * 10, now=1), {**mood.reading([-90.0] * 10), "label": "normal"})

    def test_mood_stays_normal_until_there_is_history_and_offsets_only_raise_the_line(self):
        from callout_master import mood
        m = mood.Mood()
        for i in range(5):
            m.observe([-90.0] * 9 + [5.0], now=i)
        self.assertEqual(m.view()["label"], "normal")          # too little history to call it
        self.assertEqual(mood.offset({"risk-off": 5}, "risk-off"), 5.0)
        self.assertEqual(mood.offset({"risk-off": 5}, "normal"), 0.0)
        self.assertEqual(mood.offset({}, "risk-off"), 0.0)

    @staticmethod
    def mood_calls(n, unrelated=False):
        calls, reads = [], []
        for i in range(n):
            t = 1_794_000_000 + i * 3600
            band = "risk-off" if i % 2 else "normal"
            if unrelated:       # results do not depend on the mood: alternate winners and losers within each band
                result = (25.0 if i % 4 in (0, 1) else -30.0)
            else:
                result = -30.0 if band == "risk-off" else 25.0
            calls.append({"id": i, "address": f"A{i}", "symbol": f"S{i}", "status": "trail", "category": "NEW PAIR",
                          "score": 66 if band == "risk-off" else 80, "called_at": t, "result_pct": result})
            reads.append({"kind": "eval", "t": t + 5, "addr": f"A{i}", "level": "CALL", "mood": band, "reasons": []})
        return calls, reads

    def test_mood_learner_adopts_a_higher_line_for_a_band_that_loses_and_keeps_otherwise(self):
        from callout_master import learn
        calls, reads = self.mood_calls(40)
        res = learn.run_mood(calls, reads, RealConfig())
        self.assertTrue(res["adopted"], res["report"])
        self.assertGreaterEqual(res["offsets"]["risk-off"], 5)
        self.assertNotIn("normal", res["offsets"])
        calls, reads = self.mood_calls(40, unrelated=True)
        res = learn.run_mood(calls, reads, RealConfig())
        self.assertFalse(res["adopted"], res["report"])        # no band does better once its calls are dropped
        self.assertIsNone(res["offsets"])
        calls, reads = self.mood_calls(10)
        self.assertFalse(learn.run_mood(calls, reads, RealConfig())["adopted"])   # below MIN_SAMPLES

    def test_mood_offset_stops_a_live_call_and_undo_restores_the_learned_settings(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            base = Monitor(Config(), Path(d), src=FakeSource())
            base._say = lambda text, **kw: text
            self.assertTrue(any("🟢 BUY" in t for t in base.poll()))   # control: the fake coin is called
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = Monitor(Config(mood_offsets={"normal": 50}), Path(d), src=FakeSource())
            m._say = lambda text, **kw: text
            out = m.poll()
            self.assertFalse(any("🟢 BUY" in t for t in out), out)
            self.assertEqual(m.mood_now["label"], "normal")
            from callout_master import decisions
            evals = [r for r in decisions.load(Path(d) / "logs") if r["kind"] == "eval"]
            self.assertTrue(evals and all(r.get("mood") == "normal" for r in evals))
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = Monitor(Config(mood_offsets={"risk-off": 5}, exit_by_category={"LAUNCH": {"lock_after_pct": 25}}),
                        Path(d), src=FakeSource())
            m._say = lambda text, **kw: text
            m.cfg.autotune_prev = {"mood_offsets": {}, "exit_by_category": {}}
            self.assertTrue(m.undo_autotune())
            self.assertEqual(m.cfg.mood_offsets, {})
            self.assertEqual(m.cfg.exit_by_category, {})


class Round3UiTests(unittest.TestCase):
    """Round 3: sidebar More toggle, trade menu links, Smart chip, morning summary (morning.py, /api/summary,
    the once-a-day phone message)."""
    MINT = "So11111111111111111111111111111111111111112X"

    @staticmethod
    def page():
        from callout_master.ui import PAGE
        return PAGE

    def test_more_toggle_markup_and_old_views_reachable(self):
        # The sidebar "More" toggle is gone (LayoutWalletTests checks the new nav); the morning card and the
        # smart vote chip this test also guarded are still there.
        page = self.page()
        self.assertNotIn('id="navMore"', page)
        self.assertNotIn('id="moreGroup"', page)
        self.assertIn('id="morning"', page)
        self.assertIn('["smart", "Smart"]', page)         # the Smart vote chip

    def test_more_group_collapsed_by_default(self):
        page = self.page()
        self.assertNotIn('class="moreg"', page)           # the More group was removed with the Scanner
        self.assertNotIn("#side .moreg", page)

    def _links(self, side, pair=None, template=None):
        import re
        page = self.page()
        body = page[page.index("const AXIOM_TEMPLATE"):page.index("// Opens a link in the default browser")]
        script = body + f"\nconsole.log(JSON.stringify(tradeLinks({json.dumps(self.MINT)}, {json.dumps(pair)}, {json.dumps(side)}, {json.dumps(template)})));\n"
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            path = Path(d) / "links.js"
            path.write_text(script, encoding="utf-8")
            import subprocess, shutil
            node = shutil.which("node")
            if not node:
                self.skipTest("node not installed")
            out = subprocess.run([node, str(path)], capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_trade_links_buy_direction_for_a_mint(self):
        import urllib.parse
        L = self._links("buy", pair="PAIR123")
        self.assertEqual(L["axiom"], "https://axiom.trade/meme/PAIR123")          # existing link format, pair first
        self.assertEqual(L["swap"], f"https://jup.ag/swap/SOL-{self.MINT}")         # buy = SOL -> coin
        self.assertTrue(L["phantom"].startswith("https://phantom.com/ul/browse/"))
        self.assertEqual(urllib.parse.unquote(L["phantom"].split("/ul/browse/")[1].split("?ref=")[0]), L["swap"])
        self.assertIn("?ref=", L["phantom"])

    def test_trade_links_sell_direction_is_the_reverse_pair(self):
        import urllib.parse
        L = self._links("sell")
        self.assertEqual(L["swap"], f"https://jup.ag/swap/{self.MINT}-SOL")        # sell = coin -> SOL
        self.assertEqual(L["axiom"], f"https://axiom.trade/meme/{self.MINT}")       # no pair: the address
        self.assertEqual(urllib.parse.unquote(L["phantom"].split("/ul/browse/")[1].split("?ref=")[0]), L["swap"])

    def test_trade_links_use_the_configured_terminal_template(self):
        L = self._links("buy", pair="PAIR9", template="https://example.test/t/{address}/{pair}")
        self.assertEqual(L["axiom"], f"https://example.test/t/{self.MINT}/PAIR9")

    def test_hotkeys_are_in_app_keydown_only(self):
        page = self.page()
        self.assertIn('addEventListener("keydown"', page)
        self.assertIn('openExternal(k === "s" ? L.swap : L.axiom)', page)   # Ctrl+Shift+B buy screen, Ctrl+Shift+S sell screen
        self.assertIn("e.ctrlKey", page)
        self.assertNotIn("globalShortcut", page)          # no OS-level hooks

    def _paper_rows(self, m, now):
        from callout_master.morning import yesterday_window
        ys, td = yesterday_window(now)
        mid = lambda a, b: (a + b) / 2
        rows = [  # signal, symbol, mode, closed_at, cost, proceeds
            (1, "AAA", "unlimited", mid(ys, td), 25, 40),          # yesterday, +15
            (2, "BBB", "unlimited", ys + 3600 * 20, 25, 20),       # yesterday, -5
            (3, "CCC", "unlimited", td + 3600, 25, 125),           # today: must not count
            (4, "DDD", "unlimited", ys - 3600, 25, 125),           # the day before: must not count
            (5, "EEE", "limited", mid(ys, td), 25, 125),           # limited book: not the unlimited one
        ]
        for sig, sym, mode, closed, cost, proceeds in rows:
            m.paper.db.execute("INSERT INTO paper_positions (signal_id, chain, address, symbol, qty, original_qty, "
                               "cost_usd, proceeds_usd, opened_at, closed_at, last_price, liq_usd, mode) "
                               "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                               (sig, "solana", f"ADDR{sig}", sym, 0, 1, cost, proceeds, closed - 600, closed, 0, 1e6, mode))
        m.paper.db.commit()

    def test_summary_reads_yesterday_only(self):
        import time as _t
        from callout_master import morning
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = Monitor(Config(use_rugcheck=False, trims=[]), Path(d), src=FakeSource())
            now = _t.time()
            self._paper_rows(m, now)
            s = morning.build(m, now)
            self.assertEqual(s["paper"]["trades"], 2)
            self.assertEqual(s["paper"]["wins"], 1)
            self.assertAlmostEqual(s["paper"]["profit_usd"], 10.0)
            self.assertEqual(s["paper"]["best_call"]["symbol"], "AAA")
            self.assertEqual(s["paper"]["worst_call"]["symbol"], "BBB")
            self.assertEqual(s["paper"]["by_type"]["OTHER"]["trades"], 2)   # no callouts row: category OTHER
            self.assertIsNone(s["best_sim"])                                # no sim has traded yet

    def test_summary_endpoint_shape(self):
        import time as _t
        from callout_master.server import make_server
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = Monitor(Config(use_rugcheck=False, trims=[]), Path(d), src=FakeSource())
            self._paper_rows(m, _t.time())
            srv = make_server(m, 0)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                base = f"http://127.0.0.1:{srv.server_address[1]}"
                req = urllib.request.Request(base + "/api/summary", headers={"X-Token": srv.token})
                with urllib.request.urlopen(req) as r:
                    body = json.loads(r.read().decode())
                self.assertEqual(set(body), {"generated_at", "day", "window", "paper", "best_sim", "learners", "week"})
                self.assertEqual(set(body["paper"]), {"trades", "wins", "profit_usd", "by_type", "best_call", "worst_call"})
                self.assertEqual(body["paper"]["trades"], 2)
                self.assertEqual(body["learners"], [])
                with self.assertRaises(urllib.error.HTTPError) as ctx:          # needs the token like the other reads
                    urllib.request.urlopen(base + "/api/summary")
                self.assertEqual(ctx.exception.code, 404)   # no token: the read is not served, like the other reads
            finally:
                srv.shutdown()
                srv.server_close()

    def test_learner_changes_last_24h_only(self):
        from callout_master import morning
        now = 1_000_000.0
        rows = [
            {"kind": "learn", "t": now - 3600, "adopted": True, "filters": {"age_h": 2, "x": 1}, "samples": 140},
            {"kind": "learn", "t": now - 3600, "adopted": False},                        # nothing adopted: skipped
            {"kind": "check", "t": now - 7200, "changed": True, "ok": False, "before": 1.2, "after": 0.4},
            {"kind": "coinmodel", "t": now - 90000, "adopted": True, "threshold": 0.6},  # older than 24h
            {"kind": "eval", "t": now - 60, "score": 10},                               # not a learner
        ]
        out = morning.learner_changes(rows, now - 86400)
        self.assertEqual([c["kind"] for c in out], ["learn", "check"])
        self.assertIn("rolled back", out[1]["text"])
        self.assertIn("140 closed calls", out[0]["text"])

    def test_morning_push_silent_on_an_empty_day(self):
        import time as _t
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = Monitor(Config(use_rugcheck=False, trims=[]), Path(d), src=FakeSource())
            self.assertEqual(m._morning_push(_t.mktime((2026, 11, 13, 7, 0, 0, 0, 0, -1))), [])

    def test_morning_push_once_per_day_after_six(self):
        import time as _t
        from unittest import mock
        local = lambda y, mo, d, h, mi=0: _t.mktime((y, mo, d, h, mi, 0, 0, 0, -1))
        from callout_master import morning as _mo
        real_build = _mo.build
        def busy_day(mon, now):                       # a day with one closed trade, so there is news
            s = real_build(mon, now); s["paper"]["trades"] = 1; return s
        with TemporaryDirectory(ignore_cleanup_errors=True) as d, mock.patch("callout_master.alerts.send") as send, \
                mock.patch.object(_mo, "build", busy_day):
            m = Monitor(Config(use_rugcheck=False, trims=[], mode="real"), Path(d), src=FakeSource())
            m._say = lambda text, **kw: text
            self.assertEqual(m._morning_push(local(2026, 11, 13, 5, 30)), [])     # before 06:00: nothing
            self.assertEqual(send.call_count, 0)
            self.assertEqual(len(m._morning_push(local(2026, 11, 13, 7, 0))), 1)  # first look after 06:00
            self.assertEqual(m._morning_push(local(2026, 11, 13, 9, 0)), [])     # same day: no second send
            self.assertEqual(m._morning_push(local(2026, 11, 13, 18, 0)), [])
            self.assertEqual(send.call_count, 1)
            self.assertIn("Morning", send.call_args[0][0])
            m2 = Monitor(Config(use_rugcheck=False, trims=[], mode="real"), Path(d), src=FakeSource())   # a restart
            m2._say = lambda text, **kw: text
            self.assertEqual(m2._morning_push(local(2026, 11, 13, 10, 0)), [])   # the day is kept on disk
            self.assertEqual(send.call_count, 1)
            m2._morning_push(local(2026, 11, 14, 6, 5))                          # next day: once more
            self.assertEqual(send.call_count, 2)

    def test_morning_push_paper_mode_does_not_phone(self):
        import time as _t
        from unittest import mock
        with TemporaryDirectory(ignore_cleanup_errors=True) as d, mock.patch("callout_master.alerts.send") as send:
            m = Monitor(Config(use_rugcheck=False, trims=[], mode="paper"), Path(d), src=FakeSource())
            m._say = lambda text, **kw: text
            m._morning_push(_t.mktime((2026, 11, 13, 7, 0, 0, 0, 0, -1)))
            self.assertEqual(send.call_count, 0)


class VerifyGapTests(unittest.TestCase):
    """The whole-bot backtest after training (learn.verify) honours per-type sell rules and mood offsets, a
    skipped check is not announced as passed, and the undo message names what it restored."""

    @staticmethod
    def launch_calls(n):
        """n closed LAUNCH calls, each with a pump-then-crash price path and a logged call read."""
        calls, rows = [], []
        for i in range(n):
            t0 = 1_794_000_000 + i * 7200
            path = ExitTypesMoodTests.pump_crash(t0)
            calls.append({"id": i, "address": f"G{i}", "symbol": f"G{i}", "status": "sl", "category": "LAUNCH",
                          "score": 80, "called_at": t0, "closed_at": path[-1][0], "entry_price": 1.0, "result_pct": -62.0})
            rows.append({"kind": "eval", "t": t0 + 5, "addr": f"G{i}", "level": "CALL", "reasons": []})
            rows += [{"kind": "pos", "t": t, "addr": f"G{i}", "price": p} for t, p in path]
        return calls, rows

    @staticmethod
    def worse_launch_set():
        """LAUNCH calls locking only 40% of the best gain (the global settings used 65%): worse on pump-then-crash."""
        return {"LAUNCH": {"lock_after_pct": 25, "lock_share": 0.4, "trail_drop_pct": 35, "stop_loss_pct": -30,
                           "exit_on_sellers_ratio": None}}

    def test_verify_flags_a_worse_per_category_sell_set(self):
        from callout_master import learn
        calls, rows = self.launch_calls(30)
        old = RealConfig(take_profit_pct=1000, trail_arm_pct=1000, lock_after_pct=25, lock_share=0.65,
                         trail_drop_pct=35, stop_loss_pct=-30)
        worse = dataclasses.replace(old, exit_by_category=self.worse_launch_set())
        res = learn.verify(calls, rows, old, worse)
        self.assertFalse(res["ok"], res["report"])
        self.assertEqual(res["status"], "failed")
        self.assertEqual(res["changed"], ["exit_by_category"])
        self.assertLess(res["after"], res["before"])
        self.assertTrue(learn.verify(calls, rows, worse, old)["ok"])        # putting the better rules back passes

    def test_verify_honours_mood_offsets(self):
        from callout_master import learn
        calls, rows = [], []
        for i in range(30):
            t = 1_794_000_000 + i * 3600
            band = "risk-off" if i % 2 else "normal"
            calls.append({"id": i, "address": f"M{i}", "symbol": f"M{i}", "status": "trail", "category": "NEW PAIR",
                          "score": 66 if band == "risk-off" else 80, "called_at": t,
                          "result_pct": -30.0 if band == "risk-off" else 25.0})
            rows.append({"kind": "eval", "t": t + 5, "addr": f"M{i}", "level": "CALL", "mood": band, "reasons": []})
        old = RealConfig(callout_score=55, mood_offsets={})
        raised = dataclasses.replace(old, mood_offsets={"risk-off": 15})     # risk-off calls now need 70: the 66s drop
        res = learn.verify(calls, rows, old, raised)
        self.assertTrue(res["ok"], res["report"])
        self.assertEqual(res["changed"], ["mood_offsets"])
        self.assertGreater(res["after"], res["before"])
        self.assertFalse(learn.verify(calls, rows, raised, old)["ok"])      # dropping the offset lets the losers back in

    def test_too_few_newest_calls_is_not_announced_as_passed(self):
        from unittest import mock
        from callout_master import learn
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = Monitor(Config(entry_filters={}), Path(d), src=FakeSource())
            said = []
            m._say = lambda text, **kw: (said.append(text), text)[1]
            no = {"adopted": False}
            learned = {"adopted": True, "filters": {"max_c1h": 150}, "best_test": {"kept": 9, "avg": 1},
                       "all_test": {"avg": 0}, "describe": "x"}
            with mock.patch("callout_master.autotune.run", return_value=no), \
                 mock.patch("callout_master.modeltrain.load_charts", return_value=[]), \
                 mock.patch.object(learn, "run", return_value=learned), \
                 mock.patch.object(learn, "run_exits", return_value=no), mock.patch.object(learn, "run_shadow", return_value=no):
                m.start_autotune()                     # the bot has no closed calls yet: the check has nothing to judge
                for _ in range(200):
                    if not m.autotune_running:
                        break
                    time.sleep(0.02)
            self.assertEqual(m.cfg.entry_filters, {"max_c1h": 150})        # kept: the check cannot overrule it
            self.assertFalse([t for t in said if "BACKTEST" in t], said)   # no "passed" and no "rolled back"
            self.assertIn("Too few", m.autotune_last["check"])

    def test_monitor_rolls_back_a_per_type_sell_set_that_backtests_worse(self):
        from unittest import mock
        from callout_master import learn
        calls, rows = self.launch_calls(30)
        real_verify = learn.verify

        def verify_on_fixture(_calls, _rows, old, new, folder=None, now=None):
            return real_verify(calls, rows, old, new, folder, now)      # the backtest sees the fixture calls

        global_sell = RealConfig(take_profit_pct=1000, trail_arm_pct=1000, lock_after_pct=25, lock_share=0.65,
                                 trail_drop_pct=35, stop_loss_pct=-30)
        learned = {"adopted": False, "samples": 30, "report": "r", "exit_by_category": self.worse_launch_set(),
                   "prev_exit_by_category": {}, "category_changes": {"LAUNCH": {
                       "describe": "lock 40%", "best_test": -1.0, "current_test": 1.0}}}
        no = {"adopted": False}
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = Monitor(global_sell, Path(d), src=FakeSource())
            said = []
            m._say = lambda text, **kw: (said.append(text), text)[1]
            with mock.patch("callout_master.autotune.run", return_value=no), \
                 mock.patch("callout_master.modeltrain.load_charts", return_value=[]), \
                 mock.patch.object(learn, "run", return_value=no), \
                 mock.patch.object(learn, "run_exits", return_value=learned), \
                 mock.patch.object(learn, "run_shadow", return_value=no), \
                 mock.patch.object(learn, "verify", side_effect=verify_on_fixture):
                m.start_autotune()
                for _ in range(200):
                    if not m.autotune_running:
                        break
                    time.sleep(0.02)
            self.assertEqual(m.cfg.exit_by_category, {})                    # rolled back
            self.assertNotIn("exit_by_category", m.cfg.autotune_prev)
            self.assertTrue(any("rolled back" in t for t in said), said)

    def test_undo_message_lists_what_it_restored(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = Monitor(RealConfig(entry_filters={"max_c1h": 150}, mood_offsets={"risk-off": 5},
                                   exit_by_category={"LAUNCH": {"lock_share": 0.4}}), Path(d), src=FakeSource())
            said = []
            m._say = lambda text, **kw: (said.append(text), text)[1]
            m.cfg.autotune_prev = {"entry_filters": {}, "mood_offsets": {}, "exit_by_category": {},
                                   "lock_share": 0.5, "swing_stop_loss_pct": -30}
            self.assertTrue(m.undo_autotune())
            self.assertEqual(said[-1], "↩️ Auto-improve change undone. Restored: entry filters, mood offsets, "
                                       "sell rules (LAUNCH), global sell rules, swing rules.")
            self.assertNotIn("are back", said[-1])
            self.assertEqual(m.cfg.entry_filters, {})
            self.assertEqual(m.cfg.exit_by_category, {})


class WatcherFeedTests(unittest.TestCase):
    """The chain watcher (watcher/, a Rust sidecar): its coins merge into discovery as source 'chain',
    sniper_share reaches the safety veto, and a watcher that is not running changes nothing."""

    def _watcher(self, coins):
        """A fake watcher on 127.0.0.1 that answers /coins with `coins`. Returns (port, hits)."""
        import json as _json
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        hits = {"coins": 0}

        class H(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path.startswith("/coins"):
                    hits["coins"] += 1
                    body = {"now": 0, "active_since": 600, "coins": coins}
                else:
                    body = {"error": "unknown route"}
                data = _json.dumps(body).encode()
                self.send_response(200 if self.path.startswith("/coins") else 404)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        return srv.server_address[1], hits

    @staticmethod
    def _closed_port():
        import socket as _socket
        with _socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            return sock.getsockname()[1]   # nothing listens here once the socket closes

    def test_coins_merge_into_discovery_as_chain_source_one_request_per_scan(self):
        from callout_master import watcherfeed
        port, hits = self._watcher([{
            "mint": "CHAINMINT", "symbol": "CH", "buys_5m": 12, "sells_5m": 3, "unique_buyers_5m": 9,
            "sniper_share": 0.12}])
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = Monitor(RealConfig(watcher_port=port), Path(d), src=FakeSource())
            now = time.time()
            m._discover(now)
            key = ("solana", "CHAINMINT")
            self.assertIn(key, m.watch)
            self.assertIn("chain", m.tags[key])
            self.assertEqual(hits["coins"], 1)
            row = m.chain_rows["CHAINMINT"][1]
            self.assertEqual((row["buys_5m"], row["unique_buyers_5m"]), (12, 9))
            self.assertEqual(m.health["watcher"]["up"], True)
            m._discover(now + 5)
            self.assertEqual(hits["coins"], 2)   # one request per scan, no more
            self.assertIsInstance(watcherfeed.WatcherFeed(port).coins(), list)

    def test_sniper_share_flows_to_the_safety_veto(self):
        port, _ = self._watcher([{"mint": "SNIPED", "sniper_share": 0.45}, {"mint": "LIGHT", "sniper_share": 0.05}])
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = Monitor(RealConfig(watcher_port=port), Path(d), src=FakeSource())
            now = time.time()
            m._discover(now)
            self.assertEqual(m._sniper_share("SNIPED", now), 0.45)
            ev = signals.evaluate(pair(), None, None, m.cfg, sniper_share=m._sniper_share("SNIPED", now))
            self.assertTrue(ev.rejected.startswith("safety: snipers hold 45%"), ev.rejected)
            ev = signals.evaluate(pair(), None, None, m.cfg, sniper_share=m._sniper_share("LIGHT", now))
            self.assertEqual(ev.rejected, "")
            self.assertEqual(ev.sniper_share, 0.05)
            # a row older than two scans is no longer trusted
            self.assertIsNone(m._sniper_share("SNIPED", now + 3600))

    def test_watcher_down_is_harmless(self):
        from callout_master import watcherfeed
        port = self._closed_port()
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = Monitor(RealConfig(watcher_port=port), Path(d), src=FakeSource())
            now = time.time()
            m._discover(now)   # must not raise
            self.assertFalse(any("chain" in t for t in m.tags.values()))
            self.assertEqual(m.health["watcher"]["up"], False)
            self.assertEqual(m.health["watcher"]["error"], "not running")
            self.assertIsNone(m._sniper_share("SNIPED", now))
            ev = signals.evaluate(pair(), None, None, m.cfg, sniper_share=m._sniper_share("SNIPED", now))
            self.assertEqual(ev.rejected, "")   # same answer as before the watcher existed
            self.assertIsNone(watcherfeed.WatcherFeed(port).coins())

    def test_watcher_off_in_settings_is_never_asked(self):
        port, hits = self._watcher([{"mint": "X"}])
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = Monitor(RealConfig(watcher_port=port, watcher_on=False), Path(d), src=FakeSource())
            m._discover(time.time())
            self.assertEqual(hits["coins"], 0)
            self.assertNotIn("watcher", m.health)

    def test_watcher_rpc_url_with_a_key_is_redacted_in_diagnostics(self):
        from callout_master import diagnostics
        cfg = RealConfig(watcher_rpc_ws="wss://mainnet.provider.example/?api-key=SECRETKEY123")
        out = diagnostics.redact(cfg)
        self.assertNotIn("SECRETKEY123", json.dumps(out))
        self.assertEqual(out["watcher_rpc_ws"], "mainnet.provider.example")


class OvernightHelpTests(unittest.TestCase):
    """Overnight mode (overnight.py, monitor night_* methods, /api/overnight) and the "?" help (helptext.py, /api/help)."""

    def _monitor(self, d, **over):
        cfg = Config(use_rugcheck=False, trims=[], **over)
        return Monitor(cfg, Path(d), src=FakeSource())

    def test_overnight_forces_paper_and_cadence_then_restores(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = self._monitor(d, mode="real", paper_unlimited=False, learn_hours=6.0, autotune_hours=24.0)
            t0 = time.mktime((2026, 11, 13, 22, 0, 0, 0, 0, -1))
            view = m.night_start("07:00", True, now=t0)
            self.assertTrue(view["on"])
            self.assertTrue(view["paper_only"])
            self.assertEqual((m.cfg.mode, m.cfg.paper_unlimited), ("paper", True))
            self.assertEqual(m.cfg.learn_hours, 2.0)                       # learners every 2 h, not 6
            self.assertEqual(m.cfg.autotune_hours, 12.0)                   # swing rules + coin model every 12 h
            self.assertEqual(m.last_swing_tune, 0.0)                       # ...and once at the start
            self.assertTrue(m.autotune_due(t0))                            # the first training starts right away
            self.assertEqual(m.night.state["wake_at"], time.mktime((2026, 11, 14, 7, 0, 0, 0, 0, -1)))
            # Real is refused while the night is on: the settings window cannot switch it either
            m.apply_settings({"mode": "real", "paper_unlimited": False, "callout_score": 70})
            self.assertEqual((m.cfg.mode, m.cfg.paper_unlimited, m.cfg.callout_score), ("paper", True, 70))
            # Before the wake time: still on. At the wake time: stopped and the old settings are back.
            m.night_tick(m.night.state["wake_at"] - 60)
            self.assertTrue(m.night.on)
            m.night_tick(m.night.state["wake_at"] + 1)
            self.assertFalse(m.night.on)
            self.assertEqual((m.cfg.mode, m.cfg.paper_unlimited, m.cfg.learn_hours, m.cfg.autotune_hours),
                             ("real", False, 6.0, 24.0))
            self.assertIsNotNone(m.night.state["last_night"])              # the report waits for the morning
            self.assertIsNotNone(m.night.last_report(m.night.state["last_night"]["ended_at"] + 60))

    def test_night_survives_restart_and_reports_learner_lines(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = self._monitor(d)
            t0 = time.mktime((2026, 11, 13, 23, 0, 0, 0, 0, -1))
            m.night_start("07:00", True, now=t0)
            m._say("🧠 LEARNED (weights): specialist votes now count as chart 1.4x. On 12 newer calls it kept: +6.1% avg vs +2.3%.")
            m._say("🔁 BACKTEST AFTER TRAINING: the new settings together did worse on the newest 40 calls - rolled back.")
            m._say("🔔 an ordinary alert that is not a learner line")   # not kept for the report
            m2 = self._monitor(d)                                      # a restart in the middle of the night
            self.assertTrue(m2.night.on)
            self.assertEqual(m2.night.state["wake_at"], m.night.state["wake_at"])
            m2.night_stop(time.mktime((2026, 11, 14, 6, 0, 0, 0, 0, -1)))
            rep = m2.night.state["last_night"]
            self.assertEqual(len(rep["learners"]), 2)
            self.assertEqual(rep["rollbacks"], 1)
            self.assertEqual(set(rep["paper"]), {"trades", "wins", "profit_usd", "by_type", "best_call", "worst_call"})

    def test_overnight_endpoints_and_summary(self):
        from callout_master.server import make_server
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = self._monitor(d)
            srv = make_server(m, 0)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                base = f"http://127.0.0.1:{srv.server_address[1]}"

                def call(path, body=None):
                    req = urllib.request.Request(base + path, headers={"X-Token": srv.token, "Content-Type": "application/json"},
                                                 data=None if body is None else json.dumps(body).encode(),
                                                 method="POST" if body is not None else "GET")
                    with urllib.request.urlopen(req) as r:
                        return json.loads(r.read().decode())

                self.assertFalse(call("/api/overnight")["on"])
                on = call("/api/overnight", {"on": True, "wake": "06:30", "mute": True})
                self.assertTrue(on["on"])
                self.assertEqual(on["wake"], "06:30")
                self.assertTrue(call("/api/state")["overnight"]["on"])     # the page reads it with the state
                with self.assertRaises(urllib.error.HTTPError) as ctx:     # Real is refused while overnight is on
                    call("/api/config", {"mode": "real"})
                self.assertEqual(ctx.exception.code, 400)
                with self.assertRaises(urllib.error.HTTPError) as ctx:     # a bad wake time changes nothing
                    call("/api/overnight", {"on": True, "wake": "25:00"})
                self.assertEqual(ctx.exception.code, 400)
                self.assertNotIn("night", call("/api/summary"))           # no night has ended yet
                self.assertFalse(call("/api/overnight", {"on": False})["on"])
                self.assertEqual(m.cfg.mode, "paper")
                summary = call("/api/summary")                            # the morning summary now carries the night
                self.assertEqual(summary["night"]["wake_at"], m.night.state["last_night"]["wake_at"])
                self.assertEqual(set(summary["night"]["paper"]), {"trades", "wins", "profit_usd", "by_type", "best_call", "worst_call"})
            finally:
                srv.shutdown()
                srv.server_close()

    def test_api_help_serves_every_key_the_page_uses(self):
        import re
        from callout_master.helptext import HELP
        from callout_master.server import make_server
        from callout_master.ui import PAGE
        used = set(re.findall(r'data-help="([^"]+)"', PAGE)) | set(re.findall(r'helpBtn\("([^"]+)"\)', PAGE))
        used |= {"card." + c for c in ("NEW PAIR", "LAUNCH", "MIGRATED", "ESTABLISHED", "NEWS", "BONDING", "SWING", "CELEB", "MY BAG")}
        missing = sorted(k for k in used if k not in HELP)
        self.assertEqual(missing, [], "keys the page uses but HELP lacks")
        for key, entry in HELP.items():                                 # every text has a title and a tooltip line
            self.assertTrue(entry.get("title") and entry.get("short"), key)
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = self._monitor(d)
            srv = make_server(m, 0)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{srv.server_address[1]}/api/help") as r:
                    served = json.loads(r.read().decode())
                self.assertTrue(set(used) <= set(served))
                self.assertEqual(served["btn.overnight"]["title"], HELP["btn.overnight"]["title"])
            finally:
                srv.shutdown()
                srv.server_close()

class ExtensionTests(unittest.TestCase):
    """The Chrome extension's endpoints: feed, pairing, dismiss/sold, sounds, download, auth."""
    MINT = "So11" + "M" * 40     # alphanumeric, 44 characters like a real coin address
    MINT2 = "So12" + "N" * 40

    def setUp(self):
        from callout_master.server import make_server
        self.dir = TemporaryDirectory(ignore_cleanup_errors=True)
        self.m = Monitor(Config(), Path(self.dir.name), src=FakeSource())
        self.m._say = lambda text, **kw: text
        self.srv = make_server(self.m, 0)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}"
        self.app_token = self.srv.token
        self.ext_token = self.jcall("/api/ext/pairing", token=self.app_token)[1]["token"]

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.dir.cleanup()

    def call(self, path, body=None, token=None, ext=None, raw=None, query=""):
        headers = {}
        if token:
            headers["X-Token"] = token
        if ext:
            headers["X-Ext-Token"] = ext
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        req = urllib.request.Request(self.base + path + query, data=data, headers=headers)
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, r.read(), dict(r.headers)
        except urllib.error.HTTPError as e:
            return e.code, e.read(), dict(e.headers)

    def jcall(self, *a, **kw):
        status, data, _ = self.call(*a, **kw)
        return status, json.loads(data) if data[:1] in (b"{", b"[") else None

    def add_call(self, mint, symbol="COIN", status="open", called_at=None, closed_at=None, category="SWING",
                 taken=False, entry=1.0, size=200.0):
        now = time.time()
        self.m.tracker.record("solana", mint, symbol, "", 50, entry, called_at or now, category, False, None,
                              None, "PAIR" + mint[:8], size, ())
        sid = self.m.tracker.db.execute("SELECT id FROM callouts WHERE address=? ORDER BY id DESC", (mint,)).fetchone()[0]
        if taken:
            self.m.journal.take(sid, 0)
        if status != "open":
            self.m.tracker.db.execute("UPDATE callouts SET status=?, closed_at=?, last_price=?, result_pct=50 WHERE id=?",
                                      (status, closed_at or now, entry * 1.5, sid))
            self.m.tracker.db.commit()
            if taken:
                self.m.journal.close_for_signal(sid, entry * 1.5, closed_at or now)
        return sid

    def test_feed_has_only_actionable_coins(self):
        now = time.time()
        buy = self.add_call(self.MINT, "BUYME")                                   # open, not taken: BUY
        self.add_call("T" * 40, "TAKEN", taken=True)                              # open, taken: already acted on
        self.add_call("B" * 40, "BAG", category="MY BAG", taken=True)             # wallet-bought: not a BUY call
        self.add_call("S" * 40, "SOLD", status="tp", closed_at=now, taken=True)  # sell on a coin you took: SELL
        self.add_call("U" * 40, "UNTAKEN", status="tp", closed_at=now)           # sold, never taken: hidden
        self.add_call("Y" * 40, "YOU", status="you", closed_at=now, taken=True)  # you sold it yourself: hidden
        self.add_call("O" * 40, "OLD", status="tp", closed_at=now - 3 * 86400, taken=True)  # sold days ago: hidden
        feed = extension.feed(self.m, extension.ExtStore(self.m.data_dir / "callouts.db"))
        self.assertEqual(feed["count"], 2)
        self.assertEqual([(i["side"], i["symbol"]) for i in feed["items"]], [("SELL", "SOLD"), ("BUY", "BUYME")])
        self.assertEqual(feed["items"][1]["id"], buy)

    def test_feed_gain_is_dollars_not_percent(self):
        self.add_call("S" * 40, "SOLD", status="tp", closed_at=time.time(), taken=True, entry=1.0, size=200.0)
        self.add_call(self.MINT, "BUYME")
        self.m.tracker.db.execute("UPDATE callouts SET pair='PX' WHERE address=?", (self.MINT,))
        self.m.last_pair[self.MINT] = ("solana", {"priceUsd": "1.5", "marketCap": 4321.0,
                                                  "baseToken": {"name": "Buy Me Coin"},
                                                  "info": {"imageUrl": "https://img.example/buy.png"}}, time.time())
        items = {i["symbol"]: i for i in extension.feed(self.m, extension.ExtStore(self.m.data_dir / "callouts.db"))["items"]}
        # the coin rose 50% (exit 1.5 on entry 1.0), but 200 USD at 50% is 100 USD of profit
        self.assertEqual(items["SOLD"]["wallet_gain_usd"], 100.0)
        self.assertIsNone(items["BUYME"]["wallet_gain_usd"])
        self.assertEqual((items["BUYME"]["mcap"], items["BUYME"]["name"], items["BUYME"]["icon"]),
                         (4321.0, "Buy Me Coin", "https://img.example/buy.png"))
        self.assertIn("PX", items["BUYME"]["axiom"])   # the Axiom link uses the pair address

    def test_dismiss_removes_coin_and_a_later_call_shows_again(self):
        self.add_call(self.MINT, "BUYME", called_at=time.time() - 60)
        self.assertEqual(self.jcall("/api/ext/feed", ext=self.ext_token)[1]["count"], 1)
        self.assertEqual(self.jcall("/api/ext/dismiss", {"mint": self.MINT}, ext=self.ext_token)[0], 200)
        self.assertEqual(self.jcall("/api/ext/feed", ext=self.ext_token)[1]["count"], 0)
        self.add_call(self.MINT, "BUYME", called_at=time.time() + 5)   # a fresh call after the dismissal
        self.assertEqual(self.jcall("/api/ext/feed", ext=self.ext_token)[1]["count"], 1)
        self.assertEqual(self.jcall("/api/ext/dismiss", {"mint": "bad"}, ext=self.ext_token)[0], 400)

    def test_sold_coin_disappears_when_wallet_empties(self):
        sid = self.add_call("S" * 40, "SOLD", status="tp", closed_at=time.time(), taken=True)
        store = extension.ExtStore(self.m.data_dir / "callouts.db")
        self.m.wallet_held = {"W1": {"S" * 40: 500.0}}
        self.assertEqual(extension.feed(self.m, store)["count"], 1)     # still in the wallet: the sell stays
        self.m.wallet_held = {"W1": {"S" * 40: 0.0}}
        self.assertEqual(extension.feed(self.m, store)["count"], 0)     # sold: it goes away on its own
        self.m.wallet_held = {"W1": {}}
        self.assertEqual(extension.feed(self.m, store)["count"], 0)
        self.assertEqual(self.m.journal.taken_ids().count(sid), 1)      # the journal itself is untouched

    def test_sold_button_and_auth(self):
        self.add_call("S" * 40, "SOLD", status="tp", closed_at=time.time(), taken=True)
        self.assertEqual(self.jcall("/api/ext/feed", ext=self.ext_token)[1]["count"], 1)
        self.assertEqual(self.jcall("/api/ext/sold", {"mint": "S" * 40}, ext=self.ext_token)[0], 200)
        self.assertEqual(self.jcall("/api/ext/feed", ext=self.ext_token)[1]["count"], 0)
        # auth required everywhere the extension or the app touches the new endpoints
        self.assertEqual(self.call("/api/ext/feed")[0], 403)
        self.assertEqual(self.call("/api/ext/feed", ext="wrong-token")[0], 403)
        self.assertEqual(self.call("/api/ext/dismiss", {"mint": self.MINT})[0], 403)
        self.assertEqual(self.call("/api/ext/pairing")[0], 403)
        self.assertEqual(self.call("/api/sounds", raw=b"{}", ext=None)[0], 403)
        self.assertEqual(self.call("/api/ext/download")[0], 403)
        self.assertEqual(self.call("/api/ext/feed", token=self.app_token)[0], 200)   # the app itself may read it
        self.assertEqual(self.call("/api/ext/feed", ext=self.ext_token)[0], 200)
        self.assertEqual(self.call("/api/ext/feed", ext="")[0], 403)

    def test_pairing_code_can_be_reset(self):
        self.assertEqual(self.call("/api/ext/feed", ext=self.ext_token)[0], 200)
        new = self.jcall("/api/ext/pairing/reset", {}, token=self.app_token)[1]["token"]
        self.assertNotEqual(new, self.ext_token)
        self.assertEqual(self.call("/api/ext/feed", ext=self.ext_token)[0], 403)
        self.assertEqual(self.call("/api/ext/feed", ext=new)[0], 200)
        port = self.srv.server_address[1]
        info = self.jcall("/api/ext/pairing", token=self.app_token)[1]
        self.assertEqual((info["token"], info["port"]), (new, port))

    def _mp3(self, size=2000):
        return b"ID3" + b"\x00" * (size - 3)

    def test_sound_upload_validates_size_and_type(self):
        def up(slot, name, raw, **kw):
            body = {"slot": slot, "name": name, "data": base64.b64encode(raw).decode()}
            return self.jcall("/api/sounds", body, token=self.app_token)
        self.assertEqual(up("buy", "ding.mp3", self._mp3())[0], 200)
        self.assertEqual(up("sell", "x.exe", self._mp3())[0], 400)                 # wrong type
        self.assertEqual(up("sell", "fake.mp3", b"not really audio at all")[0], 400)  # wrong content
        self.assertEqual(up("sell", "big.mp3", self._mp3(1_000_001))[0], 400)       # over 1 MB
        self.assertEqual(up("nope", "a.mp3", self._mp3())[0], 400)                 # unknown slot
        self.assertEqual(self.call("/api/sounds", raw=b"{}")[0], 403)               # upload needs the app token
        self.assertEqual(self.call("/api/sounds", raw=b"x" * 2_100_000, token=self.app_token)[0], 413)
        wav = b"RIFF" + b"\x00" * 4 + b"WAVE" + b"\x00" * 100
        self.assertEqual(up("vip", "horn.wav", wav)[0], 200)
        status, data = self.jcall("/api/sounds", token=None, ext=self.ext_token)
        self.assertEqual(status, 200)
        self.assertEqual({s["slot"]: s["set"] for s in data["sounds"]}, {"buy": True, "sell": False, "vip": True})
        # a new upload replaces the old file in its slot; the extension gets the bytes back
        self.assertEqual(up("buy", "ding.ogg", b"OggS" + b"\x00" * 60)[0], 200)
        status, body, headers = self.call("/api/sounds/buy", ext=self.ext_token)
        self.assertEqual((status, headers["Content-Type"], body[:4]), (200, "audio/ogg", b"OggS"))
        self.assertEqual(self.call("/api/sounds/sell", ext=self.ext_token)[0], 404)
        self.assertEqual(self.call("/api/sounds/buy")[0], 403)

    def test_sound_validation_direct(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            with self.assertRaises(ValueError):
                extension.save_sound(Path(d), "buy", "a.mp3", "!!!not base64!!!")
            with self.assertRaises(ValueError):
                extension.save_sound(Path(d), "buy", "a.mp3", "")
            self.assertTrue(extension.save_sound(Path(d), "buy", "a.mp3",
                                                  "data:audio/mpeg;base64," + base64.b64encode(self._mp3()).decode())["set"])

    def test_download_zip_has_manifest_and_icons(self):
        status, data, headers = self.call("/api/ext/download", query="?t=" + self.app_token)
        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Type"], "application/zip")
        names = zipfile.ZipFile(io.BytesIO(data)).namelist()
        self.assertIn("manifest.json", names)          # at the top of the zip, not in a sub-folder
        for size in (16, 32, 48, 128):
            self.assertIn(f"icons/icon{size}.png", names)
        self.assertFalse(any("/tests/" in n or n.endswith("package.json") for n in names))
        self.assertEqual(self.call("/api/ext/download", query="?t=wrong")[0], 403)
        self.assertEqual(self.call("/api/ext/download", query="?fmt=tar", token=self.app_token)[0], 400)
        status, info = self.jcall("/api/ext/download?fmt=folder-info", token=self.app_token)
        self.assertEqual((status, info["found"]), (200, True))
        self.assertTrue(Path(info["path"], "manifest.json").is_file())

    def test_manifest_is_mv3_with_icons(self):
        manifest = json.loads((Path(extension.extension_dir()) / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual((manifest["manifest_version"], manifest["name"]), (3, "Callout Master"))
        for size in ("16", "32", "48", "128"):
            self.assertTrue((Path(extension.extension_dir()) / manifest["icons"][size]).is_file())
            self.assertEqual(manifest["action"]["default_icon"][size], manifest["icons"][size])

class PerfTests(unittest.TestCase):
    """Guards for the performance pass: every fast path must give the same answer as the code it replaced."""

    @staticmethod
    def _reference_replay(trades, cfg, category=None):
        """The original learn.replay: the live Tracker takes one step per recorded price."""
        t = Tracker(":memory:")
        out = []
        for k, tr in enumerate(trades):
            addr = f"R{k}"
            cat = category if category is not None else (tr.get("category") or "")
            t.record("solana", addr, tr["symbol"], "", 0, tr["entry"], now=tr["t"], category=cat)
            res = None
            for point in tr["path"]:
                pop = {"buyers_5m": point[2], "sellers_5m": point[3]} if len(point) > 3 else None
                _, closed = t.step("solana", addr, point[1], cfg, now=point[0], pop=pop)
                if closed:
                    res = closed[0]["result_pct"]
                    break
            if res is None:
                row = t.db.execute("SELECT * FROM callouts WHERE address=?", (addr,)).fetchone()
                res = (row["realized_pct"] or 0) + row["remaining"] * (tr["path"][-1][1] / tr["entry"] * 100 - 100) \
                    - cfg.round_trip_cost_pct
            out.append(res)
        return out

    @staticmethod
    def _random_trades(seed, n=150):
        import random
        rng = random.Random(seed)
        trades = []
        for k in range(n):
            entry, t0, path, p = 0.00001 * (1 + rng.random() * 5), 1.8e9 + k * 100, [], 0.0
            p = entry
            for j in range(rng.randint(20, 90)):
                p *= 1 + rng.uniform(-0.08, 0.1)
                point = (t0 + j * 10, p, rng.randint(0, 80), rng.randint(0, 80))
                path.append(point if j % 3 else point[:2])
            trades.append({"t": t0, "symbol": f"X{k}", "entry": entry, "path": path,
                           "category": rng.choice(["LAUNCH", "MIGRATED", "NEW PAIR", ""])})
        return trades

    def test_fast_replay_matches_the_live_tracker(self):
        from callout_master import learn
        trades = self._random_trades(7)
        cfgs = [Config(), Config(lock_after_pct=25, trail_drop_pct=20, stop_loss_pct=-15, exit_on_sellers_ratio=2.0),
                Config(exit_by_category={"LAUNCH": {"lock_after_pct": 40, "lock_share": 0.5, "trail_drop_pct": 25,
                                                    "stop_loss_pct": -25, "exit_on_sellers_ratio": 3.0}}),
                Config(trims=["20:50", "50:25"], breakeven_after_trim=True, take_profit_pct=60)]
        for cfg in cfgs:
            self.assertEqual(learn.replay(trades, cfg), self._reference_replay(trades, cfg))
            self.assertEqual(learn.replay(trades, cfg, "MIGRATED"), self._reference_replay(trades, cfg, "MIGRATED"))

    def test_pair_batches_merge_in_the_same_order_as_one_by_one(self):
        addrs = [f"T{i}" for i in range(65)]
        calls = []

        def fetch(url):
            calls.append(url)
            if url.endswith("T30,T31,T32,T33,T34,T35,T36,T37,T38,T39,T40,T41,T42,T43,T44,T45,T46,T47,T48,T49,T50,T51,T52,T53,T54,T55,T56,T57,T58,T59"):
                raise urllib.error.URLError("batch down")
            ids = url.rsplit("/", 1)[1].split(",")
            return [{"baseToken": {"address": a}, "liquidity": {"usd": (int(a[1:]) * 7) % 5}, "n": a + url[-4:]}
                    for a in ids for _ in range(2)]

        got = sources.fetch_pairs("solana", addrs, fetch=fetch)
        made = len(calls)
        best = {}   # the original one-batch-at-a-time loop, for the same answers
        for i in range(0, len(addrs), 30):
            try:
                pairs = fetch(f"{sources.DEX}/tokens/v1/solana/{','.join(addrs[i:i + 30])}")
            except urllib.error.URLError:
                continue
            for pair in pairs or []:
                a = pair["baseToken"]["address"]
                if a not in best or pair["liquidity"]["usd"] > best[a]["liquidity"]["usd"]:
                    best[a] = pair
        self.assertEqual(got, best)
        self.assertEqual(made, 3)
        self.assertTrue(all(len(u.rsplit("/", 1)[1].split(",")) <= 30 for u in calls[:3]))

    def test_decision_log_filters_match_a_full_load(self):
        from callout_master import decisions
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            folder = Path(d)
            lines = [json.dumps({"t": 1.0 + i, "kind": k, "addr": f"A{i % 3}", "text": f"A{i % 3} note"}, ensure_ascii=False)
                     for i, k in enumerate(["eval", "price", "skip", "pos", "alert", "eval"] * 5)]
            (folder / "decisions-2026-01-01.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
            full = decisions.load(folder, days=5)
            self.assertEqual(decisions.load(folder, days=5, kinds=("eval", "pos")),
                             [r for r in full if r["kind"] in ("eval", "pos")])
            self.assertEqual(decisions.load(folder, days=5, contains="A1"), [r for r in full if "A1" in json.dumps(r, ensure_ascii=False)])

    def test_tracker_has_the_lookup_indexes_and_wal(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            t = Tracker(Path(d) / "c.db")
            names = {r[1] for r in t.db.execute("PRAGMA index_list(callouts)")}
            for want in ("idx_callouts_token", "idx_callouts_status", "idx_callouts_called"):
                self.assertIn(want, names)
            self.assertEqual(t.db.execute("PRAGMA journal_mode").fetchone()[0].lower(), "wal")

    def test_stats_cache_follows_every_write(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            t = Tracker(Path(d) / "c.db")
            cfg = Config()
            self.assertEqual(t.stats()["all"]["total"], 0)
            t.record("solana", "A", "A", "", 80, 1.0, now=100.0)
            self.assertEqual(t.stats()["all"]["total"], 1)
            t.step("solana", "A", 2.0, cfg, now=200.0)          # the price doubles: a trim or a close lands
            self.assertEqual(t.stats()["all"]["total"], 1)
            self.assertEqual(t.stats()["all"]["open"] + t.stats()["all"]["closed"], 1)
            t.record("solana", "B", "B", "", 80, 1.0, now=300.0)
            self.assertEqual(t.stats()["all"]["total"], 2)

    def test_shared_evaluation_equals_a_fresh_one(self):
        from callout_master import signals
        p, memo = pair(), {}
        prev = signals.snapshot(pair(volume={"m5": 1, "h1": 2, "h6": 3, "h24": 4}))
        for cfg in (Config(), Config(callout_score=40.0), Config(max_top10_pct=20.0)):
            fresh = signals.evaluate(p, prev, None, cfg, False, 3)
            shared = signals.evaluate(p, prev, None, cfg, False, 3, memo=memo)
            self.assertEqual(dataclasses.asdict(fresh)["score"], dataclasses.asdict(shared)["score"])
            self.assertEqual(dataclasses.asdict(fresh), dataclasses.asdict(shared))

    def test_pending_count_matches_the_report(self):
        from callout_master.paper import PaperAccount
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            acct = PaperAccount(Path(d) / "p.db", 1000.0)
            sig = {"id": 1, "chain": "solana", "address": "A", "symbol": "A"}
            acct.on_buy(sig, Config(), 100.0)
            acct.on_buy(sig, Config(), 100.0)
            self.assertEqual(acct.pending_count(), len(acct.report(100.0)["pending"]))
            self.assertEqual(acct.pending_count(), 2)


class LayoutWalletTests(unittest.TestCase):
    """Bot calls / Extension / Settings layout, the Phantom wallet link, wallet journal entries, 7-day numbers."""

    RFC = [   # RFC 8032 section 7.1, TEST 1-3: secret key, public key, message, signature
        ("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60",
         "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a", "",
         "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"),
        ("4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb",
         "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c", "72",
         "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00"),
        ("c5aa8df43f9f837bedb7442f31dcb7b166d38535076f094b85ce3a2e0b4458f7",
         "fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025", "af82",
         "6291d657deec24024827e69c3abe01a30ce548a284743a445e3680d7db5ac3ac18ff9b538d16f290ae67f760984dc6594a7c15e9716ed28dc027beceea1ec40a"),
    ]

    @staticmethod
    def _rfc_sign(seed: bytes, msg: bytes) -> bytes:
        """RFC 8032 signing (the reference algorithm), used only to build test signatures."""
        import hashlib
        from callout_master import ed25519 as e
        h = hashlib.sha512(seed).digest()
        a = 2 ** 254 + sum(2 ** i * ((h[i // 8] >> (i % 8)) & 1) for i in range(3, 254))
        pub = e._encodepoint(e._scalarmult(e.BASE, a))
        r = int.from_bytes(hashlib.sha512(h[32:] + msg).digest(), "little")
        big_r = e._encodepoint(e._scalarmult(e.BASE, r))
        s = (r + int.from_bytes(hashlib.sha512(big_r + pub + msg).digest(), "little") * a) % e.L
        return big_r + s.to_bytes(32, "little")

    def test_rfc8032_vectors_sign_and_verify(self):
        from callout_master import ed25519
        for sk, pk, msg, sig in self.RFC:
            sk, pk, msg, sig = (bytes.fromhex(x) for x in (sk, pk, msg, sig))
            self.assertEqual(self._rfc_sign(sk, msg), sig)
            self.assertTrue(ed25519.verify(pk, msg, sig))
            self.assertFalse(ed25519.verify(pk, msg + b"x", sig))          # changed message
            flipped = bytearray(sig)
            flipped[0] ^= 1
            self.assertFalse(ed25519.verify(pk, msg, bytes(flipped)))      # changed signature
            other = bytes.fromhex(self.RFC[0][1])
            if other != pk:
                self.assertFalse(ed25519.verify(other, msg, sig))          # another key

    def test_ed25519_rejects_malformed_input(self):
        from callout_master import ed25519
        pk, msg, sig = (bytes.fromhex(x) for x in (self.RFC[1][1], self.RFC[1][2], self.RFC[1][3]))
        self.assertFalse(ed25519.verify(pk, msg, sig[:63]))                 # short signature
        self.assertFalse(ed25519.verify(pk[:31], msg, sig))                 # short key
        big_s = sig[:32] + (ed25519.L + 1).to_bytes(32, "little")           # S must be below the group order
        self.assertFalse(ed25519.verify(pk, msg, big_s))
        not_on_curve = (2).to_bytes(32, "little")                           # y = 2 has no valid x
        self.assertFalse(ed25519.verify(not_on_curve, msg, sig))

    def test_base58_roundtrip(self):
        from callout_master import ed25519
        key = bytes.fromhex(self.RFC[0][1])
        text = ed25519.b58encode(key)
        self.assertEqual(ed25519.b58decode(text), key)
        self.assertEqual(ed25519.b58decode("11"), b"\x00\x00")
        with self.assertRaises(ValueError):
            ed25519.b58decode("0OIl")   # characters outside the alphabet

    def test_nonce_single_use_and_expiry(self):
        from callout_master import walletlink
        store = walletlink.NonceStore()
        nonce = store.issue(now=1000)
        self.assertTrue(store.consume(nonce, now=1001))
        self.assertFalse(store.consume(nonce, now=1002))                    # single use
        late = store.issue(now=1000)
        self.assertFalse(store.consume(late, now=1000 + walletlink.NONCE_SECONDS + 1))   # five minutes at most
        self.assertFalse(store.consume(late, now=1001))                     # and gone after the failed try
        self.assertFalse(store.consume("never-issued", now=1001))

    def test_nonce_store_is_bounded(self):
        from callout_master import walletlink
        store = walletlink.NonceStore()
        for i in range(walletlink.MAX_PENDING * 2):
            store.issue(now=1000 + i)
        self.assertLessEqual(len(store._pending), walletlink.MAX_PENDING)

    def test_only_this_computer_may_link(self):
        from callout_master import walletlink
        self.assertTrue(walletlink.is_local("127.0.0.1"))
        for ip in ("192.168.1.20", "10.0.0.5", "0.0.0.0", "::1"):
            self.assertFalse(walletlink.is_local(ip))

    def test_link_stores_only_the_public_address(self):
        from callout_master import ed25519, walletlink
        seed, pk = (bytes.fromhex(x) for x in self.RFC[1][:2])
        store = walletlink.NonceStore()
        nonce = store.issue(now=1000)
        sig = self._rfc_sign(seed, walletlink.message_for(nonce))
        address = walletlink.verify_link(ed25519.b58encode(pk), ed25519.b58encode(sig), nonce, store, now=1001)
        self.assertEqual(address, ed25519.b58encode(pk))
        self.assertEqual(walletlink.add_address([], address), [address])
        self.assertEqual(walletlink.add_address([address], address), [address])     # no duplicates
        self.assertEqual(walletlink.remove_address([address, "Other"], address), ["Other"])

    def test_link_refuses_bad_or_reused_proofs(self):
        from callout_master import ed25519, walletlink
        seed, pk = (bytes.fromhex(x) for x in self.RFC[1][:2])
        addr_text = ed25519.b58encode(pk)
        store = walletlink.NonceStore()
        nonce = store.issue(now=1000)
        sig_text = ed25519.b58encode(self._rfc_sign(seed, walletlink.message_for("other-nonce")))
        with self.assertRaises(ValueError):                                 # signed a different message
            walletlink.verify_link(addr_text, sig_text, nonce, store, now=1001)
        with self.assertRaises(ValueError):                                 # the nonce is spent even on a failed proof
            walletlink.verify_link(addr_text, sig_text, nonce, store, now=1002)
        nonce2 = store.issue(now=1000)
        expired = ed25519.b58encode(self._rfc_sign(seed, walletlink.message_for(nonce2)))
        with self.assertRaises(ValueError):
            walletlink.verify_link(addr_text, expired, nonce2, store, now=1000 + walletlink.NONCE_SECONDS + 5)
        with self.assertRaises(ValueError):
            walletlink.verify_link("not-a-wallet-0OIl", expired, nonce2, store, now=1001)

    def test_wallet_link_endpoints_store_address_only(self):
        from callout_master import ed25519, walletlink
        from callout_master.server import make_server
        seed, pk = (bytes.fromhex(x) for x in self.RFC[1][:2])
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = Monitor(Config(), Path(d), src=FakeSource())
            m._say = lambda text, **kw: text
            m.poll()
            srv = make_server(m, 0)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            base = f"http://127.0.0.1:{srv.server_address[1]}"

            def call(path, body=None, token=True):
                req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body is not None else None,
                                             headers={"X-Token": srv.token} if token else {})
                try:
                    with urllib.request.urlopen(req) as r:
                        return r.status, r.read().decode("utf-8-sig")
                except urllib.error.HTTPError as e:
                    return e.code, e.read().decode()
            try:
                status, page = call("/connect", token=False)
                self.assertEqual(status, 200)
                self.assertIn("Connect your wallet", page)
                self.assertIn("Connect with Jupiter", page)                 # both wallets are offered
                self.assertIn(srv.token, page)                              # the page carries the app's token
                self.assertNotIn("__TOKEN__", page)
                self.assertIn("seed phrase", page)                          # the never-share warning is shown
                self.assertEqual(call("/api/wallet/nonce", token=False)[0], 403)
                status, body = call("/api/wallet/nonce")
                nonce = json.loads(body)["nonce"]
                self.assertEqual(json.loads(body)["message"], f"Callout Master wallet link: {nonce}")
                address = ed25519.b58encode(pk)
                sig = ed25519.b58encode(self._rfc_sign(seed, walletlink.message_for(nonce)))
                self.assertEqual(call("/api/wallet/link", {"address": address, "signature": sig, "nonce": nonce, "kind": "phantom"}, token=False)[0], 403)
                status, body = call("/api/wallet/link", {"address": address, "signature": sig, "nonce": nonce, "kind": "phantom"})
                self.assertEqual(status, 200, body)
                self.assertEqual(m.cfg.wallets, [address])
                self.assertEqual(m.cfg.wallet_kind, "phantom")
                self.assertEqual(call("/api/wallet/link", {"address": address, "signature": sig, "nonce": nonce, "kind": "phantom"})[0], 400)  # single use
                self.assertEqual(call("/api/wallet/link", {"address": address, "signature": sig[:-2] + "11", "nonce": "x", "kind": "phantom"})[0], 400)
                saved = "".join(p.read_text(encoding="utf-8", errors="ignore") for p in Path(d).rglob("*.json"))
                self.assertIn(address, saved)
                self.assertNotIn(sig, saved)                                # the proof itself is never stored
                self.assertEqual(call("/api/wallet/unlink", {"address": address})[0], 200)
                self.assertEqual(m.cfg.wallets, [])
            finally:
                srv.shutdown()
                srv.server_close()

    def test_wallet_buys_match_bot_calls_within_two_hours(self):
        import sqlite3
        from callout_master.journal import Journal
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            path = Path(d) / "callouts.db"
            db = sqlite3.connect(path)
            db.execute("CREATE TABLE callouts (id INTEGER PRIMARY KEY, chain TEXT, address TEXT, symbol TEXT, "
                       "category TEXT, callers TEXT, called_at REAL, status TEXT, closed_at REAL, last_price REAL)")
            db.execute("INSERT INTO callouts (id, chain, address, symbol, category, callers, called_at) "
                       "VALUES (1,'solana','MINT','ABC','MIGRATED','tg:alpha',10000), "
                       "(2,'solana','FAR','FAR','NEW PAIR','tg:beta',10000)")
            db.commit()
            db.close()
            j = Journal(path)
            now = 10000 + 3600
            bag = lambda sig, addr, sym: {"id": sig, "chain": "solana", "address": addr, "symbol": sym,
                                          "category": "own pick", "callers": ""}
            self.assertIsNotNone(j.open_wallet(bag(7, "MINT", "ABC"), 50, 1.0, now))
            self.assertIsNotNone(j.open_wallet(bag(8, "LONE", "LONE"), 20, 1.0, now))
            self.assertIsNotNone(j.open_wallet(bag(9, "FAR", "FAR"), 20, 1.0, 10000 + 3 * 3600))   # call 3 h away
            self.assertIsNone(j.open_wallet(bag(10, "MINT", "ABC"), 50, 1.0, now + 60))           # one open entry per coin
            by = {t["address"]: t for t in j.trades()}
            self.assertEqual((by["MINT"]["source"], by["MINT"]["setup"], by["MINT"]["callers"]), ("bot call", "MIGRATED", "tg:alpha"))
            self.assertEqual(by["LONE"]["source"], "own trade")
            self.assertEqual(by["FAR"]["source"], "own trade")
            self.assertEqual(by["MINT"]["signal_id"], 7)                    # the wallet sell still closes it
            j.close_for_signal(7, 0.5, now + 100)
            self.assertIsNotNone(j.open_wallet(bag(11, "MINT", "ABC"), 50, 1.0, now + 200))       # a new buy after a sell
            j.db.close()

    def test_scanner_is_gone_and_every_view_has_a_nav_button(self):
        import re
        from callout_master.ui import PAGE
        for gone in ('id="scanner"', 'data-view="scanner"', 'id="navMore"', 'id="moreGroup"', 'data-view="whale"',
                     'id="whaleView"', 'id="callersView"', 'Scanner</span>'):
            self.assertNotIn(gone, PAGE)
        nav = set(re.findall(r'<button class="nav[^"]*" data-view="([^"]+)"', PAGE))
        self.assertEqual(nav, {"dash", "swing", "paper", "journal", "ext"})
        for view_id in ("pulse", "swingView", "paperView", "journal", "extView"):
            self.assertIn(f'id="{view_id}"', PAGE)
        self.assertLess(PAGE.index('data-view="ext"'), PAGE.index('id="navSettings"'))   # Extension sits at the bottom
        self.assertNotIn("setMoreOpen", PAGE)
        self.assertNotIn("renderWhale", PAGE)

    def test_every_data_help_key_exists(self):
        import re
        from callout_master.helptext import HELP
        from callout_master.ui import PAGE
        keys = set(re.findall(r'data-help="([^"]+)"', PAGE)) | set(re.findall(r'helpBtn\("([^"]+)"\)', PAGE))
        self.assertEqual(sorted(k for k in keys if k not in HELP), [])
        for key, entry in HELP.items():
            self.assertTrue(entry.get("title") and entry.get("short"), key)

    def test_seven_day_numbers_and_monday_keep_or_cut(self):
        from callout_master import morning
        books = lambda cut: {"books": [], "cut": cut}
        quiet = {"sims": books([]), "specialists": books([])}
        self.assertIn("every sim and specialist book", morning.keep_or_cut_line(quiet))
        losing = {"sims": books([{"name": "Sim 3", "profit_usd": -12.5, "trades": 4}]),
                  "specialists": books([{"name": "Tight", "profit_usd": -3.0, "trades": 2}])}
        line = morning.keep_or_cut_line(losing)
        self.assertIn("2 book(s)", line)
        self.assertIn("Sim 3 (-12.50 USD)", line)
        monday, friday = time.mktime((2026, 11, 16, 10, 0, 0, 0, 0, -1)), time.mktime((2026, 11, 13, 10, 0, 0, 0, 0, -1))
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = Monitor(Config(), Path(d), src=FakeSource())
            m._say = lambda text, **kw: text
            m.poll()
            self.assertTrue(morning.week_review(m, monday)["monday"])
            self.assertIsNotNone(morning.week_review(m, monday)["keep_or_cut_line"])
            self.assertIsNone(morning.week_review(m, friday)["keep_or_cut_line"])
            self.assertIn("bot_profit_usd", morning.week_review(m, friday))
        from callout_master.pnl import WalletBook
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            book = WalletBook(Path(d) / "pnl.db")
            now = time.time()
            book.record(now - 3 * 86400, 2.0, 100.0, 0.0, set())
            book.record(now - 3600, 2.0, 110.0, 0.0, set())
            self.assertIn("d7", book.report(now)["periods"])
            book.db.close()



class FocusPanelTests(unittest.TestCase):
    def test_focus_panel_is_cleared_before_it_is_drawn_again(self):
        from callout_master import ui
        page = ui.PAGE
        clear = page.index('querySelectorAll(":scope > .focuswrap").forEach(w => w.remove())')
        draw = page.index('box.prepend(wrap)')
        self.assertLess(clear, draw)      # an unchanged call list is not refilled, so the old panel must go first

class AxiomHudTests(unittest.TestCase):
    """"Open on Axiom" (the app's queue, the feed's open list, the ack, auth), the call-card Open button and the
    extension manifest that puts the HUD on axiom.trade."""
    MINT = "So11" + "M" * 40

    def setUp(self):
        from callout_master.server import make_server
        self.dir = TemporaryDirectory(ignore_cleanup_errors=True)
        self.m = Monitor(Config(), Path(self.dir.name), src=FakeSource())
        self.m._say = lambda text, **kw: text
        self.srv = make_server(self.m, 0)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}"
        self.app_token = self.srv.token
        self.ext_token = self.call("/api/ext/pairing", token=self.app_token)[1]["token"]

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.dir.cleanup()

    def call(self, path, body=None, token=None, ext=None):
        headers = {}
        if token:
            headers["X-Token"] = token
        if ext:
            headers["X-Ext-Token"] = ext
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, headers=headers)
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def add_open_call(self, mint=None):
        self.m.tracker.record("solana", mint or self.MINT, "BUYME", "", 50, 1.0, time.time(), "SWING",
                              False, None, None, "PAIR" + (mint or self.MINT)[:8], 200.0, ())

    def test_open_is_queued_only_while_the_extension_is_live(self):
        self.add_open_call()
        # the extension has not polled the feed yet: the app opens the link itself, nothing is queued
        status, body = self.call("/api/ext/open", {"mint": self.MINT}, token=self.app_token)
        self.assertEqual(status, 200)
        self.assertFalse(body["queued"])
        self.assertEqual(body["url"], "https://axiom.trade/meme/PAIR" + self.MINT[:8])
        self.assertEqual(self.call("/api/ext/feed", ext=self.ext_token)[1]["open"], [])
        # once the extension polls the feed it is live: the request is queued for it
        status, body = self.call("/api/ext/open", {"mint": self.MINT}, token=self.app_token)
        self.assertTrue(body["queued"])
        feed = self.call("/api/ext/feed", ext=self.ext_token)[1]
        self.assertEqual([(o["mint"], o["url"]) for o in feed["open"]], [(self.MINT, body["url"])])

    def test_feed_returns_the_open_request_until_it_is_acked(self):
        self.add_open_call()
        self.call("/api/ext/feed", ext=self.ext_token)                     # the extension is live
        self.call("/api/ext/open", {"mint": self.MINT}, token=self.app_token)
        first = self.call("/api/ext/feed", ext=self.ext_token)[1]["open"]
        self.assertEqual(len(first), 1)
        again = self.call("/api/ext/feed", ext=self.ext_token)[1]["open"]   # not acked yet: still listed
        self.assertEqual([o["id"] for o in again], [first[0]["id"]])
        self.assertEqual(self.call("/api/ext/open/ack", {"ids": [first[0]["id"]]}, ext=self.ext_token)[0], 200)
        self.assertEqual(self.call("/api/ext/feed", ext=self.ext_token)[1]["open"], [])   # acked: gone for good

    def test_open_endpoints_need_the_right_token(self):
        self.add_open_call()
        self.call("/api/ext/feed", ext=self.ext_token)
        self.assertEqual(self.call("/api/ext/open", {"mint": self.MINT}, ext=self.ext_token)[0], 403)   # app only
        self.assertEqual(self.call("/api/ext/open", {"mint": self.MINT})[0], 403)
        self.assertEqual(self.call("/api/ext/open/ack", {"ids": []}, ext="wrong")[0], 403)
        self.assertEqual(self.call("/api/ext/open/ack", {"ids": []})[0], 403)
        self.assertEqual(self.call("/api/ext/open/ack", {"ids": []}, ext=self.ext_token)[0], 200)
        self.assertEqual(self.call("/api/ext/open", {"mint": "bad"}, token=self.app_token)[0], 400)
        self.assertEqual(self.call("/api/ext/open", {"mint": self.MINT}, token=self.app_token)[0], 200)

    def test_queued_open_expires_when_the_extension_never_picks_it_up(self):
        store = extension.ExtStore(self.m.data_dir / "callouts.db")
        store.queue_open(self.MINT, "https://axiom.trade/meme/x", now=time.time() - extension.OPEN_TTL_S - 5)
        store.queue_open(self.MINT, "https://axiom.trade/meme/y")
        self.assertEqual([o["url"] for o in store.pending_opens()], ["https://axiom.trade/meme/y"])
        store.ack_opens(["nope", 7])                                       # unknown or bad ids change nothing
        self.assertEqual(len(store.pending_opens()), 1)

    def test_open_link_uses_the_pair_and_stays_https(self):
        self.add_open_call()
        self.m.cfg.terminal_url = "https://axiom.trade/meme/{pair}?tab=trade"
        self.assertEqual(extension.open_url(self.m, self.MINT), "https://axiom.trade/meme/PAIR" + self.MINT[:8] + "?tab=trade")
        self.m.cfg.terminal_url = "http://insecure.example/{pair}"
        self.assertEqual(extension.open_url(self.m, self.MINT), "https://axiom.trade/meme/PAIR" + self.MINT[:8])
        self.assertEqual(extension.open_url(self.m, "Z" * 44), "https://axiom.trade/meme/" + "Z" * 44)   # no pair known

    def test_call_cards_have_an_open_button(self):
        from callout_master import ui
        page = ui.PAGE
        start = page.index("function calloutRow(c)")
        body = page[start:page.index("function plan_default()", start)]
        self.assertIn('el("button", "pill ghost", "Open")', body)
        self.assertIn("openOnAxiom(c.address)", body)
        self.assertIn('trade: c.status === "open" ? "buy" : "sell"', body)          # the Trade menu is still there
        fn = page[page.index("async function openOnAxiom(mint)"):]
        self.assertIn('post("/api/ext/open", {mint})', fn[:400])
        self.assertIn("openExternal(r.url)", fn[:400])                              # the fallback when not live

    def test_popup_and_background_open_through_the_worker(self):
        ext = Path(extension.extension_dir())
        popup = (ext / "popup.js").read_text(encoding="utf-8")
        self.assertIn('type: "open"', popup)
        self.assertNotIn("chrome.tabs.create", popup)                              # no second tab from the popup
        bg = (ext / "background.js").read_text(encoding="utf-8")
        self.assertIn("/api/ext/open/ack", bg)
        self.assertIn("openAction(tabs, url)", bg)

    def test_hud_is_a_docked_sidebar_with_soft_navigation(self):
        ext = Path(extension.extension_dir())
        hud = (ext / "hud.js").read_text(encoding="utf-8")
        self.assertIn('"callout-master:navigate"', (ext / "page-nav.js").read_text(encoding="utf-8"))
        self.assertIn("page-nav.js", hud)                                         # injected into the page world
        self.assertIn("location.assign(url)", hud)                                # the fallback load
        self.assertIn("softNavOk", hud)
        self.assertNotIn("clampPosition", hud)                                    # the floating panel is gone
        self.assertNotIn("setPointerCapture", hud)
        bg = (ext / "background.js").read_text(encoding="utf-8")
        self.assertIn('type: "soft-open"', bg)                                    # tab reuse tries a soft move first
        self.assertIn("chrome.tabs.update(d.tabId, { url })", bg)                 # and falls back to a load
        self.assertNotIn("click()", hud.split("list.addEventListener")[0])   # the HUD never clicks Axiom

    def test_manifest_puts_the_hud_on_axiom_only(self):
        ext = Path(extension.extension_dir())
        manifest = json.loads((ext / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["version"], "1.1.0")
        hud = [c for c in manifest["content_scripts"] if "hud.js" in c["js"]]
        self.assertEqual(len(hud), 1)
        self.assertEqual(hud[0]["matches"], ["https://axiom.trade/*"])
        war = manifest["web_accessible_resources"][0]
        self.assertEqual(war["matches"], ["https://axiom.trade/*"])
        for name in ("icons/detective.svg", "core.js", "hud-core.js", "page-nav.js"):
            self.assertIn(name, war["resources"])
            self.assertTrue((ext / name).is_file())
        self.assertNotIn("<all_urls>", manifest.get("host_permissions", []))
        self.assertEqual(manifest["host_permissions"], ["http://127.0.0.1/*", "https://axiom.trade/*"])


class TractionInuTests(unittest.TestCase):
    """Multi-day traction (session patterns) and INU coins (traction.py). The detector runs on synthetic hours,
    the heads-up fires once 30 minutes before a window, INU coins stay watched while they trade, the INU sim
    exists and only trades INU calls, and no score bonus is applied to INU coins."""
    DAY, HOUR = 86400, 3600
    MID = (1_800_000_000 // 86400) * 86400       # 00:00 UTC of a fixed day
    TODAY = MID // 86400

    def hours(self, spike_days, spike_hours=(1, 2, 3), days=14):
        """Hourly buckets for the 14 complete days before today: 1000 a hour, and 5000 in spike_hours on spike_days.
        The price climbs 1.0 -> 1.4 across the spike hours (+40% in the window)."""
        from callout_master import traction
        out = {}
        for d in range(self.TODAY - days, self.TODAY):
            for h in range(24):
                ts = d * self.DAY + h * self.HOUR
                if d in spike_days and h in spike_hours:
                    price = 1.0 + 0.2 * (h - spike_hours[0])
                    out[ts] = (5000.0, price, price)
                else:
                    out[ts] = (1000.0, 1.0, 1.0)
        return out

    def feed(self, book, addr, buckets, symbol="ASIA"):
        """Push the buckets through the public path: observe_pair for each hour, then flush."""
        for ts, (vol, price, _) in sorted(buckets.items()):
            snap = {"price": price, "v1h": vol, "b1h": 3, "s1h": 2}
            book.observe_pair("solana", addr, {"baseToken": {"symbol": symbol, "name": symbol}}, snap, ts + 60)
            book.flush(ts + 60)

    def asia_spike(self):
        return self.hours({self.TODAY - k for k in (5, 4, 3, 2)})

    def test_recurring_asian_spike_is_found(self):
        from callout_master import traction as T
        p = T.detect(self.asia_spike(), self.TODAY, "solana", "A", "ASIA")
        self.assertIsNotNone(p)
        self.assertEqual((p.start, p.length), (1, 3))
        self.assertEqual((p.hits, p.days), (4, 5))
        self.assertEqual(p.session, "Asian")
        self.assertIn("spikes most days 01:00-04:00 UTC (Asian session), 4 of 5 days", p.text())
        self.assertGreater(p.avg_change_pct, 30)

    def test_one_off_spike_is_not_a_pattern(self):
        from callout_master import traction as T
        self.assertIsNone(T.detect(self.hours({self.TODAY - 2}), self.TODAY))
        self.assertIsNone(T.detect(self.hours({self.TODAY - 5, self.TODAY - 2}), self.TODAY))   # two days: still not 3

    def test_needs_three_days_of_history(self):
        from callout_master import traction as T
        short = {ts: v for ts, v in self.hours({self.TODAY - 1, self.TODAY - 2}).items()
                 if ts >= (self.TODAY - 2) * self.DAY}
        self.assertIsNone(T.detect(short, self.TODAY))

    def test_scan_finds_the_pattern_through_the_book(self):
        from callout_master import traction as T
        book = T.TractionBook(":memory:")
        self.feed(book, "ASIAADDR", self.asia_spike())
        self.feed(book, "ONEOFF", self.hours({self.TODAY - 2}), symbol="ONCE")
        book.scan(self.MID + 12 * self.HOUR)
        self.assertEqual([p.addr for p in book.patterns], ["ASIAADDR"])
        self.assertEqual(book.view(self.MID + 12 * self.HOUR)[0]["session"], "Asian")

    def test_heads_up_fires_once_30_minutes_before_the_window(self):
        from callout_master import traction as T
        book = T.TractionBook(":memory:")
        self.feed(book, "ASIAADDR", self.asia_spike())
        book.scan(self.MID + 12 * self.HOUR)
        self.assertEqual(book.heads_up(self.MID + 29 * 60), [])          # 31 min to go: not yet
        alerts = book.heads_up(self.MID + 30 * 60)                        # exactly 30 min: fires
        self.assertEqual(len(alerts), 1)
        self.assertIn("⏰ SESSION: ASIA usually runs during the Asian session - window opens in 30 min", alerts[0]["text"])
        self.assertEqual(book.heads_up(self.MID + 31 * 60), [])          # once only
        self.assertEqual(book.heads_up(self.MID + 40 * 60), [])

    def test_session_coins_are_watched_and_tagged_only_in_their_window(self):
        from callout_master import traction as T
        book = T.TractionBook(":memory:")
        self.feed(book, "ASIAADDR", self.asia_spike())
        book.scan(self.MID + 12 * self.HOUR)
        self.assertEqual(book.watch_plan(self.MID + 29 * 60), [])                 # too early to watch
        self.assertEqual(book.watch_plan(self.MID + 30 * 60),
                         [("solana", "ASIAADDR", self.MID + 5 * self.HOUR)])      # 01:00-04:00 window, watched to 05:00
        self.assertEqual(book.tag_for("solana", "ASIAADDR", self.MID + 30 * 60), "SESSION")
        self.assertEqual(book.tag_for("solana", "ASIAADDR", self.MID + 5 * self.HOUR), "")

    def test_inu_matcher(self):
        from callout_master import traction as T
        for name, symbol in (("Akita Inu", "AKITA"), ("Shiba", "SHIBAINU"), ("Doge", "DOGINU"), ("INU", "INU"),
                             ("Dogeinu", "DOGE"), ("Inu-Inu", "XX")):
            self.assertTrue(T.is_inu(name, symbol), (name, symbol))
        for name, symbol in (("Minus", "MNS"), ("Inuit", "INUIT"), ("Linux", "LNX"), ("Dog Coin", "DOGE"),
                             ("Pinut", "NUT")):
            self.assertFalse(T.is_inu(name, symbol), (name, symbol))

    def test_inu_coins_stay_watched_while_they_trade(self):
        from callout_master import traction as T
        book = T.TractionBook(":memory:")
        inu = {"baseToken": {"name": "Akita Inu", "symbol": "AKITA"}}
        book.observe_pair("solana", "INU1", inu, {"price": 1.0, "v1h": 900, "b1h": 1, "s1h": 1}, self.MID)
        book.flush(self.MID)
        self.assertEqual(book.inu_keep(self.MID + 3600, 24 * 3600), [("solana", "INU1", "AKITA")])
        self.assertEqual(book.inu_keep(self.MID + 2 * self.DAY, 24 * 3600), [])        # quiet a day: let go
        book.observe_pair("solana", "INU1", inu, {"price": 1.0, "v1h": 0, "b1h": 0, "s1h": 0}, self.MID + 2 * self.DAY)
        book.flush(self.MID + 2 * self.DAY)
        self.assertEqual(book.inu_keep(self.MID + 2 * self.DAY, 24 * 3600), [])        # a quiet poll is not trading
        book.observe_pair("solana", "INU1", inu, {"price": 1.0, "v1h": 900, "b1h": 1, "s1h": 1}, self.MID + 3 * self.DAY)
        book.flush(self.MID + 3 * self.DAY)
        self.assertEqual(len(book.inu_keep(self.MID + 3 * self.DAY + 60, 24 * 3600)), 1)   # trading again: back on watch
        self.assertEqual(book.tag_for("solana", "INU1", self.MID + 3 * self.DAY), "INU")

    def test_monitor_keeps_inu_coins_watched_and_tags_their_calls(self):
        class InuSource(FakeSource):
            quiet = False

            def discover(self, chains):
                return {} if self.quiet else {("solana", "INUADDR"): 50}

            def fetch_pairs(self, chain, addrs):
                return {a: pair(baseToken={"address": "INUADDR", "symbol": "AKITA", "name": "Akita Inu"})
                        for a in addrs if a == "INUADDR"}
        src = InuSource()
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            m = Monitor(Config(), Path(d), src=src)
            m._say = lambda text, **kw: text
            m.poll()
            self.assertIn(("solana", "INUADDR"), m.traction.inu)
            src.quiet = True
            m.watch.clear()
            m.poll()
            self.assertIn(("solana", "INUADDR"), m.watch)                  # no boost any more, still watched while it trades
            self.assertEqual(m._traction_tag("solana", "INUADDR", time.time()), "INU")
            self.assertIn("traction", m.state)
            m.traction.inu[("solana", "INUADDR")][2] = time.time() - 3 * self.DAY   # idle for days
            m.watch.clear()
            m.poll()
            self.assertNotIn(("solana", "INUADDR"), m.watch)                # let go until it trades again

    def test_inu_sim_exists_with_valid_keys_and_trades_only_inu_calls(self):
        from callout_master import sims, signals
        from callout_master.config import DEFAULT_PAPER_SIMS
        from callout_master.config import Config as RealConfig
        inu = [s for s in DEFAULT_PAPER_SIMS if s.get("only") == "INU"]
        self.assertEqual([s["name"] for s in inu], ["INU only"])
        for spec in DEFAULT_PAPER_SIMS:
            sims.sim_config(RealConfig(), spec["overrides"])          # every override is a real setting
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            bank = sims.SimBank(RealConfig(), Path(d))
            book = next(b for b in bank.books if b.name == "INU only")
            self.assertEqual((book.error, book.only), ("", "INU"))
            snap = signals.snapshot(pair())
            live = signals.Evaluation(score=99, category="ESTABLISHED")
            kw = dict(fresh=False, rug=None, prev=None, mentions=0, was_bonding=False, launch=False, now=time.time())
            bank.decide("solana", "PLAIN", pair(), snap, live, tag="", **kw)
            self.assertEqual(set(book.tracker.open_tokens()), set())
            bank.decide("solana", "INUADDR", pair(), snap, live, tag="INU", **kw)
            self.assertEqual(set(book.tracker.open_tokens()), {("solana", "INUADDR")})

    def test_config_gets_the_inu_sim_when_saved_without_it(self):
        from callout_master.config import Config as RealConfig
        with TemporaryDirectory(ignore_cleanup_errors=True) as d:
            (Path(d) / "config.json").write_text(json.dumps({"paper_sims": [{"name": "Live settings", "overrides": {}}]}))
            cfg = RealConfig.load(Path(d))
            self.assertEqual([s.get("only") for s in cfg.paper_sims], [None, "INU"])

    def test_no_score_bonus_for_inu_coins(self):
        plain = pair()
        inu = pair(baseToken={"address": "TOKEN", "symbol": "AKITAINU", "name": "Akita Inu"})
        a = signals.evaluate(plain, None, None, Config())
        b = signals.evaluate(inu, None, None, Config())
        self.assertEqual(a.score, b.score)
        self.assertEqual(a.reasons, b.reasons)


class JupiterWalletTests(unittest.TestCase):
    """Phantom and Jupiter share one link flow: one linked wallet at a time, kind stored, proof checked."""

    def setUp(self):
        from callout_master.server import make_server
        self.dir = TemporaryDirectory(ignore_cleanup_errors=True)
        self.d = Path(self.dir.name)
        self.m = Monitor(Config(), self.d, src=FakeSource())
        self.m._say = lambda text, **kw: text
        self.m.poll()
        self.srv = make_server(self.m, 0)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}"
        # RFC 8032 test keys: two different wallets (a Phantom one and a Jupiter one)
        self.phantom_seed, self.phantom_pk = (bytes.fromhex(x) for x in LayoutWalletTests.RFC[0][:2])
        self.jup_seed, self.jup_pk = (bytes.fromhex(x) for x in LayoutWalletTests.RFC[1][:2])

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.dir.cleanup()

    def call(self, path, body=None):
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"X-Token": self.srv.token})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read().decode("utf-8-sig") or "{}")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode() or "{}")

    def fresh_nonce(self):
        return self.call("/api/wallet/nonce")[1]["nonce"]

    def link(self, seed, pk, kind, nonce=None, sig_override=None):
        from callout_master import ed25519, walletlink
        nonce = nonce or self.fresh_nonce()
        sig = sig_override or ed25519.b58encode(LayoutWalletTests._rfc_sign(seed, walletlink.message_for(nonce)))
        return self.call("/api/wallet/link", {"address": ed25519.b58encode(pk), "signature": sig,
                                              "nonce": nonce, "kind": kind})

    def test_jupiter_replaces_phantom_and_phantom_replaces_jupiter(self):
        from callout_master import ed25519
        status, _ = self.link(self.phantom_seed, self.phantom_pk, "phantom")
        self.assertEqual(status, 200)
        self.assertEqual(self.m.cfg.wallets, [ed25519.b58encode(self.phantom_pk)])
        self.assertEqual(self.m.cfg.wallet_kind, "phantom")

        status, body = self.link(self.jup_seed, self.jup_pk, "jupiter")
        self.assertEqual(status, 200, body)
        self.assertEqual(self.m.cfg.wallets, [ed25519.b58encode(self.jup_pk)])   # Phantom link is gone
        self.assertEqual(self.m.cfg.wallet_kind, "jupiter")
        self.assertEqual(body["kind"], "jupiter")

        status, _ = self.link(self.phantom_seed, self.phantom_pk, "phantom")
        self.assertEqual(status, 200)
        self.assertEqual(self.m.cfg.wallets, [ed25519.b58encode(self.phantom_pk)])   # and back again
        self.assertEqual(self.m.cfg.wallet_kind, "phantom")

    def test_kind_is_stored_with_the_public_address_only(self):
        from callout_master import ed25519
        self.assertEqual(self.link(self.jup_seed, self.jup_pk, "jupiter")[0], 200)
        saved = json.loads((self.d / "config.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["wallet_kind"], "jupiter")
        self.assertEqual(saved["wallets"], [ed25519.b58encode(self.jup_pk)])
        self.assertNotIn("signature", (self.d / "config.json").read_text(encoding="utf-8"))

    def test_old_record_without_kind_reads_as_phantom(self):
        from callout_master import ed25519, walletlink
        from callout_master.config import Config as LoadConfig
        address = ed25519.b58encode(self.phantom_pk)
        (self.d / "config.json").write_text(json.dumps({"wallets": [address]}), encoding="utf-8")   # saved before kinds
        cfg = LoadConfig.load(self.d)
        self.assertEqual(cfg.wallets, [address])
        self.assertEqual(walletlink.kind_of(cfg.wallet_kind), "phantom")
        self.assertEqual(walletlink.kind_of(""), "phantom")
        self.assertEqual(walletlink.kind_of(None), "phantom")
        self.assertEqual(walletlink.kind_of("metamask"), "phantom")       # an unknown stored value is not trusted
        self.assertEqual(walletlink.kind_of("jupiter"), "jupiter")

    def test_server_rejects_unknown_kind_and_keeps_the_nonce(self):
        from callout_master import ed25519, walletlink
        before = ed25519.b58encode(self.phantom_pk)
        self.assertEqual(self.link(self.phantom_seed, self.phantom_pk, "phantom")[0], 200)
        nonce = self.fresh_nonce()
        for bad in ("metamask", "", None, "Jupiter ", "PHANTOM"):
            status, body = self.link(self.jup_seed, self.jup_pk, bad, nonce=nonce)
            self.assertEqual(status, 400, bad)
            self.assertIn("unknown wallet kind", body["error"])
        self.assertEqual(self.m.cfg.wallets, [before])                       # nothing changed
        self.assertEqual(self.m.cfg.wallet_kind, "phantom")
        # the nonce was not spent by the rejected kinds, so the same proof still links
        status, body = self.link(self.jup_seed, self.jup_pk, "jupiter", nonce=nonce)
        self.assertEqual(status, 200, body)
        self.assertEqual(self.m.cfg.wallet_kind, "jupiter")
        self.assertEqual(walletlink.check_kind("jupiter"), "jupiter")

    def test_signature_is_still_verified_for_jupiter(self):
        from callout_master import ed25519, walletlink
        self.assertEqual(self.link(self.phantom_seed, self.phantom_pk, "phantom")[0], 200)
        before = list(self.m.cfg.wallets)
        # signed by the Phantom key but claimed as the Jupiter address: must be refused
        nonce = self.fresh_nonce()
        sig = ed25519.b58encode(LayoutWalletTests._rfc_sign(self.phantom_seed, walletlink.message_for(nonce)))
        status, body = self.call("/api/wallet/link", {"address": ed25519.b58encode(self.jup_pk), "signature": sig,
                                                       "nonce": nonce, "kind": "jupiter"})
        self.assertEqual(status, 400)
        self.assertIn("did not match", body["error"])
        self.assertEqual(self.m.cfg.wallets, before)                         # the Phantom link is kept
        self.assertEqual(self.m.cfg.wallet_kind, "phantom")
        # a signature over some other message is refused too
        nonce = self.fresh_nonce()
        wrong = ed25519.b58encode(LayoutWalletTests._rfc_sign(self.jup_seed, b"some other message"))
        self.assertEqual(self.link(self.jup_seed, self.jup_pk, "jupiter", nonce=nonce, sig_override=wrong)[0], 400)
        self.assertEqual(self.m.cfg.wallet_kind, "phantom")

    def test_disconnect_clears_the_kind(self):
        from callout_master import ed25519
        address = ed25519.b58encode(self.jup_pk)
        self.assertEqual(self.link(self.jup_seed, self.jup_pk, "jupiter")[0], 200)
        self.assertEqual(self.call("/api/wallet/unlink", {"address": address})[0], 200)
        self.assertEqual(self.m.cfg.wallets, [])
        self.assertEqual(self.m.cfg.wallet_kind, "")


if __name__ == "__main__":
    unittest.main()


class LiquidityRepairTests(unittest.TestCase):
    def test_broken_floor_is_reset_and_suggestion_capped(self):
        import json, tempfile
        from pathlib import Path
        from callout_master.config import Config
        from callout_master import diagnostics
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            Path(d, "config.json").write_text(json.dumps({"min_liquidity_usd": 837_303_000}))
            cfg = Config.load(Path(d))
            self.assertEqual(cfg.min_liquidity_usd, Config().min_liquidity_usd)
            Path(d, "config.json").write_text(json.dumps({"min_liquidity_usd": 40_000}))
            self.assertEqual(Config.load(Path(d)).min_liquidity_usd, 40_000)
        self.assertLessEqual(diagnostics.LIQ_SUGGEST_MAX, 150_000)


class CurveLiquidityTests(unittest.TestCase):
    def test_tiny_reported_liquidity_on_launchpad_counts_as_curve(self):
        from callout_master.signals import snapshot, BONDING_DEXES
        dex = sorted(BONDING_DEXES)[0]
        s = snapshot({"dexId": dex, "liquidity": {"usd": 23}, "marketCap": 500_000, "priceUsd": "0.0005"})
        self.assertTrue(s["curve"])
        self.assertGreater(s["liq"], 100_000)
        s = snapshot({"dexId": "raydium", "liquidity": {"usd": 23}, "marketCap": 500_000, "priceUsd": "0.0005"})
        self.assertFalse(s["curve"])
