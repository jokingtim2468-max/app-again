import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from callout_master import signals
from callout_master.config import Config
from callout_master.monitor import Monitor
from callout_master.tracker import Tracker


def pair(**over):
    p = {
        "chainId": "solana", "url": "https://dexscreener.com/solana/x",
        "baseToken": {"address": "TOKEN", "symbol": "MOON", "name": "Moon"},
        "priceUsd": "0.001", "marketCap": 500_000,
        "liquidity": {"usd": 60_000},
        "volume": {"m5": 40_000, "h1": 150_000, "h6": 300_000},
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
        self.cfg, self.t = Config(), Tracker(":memory:")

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
        self.assertEqual((s["closed"], s["take_profit"], s["stop_loss"], s["expired"]), (3, 1, 1, 1))
        self.assertAlmostEqual(s["avg_result_pct"], round((47 - 63 + 7) / 3, 2))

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

    def rugcheck_summary(self, addr):
        return {"risks": [{"name": "Creator history of rugged tokens", "level": "danger"}]}

    def creator_balance(self, addr):
        return self.dev


class MonitorTests(unittest.TestCase):
    def test_alert_once_then_cooldown_then_result(self):
        with TemporaryDirectory() as d:
            cfg, src = Config(), FakeSource()
            m = Monitor(cfg, Path(d), src=src)
            m._say = lambda text: text  # no console noise
            first = m.poll()
            self.assertEqual(len(first), 1)
            self.assertIn("MOON", first[0])
            self.assertEqual(m.poll(), [])  # cooldown
            src.pair = pair(priceUsd="0.002")
            self.assertTrue(any("RESULT" in s and "TP" in s for s in m.poll()))



class DevSellTests(unittest.TestCase):
    def test_dev_dump_closes_trade_and_alerts(self):
        with TemporaryDirectory() as d:
            src = FakeSource()
            m = Monitor(Config(), Path(d), src=src)
            m._say = lambda text: text
            self.assertIn("HIGH RISK", m.poll()[0])
            src.dev, src.pair = 0.0, pair(priceUsd="0.0012")
            m.last_dev_check = 0
            out = m.poll()
            self.assertTrue(any("DEV SOLD" in s for s in out))
            self.assertTrue(any("RESULT" in s and "DEV at +17.0%" in s for s in out))
            stats = m.tracker.stats()
            self.assertEqual(stats["by_risk"]["high_risk"]["dev_sold"], 1)
            self.assertIn("NEW PAIR", stats["by_type"])


if __name__ == "__main__":
    unittest.main()
