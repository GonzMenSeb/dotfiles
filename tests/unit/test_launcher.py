import inspect
import json
import re
import unittest

from generate import icons, launcher
from generate.chart import load_surface
from generate.icontheme import APP_TILES
from generate.look import Setting
from tests.unit.helpers import REPO

SPEC = load_surface("launcher")


class Grounding(unittest.TestCase):
    def test_launcher_values_are_grounded(self):
        expected = {
            "launcher.krunner.group.applications": "Applications",
            "launcher.krunner.group.files": "Files",
            "launcher.krunner.group.settings": "Settings",
            "launcher.krunner.footer.hint.01": "↑↓ move",
            "launcher.krunner.footer.hint.02": "Enter open",
            "launcher.krunner.footer.hint.03": "Tab next group",
            "launcher.krunner.footer.hint.04": "KRunner",
            "launcher.kickoff.footer.gap": 10,
            "launcher.kickoff.user.avatar.ring.width": 1.5,
            "launcher.kickoff.power.01.icon": "lock",
            "launcher.kickoff.power.02.icon": "moon",
            "launcher.kickoff.power.03.icon": "restart",
            "launcher.kickoff.power.04.icon": "power",
            "launcher.kickoff.recent.count": 3,
            "launcher.tile.icon.size": 22,
            "launcher.tile.bead.offset": 7.04,
        }
        self.assertEqual({key: SPEC.get(key) for key in expected}, expected)

    def test_no_derived_value_is_used(self):
        derived = json.loads((REPO / "spec" / "surfaces" / "launcher.json").read_text())["derived"]
        source = inspect.getsource(launcher)
        self.assertEqual([item["key"] for item in derived if f'"{item["key"]}"' in source], [])
        for page, spec in (("launcher", SPEC), ("bar", load_surface("bar"))):
            used = set(re.findall(rf'"({page}\.[\w.-]+)"', source))
            self.assertEqual(sorted(used - set(spec)), [], page)


class Values(unittest.TestCase):
    def test_kickoff_values_match_the_chart(self):
        values = launcher.kickoff_values()
        for key, expected in {
            "width": 540, "padding": 16, "searchHeight": 38, "columns": 6, "rowGap": 6, "columnGap": 4, "tileSize": 44,
            "cellRadius": 10, "recentRowHeight": 44, "avatarSize": 30, "powerButtonWidth": 32, "markSize": 17,
            "cellSelected": "rgba(163,18,31,.28)", "placeholder": "Search apps, files, settings…",
            "pinned": launcher.pinned(), "glyphByIcon": launcher.app_glyphs(),
            "powerIcons": ["lock", "moon", "restart", "power"],
        }.items():
            self.assertEqual(values[key], expected, key)
        by_id = values["glyphByDesktopId"]
        for slot in launcher.pinned():
            for candidate in slot["candidates"]:
                self.assertEqual(by_id[candidate], slot["glyph"], candidate)
        self.assertEqual(set(by_id), {c for slot in launcher.pinned() for c in slot["candidates"]})

    def test_krunner_values_match_the_chart(self):
        values = launcher.krunner_values()
        groups = [["Applications", "^exec://"], ["Files", "^file://"], ["Settings", "^krunner_systemsettings_"]]
        for key, expected in {
            "padding": 10, "inputHeight": 44, "inputFontSize": 16, "caretWidth": 1.5, "caretHeight": 18,
            "caretColor": "#d42a35", "dividerMargins": [6, 0, 8], "appRowHeight": 48, "appTile": 30,
            "actionRowHeight": 40, "actionTile": 26, "fileRowHeight": 36, "footerFontSize": 11, "footerGap": 16,
            "groups": groups, "hints": ["↑↓ move", "Enter open", "Tab next group", "KRunner"],
            "glyphByIcon": launcher.app_glyphs(),
        }.items():
            self.assertEqual(values[key], expected, key)
        self.assertEqual(launcher.kickoff_values()["groups"], groups)

    def test_pinned_follows_the_chart_and_every_app_has_candidates(self):
        pinned = launcher.pinned()
        self.assertEqual([slot["name"] for slot in pinned], [
            "Firefox", "Ghostty", "Dolphin", "Code", "Slack", "Discord", "Spotify", "Steam", "Obsidian", "Kate", "Monitor", "Settings"])
        self.assertEqual([slot["glyph"] for slot in pinned], [
            "globe", "term", "folder", "code", "hash", "chat", "waves", "pad", "gem", "pen", "pulse", "sliders"])
        for slot in pinned:
            self.assertTrue(slot["candidates"], slot["name"])
            for candidate in slot["candidates"]:
                self.assertTrue(candidate.endswith(".desktop"), candidate)

    def test_app_glyphs_cover_every_alias(self):
        glyphs = launcher.app_glyphs()
        self.assertEqual(glyphs["org.mozilla.firefox"], "globe")
        self.assertEqual(set(glyphs), {alias for aliases in APP_TILES.values() for alias in aliases})

    def test_settings_center_krunner(self):
        self.assertIn(Setting("krunnerrc", "General", "FreeFloating", "true"), launcher.settings())


