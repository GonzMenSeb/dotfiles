import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from generate import ghostty
from generate.chart import load_surface
from tests.unit.helpers import REPO

THEME_KEYS = {"palette", "background", "foreground", "cursor-color", "cursor-text", "selection-background", "selection-foreground"}
SETTING_NAMES = {
    "font-family": "font-family", "font-size": "font-size", "adjust-cell-height": "adjust-cell-height",
    "background-opacity": "background-opacity", "background-blur": "background-blur", "window-padding-x": "window-padding-x",
    "window-padding-y": "window-padding-y", "window-padding-balance": "window-padding-balance", "cursor-style": "cursor-style",
    "cursor-style-blink": "cursor-style-blink", "window-decoration": "window-decoration", "gtk-toolbar-style": "gtk-toolbar-style",
    "window-show-tab-bar": "window-show-tab-bar", "gtk-wide-tabs": "gtk-wide-tabs",
    "window-titlebar-background": "window-titlebar-background.crypt", "gtk-custom-css": "gtk-custom-css",
    "unfocused-split-opacity": "unfocused-split-opacity", "split-divider-color": "split-divider-color.seam",
    "quick-terminal-position": "quick-terminal-position", "quick-terminal-size": "quick-terminal-size",
}
CHART_KEYS = set(SETTING_NAMES) | {"theme", "bold-color", "shell-integration-features", "window-theme", "keybind"}


def text(value):
    return {True: "true", False: "false"}.get(value, str(value))


def parse(text):
    return [tuple(part.strip() for part in line.split("=", 1)) for line in text.splitlines() if line.strip()]


def values(key):
    return [value for name, value in parse(ghostty.config()) if name == key]


class Config(unittest.TestCase):
    def test_every_chart_row_is_present(self):
        chrome = load_surface("gh-chrome")
        for key, name in SETTING_NAMES.items():
            expected = text(chrome[f"gh-chrome.setting.{name}"]) + ("%" if key == "quick-terminal-size" else "")
            self.assertEqual(values(key)[-1], expected, key)
        self.assertEqual(values("theme"), [chrome["gh-chrome.setting.theme"]])

    def test_bold_is_bright_uses_the_canonical_key_with_the_htop_bold_colour(self):
        self.assertEqual(values("bold-color"), [load_surface("htop")["htop.term.fg.bold"]])
        self.assertEqual(values("bold-is-bright"), [])

    def test_platform_lines(self):
        self.assertEqual(values("window-theme"), ["ghostty"])
        self.assertEqual(values("keybind"), ["ctrl+shift+a=toggle_tab_overview"])
        self.assertNotIn("global:", ghostty.config())

    def test_title_feature_is_off_and_the_rest_kept(self):
        self.assertEqual(values("shell-integration-features"), ["no-cursor,sudo,no-title,ssh-terminfo"])

    def test_only_known_keys(self):
        lines = parse(ghostty.config())
        self.assertEqual({name for name, _ in lines}, CHART_KEYS | THEME_KEYS | {"config-file"})
        self.assertEqual(lines[-1], ("config-file", "?../local.ghostty"))
        self.assertEqual([name for name, _ in lines].count("config-file"), 1)

    def test_font_family_resets_then_sets(self):
        self.assertEqual(values("font-family"), ['""', load_surface("gh-chrome")["gh-chrome.setting.font-family"]])

    def test_colour_lines_repeat_the_theme(self):
        config_lines = ghostty.config().splitlines()
        indexes = [config_lines.index(line) for line in ghostty.theme().splitlines()]
        self.assertGreater(min(indexes), config_lines.index("theme = Ichor"))
        self.assertLess(max(indexes), config_lines.index('font-family = ""'))

    def test_theme_palette_and_colours(self):
        tokens = json.loads((REPO / "spec" / "tokens.json").read_text())
        lines = parse(ghostty.theme())
        palette = [value for name, value in lines if name == "palette"]
        self.assertEqual(palette, [f"{n}={colour}" for n, colour in enumerate(tokens["ansi"])])
        colours = dict(line for line in lines if line[0] != "palette")
        palette_tokens = tokens["palette"]
        self.assertEqual(colours, {
            "background": palette_tokens["void"], "foreground": palette_tokens["bone"], "cursor-color": palette_tokens["art"],
            "cursor-text": palette_tokens["void"], "selection-background": palette_tokens["clot"],
            "selection-foreground": palette_tokens["ivory"],
        })

    def test_include_line_points_at_the_generated_config(self):
        self.assertEqual(ghostty.INCLUDE_LINE, "config-file = ?ichor/config.ghostty")


