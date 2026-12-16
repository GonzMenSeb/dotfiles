import contextlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from generate import spicetify
from generate.chart import js_object, load_surface
from generate.spicetify import CLIENT_CLASSES_1_2_95, COLOR_KEYS, color_ini, config, decide, hooks, stamp, user_css
from tests.unit.helpers import REPO

BUILD = load_surface("spbuild")
SP = load_surface("sp")
PALETTE = json.loads((REPO / "spec" / "tokens.json").read_text())["palette"]
DEAD_HOOKS = (".encore-text", ".main-card-card", ".main-trackList-active", ".main-trackList-rowTitle",
              ".main-trackList-playingIcon", "[data-testid", "trackListRow[aria-selected")


def blocks(css):
    return {selector.strip(): body.strip() for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)}


def block_with(selector):
    return next(body for name, body in blocks(user_css()).items() if selector in name.split(",\n"))


def declared(selector):
    return "\n".join(body for name, body in blocks(user_css()).items() if selector in name.split(",\n"))


class ColorIni(unittest.TestCase):
    def test_color_ini_has_18_keys_in_chart_order_with_bare_hex(self):
        lines = color_ini().splitlines()
        self.assertEqual(lines[0], "[Ichor]")
        self.assertTrue(color_ini().endswith("\n"))
        self.assertEqual(len(COLOR_KEYS), BUILD["spbuild.colorini.key.count"])
        self.assertEqual(len(lines) - 1, 18)
        self.assertIn("button = a3121f", lines)
        self.assertIn("shadow = 000000", lines)
        self.assertIn("button-active = d42a35", lines)
        self.assertNotIn("#", color_ini())

    def test_color_ini_matches_the_charts_const_T(self):
        chart = js_object("apps.html", "T")
        self.assertEqual(list(COLOR_KEYS), [row[0] for row in chart])
        self.assertEqual(color_ini().splitlines()[1:], [f"{key} = {hex_}" for key, hex_, _ in chart])


