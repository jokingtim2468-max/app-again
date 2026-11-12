import copy
import json
import os
import unittest

import _path  # noqa: F401
import schema_check

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _example():
    with open(os.path.join(HERE, "examples", "example.job.json"), encoding="utf-8") as fh:
        return json.load(fh)


class JobSchema(unittest.TestCase):
    def test_example_job_is_valid(self):
        self.assertEqual(schema_check.validate_job(_example()), [])

    def test_missing_required_key_is_reported(self):
        job = _example()
        del job["output"]
        errors = schema_check.validate_job(job)
        self.assertTrue(any("output" in e for e in errors))

    def test_bad_format_and_fps_are_rejected(self):
        job = _example()
        job["format"] = "4:3"
        job["fps"] = 24
        errors = schema_check.validate_job(job)
        self.assertTrue(any("format" in e for e in errors))
        self.assertTrue(any("fps" in e for e in errors))

    def test_unknown_action_is_rejected(self):
        job = _example()
        job["shots"][0]["actions"][0]["action"] = "moonwalk"
        self.assertTrue(schema_check.validate_job(job))

    def test_unknown_character_reference_is_rejected(self):
        job = _example()
        job["shots"][0]["actions"][0]["character"] = "ghost"
        errors = schema_check.validate_job(job)
        self.assertTrue(any("ghost" in e for e in errors))

    def test_camera_target_may_be_point_or_character(self):
        job = _example()
        job["shots"][0]["camera"]["target"] = [1, 2, 3]
        self.assertEqual(schema_check.validate_job(job), [])
        job["shots"][0]["camera"]["target"] = "nobody"
        self.assertTrue(schema_check.validate_job(job))

    def test_start_must_be_three_numbers(self):
        job = copy.deepcopy(_example())
        job["characters"][0]["start"] = [0, 0]
        self.assertTrue(schema_check.validate_job(job))

    def test_extra_top_level_key_is_rejected(self):
        job = _example()
        job["surprise"] = True
        self.assertTrue(schema_check.validate_job(job))

    def test_duplicate_character_ids_are_rejected(self):
        job = _example()
        job["characters"][1]["id"] = job["characters"][0]["id"]
        errors = schema_check.validate_job(job)
        self.assertTrue(any("unique" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
