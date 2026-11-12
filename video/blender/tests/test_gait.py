import math
import unittest

import _path  # noqa: F401
import gait
import motion


DIMS = motion.Dims(reach=0.7, lateral=0.2, clearance=0.02)


def _rest(root, dims=DIMS):
    return motion.rest_hands(root, 0.0, dims)


class SwingPlanner(unittest.TestCase):
    def setUp(self):
        self.start = (0.0, 0.0, 0.0)
        self.root = (0.0, 0.0, DIMS.reach)
        self.params = gait.GaitParams(arm_reach=DIMS.reach)

    def plan(self, goal, **kw):
        return gait.plan_arm_swing((0.0, 0.0, 0.0), goal, _rest(self.root), 30, self.params, **kw)

    def test_steps_scale_with_distance(self):
        short = self.plan((1.0, 0.0, 0.0))
        long = self.plan((4.0, 0.0, 0.0))
        self.assertGreater(long.info["steps"], short.info["steps"])
        self.assertGreater(long.frames, short.frames)

    def test_stride_is_consistent_with_swing_angle(self):
        c = self.plan((3.0, 0.0, 0.0))
        stride = c.info["stride"]
        a = math.radians(c.info["swing_half_angle_deg"])
        self.assertAlmostEqual(stride, 2.0 * DIMS.reach * math.sin(a), places=6)

    def test_swing_angle_capped(self):
        c = self.plan((10.0, 0.0, 0.0))
        self.assertLessEqual(c.info["swing_half_angle_deg"], self.params.max_swing_deg + 1e-6)

    def test_planted_hands_never_slide(self):
        c = self.plan((3.0, 1.0, 0.0))
        for hand in ("L", "R"):
            for i in range(1, c.frames):
                if c.locked[hand][i] and c.locked[hand][i - 1]:
                    self.assertEqual(c.hands[hand][i], c.hands[hand][i - 1], f"{hand} slid at frame {i}")

    def test_hands_alternate_and_pivots_cover_the_path(self):
        c = self.plan((3.0, 0.0, 0.0))
        hands = [p.hand for p in sorted(c.pivots, key=lambda p: p.start)]
        for a, b in zip(hands, hands[1:]):
            self.assertNotEqual(a, b)
        self.assertGreater(max(p.pos[0] for p in c.pivots), 3.0 - 1e-6)

    def test_root_stays_within_arm_reach_of_locked_hands(self):
        c = self.plan((3.0, 0.0, 0.0))
        worst = 0.0
        for i in range(c.frames):
            for hand in ("L", "R"):
                if c.locked[hand][i]:
                    worst = max(worst, math.dist(c.root[i], c.hands[hand][i]))
        self.assertLessEqual(worst, DIMS.reach * 1.02)

    def test_duration_overrides_speed(self):
        fast = self.plan((2.0, 0.0, 0.0), duration_s=0.8)
        slow = self.plan((2.0, 0.0, 0.0), duration_s=2.0)
        self.assertGreater(slow.frames, fast.frames)

    def test_stationary_when_goal_is_start(self):
        c = self.plan((0.0, 0.0, 0.0))
        self.assertEqual(c.info["steps"], 0)
        self.assertTrue(all(c.locked["L"]) and all(c.locked["R"]))

    def test_ground_function_is_followed(self):
        def ground(x, y):
            return 0.3 * x            # a slope
        c = gait.plan_arm_swing((0.0, 0.0, 0.0), (2.0, 0.0, 0.0), _rest(self.root), 30,
                                self.params, ground_fn=ground)
        for p in c.pivots:
            self.assertAlmostEqual(p.pos[2], 0.3 * p.pos[0] + self.params.hand_clearance, places=6)