class UserCss(unittest.TestCase):
    def test_user_css_values_come_from_the_spec(self):
        css = user_css()
        header = (BUILD["spbuild.usercss.header.gradient.from"], BUILD["spbuild.usercss.header.gradient.to"])
        fade = f"{BUILD['spbuild.usercss.actionbar.gradient.from']}, transparent {BUILD['spbuild.usercss.actionbar.gradient.length']}px"
        width, offset = BUILD["spbuild.usercss.focus.outline.width"], BUILD["spbuild.usercss.focus.outline.offset"]
        for wanted in (f"linear-gradient({header[0]}, {header[1]})",
                       f"linear-gradient({fade})",
                       f"--progress-bar-height: {BUILD['spbuild.usercss.progress.height']}px",
                       f"--bg-color: {BUILD['spbuild.usercss.progress.track']}",
                       f"outline: {width}px solid var(--spice-button-active)",
                       f"outline-offset: {offset}px",
                       f"border-radius: {BUILD['spbuild.usercss.corner.radius']}px",
                       f"--font-family: {BUILD['spbuild.usercss.font.family']}",
                       f"--text-base: {BUILD['spbuild.usercss.play.glyph.fill']}",
                       f"color: {SP['sp.tracklist.row.selected.title.colour.ivory']}"):
            self.assertIn(wanted, css)
        self.assertIn('"Geist", system-ui, sans-serif', css)

    def test_every_hex_in_user_css_is_a_spec_value(self):
        spec_text = " ".join(str(value) for value in [*SP.values(), *BUILD.values()])
        allowed = set(PALETTE.values()) | set(re.findall(r"#[0-9a-f]{6}\b", spec_text))
        seen = set(re.findall(r"#[0-9a-fA-F]{6}\b", user_css()))
        self.assertTrue(seen)
        self.assertLessEqual(seen, allowed)

    def test_header_follows_the_code_not_the_caption(self):
        header = block_with(BUILD["spbuild.usercss.header.selector"])
        self.assertNotIn(PALETTE["void"], header)
        self.assertIn(BUILD["spbuild.usercss.header.gradient.from"], header)

    def test_the_seven_dead_hooks_are_gone(self):
        css = user_css()
        for dead in DEAD_HOOKS:
            self.assertNotIn(dead, css)

    def test_play_button_never_goes_green(self):
        rules = block_with(".encore-bright-accent-set")
        self.assertIn("--background-base: var(--spice-button);", rules)
        self.assertIn("--background-highlight: var(--spice-button);", rules)
        self.assertIn("--background-press: var(--spice-button-active);", rules)

    def test_selected_row_is_solid_and_stays_solid_on_hover(self):
        selected = '[role="row"][aria-selected="true"] > .main-trackList-trackListRow'
        for selector in (selected, f"{selected}:hover"):
            self.assertIn("background-color: var(--spice-selected-row) !important;", block_with(selector))

    def test_progress_fill_stays_bone_on_hover(self):
        bar = block_with(".playback-bar .progress-bar")
        self.assertIn("--fg-color: var(--spice-text);", bar)
        self.assertIn("--is-active-fg-color: var(--spice-text);", bar)

    def test_now_playing_panel_takes_the_panel_radius(self):
        self.assertEqual(BUILD["spbuild.usercss.corner.radius"], SP["sp.panel.radius"])
        panel = declared(f".{CLIENT_CLASSES_1_2_95['nowPlaying']}")
        self.assertIn(f"border-radius: {SP['sp.panel.radius']}px;", panel)
        self.assertIn(f"background-color: {SP['sp.nowplaying.background.crypt']};", panel)

    def test_cards_are_clear_at_rest_and_ash_on_hover_focus_and_open_menu(self):
        card = f".{CLIENT_CLASSES_1_2_95['card']}"
        self.assertIn("background: transparent;", declared(card))
        self.assertEqual(SP["sp.card.hover.fill"], PALETTE["ash"])
        for state in (f"{card}:hover", f"{card}:focus-within", f"{card}[data-context-menu-open=true]"):
            with self.subTest(state=state):
                self.assertEqual(declared(state), f"background: {SP['sp.card.hover.fill']};")
        self.assertIn(f"border-radius: {SP['sp.card.radius']}px;", declared(card))

    def test_active_chip_is_seam_with_ivory_text_in_every_state(self):
        body = declared(f".{CLIENT_CLASSES_1_2_95['chipSelected']}")
        for name in ("--background-base", "--background-highlight", "--background-press"):
            self.assertIn(f"{name}: {SP['sp.chip.active.background.seam']};", body)
        self.assertIn(f"--text-base: {SP['sp.chip.active.colour.ivory']};", body)

    def test_hooks_list_every_selected_class(self):
        selectors = " ".join(blocks(user_css()))
        self.assertEqual(hooks(), sorted(set(re.findall(r"\.([A-Za-z_][\w-]*)", selectors))))
        self.assertEqual(hooks(), sorted(set(hooks())))
        self.assertIn(CLIENT_CLASSES_1_2_95["card"], hooks())
        self.assertIn("Root__top-container", hooks())


class Config(unittest.TestCase):
    def test_config_rows_and_the_unreachable_network_default(self):
        rows = config("/spotify", "/prefs")
        self.assertEqual(rows, [("spotify_path", "/spotify"), ("prefs_path", "/prefs"),
                                ("current_theme", "Ichor"), ("color_scheme", "Ichor"), ("check_spicetify_update", "0")])
        self.assertEqual(dict(rows)["current_theme"], BUILD["spbuild.install.config.current_theme"])

    def test_stamp_changes_with_each_input(self):
        base = stamp("c1", "s1", "m1")
        self.assertEqual(set(base), {"tool", "theme"})
        for changed in (("c2", "s1", "m1"), ("c1", "s2", "m1"), ("c1", "s1", "m2")):
            other = stamp(*changed)
            self.assertNotEqual(other["tool"], base["tool"], changed)
            self.assertEqual(other["theme"], base["theme"], changed)
        with mock.patch.object(spicetify, "user_css", return_value="other"):
            self.assertNotEqual(stamp("c1", "s1", "m1")["theme"], base["theme"])
        with mock.patch.object(spicetify, "color_ini", return_value="other"):
            self.assertNotEqual(stamp("c1", "s1", "m1")["theme"], base["theme"])
        self.assertEqual(stamp("c1", "s1", "m1"), base)

    def test_the_theme_stamp_follows_the_non_path_config(self):
        base = stamp("c", "s", "m")["theme"]
        rows = [("spotify_path", "/elsewhere"), ("prefs_path", "/elsewhere"), ("current_theme", "Ichor"),
                ("color_scheme", "Ichor"), ("check_spicetify_update", "0")]
        with mock.patch.object(spicetify, "config", return_value=rows):
            self.assertEqual(stamp("c", "s", "m")["theme"], base)
        with mock.patch.object(spicetify, "config", return_value=[*rows[:-1], ("check_spicetify_update", "1")]):
            self.assertNotEqual(stamp("c", "s", "m")["theme"], base)


