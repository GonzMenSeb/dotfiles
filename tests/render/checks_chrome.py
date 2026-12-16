import re
import shutil
import tempfile
from pathlib import Path

from generate.chart import load_surface
from tests.render import scenes
from tests.render.scenes import PALETTE as P

MODES = {"i": "insert", "v": "visual", "V": "visual-line", "R": "replace"}
CAPS = ("", "")


def hairline():
    return re.search(r"#[0-9a-fA-F]{6}", load_surface("nv")["nv.bufferline.buffer.separator"]).group().lower()


class ChromeChecks:
    def hero(self, *steps):
        return self.grid(scenes.extended(scenes.hero_scene(self.project), *steps))

    def left(self):
        nv = load_surface("nv")
        return nv["nv.tree.width"] + nv["nv.tree.separator.width"]

    def rows_of(self, grid, number):
        return scenes.line_row(grid, number, self.left())

    def significant_runs(self, grid, row):
        return [(run.text.strip(), run.fg, run.bg, run.bold) for run in grid.runs(row) if run.text.strip()]

    def test_the_screen_has_no_command_line_row(self):
        nv = load_surface("nv")
        grid = self.hero()
        self.assertEqual(grid.rows, nv["nv.screen.rows"])
        self.assertEqual({run.bg for run in grid.runs(0)}, {P["crypt"]})
        block = self.significant_runs(grid, grid.rows - 1)[1]
        self.assertEqual(block[:3], ("NORMAL", nv["nv.statusline.mode.normal.foreground"], nv["nv.statusline.mode.normal.background"]))
        self.assertEqual(grid.cell(0, 0).ch, " ")
        self.assertEqual(scenes.line_row(grid, scenes.chart()["hero_state"]["first"], self.left()), 1)

    def test_statusline_runs_match_the_chart(self):
        nv, data = load_surface("nv"), scenes.chart()
        line = data["hero_state"]["cursor"][0]
        percent = f"{line * 100 // len(data['go'])}%"
        grid = self.hero()
        expected = [
            (CAPS[0], P["smoke"], P["crypt"], False),
            ("NORMAL", nv["nv.statusline.mode.normal.foreground"], nv["nv.statusline.mode.normal.background"], True),
            (CAPS[1], P["smoke"], P["ash"], False),
            (" main", nv["nv.statusline.branch.color"], nv["nv.statusline.branch.background"], False),
            (CAPS[1], P["ash"], P["crypt"], False),
            (scenes.FILE, nv["nv.statusline.color"], nv["nv.statusline.background"], False),
            (nv["nv.statusline.modified.glyph"], nv["nv.statusline.modified.color"], P["crypt"], False),
            (f'{nv["nv.diagnostic.error.sign.glyph"]} 1', nv["nv.diagnostic.error.color"], P["crypt"], False),
            (f'{nv["nv.diagnostic.warning.sign.glyph"]} 1', nv["nv.diagnostic.warning.color"], P["crypt"], False),
            (f'go{" " * nv["nv.statusline.right.item-gap"]}{nv["nv.statusline.right.encoding"]}', nv["nv.statusline.color"],
             P["crypt"], False),
            (CAPS[0], P["ash"], P["crypt"], False),
            (percent, nv["nv.statusline.branch.color"], nv["nv.statusline.branch.background"], False),
            (CAPS[0], P["smoke"], P["ash"], False),
            (nv["nv.cursor.hero.statusline.position"], nv["nv.statusline.mode.normal.foreground"],
             nv["nv.statusline.mode.normal.background"], True),
            (CAPS[1], P["smoke"], P["crypt"], False),
        ]
        self.assertEqual(self.significant_runs(grid, grid.rows - 1), expected)
        self.assertEqual(sum(grid.text(grid.rows - 1).count(cap) for cap in CAPS), 6)

    def test_mode_blocks_follow_nv_syntax(self):
        spec = load_surface("nv-syntax")
        for key, mode in MODES.items():
            grid = self.hero({"keys": key})
            label, fg, bg, _ = self.significant_runs(grid, grid.rows - 1)[1]
            self.assertEqual((label, fg, bg), tuple(spec[f"nv-syntax.mode.{mode}.{part}"] for part in ("label", "foreground", "background")),
                             mode)

    def test_command_mode_block_follows_nv_syntax(self):
        spec = load_surface("nv-syntax")
        block = ("(function() local a = require('lualine.themes.ichor').command.a; "
                 "return require('lualine.utils.mode').get_mode() .. ' ' .. a.fg .. ' ' .. a.bg end)()")
        grid = self.hero({"keys": ":"}, {"lua": f"vim.g.block = {block}"}, {"keys": "<Esc>"}, scenes.report_step({"block": "vim.g.block"}))
        wanted = " ".join(spec[f"nv-syntax.mode.command.{part}"] for part in ("label", "foreground", "background"))
        self.assertEqual(scenes.read_report(grid, self.left())["block"], wanted)

    def test_inactive_statusline_colours(self):
        spec = load_surface("nv-syntax")
        expressions = {section: "(function() local s = require('lualine.themes.ichor').inactive." + section +
                       "; return s.fg .. ' ' .. s.bg end)()" for section in "abc"}
        found = scenes.read_report(self.hero(scenes.report_step(expressions)), self.left())
        want = f'{spec["nv-syntax.mode.inactive.segment.foreground"]} {spec["nv-syntax.mode.inactive.segment.background"]}'
        self.assertEqual(found, {"a": want, "b": want, "c": want})

    def test_bufferline_row(self):
        nv = load_surface("nv")
        grid = self.hero()
        width = nv["nv.bufferline.offset.width"]
        label = nv["nv.bufferline.offset.label"]
        self.assertEqual(grid.text(0)[:width].strip(), label)
        self.assertEqual(grid.text(0)[:width].index(label), (width - len(label)) // 2)
        self.assertEqual({grid.cell(0, column).fg for column in range(width) if grid.cell(0, column).ch != " "},
                         {nv["nv.bufferline.offset.color"]})
        self.assertEqual({run.bg for run in grid.runs(0)}, {P["crypt"]})
        text = grid.text(0)
        active = grid.cell(0, text.index("health.go"))
        self.assertEqual((active.fg, active.underline, active.sp), (nv["nv.bufferline.buffer.active.color"], True,
                                                                    nv["nv.bufferline.buffer.active.underline.color"]))
        for name in ("pool.go", "main.tf", "README.md"):
            self.assertEqual(grid.cell(0, text.index(name)).fg, nv["nv.bufferline.color"], name)
        self.assertEqual(text.count(nv["nv.bufferline.buffer.modified.glyph"]), 1)
        self.assertEqual(text.count(nv["nv.bufferline.buffer.close.glyph"]), 3)
        separators = {grid.cell(0, column).fg for column in range(grid.cols) if grid.cell(0, column).ch in "▏▕"}
        self.assertEqual(separators, {hairline()})

    def tree_row(self, grid, name):
        width = load_surface("nv")["nv.tree.width"]
        for row in range(1, grid.rows - 1):
            if re.search(rf"(?<![\w.]){re.escape(name)}(?![\w.])", grid.text(row)[:width]):
                return row
        raise LookupError(name)

    def tree_cell(self, grid, name):
        return grid.cell(self.tree_row(grid, name), grid.text(self.tree_row(grid, name)).index(name))

    def test_tree_rows(self):
        nv, data = load_surface("nv"), scenes.chart()
        grid = self.hero()
        width = nv["nv.tree.width"]
        self.assertEqual({grid.cell(row, width).ch for row in range(1, grid.rows - 1)}, {"│"})
        self.assertEqual({grid.cell(row, width).fg for row in range(1, grid.rows - 1)}, {nv["nv.tree.separator.line.color"]})
        root = self.tree_cell(grid, data["tree"][0]["n"])
        self.assertEqual((root.fg, root.bold), (nv["nv.tree.root.color"], True))
        current = self.tree_cell(grid, "health.go")
        self.assertEqual((current.fg, current.bold, current.bg), (nv["nv.tree.current.color"], True, nv["nv.tree.current.background"]))
        for entry in scenes.tree_entries():
            if not entry.is_dir and entry.path.name != "health.go":
                cell = self.tree_cell(grid, entry.path.name)
                self.assertEqual((cell.fg, cell.bold), (nv["nv.tree.file.color"], False), entry.path.name)
            if entry.is_dir:
                self.assertEqual(self.tree_cell(grid, entry.path.name).fg, nv["nv.tree.folder.color"], entry.path.name)
            if entry.git:
                row = self.tree_row(grid, entry.path.name)
                letter = grid.cell(row, width - 1 - nv["nv.tree.git.letter.padding-right"])
                colour = nv["nv.tree.git.modified.color" if entry.git == "M" else "nv.tree.git.untracked.color"]
                self.assertEqual((letter.ch, letter.fg), (entry.git, colour), entry.path.name)
        markers = {grid.cell(row, column).fg for row in range(1, grid.rows - 1) for column in range(width)
                   if grid.cell(row, column).ch in "│└├"}
        self.assertEqual(markers, {nv["nv.tree.indent.color"]})

    def test_signs_follow_the_chart(self):
        nv, git = load_surface("nv"), scenes.chart()["hero_state"]["git"]
        grid = self.hero()
        glyph = {"a": "┃", "c": "┃", "d": "▁"}
        colour = {"a": nv["nv.editor.git.added.color"], "c": nv["nv.editor.git.changed.color"], "d": nv["nv.editor.git.removed.color"]}
        diagnostics = set(scenes.chart()["hero_state"]["diagnostics"])
        for number, mark in git.items():
            sign = grid.cell(self.rows_of(grid, int(number)), self.left())
            if number in diagnostics:
                self.assertEqual(sign.ch, {"w": "▲", "e": "✕"}[scenes.chart()["hero_state"]["diagnostics"][number]["sev"]])
            else:
                self.assertEqual((sign.ch, sign.fg), (glyph[mark], colour[mark]), number)
        self.assertEqual(grid.cell(self.rows_of(grid, 38), self.left()).fg, nv["nv.diagnostic.error.sign.color"])

    def guide_levels(self):
        lines = scenes.chart()["go"]
        levels = [None if not line.strip() else len(line) - len(line.lstrip("\t")) for line in lines]
        for index, level in enumerate(levels):
            if level is None:
                above = next((levels[j] for j in range(index - 1, -1, -1) if levels[j] is not None), 0)
                below = next((levels[j] for j in range(index + 1, len(levels)) if levels[j] is not None), 0)
                levels[index] = min(above, below)
        return levels

    def test_indent_guides(self):
        nv, state, lines = load_surface("nv"), scenes.chart()["hero_state"], scenes.chart()["go"]
        grid = self.hero()
        step = nv["nv.editor.indent-guide.step.go"]
        first, last, scope_level = state["scope"]
        levels = self.guide_levels()
        for number in range(state["first"], state["first"] + state["rows"]):
            expanded = scenes.expand(lines[number - 1])
            lead = len(expanded) - len(expanded.lstrip())
            for level in range(levels[number - 1]):
                if lines[number - 1].strip() and level * step >= lead:
                    continue
                cell = grid.cell(self.rows_of(grid, number), self.left() + scenes.gutter() + level * step)
                scoped = first <= number <= last and level == scope_level
                colour = nv["nv.editor.indent-guide.scope.color" if scoped else "nv.editor.indent-guide.color"]
                self.assertEqual((cell.ch, cell.fg), ("▏", colour), f"line {number} guide {level}")

    def lsp_report(self, executables):
        with tempfile.TemporaryDirectory(prefix="ichor-path-") as directory:
            (Path(directory) / "git").symlink_to(shutil.which("git"))
            for name in executables:
                (Path(directory) / name).write_text("#!/bin/sh\n")
                (Path(directory) / name).chmod(0o755)
            probe = scenes.report_step({"gopls": "vim.lsp.is_enabled('gopls')", "golangci": "vim.lsp.is_enabled('golangci_lint_ls')",
                                        "messages": scenes.MESSAGES})
            return scenes.read_report(self.grid({"rows": 12, "cols": 100, "setup": [probe]}, env={"PATH": directory}))

    def test_lsp_servers_enable_only_when_present(self):
        self.assertEqual(self.lsp_report([]), {"gopls": "false", "golangci": "false", "messages": ""})
        self.assertEqual(self.lsp_report(["gopls"]), {"gopls": "true", "golangci": "false", "messages": ""})