class ClimbPlanner(unittest.TestCase):
    def test_climb_locks_grabs_in_order_and_alternates(self):
        pts = [(0.25, 3.95, 1.0), (-0.2, 3.95, 1.6), (0.2, 3.95, 2.2), (-0.2, 3.95, 2.8)]
        root = (0.0, 3.6, 0.8)
        c = gait.plan_climb(root, pts, _rest(root), 30, gait.GaitParams(arm_reach=DIMS.reach))
        hands = [p.hand for p in c.pivots]
        self.assertEqual(hands, ["L", "R", "L", "R"])
        self.assertEqual([p.pos for p in c.pivots], pts)

    def test_climb_keeps_locked_hands_in_reach(self):
        pts = [(0.25, 3.95, 1.0), (-0.2, 3.95, 1.6), (0.2, 3.95, 2.2), (-0.2, 3.95, 2.8)]
        root = (0.0, 3.6, 0.8)
        c = gait.plan_climb(root, pts, _rest(root), 30, gait.GaitParams(arm_reach=DIMS.reach))
        worst = max(math.dist(c.root[i], c.hands[h][i])
                    for i in range(c.frames) for h in "LR" if c.locked[h][i])
        self.assertLessEqual(worst, DIMS.reach * 1.02)

    def test_grabs_further_than_two_reaches_are_refused(self):
        with self.assertRaises(ValueError):
            gait.plan_climb((0, 0, 0), [(0, 0, 1.0), (0, 0, 3.0)], {"L": (0, 0, 0), "R": (0, 0, 0)},
                            30, gait.GaitParams(arm_reach=0.5))


class ActionInvariants(unittest.TestCase):
    """Every action: array lengths agree, locks hold still, locked hands stay in reach."""

    def test_all_actions(self):
        dims = motion.Dims(reach=0.7, lateral=0.2)
        state = motion.CharState.at_start((0.0, 0.0, 0.0), 0.0, dims)
        cases = {
            "idle": {"duration": 1.0},
            "arm_swing_locomotion": {"to": [2.5, 0.0, 0.0]},
            "jump_fling": {"to": [1.5, 1.0, 0.0]},
            "look_around": {},
            "wave": {"hand": "L"},
            "scared_recoil": {},
            "celebrate": {},
        }
        for name, params in cases.items():
            s, _ = motion.run_action(name, state, dims, 30, params)
            n = s.n
            self.assertEqual(len(s.root), n, name)
            self.assertEqual(len(s.yaw), n, name)
            self.assertEqual(len(s.lean), n, name)
            self.assertEqual(len(s.head), n, name)
            for h in "LR":
                self.assertEqual(len(s.hands[h]), n, name)
                self.assertEqual(len(s.locked[h]), n, name)
                for i in range(1, n):
                    if s.locked[h][i] and s.locked[h][i - 1]:
                        self.assertEqual(s.hands[h][i], s.hands[h][i - 1], f"{name} {h} slid at {i}")
            worst = max([math.dist(s.root[i], s.hands[h][i]) for i in range(n) for h in "LR"
                         if s.locked[h][i]] or [0.0])
            self.assertLessEqual(worst, dims.reach * 1.05, name)
            state = s.last_state(dims)

    def test_climb_accepts_target_and_height(self):
        motion.validate_action("climb", {"target": [0.0, 3.9, 2.8], "height": 2.0})
        dims = motion.Dims(reach=0.7, lateral=0.2)
        state = motion.CharState.at_start((0.0, 3.4, 0.0), 0.0, dims)
        s, info = motion.run_action("climb", state, dims, 30,
                                    {"target": [0.0, 3.9, 2.8], "height": 2.0})
        self.assertGreaterEqual(info["grabs"], 4)
        worst = max(math.dist(s.root[i], s.hands[h][i]) for i in range(s.n) for h in "LR" if s.locked[h][i])
        self.assertLessEqual(worst, dims.reach * 1.02)

    def test_climb_needs_exactly_one_form(self):
        with self.assertRaises(ValueError):
            motion.validate_action("climb", {})
        with self.assertRaises(ValueError):
            motion.validate_action("climb", {"points": [[0, 0, 1]], "target": [0, 0, 2], "height": 1})
        with self.assertRaises(ValueError):
            motion.validate_action("climb", {"target": [0, 0, 2]})   # height missing

    def test_validate_action_rejects_unknown_and_bad_params(self):
        with self.assertRaises(ValueError):
            motion.validate_action("moonwalk", {})
        with self.assertRaises(ValueError):
            motion.validate_action("arm_swing_locomotion", {})          # needs 'to'
        with self.assertRaises(ValueError):
            motion.validate_action("wave", {"hand": "X"})
        with self.assertRaises(ValueError):
            motion.validate_action("idle", {"speed": 2})                # not an idle param


if __name__ == "__main__":
    unittest.main()
