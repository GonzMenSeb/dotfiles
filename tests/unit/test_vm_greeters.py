import unittest

from tests.vm.greeters import blend


class Blend(unittest.TestCase):
    def test_an_overlay_darkens_by_its_alpha(self):
        self.assertEqual(blend("rgba(6,5,6,.35)", "#ffffff"), "#a8a8a8")

    def test_an_opaque_colour_replaces_what_is_under_it(self):
        self.assertEqual(blend("#d42a35", "#101010"), "#d42a35")

    def test_a_transparent_colour_leaves_what_is_under_it(self):
        self.assertEqual(blend("rgba(1,2,3,0)", "#0a141e"), "#0a141e")


if __name__ == "__main__":
    unittest.main()
