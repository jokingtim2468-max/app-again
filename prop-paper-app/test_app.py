"""python -m unittest test_app.py"""
import csv, json, sys, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "mt5-scalper/backtest/idx"))
from engine import Engine, Bar, AccountCfg, Costs, Strategy  # noqa: E402
from prop_engine import PropRules, PropGuard  # noqa: E402

CSV = HERE.parent / "mt5-scalper/backtest/idx/qqq_5m.csv"


def bars():
    return [Bar(r["t"][:16], float(r["o"]), float(r["h"]), float(r["l"]), float(r["c"])) for r in csv.DictReader(open(CSV))]


def eng(**kw):
    return Engine([AccountCfg("A", 750), AccountCfg("B", 500)], PropRules(), 41.0, Costs(), 150, log=lambda m: None, **kw)


class Parity(unittest.TestCase):
    def test_signal_parity_with_backtest(self):
        import bt
        b = bars(); bb = bt.load(str(CSV)[:-4]); ref = bt.ORB(bb, with_swing=True)
        want = []; s = Strategy(); got = []
        # backtest emits a signal only when flat; ORB holds max one trade per day, so collect its entry() calls
        for i in range(len(bb)):
            sig = ref.entry(i)
            if sig: want.append((bb[i][0][:16], sig[0], round(sig[1], 6)))
        for x in b:
            sig = s.on_bar(x)
            if sig: got.append((x.t, sig[0], round(sig[1], 6)))
        self.assertEqual(got, want)
        self.assertGreater(len(got), 15)


class Engine_(unittest.TestCase):
    def test_warmup_never_trades(self):
        e = eng()
        for x in bars(): e.warm(x)
        for a in e.accts:
            self.assertEqual(a.guard.bal, 50_000); self.assertEqual(a.trades, []); self.assertIsNone(a.pos)
        self.assertGreater(e.s.n, 1600)

    def test_restart_persistence(self):
        b = bars(); e = eng(); cut = None
        for i, x in enumerate(b):
            e.on_bar(x)
            if any(a.pos for a in e.accts): cut = i; break
        self.assertIsNotNone(cut)
        st = json.loads(json.dumps(e.to_state()))
        e2 = eng(); e2.load_state(st)
        for a, a2 in zip(e.accts, e2.accts):
            self.assertEqual((a.guard.bal, a.guard.hwm, a.guard.status, a.pos), (a2.guard.bal, a2.guard.hwm, a2.guard.status, a2.pos))
        # continuing either engine gives identical results
        for x in b[cut + 1:]: e.on_bar(x); e2.on_bar(x)
        self.assertEqual([a.guard.bal for a in e.accts], [a.guard.bal for a in e2.accts])

    def test_flatten_when_1555_bar_missing(self):
        b = [x for x in bars() if x.t[11:16] < "15:55"]       # drop every 15:55 bar
        e = eng()
        for i, x in enumerate(b):
            e.on_bar(x)
            nxt = b[i + 1].t[:10] if i + 1 < len(b) else None
            if nxt != x.t[:10]:
                e.force_flat(x.c, x.t)        # what the live wall clock does at 15:58
                for a in e.accts: self.assertIsNone(a.pos, "position carried past the close")
                e.close_day(x.t[:10])
        self.assertTrue(any("clock" in t["why"] for a in e.accts for t in a.trades))

    def test_overnight_safety_flatten(self):
        """With no 15:55 bar and no clock flatten, nothing may stay open into the next day's first bar."""
        e = eng(); b = [x for x in bars() if x.t[11:16] < "15:55"]
        for i, x in enumerate(b):
            e.on_bar(x)
            if i + 1 < len(b) and b[i + 1].t[:10] != x.t[:10]:
                e.on_bar(b[i + 1])                 # first bar of the next day triggers the rollover
                for a in e.accts:
                    for t in a.trades:
                        self.assertTrue(t["exit_t"][:10] == t["entry_t"][:10] or t["why"] == "overnight safety flatten")
                break
        self.assertTrue(any(t["why"] == "overnight safety flatten" for a in e.accts for t in a.trades) or
                        not any(a.trades for a in e.accts))

    def test_slippage_costs_money(self):
        def run(c):
            e = Engine([AccountCfg("A", 500)], PropRules(), 41.0, c, 0, log=lambda m: None)
            for x in bars(): e.on_bar(x)
            return e.accts[0].guard.bal
        self.assertLess(run(Costs(1.2, 2, 4, 2)), run(Costs(0, 0, 0, 0)))


