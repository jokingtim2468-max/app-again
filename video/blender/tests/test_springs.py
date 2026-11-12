import math
import unittest

import _path  # noqa: F401
import springs


class CriticallyDampedSpring(unittest.TestCase):
    def test_step_response_does_not_overshoot(self):
        vals = springs.simulate([1.0] * 240, fps=30, stiffness=120.0, damping_ratio=1.0, initial=0.0)
        self.assertLessEqual(max(vals), 1.0 + 1e-3)

    def test_settles_on_target(self):
        vals = springs.simulate([1.0] * 240, fps=30, stiffness=120.0, damping_ratio=1.0, initial=0.0)
        self.assertAlmostEqual(vals[-1], 1.0, places=3)

    def test_underdamped_spring_overshoots(self):
        vals = springs.simulate([1.0] * 120, fps=30, stiffness=120.0, damping_ratio=0.3, initial=0.0)
        self.assertGreater(max(vals), 1.05)

    def test_lags_a_moving_target(self):
        targets = [i / 30.0 for i in range(90)]   # ramp at 1 unit/s
        vals = springs.simulate(targets, fps=30, stiffness=60.0, damping_ratio=1.0, initial=0.0)
        # a lagging follower sits behind the ramp once it has caught up with the start
        self.assertLess(vals[-1], targets[-1])
        self.assertGreater(targets[-1] - vals[-1], 0.01)

    def test_constant_target_stays_put(self):
        vals = springs.simulate([0.5] * 30, fps=30, initial=0.5)
        self.assertTrue(all(abs(v - 0.5) < 1e-9 for v in vals))

    def test_substepping_keeps_large_dt_stable(self):
        s = springs.Spring1D(stiffness=900.0, damping_ratio=1.0, value=0.0)
        v = s.step(1.0, dt=0.5)            # one big step must not blow up
        self.assertTrue(math.isfinite(v))
        self.assertLess(abs(v), 2.0)

    def test_rejects_bad_parameters(self):
        with self.assertRaises(ValueError):
            springs.Spring1D(stiffness=0.0)
        with self.assertRaises(ValueError):
            springs.Spring1D(damping_ratio=-1.0)


class TorsoLean(unittest.TestCase):
    def test_lean_follows_acceleration_with_a_lag_and_settles(self):
        fps = 30
        accel = [0.0] * 15 + [6.0] * 15 + [0.0] * 60
        lean = springs.lean_from_acceleration(accel, gain=0.02, max_angle=0.3, fps=fps)
        self.assertLess(min(lean), -0.02)          # chest drops back when pushed forward
        self.assertAlmostEqual(lean[-1], 0.0, places=3)   # and returns to upright
        peak = lean.index(min(lean))
        self.assertGreater(peak, 15)               # the peak comes after the push starts (lag)

    def test_lean_is_clamped(self):
        lean = springs.lean_from_acceleration([1000.0] * 60, gain=1.0, max_angle=0.2, fps=30)
        self.assertLessEqual(max(abs(v) for v in lean), 0.2 + 1e-6)


class Vec3(unittest.TestCase):
    def test_vector_spring_matches_scalar_per_axis(self):
        targets = [(1.0, 0.0, 0.5)] * 60
        vec = springs.simulate_vec(targets, fps=30, initial=(0.0, 0.0, 0.0))
        x = springs.simulate([1.0] * 60, fps=30, initial=0.0)
        self.assertAlmostEqual(vec[-1][0], x[-1], places=9)


if __name__ == "__main__":
    unittest.main()
