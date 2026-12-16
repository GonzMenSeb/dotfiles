import json
import shutil
import unittest

from generate.nvcells import OUT, chart_data, literal, syntax_rows


class Fixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(OUT.read_text())

    def colours(self, line, word):
        cells = self.data["hero_cells"][line - 4]
        text = "".join(char for char, _ in cells)
        start = text.index(word)
        return {hex for _, hex in cells[start:start + len(word)]}

    def test_hero_has_807_visible_characters(self):
        self.assertEqual(sum(len(line) for line in self.data["hero_cells"]), 807)

    def test_columns_are_positions_in_the_expanded_line(self):
        for number, (cells, columns) in enumerate(zip(self.data["hero_cells"], self.data["hero_columns"]), 4):
            expanded = self.data["go"][number - 1].replace("\t", " " * 4)
            self.assertEqual(len(cells), len(columns))
            for (char, _), column in zip(cells, columns):
                self.assertEqual(expanded[column], char, f"line {number}")

    def test_class_colours_follow_the_chart_css(self):
        self.assertEqual(self.colours(12, "DefaultTimeout"), {"#f2ebe9"})
        self.assertEqual(self.colours(12, "const"), {"#b46b9e"})
        self.assertEqual(self.colours(12, "time"), {"#8f8589"})
        self.assertEqual(self.colours(12, "4"), {"#c46a3c"})
        self.assertEqual(self.colours(4, '"context"'), {"#7f9a6a"})
        self.assertEqual(self.colours(33, "Client"), {"#f2ebe9"})
        self.assertEqual(self.colours(16, "Client*"), {"#8f8589"})
        self.assertEqual(self.data["hero_cells"][16 - 4][-1][1], "#f2ebe9")

    def test_sets_hold_the_chart_names(self):
        sets = self.data["sets"]
        self.assertEqual(sets["types"], sorted("Checker Upstream Duration Client Context Pool RWMutex Time CancelFunc".split()))
        self.assertTrue({"http", "time", "context", "fmt", "errors", "sync", "sort"} <= set(sets["mods"]))

    def test_syntax_rows_have_the_chart_colours(self):
        rows = {tuple(row["groups"]): row["hex"] for row in self.data["syntax_rows"]}
        self.assertEqual(rows[("@keyword", "Keyword")], "#b46b9e")
        self.assertEqual(rows[("@variable.member", "@property", "@module")], "#8f8589")
        self.assertEqual(rows[("@comment",)], "#5c5459")
        self.assertEqual(rows[("DiagnosticError",)], "#ff4545")
        self.assertEqual(rows[("Cursor",)], "#d42a35")
        self.assertEqual(len(rows), 15)

    def test_hero_state_holds_cursor_diagnostics_and_git_marks(self):
        state = self.data["hero_state"]
        self.assertEqual((state["first"], state["rows"], state["cursor"]), (4, 38, [23, 27]))
        self.assertEqual({number: item["sev"] for number, item in state["diagnostics"].items()}, {"33": "w", "38": "e"})
        self.assertEqual(state["git"], {"18": "a", "28": "c", "29": "c", "36": "d", "38": "a"})

    def test_tree_and_grep_data(self):
        self.assertEqual(len(self.data["grep_rows"]), 7)
        self.assertEqual(self.data["grep_rows"][-1][:2], ["internal/proxy/health.go", "23"])
        self.assertEqual([row["n"] for row in self.data["tree"] if row.get("cur")], ["health.go"])


class Helpers(unittest.TestCase):
    def test_literal_skips_brackets_inside_strings(self):
        self.assertEqual(literal("x=['](',[1]],2", 2), "['](',[1]]")

    def test_group_names_lose_their_parentheticals(self):
        rows = syntax_rows([["@variable.builtin (HCL var, each)", "plum", "#b46b9e"], ["@keyword, Keyword", "plum", "#b46b9e"]])
        self.assertEqual([row["groups"] for row in rows], [["@variable.builtin"], ["@keyword", "Keyword"]])


@unittest.skipUnless(shutil.which("node"), "node is a generator dependency only")
class Generator(unittest.TestCase):
    def test_committed_fixture_matches_the_generator(self):
        self.assertEqual(chart_data(), json.loads(OUT.read_text()))


if __name__ == "__main__":
    unittest.main()
