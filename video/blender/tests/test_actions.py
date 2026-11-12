"""Gun actions: validators, aim geometry, shot recoil timing and the hit fall (pure Python, no bpy)."""
import math
import os
import unittest

import _path  # noqa: F401
import motion
from motion import CharState, Dims, Samples

FPS = 30
DIMS = Dims(reach=0.6, lateral=0.2, clearance=0.02, shoulder_up=0.28, arm_len=0.5)


def state_at(x=0.0, y=0.0, yaw_deg=0.0):
    return CharState.at_start((x, y, 0.0), yaw_deg, DIMS)


def dist(a, b):
    return math.dist(a, b)


class Validators(unittest.TestCase):
    def test_aim_needs_exactly_one_target(self):
        with self.assertRaises(ValueError):
            motion.validate_action("aim", {})
        with self.assertRaises(ValueError):
            motion.validate_action("aim", {"target_character": "mother", "target": [0, 0, 1]})
        self.assertTrue(motion.validate_action("aim", {"target_character": "mother"}))
        self.assertTrue(motion.validate_action("aim", {"target": [0.5, 1.0, 0.8], "hold": 0.4}))

    def test_aim_target_point_must_be_three_numbers(self):
        with self.assertRaises(ValueError):
            motion.validate_action("aim", {"target": [0.5, 1.0]})

    def test_shoot_needs_a_target_character(self):
        with self.assertRaises(ValueError):
            motion.validate_action("shoot", {})
        self.assertTrue(motion.validate_action("shoot", {"target_character": "mother", "hold": 0.3}))

    def test_hit_fall_needs_the_shooter_position(self):
        with self.assertRaises(ValueError):
            motion.validate_action("hit_fall", {})
        with self.assertRaises(ValueError):
            motion.validate_action("hit_fall", {"from": [1.0, 2.0]})
        self.assertTrue(motion.validate_action("hit_fall", {"from": [1.0, 2.0, 0.5], "duration": 2.0}))

    def test_hold_range_and_unknown_params_are_rejected(self):
        with self.assertRaises(ValueError):
            motion.validate_action("aim", {"target_character": "mother", "hold": -1})
        with self.assertRaises(ValueError):
            motion.validate_action("shoot", {"target_character": "mother", "speed": 2})
        with self.assertRaises(ValueError):
            motion.validate_action("lower_arm", {"duration": 0.01})

    def test_aim_without_a_known_target_position_fails_clearly(self):
        with self.assertRaises(ValueError):
            motion.run_action("aim", state_at(), DIMS, FPS, {"target_character": "ghost"}, None, {})


class Aim(unittest.TestCase):
    def test_hand_points_at_the_target_within_arm_reach(self):
        st = state_at()
        target = (1.2, 0.6, 0.9)
        s, info = motion.run_action("aim", st, DIMS, FPS, {"target": list(target), "hold": 0.5})
        S = motion._shoulder(st.root, st.yaw, DIMS, "R")
        hand = s.hands["R"][-1]
        self.assertLessEqual(dist(S, hand), DIMS.arm_len + 1e-9)
        # the hand lies on the line from the shoulder to the target
        want = [t - s0 for t, s0 in zip(target, S)]
        got = [h - s0 for h, s0 in zip(hand, S)]
        cos = sum(a * b for a, b in zip(want, got)) / (math.hypot(*want) * math.hypot(*got))
        self.assertGreater(cos, 0.999)

    def test_left_hand_stays_planted_and_right_hand_is_free(self):
        st = state_at()
        s, _ = motion.run_action("aim", st, DIMS, FPS, {"target": [1.0, 1.0, 0.7]})
        self.assertTrue(all(s.locked["L"]))
        self.assertEqual(set(s.hands["L"]), {st.hands["L"]})
        self.assertFalse(any(s.locked["R"]))

    def test_arm_rises_over_the_rise_time_then_holds(self):
        st = state_at()
        hold = 0.5
        s, _ = motion.run_action("aim", st, DIMS, FPS, {"target": [1.0, 1.0, 0.9], "hold": hold})
        n_rise = round(motion.AIM_RISE_S * FPS)
        n_hold = round(hold * FPS)
        self.assertEqual(s.n, n_rise + n_hold)
        # the hand is still moving during the rise and exactly still during the hold
        self.assertNotEqual(s.hands["R"][n_rise - 3], s.hands["R"][n_rise - 1])
        self.assertEqual(s.hands["R"][n_rise], s.hands["R"][-1])

    def test_look_target_starts_ahead_and_settles_on_the_target(self):
        st = state_at()
        target = (0.8, 0.8, 0.8)
        s, _ = motion.run_action("aim", st, DIMS, FPS, {"target": list(target), "hold": 0.6})
        self.assertEqual(len(s.look), s.n)
        self.assertLess(dist(s.look[-1], target), 0.01)
        self.assertGreater(dist(s.look[0], target), 0.5)     # it lags: the first frame is well off target


