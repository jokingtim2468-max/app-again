"""Revolver prop and the mother monkey variant (pure Python: geometry and tables, no bpy)."""
import json
import os
import unittest

import _path  # noqa: F401
import faceted
import props
import run
import starter_parts as sp

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Revolver(unittest.TestCase):
    def test_under_the_triangle_budget_and_every_part_is_a_closed_shell(self):
        total = 0
        for name, pts, _mat in props.make_revolver():
            _, tris = faceted.convex_hull(pts)
            total += len(tris)
            self.assertTrue(faceted.is_closed(tris), name)
        self.assertLess(total, props.MAX_TRIS)
        self.assertGreater(total, 150)

    def test_two_materials_gunmetal_and_grip_with_the_palette_colours(self):
        mats = {m for _, _, m in props.make_revolver()}
        self.assertEqual(mats, {props.MAT_GUNMETAL, props.MAT_GRIP})
        self.assertEqual(props.MATERIALS[props.MAT_GUNMETAL][1], "#3A3F47")
        self.assertEqual(props.MATERIALS[props.MAT_GRIP][1], "#5A3A22")

    def test_barrel_points_forward_and_the_muzzle_is_at_its_tip(self):
        barrel = [p for name, pts, _ in props.make_revolver() if name == "barrel" for p in pts]
        ys = [p[1] for p in barrel]
        self.assertAlmostEqual(min(ys), props.MUZZLE[1], places=6)
        self.assertLess(max(ys), 0.0)                       # toward -Y, the chest direction
        xs, zs = [p[0] for p in barrel], [p[2] for p in barrel]
        self.assertTrue(min(xs) <= props.MUZZLE[0] <= max(xs))   # the muzzle lies on the barrel's end face
        self.assertTrue(min(zs) <= props.MUZZLE[2] <= max(zs))

    def test_barrel_and_cylinder_are_octagonal(self):
        for name, pts, _ in props.make_revolver():
            if name in ("barrel", "cylinder"):
                self.assertEqual(len(pts), 16, name)        # two octagons of eight corners

    def test_prop_files_are_listed_for_the_job_schema(self):
        with open(os.path.join(HERE, "job.schema.json"), encoding="utf-8") as fh:
            schema = json.load(fh)
        enum = schema["properties"]["characters"]["items"]["properties"]["props"]["items"]["properties"]["id"]["enum"]
        self.assertEqual(sorted(enum), sorted(props.PROP_FILES))


class MotherVariant(unittest.TestCase):
    def test_mother_is_a_brown_variant_with_a_lighter_face_and_a_tuft(self):
        self.assertIn("mother", sp.VARIANTS)
        self.assertEqual(sp.VARIANTS["mother"]["face"], "#E3C49A")
        self.assertEqual(sp.VARIANTS["mother"]["fur"], sp.VARIANTS["brown"]["fur"])
        self.assertAlmostEqual(sp.VARIANTS["mother"]["scale"], 1.1)
        names = [n for n, _, _ in sp.monkey_parts("mother")]
        self.assertTrue(any(n.startswith("tuft") for n in names))
        self.assertTrue(any(n.startswith("bow") for n in names))

    def test_brown_and_mystery_parts_are_unchanged_by_the_variant(self):
        self.assertNotIn("tuft_base", [n for n, _, _ in sp.monkey_parts("brown")])
        self.assertNotIn("scale", sp.VARIANTS["brown"])
        self.assertNotIn("scale", sp.VARIANTS["mystery"])


class RevealJob(unittest.TestCase):
    def job(self):
        return run.load_job(os.path.join(HERE, "examples", "revolver_reveal.job.json"))

    def test_reveal_plans_six_seconds_with_the_shot_in_order(self):
        plan = run.plan_job(self.job())
        self.assertEqual(plan.total, 180)
        self.assertEqual(plan.warnings, [])
        self.assertEqual([a["action"] for a in plan.actions],
                         ["look_around", "aim", "shoot", "hit_fall", "lower_arm"])

    def test_muzzle_flash_is_on_the_fire_frame_and_the_hit_follows_it(self):
        plan = run.plan_job(self.job())
        flash = [e for e in plan.summary()["events"] if e["kind"] == "muzzle_flash"]
        self.assertEqual([e["frame"] for e in flash], [114])
        hit = [a for a in plan.actions if a["action"] == "hit_fall"][0]
        self.assertEqual(hit["start_frame"] - flash[0]["frame"], 6)   # 0.2 s after the flash

    def test_resolution_scale_is_read_and_falls_back_to_preview_scale(self):
        job = self.job()
        self.assertEqual(job["resolution_scale"], 0.5)
        old = dict(job)
        old.pop("resolution_scale")
        old["preview_scale"] = 0.25
        self.assertEqual(run.load_job(old)["resolution_scale"], 0.25)

    def test_aim_target_must_be_another_character(self):
        job = self.job()
        job["shots"][1]["actions"][0]["params"]["target_character"] = "mystery"
        with self.assertRaises(run.JobError):
            run.load_job(job)

    def test_unknown_target_character_is_rejected(self):
        job = self.job()
        job["shots"][2]["actions"][0]["params"]["target_character"] = "ghost"
        with self.assertRaises(run.JobError):
            run.load_job(job)

    def test_prop_bone_and_id_are_checked_by_the_schema(self):
        job = self.job()
        job["characters"][1]["props"][0]["bone"] = "Hips"
        with self.assertRaises(run.JobError):
            run.load_job(job)


if __name__ == "__main__":
    unittest.main()
