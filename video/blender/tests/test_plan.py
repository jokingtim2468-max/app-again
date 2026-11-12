import json
import math
import os
import unittest

import _path  # noqa: F401
import run

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class JobPlan(unittest.TestCase):
    def load(self, name):
        return run.load_job(os.path.join(HERE, "examples", name))

    def test_example_plan_fills_every_shot_for_every_character(self):
        job = self.load("example.job.json")
        plan = run.plan_job(job)
        expected = sum(int(round(s["duration"] * 30)) for s in job["shots"])
        self.assertEqual(plan.total, expected)
        for cid, s in plan.timeline.items():
            self.assertEqual(s.n, plan.total, cid)
        self.assertEqual(len(plan.camera_tracks), len(job["shots"]))
        for track, (start, n) in zip(plan.camera_tracks, plan.shot_ranges):
            self.assertEqual(track.frames, n)

    def test_test_clip_is_three_seconds_and_climbs(self):
        job = self.load("test_clip.job.json")
        plan = run.plan_job(job)
        self.assertEqual(plan.total, 90)
        self.assertEqual(plan.warnings, [])
        actions = [a["action"] for a in plan.actions]
        self.assertEqual(actions, ["arm_swing_locomotion", "climb"])

    def test_hands_never_slide_and_stay_in_reach_in_the_clip(self):
        job = self.load("test_clip.job.json")
        s = run.plan_job(job).timeline["brown"]
        for h in "LR":
            for i in range(1, s.n):
                if s.locked[h][i] and s.locked[h][i - 1]:
                    self.assertEqual(s.hands[h][i], s.hands[h][i - 1])
        worst = max(math.dist(s.root[i], s.hands[h][i]) for i in range(s.n) for h in "LR" if s.locked[h][i])
        self.assertLessEqual(worst, 0.7 * 1.02)

    def test_short_shot_warns_instead_of_failing(self):
        job = self.load("test_clip.job.json")
        job["shots"][0]["duration"] = 1.0
        plan = run.plan_job(job)
        self.assertTrue(plan.warnings)

    def test_summary_is_json_serialisable(self):
        plan = run.plan_job(self.load("test_clip.job.json"))
        json.dumps(plan.summary())


if __name__ == "__main__":
    unittest.main()