class Decide(unittest.TestCase):
    wanted = {"tool": "t", "theme": "h"}

    def test_decide_table(self):
        self.assertEqual(decide("stock", self.wanted, None), "backup apply")
        self.assertEqual(decide("stock", self.wanted, self.wanted), "backup apply")
        self.assertEqual(decide("themed", self.wanted, None), "restore backup apply")
        self.assertEqual(decide("themed", self.wanted, {"tool": "other", "theme": "h"}), "restore backup apply")
        self.assertEqual(decide("themed", self.wanted, {"tool": "t", "theme": "other"}), "apply")
        self.assertEqual(decide("themed", self.wanted, dict(self.wanted)), "none")

    def test_a_partial_applied_stamp_counts_as_another_tool(self):
        self.assertEqual(decide("themed", self.wanted, {"theme": "h"}), "restore backup apply")
        self.assertEqual(decide("themed", self.wanted, {}), "restore backup apply")

    def test_an_unknown_deploy_is_an_error(self):
        with self.assertRaises(ValueError):
            decide("", self.wanted, self.wanted)


class Cli(unittest.TestCase):
    def run_main(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = spicetify.main(list(args))
        self.assertEqual(code, 0)
        return out.getvalue()

    def stamps(self, wanted, applied):
        work = Path(tempfile.mkdtemp(prefix="ichor-test-"))
        (work / "wanted").write_text("".join(f"{key} {value}\n" for key, value in wanted.items()))
        if applied is not None:
            (work / "applied").write_text(applied if isinstance(applied, str) else "".join(f"{k} {v}\n" for k, v in applied.items()))
        return str(work / "wanted"), str(work / "applied")

    def test_cli_decide_reads_two_stamp_files(self):
        wanted = {"tool": "t", "theme": "h"}
        cases = (("stock", wanted, "backup apply"),
                 ("themed", dict(wanted), "none"),
                 ("themed", {**wanted, "theme": "x"}, "apply"),
                 ("themed", {**wanted, "tool": "x"}, "restore backup apply"),
                 ("themed", None, "restore backup apply"),
                 ("themed", "", "restore backup apply"),
                 ("themed", "garbage\n", "restore backup apply"))
        for deploy, applied, expected in cases:
            with self.subTest(deploy=deploy, applied=applied):
                files = self.stamps(wanted, applied)
                self.assertEqual(self.run_main("--decide", deploy, *files), expected + "\n")

    def test_cli_stamp_prints_the_lines_decide_reads_back(self):
        printed = self.run_main("--stamp", "c", "s", "m")
        files = self.stamps(dict(line.split() for line in printed.splitlines()), printed)
        self.assertEqual(self.run_main("--decide", "themed", *files), "none\n")

    def test_cli_prints_the_generated_text(self):
        self.assertEqual(self.run_main("--color-ini"), color_ini())
        self.assertEqual(self.run_main("--user-css"), user_css())
        self.assertEqual(self.run_main("--hooks").split(), hooks())
        self.assertEqual(self.run_main("--config", "/a", "/b"), "spotify_path\t/a\nprefs_path\t/b\n"
                         "current_theme\tIchor\ncolor_scheme\tIchor\ncheck_spicetify_update\t0\n")

    def test_cli_rejects_a_wanted_file_without_the_two_stamps(self):
        files = self.stamps({"tool": "t"}, None)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            spicetify.main(["--decide", "themed", *files])


if __name__ == "__main__":
    unittest.main()
