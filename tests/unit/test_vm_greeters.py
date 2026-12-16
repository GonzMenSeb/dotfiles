import subprocess
import tempfile
import unittest
from pathlib import Path

from generate.chart import load_surface
from tests.vm.greeters import blend, blurred_glass, ink, mix, saturate
from tests.vm.pixels import Picture

LOCK = load_surface("lock")


def flat_picture(colour, width=300, height=200):
    directory = Path(tempfile.mkdtemp())
    subprocess.run(["convert", "-size", f"{width}x{height}", f"xc:{colour}", str(directory / "flat.png")], check=True)
    return Picture(directory / "flat.png")


class Blend(unittest.TestCase):
    def test_an_overlay_darkens_by_its_alpha(self):
        self.assertEqual(blend("rgba(6,5,6,.35)", "#ffffff"), "#a8a8a8")

    def test_an_opaque_colour_replaces_what_is_under_it(self):
        self.assertEqual(blend("#d42a35", "#101010"), "#d42a35")

    def test_a_transparent_colour_leaves_what_is_under_it(self):
        self.assertEqual(blend("rgba(1,2,3,0)", "#0a141e"), "#0a141e")


class Glass(unittest.TestCase):
    def test_saturate_one_keeps_a_colour_and_zero_keeps_its_luminance(self):
        self.assertEqual(saturate("#d42a35", 1), "#d42a35")
        grey = saturate("#d42a35", 0)
        self.assertEqual(grey[1:3], grey[3:5])
        self.assertEqual(grey[3:5], grey[5:7])
        self.assertEqual(int(grey[1:3], 16), round(0.213 * 0xd4 + 0.715 * 0x2a + 0.072 * 0x35))

    def test_more_saturation_pushes_channels_apart(self):
        plain, vivid = saturate("#806060", 1), saturate("#806060", 1.25)
        self.assertGreater(int(vivid[1:3], 16) - int(vivid[3:5], 16), int(plain[1:3], 16) - int(plain[3:5], 16))

    def test_blurring_a_flat_backdrop_only_saturates_it_under_the_fill(self):
        reference = flat_picture("#403030")
        fill = LOCK["lock.glass.background.gpop"]
        saturated = saturate("#403030", LOCK["lock.glass.saturate"] / 100)
        self.assertEqual(blurred_glass(reference, (100, 80, 104, 84), fill), blend(fill, saturated))

    def test_mix_runs_between_two_colours(self):
        self.assertEqual(mix("#000000", "#ff8000", 0.5), "#804000")


class Ink(unittest.TestCase):
    def test_ink_is_the_box_around_matching_pixels(self):
        picture = flat_picture("#101010")
        self.assertIsNone(ink(picture, (0, 0, 20, 20), "#ffffff", 4))
        self.assertEqual(ink(picture, (5, 6, 20, 20), "#101010", 0), (5, 6, 19, 19, 15 * 14))


if __name__ == "__main__":
    unittest.main()
