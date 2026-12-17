import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

from generate import fastfetch, png
from generate.chart import load_surface
from generate.shellchart import FIXTURE, NERD
from tests.unit.helpers import REPO

FETCH = load_surface("fffetch")
DATA = json.loads(FIXTURE.read_text())
PALETTE = json.loads((REPO / "spec" / "tokens.json").read_text())["palette"]
LAYOUTS = fastfetch.layouts()
ESC = "\u001b"
COLOUR_CODE = re.compile(r"\{##[0-9a-f]{6}\}")
ANSI = re.compile(r"\x1b\[[0-9;]*m")
FRAME_CHARS = "│╭╮╰╯├┤"


def modules(layout):
    return LAYOUTS[layout]["modules"]


def panel_rows(layout):
    return [m for m in modules(layout) if m["type"] not in ("title", "break", "custom")]


def rules(layout):
    return [m for m in modules(layout) if m["type"] == "custom" and m["format"].startswith("{##")]


def border(layout, indent):
    return f"{ESC}[{FETCH[indent] + FETCH['fffetch.panel.width']}G{{##{PALETTE['seam'][1:]}}}│"


def row_text(cells):
    return "".join(cell[0] for cell in cells)


class Layouts(unittest.TestCase):
    def test_full_layout_geometry(self):
        config = LAYOUTS["config"]
        self.assertEqual(config["logo"]["type"], "kitty-direct")
        self.assertEqual(config["logo"]["padding"], {"top": 5, "left": 2, "right": 4})
        self.assertEqual((config["logo"]["width"], config["logo"]["height"]), (FETCH["fffetch.mark.box.cols"], FETCH["fffetch.mark.box.rows"]))
        self.assertEqual(config["display"]["key"]["width"], 17)
        wanted = border("config", "fffetch.newtab.panel.indent")
        self.assertTrue(wanted.startswith(f"{ESC}[96G"))
        self.assertEqual(len(panel_rows("config")), 15)
        for row in panel_rows("config"):
            self.assertTrue(row["format"].endswith(wanted), row)

    def test_text_layout_is_the_same_panel_four_columns_left(self):
        text, config = LAYOUTS["text"], LAYOUTS["config"]
        self.assertEqual(text["logo"]["type"], "file-raw")
        self.assertEqual(text["logo"]["padding"], {"top": 6, "left": 2, "right": 4})
        wanted = border("text", "fffetch.text.panel.indent")
        self.assertTrue(wanted.startswith(f"{ESC}[92G"))
        for row in panel_rows("text"):
            self.assertTrue(row["format"].endswith(wanted), row)
        kinds = [m["type"] for m in modules("text")]
        self.assertIn("terminal", kinds)
        self.assertNotIn("terminalfont", kinds)
        self.assertIn("terminalfont", [m["type"] for m in modules("config")])
        self.assertEqual(len(modules("text")), len(modules("config")))
        self.assertEqual(text["display"], config["display"])

    def test_compact_layout_has_the_nine_chart_rows(self):
        compact = LAYOUTS["compact"]
        self.assertEqual([m["type"] for m in compact["modules"]],
                         ["title", "os", "uptime", "packages", "memory", "disk", "disk", "break", "custom"])
        self.assertEqual(len(DATA["compact"]), FETCH["fffetch.compact.rows"])
        self.assertEqual(compact["logo"]["padding"], {"top": 1, "left": 1, "right": 3})
        self.assertEqual((compact["logo"]["width"], compact["logo"]["height"]), (14, 7))
        self.assertNotIn("key", compact["display"])
        self.assertEqual(compact["display"]["bar"]["width"], FETCH["fffetch.bar.width.compact"])
        self.assertFalse(any(char in json.dumps(compact, ensure_ascii=False) for char in FRAME_CHARS))

    def test_compact_icons_follow_the_chart_rows(self):
        icons = [re.match(r"\{icon:(\w+)\}", row_text(row)).group(1) for row in DATA["compact"][1:7]]
        keys = [m["key"] for m in modules("compact")[1:7]]
        for icon, key in zip(icons, keys):
            self.assertIn(NERD[icon], key)

    def test_groups_follow_the_chart_order(self):
        labels = [match.group(1) for row in DATA["newtab"]["rows"] if (match := re.match(r"[╭├]─ (\w+)", row_text(row)))]
        self.assertEqual(tuple(labels), fastfetch.GROUPS)
        self.assertEqual(len(labels), FETCH["fffetch.panel.groups.count"])

    def test_every_chart_row_has_a_module(self):
        for layout in ("config", "text"):
            keys = [COLOUR_CODE.sub("", m["key"]) for m in panel_rows(layout)]
            for group in DATA["groups"].values():
                for icon, key in group:
                    wanted = fastfetch.display_key() if icon == "display" else key
                    if layout == "text" and icon == "term":
                        wanted = "terminal"
                    self.assertTrue(any(k.endswith(wanted) for k in keys), (layout, wanted))
        displays = [m for m in panel_rows("config") if m["type"] == "display"]
        self.assertEqual(len(displays), 1)

    def test_disks_are_one_module_per_mount(self):
        disks = [m for m in panel_rows("config") if m["type"] == "disk"]
        self.assertEqual([m["folders"] for m in disks], ["/", "/data"])

    def test_rule_rows_are_60_cells(self):
        found = rules("config")
        self.assertEqual(len(found), 5)
        starts = ("╭─ system", "├─ hardware", "├─ desktop", "├─ work", "╰")
        for rule, start in zip(found, starts):
            text = COLOUR_CODE.sub("", rule["format"])
            self.assertEqual(len(text), FETCH["fffetch.panel.width"], text)
            self.assertTrue(text.startswith(start), text)
        self.assertEqual(rules("text"), found)

    def test_threshold_and_colours(self):
        limit = FETCH["fffetch.alert.threshold.memory_or_disk"]
        for layout in LAYOUTS:
            usage = [m for m in modules(layout) if m["type"] in ("memory", "disk")]
            self.assertEqual(len(usage), 3)
            for module in usage:
                self.assertEqual(module["percent"], {"green": limit, "yellow": limit})
            colours = LAYOUTS[layout]["display"]["percent"]["color"]
            self.assertEqual(colours, {"green": PALETTE["fog"], "yellow": PALETTE["art"], "red": PALETTE["art"]})
        percent = LAYOUTS["config"]["display"]["percent"]
        self.assertEqual(percent["type"], ["num", "num-color", "bar", "bar-monochrome"])
        self.assertEqual(percent["width"], 3)

    def test_panel_colours(self):
        display = LAYOUTS["config"]["display"]
        self.assertEqual(display["color"], {"keys": PALETTE["fog"], "title": PALETTE["bone"], "output": PALETTE["bone"], "separator": PALETTE["mute"]})
        self.assertEqual(display["bar"]["color"]["total"], PALETTE["seam"])
        self.assertEqual(display["bar"]["char"], {"elapsed": "━", "total": "─"})
        self.assertEqual(display["bar"]["width"], FETCH["fffetch.bar.width.full"])
        self.assertFalse(display["brightColor"])
        self.assertEqual(display["separator"], "")

    def test_icons_are_the_nerd_table(self):
        keys = {m["type"]: m["key"] for m in panel_rows("config")}
        self.assertIn("", keys["os"])
        self.assertIn("\U000f0150", keys["uptime"])
        self.assertIn(NERD["disk"], keys["disk"])

    def test_long_names_are_capped(self):
        formats = {m["type"]: m["format"] for m in panel_rows("config")}
        self.assertIn("{name:-17}", formats["cpu"])
        self.assertIn("{vendor} {name:-26}", formats["gpu"])

    def test_palette_row(self):
        row = modules("config")[-1]["format"]
        self.assertTrue(row.startswith(" " * FETCH["fffetch.panel.palette.indent"] + ESC))
        swatches = re.findall(r"\x1b\[38;5;(\d+);48;5;(\d+)m▀▀▀\x1b\[0m ", row)
        self.assertEqual(swatches, [(str(i), str(i + 8)) for i in range(8)])
        self.assertTrue(row.endswith(" "))

    def test_title_is_bold_names_around_a_fog_at(self):
        title = modules("config")[0]["format"]
        self.assertEqual(title, "   {#bold_" + PALETTE["bone"] + "}{user-name}{#}{##" + PALETTE["fog"][1:] + "}@{#bold_" + PALETTE["bone"] + "}{host-name}{#}")

    def test_no_literal_colour_in_the_generators(self):
        for name in ("fastfetch.py", "fetchmark.py"):
            text = (REPO / "generate" / name).read_text()
            self.assertIsNone(re.search(r"#[0-9a-fA-F]{6}\b", text), name)
            self.assertNotRegex(text, r"\[38;2;\d")