class ReviewFixes(unittest.TestCase):
    def test_vol_filter_skips_high_vol_days(self):
        def n(v):
            e = Engine([AccountCfg("A", 1e9)], PropRules(start=1e9, profit_target=1e12, max_drawdown=1e12, daily_loss_limit=1e12,
                                                          consistency=0, max_contracts_nq=10**6), 41.0, Costs(), 0,
                       log=lambda m: None, vol_max=v)
            for x in bars(): e.on_bar(x)
            return len(e.accts[0].trades)
        self.assertLess(n(0.010), n(None))

    def test_kill_switch_blocks_entries(self):
        import tempfile, os
        e = eng(); f = tempfile.NamedTemporaryFile(delete=False); f.close(); e.kill_file = f.name
        for x in bars(): e.on_bar(x)
        self.assertTrue(all(a.trades == [] for a in e.accts)); os.unlink(f.name)

    def test_fees_reported(self):
        e = eng()
        for x in bars(): e.on_bar(x)
        t = [t for a in e.accts for t in a.trades]
        self.assertTrue(t and all(x["fees"] > 0 for x in t))

    def test_catch_up_never_opens_trades(self):
        e = eng(); e.catching_up = True
        for x in bars(): e.on_bar(x)
        self.assertTrue(all(a.trades == [] for a in e.accts))

    def test_bad_bars_ignored(self):
        e = eng(); e.on_bar(Bar("2026-01-02 09:30", 0, 1, -1, 1)); e.on_bar(Bar("2026-01-02 09:35", 5, 4, 6, 5))
        self.assertEqual(e.bars, [])

    def test_half_day_close_helpers(self):
        import app
        self.assertEqual(app.minus("13:00", 2), "12:58"); self.assertEqual(app.minus("16:00", -1), "16:01")


class FirmRules(unittest.TestCase):
    def test_intraday_trailing_raises_floor_on_unrealized_peak(self):
        g = PropGuard(PropRules(start=50_000, max_drawdown=2_000, dd_type="intraday"))
        g.mark(51_500, 50_000)                         # unrealized peak +1.5k, then back to flat
        self.assertEqual(g.floor, 49_500); self.assertEqual(g.status, "ACTIVE")
        g.mark(50_000, 49_400); self.assertEqual(g.status, "FAILED")

    def test_eod_trailing_ignores_unrealized_peak(self):
        g = PropGuard(PropRules(start=50_000, max_drawdown=2_000, dd_type="eod"))
        g.mark(51_500, 50_000); self.assertEqual(g.floor, 48_000)

    def test_hard_daily_limit_fails_account(self):
        g = PropGuard(PropRules(daily_loss_limit=1_000, dll_type="hard")); g.on_trade(-1_000)
        self.assertEqual(g.status, "FAILED")
        s = PropGuard(PropRules(daily_loss_limit=1_000, dll_type="soft")); s.on_trade(-1_000)
        self.assertEqual(s.status, "ACTIVE"); self.assertFalse(s.can_trade())

    def test_static_drawdown(self):
        g = PropGuard(PropRules(start=50_000, max_drawdown=2_000, dd_type="static"))
        g.on_trade(3_000); g.on_close_day(); self.assertEqual(g.floor, 48_000)

    def test_lucid_lock_offset(self):
        g = PropGuard(PropRules(start=50_000, max_drawdown=2_000, lock_offset=100, consistency=0, profit_target=10_000))
        g.on_trade(2_500); g.on_close_day(); self.assertEqual(g.floor, 50_100)


class Guard(unittest.TestCase):
    def test_trailing_locks_at_start(self):
        g = PropGuard(PropRules(start=50_000, max_drawdown=2_000))
        g.on_trade(1_500); g.on_close_day(); self.assertEqual(g.floor, 49_500)
        g.on_trade(1_000); g.on_close_day(); self.assertEqual(g.floor, 50_000)   # locked at start
        g.on_trade(500); g.on_close_day(); self.assertEqual(g.floor, 50_000)

    def test_daily_limit_room_and_size(self):
        g = PropGuard(PropRules(daily_loss_limit=1_000))
        g.on_trade(-800)
        self.assertAlmostEqual(g.room(), 200)
        self.assertEqual(g.size(750, 100, 2.0), 0)          # 1 MNQ on a 100pt stop = $200 > 95% of room

    def test_fail_on_floor(self):
        g = PropGuard(PropRules()); g.on_trade(-2_000); self.assertEqual(g.status, "FAILED")

    def test_consistency_blocks_pass(self):
        g = PropGuard(PropRules(profit_target=3_000, consistency=0.5))
        g.on_trade(3_100); g.on_close_day(); self.assertEqual(g.status, "ACTIVE")   # one day = 100% of profit
        g.on_trade(3_100); g.on_close_day(); self.assertEqual(g.status, "PASSED")   # best day 3100 <= 50% of 6200

    def test_stuck_status(self):
        e = eng(); a = e.accts[0]; a.guard.on_trade(-1_900); e.close_day("2026-01-02")
        self.assertEqual(a.guard.status, "STUCK"); self.assertFalse(a.guard.can_trade())


if __name__ == "__main__":
    unittest.main()
