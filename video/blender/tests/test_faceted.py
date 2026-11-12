import unittest

import _path  # noqa: F401
import faceted
import starter_parts


class Hull(unittest.TestCase):
    def test_box_is_a_closed_shell(self):
        _, tris = faceted.convex_hull(faceted.chamfered_box((0, 0, 0), (1, 1, 1), 0.3))
        self.assertTrue(faceted.is_closed(tris))

    def test_tube_is_a_closed_shell(self):
        _, tris = faceted.convex_hull(faceted.tube((0, 0, 0), (0, 0, 1), 0.1, sides=6))
        self.assertTrue(faceted.is_closed(tris))

    def test_hull_needs_four_points(self):
        with self.assertRaises(ValueError):
            faceted.convex_hull([(0, 0, 0), (1, 0, 0), (0, 1, 0)])

    def test_triangles_point_outward(self):
        verts, tris = faceted.convex_hull(faceted.chamfered_box((0, 0, 0), (2, 2, 2), 0.2))
        centre = (0.0, 0.0, 0.0)
        for a, b, c in tris:
            pa, pb, pc = verts[a], verts[b], verts[c]
            n = faceted._cross(faceted._sub(pb, pa), faceted._sub(pc, pa))
            self.assertGreater(faceted._dot(n, faceted._sub(pa, centre)), 0.0)

    def test_no_sphere_like_vertex_count(self):
        # a faceted solid of planar facets: chamfered box has 24 hull points
        verts, _ = faceted.convex_hull(faceted.chamfered_box((0, 0, 0), (1, 1, 1), 0.3))
        self.assertEqual(len(verts), 24)


class StarterMonkeys(unittest.TestCase):
    def test_both_variants_are_under_the_triangle_budget(self):
        for variant in starter_parts.VARIANTS:
            total = 0
            for name, pts, _mat in starter_parts.monkey_parts(variant):
                _, tris = faceted.convex_hull(pts)
                total += len(tris)
                self.assertTrue(faceted.is_closed(tris), f"{variant}/{name} is not a closed shell")
            self.assertLess(total, 4000, variant)
            self.assertGreater(total, 500, variant)

    def test_origin_is_at_the_hips_and_hands_reach_the_ground(self):
        pts = [p for _, parts, _ in [(n, pts, m) for n, pts, m in starter_parts.monkey_parts("brown")]
               for p in parts]
        zs = [p[2] for p in pts]
        self.assertAlmostEqual(min(zs), -0.61, places=2)
        hips = [p for n, parts, _ in starter_parts.monkey_parts("brown") if n == "hips" for p in parts]
        self.assertAlmostEqual(sum(p[2] for p in hips) / len(hips), -0.02, places=2)

    def test_map_is_closed_and_has_a_climbable_trunk(self):
        parts = starter_parts.map_parts()
        names = [n for n, _, _ in parts]
        self.assertIn("trunk", names)
        for name, pts, _ in parts:
            _, tris = faceted.convex_hull(pts)
            self.assertTrue(faceted.is_closed(tris), name)


if __name__ == "__main__":
    unittest.main()