class Commands(unittest.TestCase):
    def run_command(self, label, tools):
        text = fastfetch.extras(label)["text"]
        with tempfile.TemporaryDirectory() as directory:
            for name, body in tools.items():
                tool = Path(directory, name)
                tool.write_text("#!/bin/sh\n" + body + "\n")
                tool.chmod(0o755)
            return subprocess.run(["sh", "-c", text], env={"PATH": f"{directory}:/usr/bin:/bin"}, capture_output=True, text=True, timeout=20)

    def test_absent_tools_print_nothing(self):
        for label, tool in (("podman", "podman"), ("tailnet", "tailscale")):
            text = fastfetch.extras(label)["text"]
            self.assertTrue(text.startswith(f"command -v {tool} >/dev/null || exit 0"), text)
            with tempfile.TemporaryDirectory() as empty:
                run = subprocess.run(["/bin/sh", "-c", text], env={"PATH": empty}, capture_output=True, text=True, timeout=20)
            self.assertEqual((run.returncode, run.stdout), (0, ""), label)

    def test_podman_counts_running_and_images(self):
        run = self.run_command("podman", {"podman": 'case "$1" in ps) printf "a\\nb\\n";; images) printf "x\\ny\\nz\\n";; esac'})
        self.assertEqual(ANSI.sub("", run.stdout), "2 running · 3 images")
        self.assertIn(fastfetch.truecolor(FETCH["fffetch.panel.row.value.color"], ESC) + "2", run.stdout)

    def test_tailnet_up_prints_the_address(self):
        run = self.run_command("tailnet", {"tailscale": "echo 100.84.12.7"})
        self.assertEqual(ANSI.sub("", run.stdout), "100.84.12.7 · up")

    def test_tailnet_down_is_arterial(self):
        run = self.run_command("tailnet", {"tailscale": "exit 1"})
        self.assertEqual(ANSI.sub("", run.stdout), FETCH["fffetch.tailnet.down.text"])
        self.assertIn(fastfetch.truecolor(FETCH["fffetch.tailnet.down.color"], ESC), run.stdout)


