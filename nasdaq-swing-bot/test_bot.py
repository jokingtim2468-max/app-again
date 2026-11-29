"""Run: python -m unittest test_bot.py"""
import unittest, logging
from pathlib import Path
from strategy import Bar, PositionState, evaluate, position_size, hourly_from_30m
import bot

CSV = Path(__file__).resolve().parent.parent / "mt5-scalper/backtest/idx/qqq_1h.csv"


class T(unittest.TestCase):
    def test_sizing_risk_and_cash_cap(self):
        self.assertAlmostEqual(position_size(100, 100, 600, 15, 0.01), round(1 / 15, 4))   # $1 risk / $15 stop
        self.assertLessEqual(position_size(100, 10, 600, 0.5, 0.01) * 600, 10)               # never above cash

    def test_wait_without_history(self):
        self.assertEqual(evaluate([Bar('t', 1, 1, 1, 1)] * 5, PositionState()).action, 'WAIT')

    def test_breakout_and_chandelier(self):
        bars = [Bar(f'b{i}', 100, 101, 99, 100) for i in range(220)] + [Bar('x', 100, 110, 100, 110)]
        s = evaluate(bars, PositionState()); self.assertEqual(s.action, 'BUY'); self.assertGreater(s.stop, 0)
        pos = PositionState(True, 110, 100, 120, 1)
        self.assertEqual(evaluate(bars[:-1] + [Bar('y', 100, 100, 90, 90)], pos).action, 'SELL')

    def test_hourly_slots(self):
        b30 = [Bar(f"2026-01-05 {9 + (30 + 30*i)//60:02d}:{(30 + 30*i) % 60:02d}", 1, 2, 0.5, 1.5) for i in range(13)]
        self.assertEqual([b.t[11:] for b in hourly_from_30m(b30)],
                         ['09:30', '10:30', '11:30', '12:30', '13:30', '14:30', '15:30'])

    @unittest.skipUnless(CSV.exists(), "backtest data not present")
    def test_replay_matches_backtest(self):
        rs, eq = bot.replay(str(CSV), 100.0, logging.getLogger("t"))
        self.assertEqual(len(rs), 57)          # backtest V2 on the same data: 57 trades
        self.assertGreater(eq, 100.0)


if __name__ == '__main__':
    unittest.main()
