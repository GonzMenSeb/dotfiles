import tempfile
import unittest
from pathlib import Path

from tests.vm.pictures import Picture, channels, close_to, css_alpha, css_shadow, runs


class Row:
    def __init__(self, text):
        self.text = text

    def pixel(self, x, y):
        return "#ffffff" if self.text[x] == "x" else "#000000"


LIT = lambda colour: colour == "#ffffff"


class Runs(unittest.TestCase):
    def scan(self, text):
        return runs(Row(text), [(x, 0) for x in range(len(text))], LIT)

    def test_runs_are_indices_into_the_points(self):
        self.assertEqual(self.scan("..xx...x.xxx"), [(2, 2), (7, 1), (9, 3)])

    def test_a_run_reaching_the_end_is_kept(self):
        self.assertEqual(self.scan("..xx"), [(2, 2)])

    def test_nothing_lit(self):
        self.assertEqual(self.scan("...."), [])

    def test_points_may_run_down_a_column(self):
        self.assertEqual(runs(Row("x.x"), [(2, 5), (1, 9), (0, 3)], LIT), [(0, 1), (2, 1)])


def ppm(width, pixels):
    rows = [pixels[i:i + width] for i in range(0, len(pixels), width)]
    header = f"P6\n{width} {len(rows)}\n255\n".encode()
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "picture.ppm"
        path.write_bytes(header + b"".join(bytes.fromhex(colour.lstrip("#")) for colour in pixels))
        return Picture(path)


class Pictures(unittest.TestCase):
    def test_pixels_whose_first_byte_is_whitespace_are_not_swallowed(self):
        picture = ppm(2, ["#0b0a0c", "#202020", "#ffffff", "#000000"])
        self.assertEqual([picture.pixel(x, y) for y in range(2) for x in range(2)], ["#0b0a0c", "#202020", "#ffffff", "#000000"])
        self.assertEqual((picture.width, picture.height), (2, 2))

    def test_crop_rows_keeps_only_those_rows(self):
        picture = ppm(2, ["#010101", "#020202", "#030303", "#040404", "#050505", "#060606"])
        part = picture.crop_rows(1, 3)
        self.assertEqual((part.width, part.height), (2, 2))
        self.assertEqual([part.pixel(x, y) for y in range(2) for x in range(2)], ["#030303", "#040404", "#050505", "#060606"])
        self.assertEqual(picture.height, 3)


    def test_drift_is_the_mean_luminance_change_over_a_grid(self):
        before = ppm(2, ["#000000", "#101010", "#202020", "#303030"])
        after = ppm(2, ["#000000", "#101010", "#202020", "#303030"])
        self.assertEqual(before.drift(after, step=1), 0)
        brighter = ppm(2, ["#040404", "#141414", "#242424", "#343434"])
        self.assertEqual(before.drift(brighter, step=1), 4)


class Aliases(unittest.TestCase):
    def test_pixels_is_the_name_later_plans_import(self):
        from tests.vm import pictures, pixels
        for name in pixels.__all__:
            self.assertIs(getattr(pixels, name), getattr(pictures, name))


class Colours(unittest.TestCase):
    def test_channels_and_tolerance(self):
        self.assertEqual(channels("#0a141e"), [10, 20, 30])
        self.assertTrue(close_to("#0a141e", "#0b131f", 1))
        self.assertFalse(close_to("#0a141e", "#0d141e", 2))

    def test_css_shadow_is_parsed_and_centred_by_the_blur(self):
        shadow = css_shadow("0px 8px 24px 2px rgba(0,0,0,0.5)")
        self.assertEqual(shadow, {"y": 8, "blur": 24, "spread": 2, "alpha": 0.5})
        inside = css_alpha(shadow, (200, 100), (100, 58))
        self.assertAlmostEqual(inside, 0.5, places=3)
        self.assertLess(css_alpha(shadow, (200, 100), (-30, 58)), 0.01)


if __name__ == "__main__":
    unittest.main()