class Shoot(unittest.TestCase):
    def setUp(self):
        self.st = state_at()
        self.ctx = {"head_points": {"mother": (0.0, 1.5, 0.9)}}
        self.s, self.info = motion.run_action("shoot", self.st, DIMS, FPS,
                                              {"target_character": "mother", "hold": 0.35}, None, self.ctx)
        self.aim_n = round(motion.AIM_RISE_S * FPS) + round(0.35 * FPS)

    def test_fire_frame_is_the_first_frame_after_the_aim(self):
        self.assertEqual(self.info["fire_frame"], self.aim_n)
        flashes = [e for e in self.s.events if e["kind"] == "muzzle_flash"]
        self.assertEqual([e["frame"] for e in flashes], [self.aim_n])

    def test_kick_rises_within_three_frames_then_comes_back(self):
        f = self.aim_n
        base = self.s.hands["R"][f - 1]
        up = [self.s.hands["R"][f + i][2] - base[2] for i in range(3)]
        self.assertGreater(max(up), 0.03)                       # a clear upward kick
        self.assertEqual(up.index(max(up)) in (0, 1, 2), True)  # the peak is inside the 3 frames
        # the spring pulls the hand back: by the end of the post-fire window it is well below the peak
        self.assertLess(self.s.hands["R"][-1][2] - base[2], 0.6 * max(up))

    def test_torso_jolts_back_on_the_fire_frame(self):
        f = self.aim_n
        before = self.s.lean[f - 1]
        jolt = min(self.s.lean[f + i] for i in range(3))
        self.assertLess(jolt, before - 0.04)

    def test_left_hand_and_body_do_not_move_during_the_kick(self):
        f = self.aim_n
        self.assertEqual(set(self.s.hands["L"][f:]), {self.s.hands["L"][f - 1]})
        self.assertEqual(set(self.s.root[f:]), {self.st.root})

    def test_shot_samples_are_one_frame_per_sample(self):
        for h in ("L", "R"):
            self.assertEqual(len(self.s.hands[h]), self.s.n)
        self.assertEqual(len(self.s.look), self.s.n)

    def test_shooting_needs_the_target_position(self):
        with self.assertRaises(ValueError):
            motion.run_action("shoot", self.st, DIMS, FPS, {"target_character": "nobody"}, None, self.ctx)


