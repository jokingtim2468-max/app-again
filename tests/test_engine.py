"""Auto-mode logic with a fake display and fake focus (no real screen changes)."""
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()

from stretchres import engine as eng, focus  # noqa: E402
from stretchres.config import Config  # noqa: E402
from stretchres.display import Backend, Mode, Monitor  # noqa: E402


class FakeBackend(Backend):
    def __init__(self):
        self.calls = []

    def list_monitors(self):
        return [Monitor("A", "A", True, Mode(1920, 1080, 144), Mode(1920, 1080, 144)),
                Monitor("B", "B", False, Mode(2560, 1440, 60), Mode(2560, 1440, 60))]

    def apply(self, monitor, mode, scaling):
        self.calls.append(("apply", monitor.id, mode.width, mode.height, scaling))

    def revert(self, monitor_id, original=None):
        self.calls.append(("revert", monitor_id))


class EngineTests(unittest.TestCase):
    def make(self, **kw):
        cfg = Config(**kw)
        b = FakeBackend()
        e = eng.Engine(b, cfg)
        e.refresh_monitors()
        return e, b

    def test_defaults_to_primary(self):
        e, b = self.make(mode="manual")
        e.apply()
        self.assertEqual(b.calls, [("apply", "A", 1440, 1080, "stretch")])
        e.revert()
        self.assertEqual(b.calls[-1], ("revert", "A"))
        self.assertFalse(e.is_applied)

    def test_both_monitors(self):
        e, b = self.make(mode="manual", monitors=["A", "B"])
        e.apply()
        self.assertEqual({c[1] for c in b.calls}, {"A", "B"})

    def test_auto_applies_on_focus_and_reverts_after_delay(self):
        e, b = self.make(mode="auto", revert_delay_ms=100, game_exes=["robrun"])
        with mock.patch.object(focus, "foreground_exe", return_value="RobRun-Win64-Shipping.exe"):
            e._tick()
        self.assertTrue(e.is_applied)
        with mock.patch.object(focus, "foreground_exe", return_value="explorer.exe"):
            e._tick()
            self.assertTrue(e.is_applied, "should wait for the grace period")
            time.sleep(0.15)
            e._tick()
        self.assertFalse(e.is_applied)

    def test_quick_alt_tab_does_not_flicker(self):
        e, b = self.make(mode="auto", revert_delay_ms=500)
        with mock.patch.object(focus, "foreground_exe", return_value="robrun.exe"):
            e._tick()
        with mock.patch.object(focus, "foreground_exe", return_value="discord.exe"):
            e._tick()
        with mock.patch.object(focus, "foreground_exe", return_value="robrun.exe"):
            e._tick()
        self.assertEqual([c[0] for c in b.calls], ["apply"])

    def test_crash_recovery(self):
        e, b = self.make(mode="manual")
        e.apply()
        e2, b2 = self.make(mode="manual")  # simulates a fresh launch after a crash
        self.assertTrue(e2.recover())
        self.assertEqual(b2.calls, [("revert", "A")])
        self.assertFalse(e2.recover())

    def test_manual_mode_ignores_focus(self):
        e, b = self.make(mode="manual")
        with mock.patch.object(focus, "foreground_exe", return_value="robrun.exe"):
            e._tick()
        self.assertEqual(b.calls, [])


if __name__ == "__main__":
    unittest.main()
