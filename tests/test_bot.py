import unittest
from datetime import datetime, time
from nybot.data import Bar
from nybot.strategy import StrategyConfig, daily_bias, atr, find_signal
from nybot.account import Account, PropRules
from nybot.backtest import run


def day(close, hi=None, lo=None, d=1):
    return Bar(datetime(2026, 1, d), close, hi or close + 5, lo or close - 5, close)


class T(unittest.TestCase):
    def test_bias(self):
        up = [day(100 + i, d=i + 1) for i in range(14)]
        up[-1] = Bar(up[-1].time, 110, 115, 105, 114)
        self.assertEqual(daily_bias(up, 14), "long")
        dn = [day(200 - i, d=i + 1) for i in range(14)]
        dn[-1] = Bar(dn[-1].time, 190, 192, 180, 181)
        self.assertEqual(daily_bias(dn, 14), "short")

    def test_atr(self):
        self.assertAlmostEqual(atr([day(100, d=i + 1) for i in range(15)], 14), 10)

    def test_signal_long(self):
        hist = [day(100 + i, d=i + 1) for i in range(15)]
        hist[-1] = Bar(hist[-1].time, 110, 115, 105, 114)
        mk = lambda h, m, o, hi, lo, c: Bar(datetime(2026, 2, 1, h, m), o, hi, lo, c)
        bars = [mk(8, 0, 100, 101, 99, 100), mk(9, 0, 100, 101, 99, 100),
                mk(9, 30, 100, 102, 100, 101.5)]
        s = find_signal(bars, hist, StrategyConfig())
        self.assertEqual((s.side, s.entry, s.stop), ("long", 101.5, 99))
        self.assertGreater(s.target, s.entry)

    def test_no_counter_bias_trade(self):
        hist = [day(100 + i, d=i + 1) for i in range(15)]
        hist[-1] = Bar(hist[-1].time, 110, 115, 105, 114)
        mk = lambda h, m, o, hi, lo, c: Bar(datetime(2026, 2, 1, h, m), o, hi, lo, c)
        bars = [mk(8, 0, 100, 101, 99, 100), mk(9, 30, 100, 100, 97, 98)]
        self.assertIsNone(find_signal(bars, hist, StrategyConfig()))

    def test_account_rules(self):
        a = Account("x")
        self.assertEqual(a.balance, 10000)
        self.assertAlmostEqual(a.floor(), 9500)
        self.assertAlmostEqual(a.size_for(100, 90), 5.0)  # 0.5% of 10k / 10
        a.position = dict(side="long", entry=100, qty=60, stop=90, init_stop=90, target=120)
        a.close(91, None, "stop")  # -540 -> breaches 5% daily
        self.assertEqual(a.status, "failed")

    def test_pass(self):
        a = Account("y")
        a.position = dict(side="short", entry=100, qty=100, stop=110, init_stop=110, target=80)
        a.close(90, None, "target")
        self.assertEqual(a.status, "passed")

    def test_run_sample(self):
        import tempfile, os
        from nybot.sample import generate
        from nybot.data import load_csv
        p = os.path.join(tempfile.mkdtemp(), "b.csv")
        generate(p, days=60)
        accs = run(load_csv(p), [Account("a"), Account("b", PropRules(risk_pct=1))], StrategyConfig())
        for acc in accs:
            self.assertGreaterEqual(acc.balance, 9000 - 1e-6)  # never below max DD


if __name__ == "__main__":
    unittest.main()