class HitFall(unittest.TestCase):
    def setUp(self):
        self.src = (-1.0, -0.6, 0.5)
        self.st = state_at(0.7, 0.4, yaw_deg=-59.5)
        self.s, self.info = motion.run_action("hit_fall", self.st, DIMS, FPS,
                                              {"from": list(self.src), "duration": 2.0})
        self.n_rec = round(motion.RECOIL_S * FPS)
        self.n_fall = round(motion.FALL_S * FPS)

    def away(self):
        ax, ay = self.st.root[0] - self.src[0], self.st.root[1] - self.src[1]
        d = math.hypot(ax, ay)
        return ax / d, ay / d

    def test_recoil_pushes_the_body_away_from_the_shooter(self):
        ax, ay = self.away()
        end = self.s.root[self.n_rec]
        moved = ((end[0] - self.st.root[0]) * ax + (end[1] - self.st.root[1]) * ay)
        self.assertGreaterEqual(moved, 0.9 * motion.RECOIL_DIST)

    def test_torso_tips_backward_and_lies_down_over_the_fall_window(self):
        self.assertLess(self.s.lean[self.n_rec + self.n_fall], -1.0)
        self.assertLess(min(self.s.lean), -1.2)
        self.assertLess(min(self.s.lean), -0.9 * motion.FALL_LEAN)

    def test_hips_drop_to_the_ground_and_do_not_sink_through_it(self):
        z0 = self.st.root[2]
        lying = 0.0 + motion.LIE_HIP_HEIGHT
        end_z = self.s.root[self.n_rec + self.n_fall][2]
        self.assertLess(end_z, z0 - 0.3)
        self.assertLess(abs(end_z - lying), 0.08)
        self.assertGreaterEqual(min(p[2] for p in self.s.root), lying - 0.005)

    def test_the_body_ends_further_from_the_shooter_than_it_started(self):
        ax, ay = self.away()
        end = self.s.root[-1]
        self.assertGreater((end[0] - self.st.root[0]) * ax + (end[1] - self.st.root[1]) * ay,
                           motion.RECOIL_DIST)

    def test_arms_go_limp_and_are_planted_after_landing(self):
        for h in ("L", "R"):
            self.assertFalse(any(self.s.locked[h][: self.n_rec]))
            self.assertTrue(all(self.s.locked[h][self.n_rec + self.n_fall:]))
            # the final hand is on the ground, at clearance above it
            self.assertLess(self.s.hands[h][-1][2], 0.05)

    def test_chest_turns_to_face_the_shooter(self):
        face = self.s.yaw[-1]
        fx, fy = motion.forward_of(face)
        sx, sy = self.src[0] - self.st.root[0], self.src[1] - self.st.root[1]
        d = math.hypot(sx, sy)
        self.assertGreater(fx * sx / d + fy * sy / d, 0.95)


class RecoilTiming(unittest.TestCase):
    def test_shot_recoil_and_fall_follow_the_declared_timings(self):
        self.assertEqual(round(motion.RECOIL_S * FPS), 4)
        self.assertEqual(round(motion.FALL_S * FPS), 24)

    def test_lower_arm_returns_the_right_hand_to_its_rest_point(self):
        st = state_at()
        rest = motion.rest_hands(st.root, st.yaw, DIMS)["R"]
        raised = Samples()
        st2 = CharState(root=st.root, yaw=st.yaw, hands=dict(st.hands, R=(0.5, 0.5, 1.0)))
        s, _ = motion.run_action("lower_arm", st2, DIMS, FPS, {"duration": 0.8})
        self.assertLess(dist(s.hands["R"][-1], rest), 1e-9)
        self.assertEqual(s.hands["R"][0], (0.5, 0.5, 1.0))


class SamplesEvents(unittest.TestCase):
    def test_extend_offsets_events_and_look_points(self):
        a = Samples(root=[(0, 0, 0)] * 3, yaw=[0] * 3, lean=[0] * 3, head=[(0, 0)] * 3,
                    hands={"L": [(0, 0, 0)] * 3, "R": [(0, 0, 0)] * 3},
                    locked={"L": [True] * 3, "R": [False] * 3},
                    events=[{"kind": "muzzle_flash", "frame": 1}])
        b = Samples(root=[(1, 0, 0)] * 2, yaw=[0] * 2, lean=[0] * 2, head=[(0, 0)] * 2,
                    hands={"L": [(0, 0, 0)] * 2, "R": [(0, 0, 0)] * 2},
                    locked={"L": [True] * 2, "R": [False] * 2},
                    events=[{"kind": "muzzle_flash", "frame": 0}], look=[(1, 1, 1), (1, 1, 1)])
        total = Samples().extend(a).extend(b)
        self.assertEqual([e["frame"] for e in total.events], [1, 3])
        self.assertEqual(total.look, [None, None, None, (1, 1, 1), (1, 1, 1)])
        total.truncate(2)
        self.assertEqual(len(total.events), 1)


if __name__ == "__main__":
    unittest.main()
