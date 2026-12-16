import unittest

from generate import symbolic
from generate.chart import js_object

GLYPHS = js_object("desktop.html", "I")


class Symbolic(unittest.TestCase):
    def test_glyph_is_recoloured_by_the_scheme(self):
        svg = symbolic.themed(GLYPHS["bell"])
        self.assertIn('<defs><style type="text/css" id="current-color-scheme">.ColorScheme-Text{color:#d9cfcf;}</style></defs>', svg)
        self.assertIn(f'<g class="ColorScheme-Text" fill="none" stroke="currentColor">{GLYPHS["bell"]}</g>', svg)
        self.assertLess(svg.index("current-color-scheme"), svg.index("<g "))

    def test_glyph_keeps_the_chart_stroke(self):
        head = symbolic.themed(GLYPHS["bell"]).split(">", 1)[0]
        for attribute in ('viewBox="0 0 24 24"', 'stroke-width="1.5"', 'stroke-linecap="round"', 'stroke-linejoin="round"'):
            self.assertIn(attribute, head)

    def test_state_variant_is_drawn_in(self):
        self.assertIn(f'<g fill="none" stroke="#8f8589" color="#8f8589">{GLYPHS["mic"]}</g>', symbolic.themed(GLYPHS["mic"], "#8f8589"))

    def test_every_chart_glyph_has_an_ichor_name(self):
        self.assertLessEqual({f"ichor-{name}" for name in GLYPHS}, set(symbolic.glyphs()))

    def test_the_mark_keeps_its_arterial_bead(self):
        self.assertIn('fill="#d42a35"', symbolic.glyphs()["ichor-mark"][0])

    def test_tray_and_osd_names_map_to_chart_glyphs(self):
        names = {name: glyph for glyph, names in symbolic.NAMES.items() for name in names}
        for name, glyph in (("start-here", "ichor-mark"), ("audio-volume-high-danger", "ichor-vol"),
                            ("audio-volume-muted", "ichor-mute"), ("microphone-sensitivity-low", "ichor-mic"),
                            ("input-keyboard-brightness", "ichor-kbd"), ("notification-inactive", "ichor-bell"),
                            ("notifications-disabled", "ichor-belloff"), ("network-bluetooth-activated", "ichor-bt"),
                            ("network-wireless", "ichor-wifi"), ("network-wireless-100-locked", "ichor-wifi"),
                            ("network-wireless-connected-60", "ichor-wifi2"), ("network-wireless-20", "ichor-wifi1"),
                            ("network-wired-activated", "ichor-net"), ("battery-000-charging", "ichor-bolt"),
                            ("battery-100-charging", "ichor-bolt")):
            self.assertEqual(names.get(name), glyph, name)

    def test_every_name_has_one_glyph_that_exists(self):
        names = [name for names in symbolic.NAMES.values() for name in names]
        self.assertEqual(len(names), len(set(names)))
        self.assertLessEqual(set(symbolic.NAMES), set(symbolic.glyphs()))


if __name__ == "__main__":
    unittest.main()
