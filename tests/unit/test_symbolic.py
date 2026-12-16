import re
import unittest

from generate import symbolic
from generate.chart import js_object
from tests.unit.helpers import REPO

GLYPHS = js_object("desktop.html", "I")
DIM = re.search(r'opacity="([^"]+)"', GLYPHS["wifi1"]).group(1)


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

    def test_themed_stroke_is_optional(self):
        self.assertNotIn("stroke-width=\"1.1\"", symbolic.themed(GLYPHS["bell"], "#fff"))
        self.assertEqual(symbolic.themed(GLYPHS["bell"], "#fff"), symbolic.themed(GLYPHS["bell"], "#fff", None))
        self.assertIn(f'<g fill="none" stroke="#fff" color="#fff" stroke-width="1.1">{GLYPHS["bell"]}</g>',
                      symbolic.themed(GLYPHS["bell"], "#fff", 1.1))
        self.assertIn('class="ColorScheme-Text" fill="none" stroke="currentColor" stroke-width="1.2"',
                      symbolic.themed(GLYPHS["bell"], stroke=1.2))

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

    def test_volume_levels_dim_the_unreached_arcs(self):
        low, medium = symbolic.derived()["ichor-vol-low"][0], symbolic.derived()["ichor-vol-medium"][0]
        self.assertIn(f'<path d="M15.5 9.5a3.5 3.5 0 0 1 0 5" opacity="{DIM}"/>', low)
        self.assertIn(f'<path d="M18 7a7 7 0 0 1 0 10" opacity="{DIM}"/>', low)
        self.assertIn('<path d="M15.5 9.5a3.5 3.5 0 0 1 0 5"/>', medium)
        self.assertIn(f'<path d="M18 7a7 7 0 0 1 0 10" opacity="{DIM}"/>', medium)

    def test_off_states_are_fog_with_the_chart_slash(self):
        for name in ("ichor-mic-off", "ichor-bt-off", "ichor-net-off", "ichor-wifi-off", "ichor-batt-off"):
            inner, colour = symbolic.derived()[name]
            self.assertEqual(colour, "#8f8589", name)
            self.assertIn('<path d="M4 4l16 16"/>', inner, name)

    def test_battery_levels_fill_the_chart_body(self):
        self.assertIn('<rect x="5.5" y="9.5" width="5.5" height="5" rx="1" fill="currentColor" stroke="none"/>',
                      symbolic.derived()["ichor-batt-050"][0])
        self.assertIn('width="11"', symbolic.derived()["ichor-batt-100"][0])
        self.assertNotIn('fill="currentColor"', symbolic.derived()["ichor-batt-000"][0])

    def test_osd_and_tray_names_map_to_derived_states(self):
        names = {name: glyph for glyph, names in symbolic.NAMES.items() for name in names}
        self.assertEqual((names["audio-volume-low"], names["audio-volume-medium"], names["microphone-sensitivity-muted"],
                          names["battery-070-charging"], names["network-wireless-0-locked"], names["network-bluetooth-inactive"]),
                         ("ichor-vol-low", "ichor-vol-medium", "ichor-mic-off", "ichor-bolt", "ichor-wifi0", "ichor-bt-off"))

    def test_extension_doc_lists_every_derived_state(self):
        doc = (REPO / "docs" / "icon-extensions.md").read_text()
        for name in symbolic.derived():
            self.assertIn(f"`{name}`", doc)

    def test_no_signal_dims_every_wifi_arc_and_keeps_the_dot(self):
        wifi0 = symbolic.derived()["ichor-wifi0"][0]
        for arc in re.findall(r"M[^M]*", re.search(r'<path d="([^"]+)"/>', GLYPHS["wifi"]).group(1)):
            self.assertIn(f'd="{arc}" opacity="{DIM}"', wifi0)
        self.assertIn(re.search(r"<circle [^>]*/>", GLYPHS["wifi"]).group(0), wifi0)
        self.assertNotRegex(wifi0, r'<path d="[^"]+"/>')

    def test_missing_battery_is_the_empty_body_crossed(self):
        self.assertEqual(symbolic.derived()["ichor-batt-off"][0],
                         symbolic.derived()["ichor-batt-000"][0] + '<path d="M4 4l16 16"/>')

    def test_every_derived_row_of_the_icon_names_table_is_mapped(self):
        names = {name: glyph for glyph, names in symbolic.NAMES.items() for name in names}
        for name, glyph in (("audio-input-microphone-muted", "ichor-mic-off"), ("network-wireless-0", "ichor-wifi0"),
                            ("network-wireless-connected-00", "ichor-wifi0"), ("network-wireless-disconnected", "ichor-wifi-off"),
                            ("network-wireless-off", "ichor-wifi-off"), ("network-offline", "ichor-wifi-off"),
                            ("network-disconnect", "ichor-wifi-off"), ("network-wired-disconnected", "ichor-net-off"),
                            ("battery-000", "ichor-batt-000"), ("battery-040", "ichor-batt-040"),
                            ("battery-100", "ichor-batt-100"), ("battery-full", "ichor-batt-100"),
                            ("battery-missing", "ichor-batt-off")):
            self.assertEqual(names.get(name), glyph, name)

    def test_extension_doc_rows_name_what_each_state_serves(self):
        rows = {line.split("|")[1].strip(): line for line in (REPO / "docs" / "icon-extensions.md").read_text().splitlines()
                if line.startswith("| `ichor-")}
        self.assertEqual(set(rows), {f"`{name}`" for name in symbolic.derived()})
        for name in symbolic.derived():
            self.assertEqual(set(re.findall(r"`([^`]+)`", rows[f"`{name}`"].split("|")[-2])), set(symbolic.NAMES[name]), name)


if __name__ == "__main__":
    unittest.main()