class ChartQml(unittest.TestCase):
    def test_chart_qml_types_and_order(self):
        text = launcher.chart_qml({"b": 1.5, "a": "#d42a35", "c": 3})
        self.assertTrue(text.startswith("pragma Singleton\nimport QtQuick\n"))
        positions = [text.index(f"readonly property {line}") for line in ("color a:", "real b:", "int c:")]
        self.assertEqual(positions, sorted(positions))

    def test_chart_qml_emits_each_type(self):
        text = launcher.chart_qml({"c": "rgba(163,18,31,.28)", "l": [1, [2]], "s": "a\"b↑", "w": 7.0, "h": "#d42a35"})
        self.assertIn("readonly property color c: Qt.rgba(163/255, 18/255, 31/255, 0.28)", text)
        self.assertIn('readonly property var l: [1, [2]]', text)
        self.assertIn('readonly property var o: ({"k": 1})', launcher.chart_qml({"o": {"k": 1}}))
        self.assertIn('readonly property string s: "a\\"b↑"', text)
        self.assertIn("readonly property int w: 7", text)
        self.assertIn('readonly property color h: "#d42a35"', text)

    def test_every_value_is_emitted(self):
        for values in (launcher.kickoff_values(), launcher.krunner_values()):
            text = launcher.chart_qml(values)
            self.assertEqual(sorted(re.findall(r"readonly property \w+ (\w+):", text)), sorted(values))


class Images(unittest.TestCase):
    def test_kickoff_tiles_have_a_bead_only_in_the_bead_variant(self):
        images = launcher.images("kickoff")
        self.assertNotIn("#d42a35", images["tile-globe-44.svg"])
        self.assertIn('<circle cx="34.96" cy="9.04" r="2" fill="#d42a35"/>', images["tile-globe-44-bead.svg"])

    def test_every_tile_glyph_has_every_size(self):
        glyphs = set(APP_TILES)
        for kind, sizes in (("kickoff", (44, 30, 26)), ("krunner", (30, 26))):
            images = launcher.images(kind)
            for glyph in glyphs:
                for size in sizes:
                    self.assertIn(f"tile-{glyph}-{size}.svg", images, kind)
        self.assertNotIn("tile-globe-30-bead.svg", launcher.images("kickoff"))
        self.assertFalse([name for name in launcher.images("krunner") if name.endswith("-bead.svg")])

    def test_glyphs_carry_their_token_and_the_mark_has_a_bead(self):
        images = launcher.images("kickoff")
        self.assertIn('stroke="#f2ebe9"', images["glyph-search-ivory.svg"])
        self.assertNotIn("currentColor", images["glyph-search-ivory.svg"])
        self.assertIn('stroke="#d9cfcf"', images["mark.svg"])
        self.assertIn('fill="#d42a35"', images["mark.svg"])
        self.assertNotIn("mark.svg", launcher.images("krunner"))

    def test_tile_size_keeps_the_committed_icons(self):
        committed = REPO / "icons" / "ichor"
        for relative, text in icons.build().items():
            self.assertEqual((committed / relative).read_text(), text, relative)

    def test_small_tiles_use_the_chart_stroke_rule(self):
        self.assertEqual([icons.tile_stroke(size) for size in (48, 44, 30, 26)], ["1.5", "1.5", "1.6", "1.6"])


class Shortcuts(unittest.TestCase):
    def test_shortcut_codes(self):
        self.assertEqual(launcher.key_code("Meta"), 16777250)
        self.assertEqual(launcher.key_code("Alt+Space"), 134217760)
        self.assertEqual(launcher.key_code("Alt+F1"), 150994992)
        self.assertEqual(launcher.krunner_keys(), [16777250, 134217760])

    def test_busctl_keys(self):
        self.assertEqual(launcher.busctl_keys([7, 9]), "2 4 7 0 0 0 4 9 0 0 0")

    def test_without_keys_keeps_the_rest(self):
        current = [[16777250, 0, 0, 0], [150994992, 0, 0, 0]]
        self.assertEqual(launcher.without_keys(current, [16777250, 134217760]), [150994992])

    def test_busctl_output_round_trips(self):
        text = "a(ai) 2 4 16777250 0 0 0 4 150994992 0 0 0\n"
        self.assertEqual(launcher.parse_busctl_keys(text), [[16777250, 0, 0, 0], [150994992, 0, 0, 0]])
        self.assertEqual(launcher.parse_busctl_keys("a(ai) 0\n"), [])

    def test_settled_needs_the_chart_keys_on_krunner_and_none_of_them_on_plasmashell(self):
        stripped, both = "a(ai) 1 4 150994992 0 0 0", "a(ai) 2 4 16777250 0 0 0 4 150994992 0 0 0"
        chart = "a(ai) 2 4 134217760 0 0 0 4 16777250 0 0 0"
        self.assertTrue(launcher.settled(stripped, chart))
        self.assertFalse(launcher.settled(both, chart))
        self.assertFalse(launcher.settled(stripped, "a(ai) 1 4 16777250 0 0 0"))
        self.assertFalse(launcher.settled(stripped, "a(ai) 0"))


if __name__ == "__main__":
    unittest.main()