class Braille(unittest.TestCase):
    @staticmethod
    def drawn(grid):
        arterial = fastfetch.truecolor(FETCH["fffetch.braille.color.3"], ESC)
        lines, found = fastfetch.braille(grid).splitlines(), set()
        cells = []
        for number, line in enumerate(lines):
            colour, column, visible = None, 0, ""
            for token in re.findall(r"\x1b\[[0-9;]*m|.", line):
                if token.startswith(ESC):
                    colour = token
                    continue
                visible += token
                if token != " " and colour == arterial:
                    found.add((number, column))
                column += 1
            cells.append(visible)
        return cells, found

    def test_braille_rows_match_the_chart_grid(self):
        grid = DATA["marks"]["braille"]["cells"]
        cells, found = self.drawn(grid)
        self.assertEqual(len(cells), FETCH["fffetch.braille.rows"])
        self.assertEqual({len(line) for line in cells}, {FETCH["fffetch.braille.cols"]})
        self.assertEqual(found, {(r, c) for r, row in enumerate(grid) for c, (bits, colour) in enumerate(row) if colour == 3 and bits})
        for line, row in zip(cells, grid):
            self.assertEqual(line, "".join(chr(0x2800 + bits) if bits else " " for bits, _ in row))

    def test_small_braille(self):
        cells, _ = self.drawn(DATA["marks"]["braille_small"]["cells"])
        self.assertEqual((len(cells), {len(line) for line in cells}), (7, {14}))

    def test_colour_changes_only_when_needed(self):
        lines = fastfetch.braille([[[1, 2], [1, 2], [0, 0], [1, 2], [1, 3]]]).splitlines()
        self.assertEqual(len(re.findall(r"\x1b\[38;2", lines[0])), 2)
        self.assertTrue(lines[0].endswith(f"{ESC}[0m"))


class Written(unittest.TestCase):
    def test_write_produces_every_file(self):
        with tempfile.TemporaryDirectory() as directory:
            fastfetch.write(Path(directory))
            files = {path.name for path in Path(directory).iterdir()}
            self.assertEqual(files, {"config.jsonc", "compact.jsonc", "text.jsonc", "ichor-mark.braille", "ichor-mark-small.braille",
                                     "ichor-mark.png", "ichor-mark-small.png"})
            for name in ("config", "compact", "text"):
                json.loads(Path(directory, f"{name}.jsonc").read_text())
            self.assertEqual(png.decode(Path(directory, "ichor-mark.png").read_bytes())[:2], (480, 600))
            self.assertEqual(png.decode(Path(directory, "ichor-mark-small.png").read_bytes())[:2], (224, 280))


if __name__ == "__main__":
    unittest.main()
