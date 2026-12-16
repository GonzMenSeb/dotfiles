import re

from generate.chart import load_surface
from tests.render import scenes
from tests.render.scenes import ANSI
from tests.render.scenes import PALETTE as P

CORNERS = "╭╮╰╯"
RESULT = re.compile(r"^\s*>?\s*(\S+?):(\d+):(\d+):(.*?)\s*$")


def locate(grid, predicate):
    return [(row, col) for row in range(grid.rows) for col in range(grid.cols) if predicate(grid.cell(row, col))]


def span(grid, row, start, stop):
    return [grid.cell(row, col) for col in range(start, stop)]


class ReviewChecks:
    def bare_path(self):
        return {}

    def hover(self):
        return self.grid(scenes.hover_scene(self.project))

    def test_hover_float_colours(self):
        nv, grid = load_surface("nv"), self.hover()
        ((top, left),) = locate(grid, lambda cell: cell.ch == "╭" and cell.bg == P["ash"])
        ((_, right),) = locate(grid, lambda cell: cell.ch == "╮" and cell.bg == P["ash"])
        ((bottom, _),) = locate(grid, lambda cell: cell.ch == "╰" and cell.bg == P["ash"])
        for row in range(top, bottom + 1):
            self.assertEqual({cell.bg for cell in span(grid, row, left, right + 1)}, {P["ash"]}, row)
        edges = [grid.cell(row, column) for row in range(top, bottom + 1) for column in (left, right)]
        edges += span(grid, top, left, right + 1) + span(grid, bottom, left, right + 1)
        self.assertEqual({(cell.fg, cell.bg) for cell in edges}, {(P["seam"], P["ash"])})

        def row_of(text):
            return next(row for row in range(top, bottom + 1) if text in grid.text(row))

        signature = row_of("func WithTimeout")
        text = grid.text(signature)
        self.assertEqual(grid.cell(signature, text.index("func")).fg, P["plum"])
        self.assertEqual(grid.cell(signature, text.index("WithTimeout")).fg, P["dusk"])
        self.assertEqual(grid.cell(signature, text.index("Context")).fg, P["ivory"])
        for sentence in ("WithTimeout returns", "Canceling this context", "call cancel as soon"):
            row = row_of(sentence)
            body = [cell for cell in span(grid, row, left + 1, right) if cell.ch != " "]
            self.assertEqual({cell.fg for cell in body}, {P["bone"]}, sentence)
        link = row_of("context.WithTimeout on pkg.go.dev")
        start = grid.text(link).index("context.WithTimeout on pkg.go.dev")
        label = span(grid, link, start, start + len("context.WithTimeout on pkg.go.dev"))
        self.assertEqual({(cell.fg, cell.underline, cell.sp) for cell in label}, {(P["fog"], True, P["mute"])})
        tree = nv["nv.tree.width"] + nv["nv.tree.separator.width"]
        self.assertEqual(top, scenes.line_row(grid, scenes.chart()["hero_state"]["cursor"][0], tree) + 1)

    def diff(self):
        return self.grid(scenes.diff_scene(self.root))

    def diff_geometry(self, grid):
        rows = scenes.chart()["diff_rows"]
        (separator,) = {col for col in range(grid.cols) if all(grid.cell(row, col).ch == "│" for row in range(1, len(rows) + 1))}
        return rows, separator, scenes.gutter()

    def test_diff_washes(self):
        spec, grid = load_surface("nv-review"), self.diff()
        wash = {"add": spec["nv-review.diff.added.background"], "change": spec["nv-review.diff.changed.background"],
                "text": spec["nv-review.diff.changed-text.background"], "delete": spec["nv-review.diff.missing.background"]}
        rows, separator, gutter = self.diff_geometry(grid)
        panes = {"left": (gutter, separator), "right": (separator + 1 + gutter, grid.cols)}
        signs = {"addR": ("┃", spec["nv-review.diff.sign.added.color"]), "chg": ("┃", spec["nv-review.diff.sign.changed.color"])}

        def words(row, side):
            cells = span(grid, row, *panes[side])
            return "".join(cell.ch for cell in cells if cell.bg == wash["text"])

        for index, entry in enumerate(rows):
            kind, _, left_text, _, right_text, left_words, right_words = (*entry, None, None)[:7]
            row = index + 1
            context = f"row {row} {kind}"
            if kind == "fold":
                for side, text in (("left", left_text), ("right", right_text)):
                    start, stop = panes[side]
                    cells = span(grid, row, start, stop)
                    self.assertEqual("".join(cell.ch for cell in cells[:len(text)]), text, context)
                    self.assertEqual({(cell.fg, cell.bg) for cell in cells[:len(text)]}, {(P["mute"], P["crypt"])}, context)
                    self.assertEqual({cell.bg for cell in cells}, {P["crypt"]}, context)
                continue
            if kind == "addR":
                self.assertEqual({(cell.ch, cell.fg, cell.bg) for cell in span(grid, row, *panes["left"])},
                                 {("╱", P["seam"], wash["delete"])}, context)
                self.assertEqual({cell.bg for cell in span(grid, row, *panes["right"])}, {wash["add"]}, context)
            elif kind == "chg":
                for side in panes:
                    self.assertLessEqual({cell.bg for cell in span(grid, row, *panes[side])}, {wash["change"], wash["text"]}, context)
                if left_words and right_words:
                    self.assertEqual((words(row, "left"), words(row, "right")), (left_words, right_words), context)
            else:
                for side in panes:
                    self.assertEqual({cell.bg for cell in span(grid, row, *panes[side])}, {None}, context)
            expected = signs.get(kind, (" ", None))
            sign = grid.cell(row, separator + 1)
            self.assertEqual((sign.ch, sign.fg if expected[1] else None), expected, context)
            self.assertEqual({cell.ch for cell in span(grid, row, 0, 2)}, {" "}, context)
        row_25 = next(index + 1 for index, entry in enumerate(rows) if entry[0] == "chg" and entry[1] == 25)
        self.assertEqual((words(row_25, "left"), words(row_25, "right").strip()), ("", rows[row_25 - 1][6].strip()))

    def test_diff_terminal_split(self):
        spec, grid = load_surface("nv-review"), self.diff()
        rows, _, _ = self.diff_geometry(grid)
        rule = len(rows) + 1
        self.assertEqual({(cell.ch, cell.fg) for cell in span(grid, rule, 0, grid.cols)},
                         {("─", spec["nv-review.diff.layout.horizontal-rule.color"]), ("┴", spec["nv-review.diff.layout.horizontal-rule.color"])})
        first = rule + 1
        self.assertTrue(grid.text(first).startswith("0123456789abcdef"), grid.text(first))
        for index in range(16):
            self.assertEqual(grid.cell(first, index).fg, ANSI[index], index)
        self.assertEqual(grid.rows - first - 1, spec["nv-review.diff.layout.terminal-rows"])

    def grep(self):
        return self.grid(scenes.grep_scene(self.project))

    def boxes(self, grid):
        spec = load_surface("nv-review")
        top = locate(grid, lambda cell: cell.ch == "╭" and cell.bg == P["ash"])[0][0]
        lefts = [col for row, col in locate(grid, lambda cell: cell.ch == "╭" and cell.bg == P["ash"]) if row == top]
        rights = [col for row, col in locate(grid, lambda cell: cell.ch == "╮" and cell.bg == P["ash"]) if row == top]
        self.assertEqual(len(lefts), 2)
        self.assertEqual(rights[1] - lefts[0] + 1, spec["nv-review.find.telescope.layout.width"])
        return top, (lefts[0], rights[0]), (lefts[1], rights[1])

    def test_telescope_structure_and_colours(self):
        spec, grid = load_surface("nv-review"), self.grep()
        top, results, preview = self.boxes(grid)
        self.assertEqual(preview[1] - preview[0] - 1, spec["nv-review.find.telescope.layout.width"] * spec["nv-review.find.telescope.preview.width.percent"] // 100)
        for title in (" Results ", " Live Grep ", " Grep Preview "):
            row, column = next((row, grid.text(row).index(title)) for row in range(grid.rows) if title in grid.text(row))
            self.assertEqual({(cell.fg, cell.bg) for cell in span(grid, row, column, column + len(title))}, {(P["fog"], P["ash"])}, title)
        borders = locate(grid, lambda cell: cell.bg == P["ash"] and cell.ch in "╭╮╰╯─│")
        self.assertGreater(len(borders), 100)
        self.assertEqual({grid.cell(row, col).fg for row, col in borders if (row, col) not in self.title_cells(grid)}, {P["seam"]})

        prompt = next(row for row in range(grid.rows) if "❯" in grid.text(row))
        text = grid.text(prompt)
        self.assertEqual(grid.cell(prompt, text.index("❯")).fg, spec["nv-review.find.telescope.prompt.marker.color"])
        typed = text.index(scenes.QUERY)
        self.assertEqual({cell.fg for cell in span(grid, prompt, typed, typed + len(scenes.QUERY))}, {spec["nv-review.find.telescope.prompt.text.color"]})
        counter = re.search(r"\d+ / \d+", text)
        self.assertEqual({cell.fg for cell in span(grid, prompt, counter.start(), counter.end())}, {spec["nv-review.find.telescope.prompt.counter.color"]})

        bottom = next(row for row, col in locate(grid, lambda cell: cell.ch == "╰" and cell.bg == P["ash"]) if col == results[0])
        shown = [row for row in range(top + 1, bottom) if RESULT.match(grid.text(row)[results[0] + 1:results[1]].replace(">", " ", 1))]
        selected = [row for row in shown if grid.text(row)[results[0] + 1] == ">"]
        self.assertEqual(len(selected), 1)
        self.assertGreaterEqual(len(shown), 7)
        matched = []
        for row in shown:
            cells = span(grid, row, results[0] + 1, results[1])
            body = grid.text(row)[results[0] + 3:results[1]]
            path, line, column, _ = RESULT.match(body).groups()
            if row in selected:
                self.assertEqual({cell.bg for cell in cells}, {spec["nv-review.find.telescope.selected.background"]})
                self.assertEqual((cells[0].ch, cells[0].fg), (">", spec["nv-review.find.telescope.selected.caret.color"]))
                self.assertEqual({cell.fg for cell in cells[2:] if cell.ch != " "}, {spec["nv-review.find.telescope.selected.color"]})
                continue
            offset = results[0] + 3
            position = f":{line}:{column}:"
            self.assertEqual({cell.fg for cell in span(grid, row, offset, offset + len(path))}, {spec["nv-review.find.telescope.result.path.color"]})
            self.assertEqual({cell.fg for cell in span(grid, row, offset + len(path), offset + len(path) + len(position))},
                             {spec["nv-review.find.telescope.result.position.color"]})
            start = offset + len(path) + len(position)
            tail = span(grid, row, start, results[1])
            plain = {cell.fg for cell in tail if cell.ch != " " and not cell.bold}
            self.assertLessEqual(plain, {spec["nv-review.find.telescope.result.default.color"]})
            found = scenes.source_line(path, int(line)).lstrip().find(scenes.QUERY)
            wanted = set(range(start + found, min(start + found + len(scenes.QUERY), results[1]))) if found >= 0 else set()
            self.assertEqual({col for col in range(offset, results[1]) if grid.cell(row, col).bold}, wanted, grid.text(row))
            matched.extend(cell for cell in span(grid, row, offset, results[1]) if cell.bold)
        self.assertTrue(matched)
        self.assertEqual({cell.fg for cell in matched}, {spec["nv-review.find.telescope.result.match.color"]})

    def title_cells(self, grid):
        cells = set()
        for title in (" Results ", " Live Grep ", " Grep Preview "):
            row = next(row for row in range(grid.rows) if title in grid.text(row))
            column = grid.text(row).index(title)
            cells.update((row, col) for col in range(column, column + len(title)))
        return cells

    def test_telescope_preview(self):
        spec, grid = load_surface("nv-review"), self.grep()
        top, _, preview = self.boxes(grid)
        inner = (preview[0] + 1, preview[1])
        row = next(row for row in range(top, grid.rows) if "defer cancel()" in grid.text(row)[inner[0]:inner[1]])
        start = grid.text(row).index("defer", inner[0])
        self.assertEqual(grid.cell(row, start).fg, P["plum"])
        self.assertEqual(grid.cell(row, start + len("defer ")).fg, P["dusk"])
        found = 0
        for row in range(top + 1, grid.rows):
            text, column = grid.text(row), inner[0]
            while (column := text.find(scenes.QUERY, column, inner[1])) >= 0:
                self.assertEqual({(cell.fg, cell.bg) for cell in span(grid, row, column, column + len(scenes.QUERY))},
                                 {(spec["nv-review.find.telescope.preview.match.color"], spec["nv-review.find.telescope.preview.match.background"])})
                column += len(scenes.QUERY)
                found += 1
        self.assertGreaterEqual(found, 3)
        current = next(row for row in range(top, grid.rows) if "context.WithTimeout(ctx" in grid.text(row)[inner[0]:inner[1]])
        self.assertEqual(grid.cell(current, inner[0] + 1).bg, spec["nv-review.find.telescope.preview.current-line.background"])

    def test_the_quiet_reviews(self):
        nv = load_surface("nv")
        tree = nv["nv.tree.width"] + nv["nv.tree.separator.width"]
        quiet = self.root / "quiet"
        report = scenes.report_step({"messages": scenes.MESSAGES})
        scene = {"rows": 12, "cols": 100, "cwd": str(quiet)}
        wait_for_tree = {"lua": "vim.wait(3000, function() return vim.bo.filetype == 'neo-tree' end, 20)"}
        for name, started, left in (
                ("nvim -d", {**scene, "args": ["-d", "same.txt", "same.txt"], "setup": [{"ex": "only"}, report]}, 0),
                ("nvim .", {**scene, "args": ["."], "setup": [wait_for_tree, {"ex": "wincmd l"}, {"ex": "enew"}, report]}, tree),
                ("go without gopls", scenes.extended(scenes.syntax_scene(self.project), report), 0)):
            found = scenes.read_report(self.grid(started, env=self.bare_path()), left)
            self.assertEqual(found.get("messages"), "", name)
