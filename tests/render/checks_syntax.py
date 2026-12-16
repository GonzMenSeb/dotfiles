from generate.chart import load_surface
from tests.render import scenes
from tests.render.scenes import PALETTE as P

TEXT_ROWS = (12, 13)
FOLD = {"long": (1, 17), "short": (19, 24)}


class SyntaxChecks:
    def syntax_grid(self):
        return self.grid(scenes.syntax_scene(self.project))

    def editor_rows(self, grid):
        first = scenes.chart()["hero_state"]["first"]
        top = scenes.line_row(grid, first)
        return {number: top + number - first for number in range(first, first + scenes.chart()["hero_state"]["rows"])}

    def test_every_hero_character_has_the_charts_colour(self):
        data, grid = scenes.chart(), self.syntax_grid()
        rows, gutter = self.editor_rows(grid), scenes.gutter()
        wrong, total = [], 0
        for number, cells, columns in zip(rows, data["hero_cells"], data["hero_columns"]):
            for (char, colour), column in zip(cells, columns):
                total += 1
                cell = grid.cell(rows[number], gutter + column)
                if (cell.ch, cell.fg) != (char, colour):
                    wrong.append((number, column, char, colour, cell.ch, cell.fg))
        self.assertEqual(total, 807)
        self.assertEqual(wrong, [], f"{len(wrong)} of {total} characters differ")

    def test_every_syntax_row_group_has_the_charts_colour(self):
        probes = {group: ("bg" if group == "Cursor" else "fg")
                  for row in scenes.chart()["syntax_rows"] for group in row["groups"]}
        expressions = {group: scenes.hl_expression(group, attribute) for group, attribute in probes.items()}
        grid = self.grid({"rows": 39, "cols": 120, "setup": [scenes.report_step(expressions)]})
        found = scenes.read_report(grid)
        wrong = {group: (found[group], row["hex"]) for row in scenes.chart()["syntax_rows"] for group in row["groups"]
                 if found[group] != row["hex"]}
        self.assertEqual(wrong, {})

    def test_comments_are_italic(self):
        grid = self.syntax_grid()
        cell = grid.cell(self.editor_rows(grid)[11], scenes.gutter())
        self.assertEqual((cell.ch, cell.italic), ("/", True))

    def test_gutter_geometry(self):
        nv = load_surface("nv")
        grid = self.syntax_grid()
        rows, gutter = self.editor_rows(grid), scenes.gutter()
        self.assertEqual(gutter, 6)
        self.assertEqual(grid.cell(rows[9], gutter).ch, ")")
        self.assertEqual(grid.cell(rows[9], gutter - 1).ch, " ")
        current = scenes.chart()["hero_state"]["cursor"][0]
        for number, row in rows.items():
            for column in range(nv["nv.editor.sign.width"], gutter - nv["nv.editor.gap.width"]):
                cell = grid.cell(row, column)
                if not cell.ch.isdigit():
                    continue
                if number == current:
                    self.assertEqual((cell.fg, cell.bg, cell.bold), (nv["nv.editor.number.current.color"], P["crypt"], True))
                else:
                    self.assertEqual((cell.fg, cell.bold), (nv["nv.editor.number.color"], False), f"line {number}")

    def test_cursorline_covers_sign_number_and_text(self):
        grid = self.syntax_grid()
        current = scenes.chart()["hero_state"]["cursor"][0]
        for number, row in self.editor_rows(grid).items():
            backgrounds = {grid.cell(row, column).bg for column in range(grid.cols)}
            self.assertEqual(backgrounds, {P["crypt"]} if number == current else {None}, f"line {number}")

    def test_visual_selection_is_clot_and_keeps_syntax_colours(self):
        data = scenes.chart()
        scene = scenes.syntax_scene(self.project)
        before = self.grid(scene)
        after = self.grid(scenes.extended(
            scene, {"lua": f"vim.api.nvim_win_set_cursor(0, {{{TEXT_ROWS[0]}, 0}})"}, {"keys": "Vj"}))
        rows = self.editor_rows(before)
        first = data["hero_state"]["first"]
        for number in TEXT_ROWS:
            for (char, _), column in zip(data["hero_cells"][number - first], data["hero_columns"][number - first]):
                cell, plain = after.cell(rows[number], scenes.gutter() + column), before.cell(rows[number], scenes.gutter() + column)
                self.assertEqual((cell.ch, cell.fg, cell.bg), (char, plain.fg, P["clot"]), f"line {number}")

    def test_end_of_buffer_tildes_are_seam(self):
        grid = self.grid({"rows": 10, "cols": 40, "setup": [{"ex": "enew"}]})
        tildes = [grid.cell(row, 0) for row in range(grid.rows) if grid.cell(row, 0).ch == load_surface("nv")["nv.editor.eob.glyph"]]
        self.assertGreaterEqual(len(tildes), 5)
        self.assertEqual({cell.fg for cell in tildes}, {P["seam"]})

    def test_diagnostics_draw_like_the_chart(self):
        data, plain = scenes.chart(), self.syntax_grid()
        grid = self.grid(scenes.extended(scenes.syntax_scene(self.project), scenes.diagnostics_step()))
        rows = self.editor_rows(grid)
        nv = load_surface("nv")
        wanted = {
            int(nv["nv.diagnostic.hero.warning.line"]): ("warning", "▲", P["copper"]),
            int(nv["nv.diagnostic.hero.error.line"]): ("error", "✕", P["alarm"]),
        }
        for number, (_, glyph, colour) in wanted.items():
            spec = data["hero_state"]["diagnostics"][str(number)]
            sign = grid.cell(rows[number], 0)
            self.assertEqual((sign.ch, sign.fg), (glyph, colour))
            start = scenes.code_column(number, spec["at"])
            for column in range(start, start + len(spec["at"])):
                cell = grid.cell(rows[number], column)
                self.assertEqual((cell.undercurl, cell.sp, cell.fg), (True, colour, plain.cell(rows[number], column).fg))
            end = scenes.gutter() + len(scenes.expand(data["go"][number - 1]))
            trailing = "  " + nv["nv.diagnostic.virtual-text.prefix"] + " " + spec["msg"]
            self.assertEqual(grid.text(rows[number])[end:end + len(trailing)], trailing)
            self.assertEqual({grid.cell(rows[number], end + index).fg for index, char in enumerate(trailing) if char != " "},
                             {colour})

    def test_fold_text_matches_the_chart(self):
        spec = load_surface("nv-review")
        grid = self.grid(scenes.extended(
            scenes.syntax_scene(self.project),
            *({"ex": f"{first},{last}fold"} for first, last in FOLD.values()),
            scenes.report_step({name: f"vim.fn.foldtextresult({first})" for name, (first, _) in FOLD.items()}),
        ))
        found = scenes.read_report(grid)
        self.assertEqual(found["long"], spec["nv-review.diff.fold.text.long"])
        short = spec["nv-review.diff.fold.text.short"]
        self.assertEqual(found["short"], short[:short.index("lines: ") + len("lines: ")] + scenes.chart()["go"][FOLD["short"][0] - 1])

    def test_cmdheight_is_zero(self):
        grid = self.grid({"rows": 10, "cols": 40, "setup": [scenes.report_step({"cmdheight": "vim.o.cmdheight"})]})
        self.assertEqual(scenes.read_report(grid)["cmdheight"], "0")
