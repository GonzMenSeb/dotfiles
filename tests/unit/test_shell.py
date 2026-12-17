import re
import tomllib
import unicodedata
import unittest
from pathlib import Path
import tempfile

from generate import shell
from generate.chart import load_surface
from tests.unit.helpers import REPO

FFTERM = load_surface("ffterm")
GHOSTTY = load_surface("ghostty")
CONFIG = tomllib.loads(shell.starship_toml())


class Starship(unittest.TestCase):
    def test_starship_palette_is_the_chart_tokens(self):
        wanted = {name: FFTERM[f"ffterm.palette.{name}"] for name in ("bone", "fog", "mute", "ash", "art")}
        self.assertEqual(CONFIG["palettes"]["ichor"], wanted)
        self.assertEqual(CONFIG["palette"], "ichor")

    def test_one_dirty_mark_for_any_state(self):
        glyph = GHOSTTY["ghostty.prompt.dirty.glyph"]
        text = CONFIG["git_status"]["format"]
        self.assertEqual(text.count(glyph), 1)
        self.assertTrue(text.startswith(f"([{glyph}](art)"), text)
        self.assertLess(text.index(glyph), text.index(" )"))
        for state in ("conflicted", "deleted", "renamed", "modified", "typechanged", "staged", "untracked"):
            self.assertEqual(CONFIG["git_status"][state], "​", state)
            self.assertIn(f"${state}", text)

    def test_glyphs_come_from_the_spec(self):
        self.assertEqual(CONFIG["status"]["symbol"], "✕")
        self.assertTrue(CONFIG["status"]["format"].startswith("[$symbol $status]"))
        for name in ("success_symbol", "error_symbol"):
            self.assertIn("❯", CONFIG["character"][name])
            self.assertIn("(fog)", CONFIG["character"][name])
        self.assertEqual(CONFIG["cmd_duration"]["min_time"], 2000)

    def test_chips(self):
        kubernetes, terraform = CONFIG["kubernetes"], CONFIG["terraform"]
        self.assertEqual(kubernetes["detect_extensions"], ["yaml", "yml"])
        [production] = CONFIG["kubernetes"]["contexts"]
        for context, shown in (("prod-co", True), ("production", True), ("eu-prod", True), ("product-x", False), ("staging", False)):
            self.assertEqual(bool(re.fullmatch(production["context_pattern"], context)), shown, context)
        self.assertEqual(production["style"], "fg:bright-red bg:ash")
        self.assertEqual(terraform["detect_folders"], [".terraform"])
        for chip in (kubernetes, terraform):
            self.assertTrue(chip["format"].startswith(" "))
            self.assertIn("", chip["format"])
            self.assertIn("", chip["format"])
        self.assertEqual(kubernetes["symbol"], "\U000f10fe ")
        self.assertEqual(terraform["symbol"], " ")
        self.assertEqual(CONFIG["git_branch"]["symbol"], " ")

    def test_directory_rule(self):
        directory = CONFIG["directory"]
        self.assertEqual((directory["truncation_length"], directory["fish_style_pwd_dir_length"]), (2, 1))
        self.assertIs(directory["truncate_to_repo"], False)
        self.assertEqual(directory["read_only"], "")

    def test_one_line_prompt_with_the_right_chips(self):
        self.assertIs(CONFIG["add_newline"], False)
        self.assertEqual(CONFIG["format"], "$directory$git_branch$git_status$status$character")
        self.assertEqual(CONFIG["right_format"], "$cmd_duration$kubernetes$terraform")

    def test_private_use_and_zero_width_glyphs_are_written_as_escapes(self):
        for char in shell.starship_toml():
            self.assertNotIn(unicodedata.category(char), ("Co", "Cf"), hex(ord(char)))

    def test_generator_holds_no_literal_colour(self):
        self.assertIsNone(re.search(r"#[0-9a-fA-F]{6}", (REPO / "generate" / "shell.py").read_text()))


class Zsh(unittest.TestCase):
    text = shell.ichor_zsh()

    def test_ichor_zsh_order(self):
        order = [self.text.index(part) for part in ("compinit", "STARSHIP_CONFIG", "_ichor_fastfetch", "starship init zsh")]
        self.assertEqual(order, sorted(order))
        self.assertTrue(self.text.startswith("if [[ -n $ICHOR_ZSH_LOADED ]]"))

    def test_the_loaded_flag_is_never_exported(self):
        self.assertNotIn("export ICHOR_ZSH_LOADED", self.text)
        self.assertNotIn("typeset -x", self.text)

    def test_ichor_zsh_colours(self):
        self.assertIn("GREP_COLORS=mt=93", self.text)
        self.assertIn('LS_COLORS="${LS_COLORS:+$LS_COLORS:}di=34:ln=36:ex=92:so=95:', self.text)
        self.assertIn("*.png=95", self.text)
        for key, value in shell.git_colours():
            self.assertIn(f"{key}={value}", self.text)

    def test_git_colours_are_the_charts_slots(self):
        self.assertEqual(shell.git_colours(), [
            ("color.status.changed", "yellow"),
            ("color.status.untracked", "brightblack"),
            ("color.decorate.HEAD", "brightcyan"),
            ("color.decorate.branch", "brightgreen"),
            ("color.decorate.remoteBranch", "brightred"),
        ])

    def test_titles_have_no_suffix(self):
        self.assertEqual(shell.TITLE_SUFFIX, "")

    def test_zshrc_sources_ichor_then_old_then_local(self):
        text = shell.zshrc()
        order = [text.index(part) for part in ("ichor/shell/ichor.zsh", ".zshrc.pre-ichor", ".zshrc.local")]
        self.assertEqual(order, sorted(order))
        self.assertIn("if [[ -r $ichor_rc ]]; then source $ichor_rc; fi", text)

    def test_ripgreprc_is_the_grep_slot_without_bold(self):
        self.assertEqual(shell.ripgreprc(), "--colors=match:fg:11\n--colors=match:style:nobold\n")

    def test_write_puts_the_three_files_in_the_directory(self):
        with tempfile.TemporaryDirectory() as work:
            shell.write(Path(work) / "shell")
            names = sorted(path.name for path in (Path(work) / "shell").iterdir())
            self.assertEqual(names, ["ichor.zsh", "ripgreprc", "starship.toml"])
            self.assertEqual((Path(work) / "shell" / "ichor.zsh").read_text(), self.text)


if __name__ == "__main__":
    unittest.main()
