import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import cutkit  # noqa: E402


def point_in_poly(x, y, pts):
    inside = False
    for i in range(len(pts)):
        (x1, y1), (x2, y2) = pts[i - 1], pts[i]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


class TestCutKit(unittest.TestCase):
    def test_mating_edges_are_complements(self):
        t, s = cutkit.edge_states("T", 7), cutkit.edge_states("S", 7)
        self.assertEqual([a + b for a, b in zip(t, s)], [1] * 7)

    def test_finger_count_is_odd(self):
        for L in (30, 47.5, 100, 251):
            self.assertEqual(cutkit.finger_count(L, 12) % 2, 1)

    def test_outlines_are_axis_aligned(self):
        for _, pts in cutkit.box_panels(100, 60, 40, 3, 12):
            for i in range(len(pts)):
                (x1, y1), (x2, y2) = pts[i - 1], pts[i]
                self.assertTrue(abs(x1 - x2) < 1e-9 or abs(y1 - y2) < 1e-9)

    def test_kerf_grows_outline_by_full_kerf(self):
        name, pts = cutkit.box_panels(100, 60, 40, 3, 12)[1]  # front, corners at the edge
        grown = cutkit.offset_rectilinear(pts, 0.1)
        x0, y0, x1, y1 = cutkit.bbox(grown)
        self.assertAlmostEqual(x1 - x0, 106 + 0.2, places=6)
        self.assertAlmostEqual(y1 - y0, 43 + 0.2, places=6)

    def test_front_and_bottom_fill_the_joint_band_once(self):
        # Along the front-bottom joint, every spot in the thickness band
        # belongs to exactly one of the two panels.
        t = 3
        panels = dict(cutkit.box_panels(100, 60, 40, t, 12))
        front, bottom = panels["front"], panels["bottom"]
        for i in range(1, 106):
            x = i + 0.5
            in_front = point_in_poly(x, t / 2, front)  # front's bottom band
            in_bottom = point_in_poly(x, t / 2, bottom)  # bottom's front band
            if x > t and x < 106 - t:
                self.assertNotEqual(in_front, in_bottom, f"overlap or hole at x={x}")

    def test_bad_inputs_are_rejected(self):
        with self.assertRaises(ValueError):
            cutkit.build(100, 60, 40, 3, 5, 12, 600, 450)  # kerf larger than sheet
        with self.assertRaises(ValueError):
            cutkit.build(100, 60, 40, 3, 0.15, 4, 600, 450)  # fingers too thin

    def test_parts_must_fit_the_bed(self):
        with self.assertRaises(ValueError):
            cutkit.build(500, 400, 300, 3, 0.15, 12, 600, 450)

    def test_svg_marks_cuts_red_and_labels_blue(self):
        svg, placed = cutkit.build(100, 60, 40, 3, 0.15, 12, 600, 450, "Calipers")
        self.assertEqual(svg.count('stroke="#FF0000"'), 5)
        self.assertIn('fill="#0000FF"', svg)
        self.assertIn("Calipers front", svg)

    def test_bad_bed_size_gives_error_not_crash(self):
        for bed in ("600", "600x", "axb", "600x450x3"):
            self.assertEqual(cutkit.main(["--width", "10", "--depth", "10", "--height", "10", "--bed", bed]), 1)

    def test_label_special_characters_keep_svg_valid(self):
        import xml.dom.minidom
        svg, _ = cutkit.build(100, 60, 40, 3, 0.15, 12, 600, 450, "Nuts & Bolts <M3>")
        xml.dom.minidom.parseString(svg)  # raises if the SVG is broken
        self.assertIn("Nuts &amp; Bolts &lt;M3&gt; front", svg)

    def test_unwritable_output_gives_error_not_crash(self):
        bad = os.path.join(os.path.dirname(__file__), "no_such_dir", "bin.svg")
        self.assertEqual(cutkit.main(["--width", "10", "--depth", "10", "--height", "10", "-o", bad]), 1)


if __name__ == "__main__":
    unittest.main()
