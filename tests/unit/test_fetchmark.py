import json
import unittest

from generate import fetchmark, png
from generate.chart import load_surface
from generate.shellchart import FIXTURE

MARKS = json.loads(FIXTURE.read_text())["marks"]
FETCH = load_surface("fffetch")
SCALE = 2


def hex_rgb(colour):
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))


class Mark(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.width, cls.height, cls.rgba = fetchmark.render(MARKS["full"], SCALE)

    def pixel(self, x, y):
        offset = 4 * (int(y) * self.width + int(x))
        return tuple(self.rgba[offset:offset + 4])

    def first_vertex(self, number):
        return fetchmark.parse(MARKS["full"]["paths"][number]["d"])[0][0]

    def test_size_and_transparency(self):
        self.assertEqual((self.width, self.height), (FETCH["fffetch.mark.png.width"], FETCH["fffetch.mark.png.height"]))
        self.assertEqual(self.pixel(0, 0)[3], 0)

    def test_core_is_arterial(self):
        core = MARKS["full"]["core"]
        self.assertEqual(self.pixel(core["cx"] * SCALE, core["cy"] * SCALE), (*hex_rgb(FETCH["fffetch.mark.core.fill"]), 255))

    def test_outer_stroke_is_fog(self):
        red, green, blue, alpha = self.pixel(*(value * SCALE for value in self.first_vertex(0)))
        for got, wanted in zip((red, green, blue), hex_rgb(FETCH["fffetch.mark.full.path0.stroke"])):
            self.assertLessEqual(abs(got - wanted), 2)
        self.assertGreaterEqual(alpha, 200)

    def test_faint_stroke_has_its_opacity(self):
        alpha = self.pixel(*(value * SCALE for value in self.first_vertex(5)))[3]
        self.assertLessEqual(abs(alpha - FETCH["fffetch.mark.full.path5.opacity"] * 255), 30)

    def test_a_path_that_doubles_back_is_not_blended_twice(self):
        mark = {"w": 10, "h": 10, "core": {"cx": 9, "cy": 9, "r": 0.1},
                "paths": [{"d": "M2 5L8 5L2 5", "stroke": FETCH["fffetch.mark.full.path0.stroke"], "width": 2, "opacity": 0.5}]}
        width, _, rgba = fetchmark.render(mark, 1)
        self.assertLessEqual(abs(rgba[4 * (5 * width + 5) + 3] - 128), 2)

    def test_small_mark_size(self):
        width, height, _ = fetchmark.render(MARKS["small"], SCALE)
        self.assertEqual((width, height), (MARKS["small"]["w"] * SCALE, MARKS["small"]["h"] * SCALE))

    def test_png_round_trips(self):
        self.assertEqual(png.decode(fetchmark.png(MARKS["full"], SCALE))[:2], (self.width, self.height))


class PathData(unittest.TestCase):
    def test_unknown_path_command_raises(self):
        for data in ("M0 0C1 1 2 2 3 3", "M0 0Q1 1 2 2", "M0 0L1 1H4"):
            with self.assertRaises(ValueError, msg=data):
                fetchmark.parse(data)

    def test_garbage_raises(self):
        with self.assertRaises(ValueError):
            fetchmark.parse("M0 0L1 1;")

    def test_close_returns_to_the_start(self):
        self.assertEqual(fetchmark.parse("M0 0L4 0L4 4Z"), [[(0.0, 0.0), (4.0, 0.0), (4.0, 4.0), (0.0, 0.0)]])

    def test_a_second_move_starts_a_new_shape(self):
        self.assertEqual(len(fetchmark.parse("M0 0L1 1M5 5L6 6")), 2)


if __name__ == "__main__":
    unittest.main()