class Platform(unittest.TestCase):
    def test_desktop_entry_binds_f12_without_showing_in_menus(self):
        entry = dict(parse(ghostty.desktop_entry()[ghostty.desktop_entry().index("\n") + 1:]))
        self.assertEqual(entry["X-KDE-Shortcuts"], load_surface("gh-splits")["gh-splits.shortcut.quick-terminal"])
        self.assertEqual(entry["NoDisplay"], "true")
        self.assertEqual(entry["Exec"], "ghostty +toggle-quick-terminal")
        self.assertTrue(ghostty.desktop_entry().startswith("[Desktop Entry]\n"))

    def test_settings(self):
        self.assertEqual([(s.file, s.group, s.key, s.value) for s in ghostty.settings()], [
            ("kwinrc", "Plugins", "slidingpopupsEnabled", "true"),
            ("kdeglobals", "General", "TerminalApplication", "ghostty --gtk-single-instance=true"),
            ("kdeglobals", "General", "TerminalService", "com.mitchellh.ghostty.desktop"),
            ("kglobalshortcutsrc", "services/org.kde.konsole.desktop", "_launch", "none"),
        ])

    def test_ghostty_launch_shortcut_is_left_to_its_desktop_file_default(self):
        self.assertNotIn(ghostty.TERMINAL_SERVICE, "".join(s.group for s in ghostty.settings()))

    def test_terminal_shortcut_is_ctrl_alt_t_as_a_qt_key_code(self):
        self.assertEqual(ghostty.terminal_code(), 0x04000000 | 0x08000000 | 0x54)
        self.assertEqual(ghostty.terminal_keys(), "1 4 201326676 0 0 0")

    def test_cli_prints_the_terminal_key(self):
        for flag, expected in (("--terminal-code", "201326676"), ("--terminal-keys", "1 4 201326676 0 0 0")):
            result = subprocess.run([sys.executable, "-m", "generate.ghostty", flag], cwd=REPO, check=True, capture_output=True, text=True)
            self.assertEqual(result.stdout, expected + "\n")

    def test_trigger_spelling(self):
        self.assertEqual(ghostty.keybind_trigger("Ctrl+Shift+A"), "ctrl+shift+a")

    def test_cli_writes_the_tree(self):
        with tempfile.TemporaryDirectory() as target:
            subprocess.run([sys.executable, "-m", "generate.ghostty", "--write", target], cwd=REPO, check=True)
            root = Path(target)
            self.assertEqual((root / "ichor/config.ghostty").read_text(), ghostty.config())
            self.assertEqual((root / "ichor/ichor.css").read_text(), ghostty.css())
            self.assertEqual((root / "themes/Ichor").read_text(), ghostty.theme())
            self.assertEqual((root / "applications/ichor-quick-terminal.desktop").read_text(), ghostty.desktop_entry())
            self.assertEqual((root / "settings.tsv").read_text(), "".join(f"{s.file}\t{s.group}\t{s.key}\t{s.value}\n" for s in ghostty.settings()))


class Source(unittest.TestCase):
    def test_no_literal_colour_in_the_generator(self):
        self.assertIsNone(re.search(r"#[0-9a-fA-F]{6}", (REPO / "generate" / "ghostty.py").read_text()))


if __name__ == "__main__":
    unittest.main()
