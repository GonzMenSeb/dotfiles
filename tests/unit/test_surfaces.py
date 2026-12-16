import json
import re
import subprocess
import unittest

from generate.surfaces import SURFACES, css_variables, normalize, palette, value_grounded
from tests.unit.helpers import REPO


def entry(value, snippet, key="x.y", **extra):
    return {"key": key, "value": value, "unit": "", "file": "desktop.html", "line": 1, "snippet": snippet, **extra}


class StrictValues(unittest.TestCase):
    def test_numbers_match_whole_tokens_only(self):
        self.assertFalse(value_grounded(entry(3, "height:30px")))
        self.assertTrue(value_grounded(entry(30, "height:30px")))
        self.assertTrue(value_grounded(entry(0.55, "opacity:.55")))

    def test_booleans_match_their_text(self):
        self.assertTrue(value_grounded(entry(True, "background-blur = true")))
        self.assertFalse(value_grounded(entry(True, "background-blur = false")))

    def test_colour_words_must_belong_to_the_entry(self):
        self.assertFalse(value_grounded(entry("#d42a35", "border fog, cursor art", key="x.border")))
        self.assertTrue(value_grounded(entry("#8f8589", "fog when off", key="icons.color.off")))
        self.assertTrue(value_grounded(entry("#d42a35", "cursor arterial block", key="x.cursor.art")))
        self.assertTrue(value_grounded(entry("#d42a35", "cursor arterial block", key="x.cursor", token="art")))

    def test_css_variables_and_url_escapes_resolve(self):
        self.assertTrue(value_grounded(entry("#8f8589", "stroke='%238f8589'")))
        self.assertTrue(value_grounded(entry("#d9cfcf", "color:var(--bone)")))

    def test_expressions_are_evaluated(self):
        self.assertTrue(value_grounded(entry(0.07, "opacity:.07", expression=".07")))
        self.assertFalse(value_grounded(entry(12345, "opacity:.07", expression=".07")))
        self.assertTrue(value_grounded(entry("#d42a35", "background:${P.art}", expression="P.art")))
        self.assertTrue(value_grounded(entry(22, "${ic(n,Math.round(s*.5))}", expression="Math.round(s*.5)", bindings={"s": 44})))
        self.assertFalse(value_grounded(entry(22, "${ic(n,Math.round(s*.5))}", expression="Math.round(s*.5)")))

    def test_expression_may_combine_names_the_snippet_binds(self):
        snippet = "const W=1240,ROWS=38;"
        self.assertTrue(value_grounded(entry(40, snippet, expression="ROWS+2", bindings={"ROWS": 38})))
        self.assertFalse(value_grounded(entry(40, snippet, expression="ROWS+2", bindings={"ROWS": 37})))
        self.assertFalse(value_grounded(entry(40, snippet, expression="ROWS+2")))

    def test_counted_values_equal_occurrences(self):
        cells = '<i class="on"></i><i class="on"></i><i class="off"></i>'
        self.assertTrue(value_grounded(entry(3, cells, counted='<i class="o')))
        self.assertFalse(value_grounded(entry(4, cells, counted='<i class="o')))

    def test_page_variables_become_their_colour(self):
        from generate.surfaces import canonical_colour
        for written in ("var(--gline)", "var(--gline)=rgba(242,235,233,.08)"):
            item = canonical_colour(entry(written, ".msep{height:1px;background:var(--gline);margin:5px 4px}"))
            self.assertEqual((item["value"], item["token"]), ("rgba(242,235,233,.08)", "gline"))
            self.assertTrue(value_grounded(item))

    def test_bracket_members_resolve(self):
        item = entry("#929fc6", "cached:[TOK.mute,TOK.dusk,TOK['ANSI 12']]", expression="TOK['ANSI 12']", file="terminal.html", line=1351)
        self.assertTrue(value_grounded(item))
        self.assertFalse(value_grounded({**item, "value": "#929fc7"}))


class CommittedSurfaces(unittest.TestCase):
    def test_committed_surfaces_are_normalized(self):
        for path in sorted(SURFACES.glob("*.json")):
            surface = json.loads(path.read_text())
            self.assertEqual(normalize(surface), surface, path.stem)

    def test_page_level_colour_variables_are_resolved_to_hex(self):
        for path in sorted(SURFACES.glob("*.json")):
            for e in json.loads(path.read_text())["entries"]:
                token = isinstance(e["value"], str) and re.fullmatch(r"var\(--([\w-]+)\)", e["value"])
                if token:
                    self.assertNotIn(token.group(1), css_variables(e["file"]), f"{path.stem} {e['key']}")
                if isinstance(e["value"], str):
                    self.assertNotIn(e["value"], palette(), f"{path.stem} {e['key']} names a token; store its hex")

    def test_every_conflict_side_is_grounded(self):
        from tests.unit.test_spec import grounded
        for conflict in json.loads((REPO / "spec" / "conflicts.json").read_text()):
            for side in conflict["sides"]:
                self.assertTrue(grounded(side), f"{conflict['topic']}: {side}")


if __name__ == "__main__":
    unittest.main()
