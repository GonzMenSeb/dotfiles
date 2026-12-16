import json
import re
import shutil
import unittest

from generate.chart import load_surface
from generate.shellchart import FIXTURE, NERD, chart_data
from tests.unit.helpers import REPO

TOKENS = json.loads((REPO / "spec" / "tokens.json").read_text())
PALETTE, ANSI = TOKENS["palette"], TOKENS["ansi"]
DATA = json.loads(FIXTURE.read_text())


def text(row):
    return "".join(cell[0] for cell in row)


def chip_body(row):
    start = next(i for i, cell in enumerate(row) if cell[0] == "{cap-left}")
    return row[start + 1:next(i for i, cell in enumerate(row) if cell[0] == "{cap-right}")]


class ChartRows(unittest.TestCase):
    def test_anatomy_first_prompt_reads_like_the_chart(self):
        first = DATA["anatomy"][0]
        self.assertEqual(first["cols"], 79)
        self.assertEqual(text(first["left"]), "~/w/platform/k8s {icon:branch} main {dot} ⇡1 ❯ ")
        self.assertEqual(text(first["right"]), "14s {cap-left}{icon:helm} staging · proxies{cap-right}")
        self.assertEqual({cell[1] for cell in first["right"][:3]}, {PALETTE["mute"]})
        self.assertEqual({cell[2] for cell in chip_body(first["right"])}, {PALETTE["ash"]})

    def test_production_chip_text_is_ansi_9(self):
        bright_red = load_surface("ffterm")["ffterm.ansi.9.bright-red.hex"]
        body = [cell for cell in chip_body(DATA["anatomy"][2]["right"]) if cell[0] != " "]
        self.assertTrue(body)
        self.assertEqual({cell[1] for cell in body}, {bright_red})

    def test_failure_prompt_has_the_code_in_arterial(self):
        left = DATA["anatomy"][1]["left"]
        start = next(i for i, cell in enumerate(left) if cell[0] == "✕")
        self.assertEqual(text(left[start:start + 3]), "✕ 3")
        self.assertEqual({cell[1] for cell in left[start:start + 3]}, {PALETTE["art"]})

    def test_session_rows_count_and_widths(self):
        session = DATA["session"]
        self.assertEqual(len(session), 11)
        self.assertEqual({row["cols"] for row in session}, {156})
        self.assertEqual(session[0]["cmd"], "cd ~/dotfiles")
        self.assertIn("✕ 3", text(session[-1]["left"]))

    def test_newtab_panel_is_25_rows_and_60_wide(self):
        rows = DATA["newtab"]["rows"]
        self.assertEqual(len(rows), 25)
        width = load_surface("fffetch")["fffetch.panel.width"]
        framed = [row for row in rows if row and row[0][0] in "│╭├╰"]
        self.assertEqual(len(framed), 22)
        for row in framed:
            self.assertEqual(len(row), width, text(row))
            self.assertIn(row[-1][0], "│╮┤╯")
        rules = [text(row) for row in rows if row and row[0][0] in "╭├╰"]
        for rule, prefix in zip(rules, ("╭─ system", "├─ hardware", "├─ desktop", "├─ work", "╰")):
            self.assertTrue(rule.startswith(prefix), rule)

    def test_palette_row_is_eight_half_blocks(self):
        swatches = [cell for cell in DATA["newtab"]["rows"][-1] if cell[0] == "▀"]
        self.assertEqual(len(swatches), 24)
        for i in range(8):
            self.assertEqual({(cell[1], cell[2]) for cell in swatches[3 * i:3 * i + 3]}, {(ANSI[i], ANSI[i + 8])})

    def test_groups_follow_the_chart(self):
        groups = DATA["groups"]
        self.assertEqual(groups["system"], [["fedora", "os"], ["tux", "kernel"], ["clock", "uptime"], ["box", "packages"]])
        self.assertEqual(groups["work"][2], ["vpn", "tailnet"])

    def test_compact_and_text_layouts(self):
        self.assertEqual(len(DATA["compact"]), 9)
        self.assertEqual(len(DATA["text"]), 25)
        self.assertIn("Ghostty 1.4.0", "".join(text(row) for row in DATA["text"]))

    def test_titles_follow_the_tab(self):
        self.assertTrue(DATA["tabs_and_titles"])
        for window in DATA["tabs_and_titles"]:
            self.assertEqual(window["title"], window["tab"] + " — Ghostty")

    def test_every_placeholder_icon_has_a_nerd_glyph(self):
        icons = set(re.findall(r"\{icon:(\w+)\}", json.dumps(DATA, ensure_ascii=False)))
        self.assertTrue(icons)
        self.assertLessEqual(icons, set(NERD))

    @unittest.skipUnless(shutil.which("node"), "node is a generator dependency only")
    def test_committed_fixture_matches_the_chart(self):
        self.assertEqual(chart_data(), DATA)


if __name__ == "__main__":
    unittest.main()
