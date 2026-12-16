import json
import re
import subprocess
import unittest

from tests.unit.helpers import REPO

TOKENS = REPO / "spec" / "tokens.json"


class Chart(unittest.TestCase):
    def test_chart_is_pinned(self):
        r = subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=REPO / "chart", capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class Tokens(unittest.TestCase):
    def setUp(self):
        self.tokens = json.loads(TOKENS.read_text())

    def test_palette_has_24_tokens_from_chart(self):
        palette = self.tokens["palette"]
        self.assertEqual(len(palette), 24)
        self.assertEqual(palette["art"], "#d42a35")
        self.assertEqual(palette["void"], "#0b0a0c")
        self.assertEqual(palette["label"], "#6e6469")

    def test_ansi_has_16_hex(self):
        ansi = self.tokens["ansi"]
        self.assertEqual(len(ansi), 16)
        self.assertEqual(ansi[0], "#121014")
        self.assertEqual(ansi[4], "#6f7fa8")
        self.assertEqual(ansi[15], "#f2ebe9")

    def test_icon_sets_listed(self):
        self.assertEqual(len(self.tokens["icons"]["symbolic"]), 60)
        self.assertEqual(self.tokens["icons"]["apps"][0], ["term", "Ghostty"])

    def test_tokens_match_generator_output(self):
        fresh = subprocess.run(["python3", "-m", "generate.tokens", "--print"], cwd=REPO, capture_output=True, text=True)
        self.assertEqual(fresh.returncode, 0, fresh.stderr)
        self.assertEqual(fresh.stdout, TOKENS.read_text())


if __name__ == "__main__":
    unittest.main()


SURFACES = REPO / "spec" / "surfaces"
CHART_PAGES = ("desktop.html", "terminal.html", "apps.html")


def surface_files():
    return sorted(SURFACES.glob("*.json"))


def grounded(item):
    lines = (REPO / "chart" / item["file"]).read_text().splitlines()
    window = lines[max(0, item["line"] - 4):item["line"] + 3]
    return any(item["snippet"] in line for line in window)


CSS_VARIABLES = {
    page: dict(re.findall(r"--([\w-]+):([^;}]+)", " ".join(re.findall(r":root\{([^}]*)\}", (REPO / "chart" / page).read_text()))))
    for page in (*CHART_PAGES, "wallpapers.html")
}
PALETTE = json.loads((REPO / "spec" / "tokens.json").read_text())["palette"]
COLOUR_WORDS = {**PALETTE, "arterial": PALETTE["art"], "oxblood": PALETTE["ox"], "deletion": PALETTE["del"]}
NUMBER_WORDS = {word: n for n, word in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen".split())}


def resolve_variables(snippet, page):
    for _ in range(3):
        snippet = re.sub(r"var\(--([\w-]+)\)", lambda m: CSS_VARIABLES[page].get(m.group(1), m.group(0)), snippet)
    return snippet


def number_forms(value):
    text = str(value)
    forms = {text, text[:-2] if text.endswith(".0") else text}
    if text.startswith("0."):
        forms.add(text[1:])
    return forms


def value_in_snippet(entry):
    snippet = resolve_variables(entry["snippet"], entry["file"])
    if "expression" in entry:
        return entry["expression"] in entry["snippet"]
    value = entry["value"]
    if isinstance(value, str) and value.startswith("#"):
        words = re.findall(r"[a-z]+", snippet.lower())
        return value.lower() in snippet.lower() or any(COLOUR_WORDS.get(w) == value.lower() for w in words)
    if isinstance(value, (int, float)):
        words = re.findall(r"[a-z]+", snippet.lower())
        return any(form in snippet for form in number_forms(value)) or any(NUMBER_WORDS.get(w) == value for w in words)
    return value in snippet


class Surfaces(unittest.TestCase):
    def test_every_section_has_a_surface_file(self):
        sections = {"wallpapers"}
        for page in CHART_PAGES:
            sections |= set(re.findall(r'class="band" id="([a-z-]+)"', (REPO / "chart" / page).read_text()))
        self.assertEqual({path.stem for path in surface_files()}, sections)

    def test_every_surface_entry_is_grounded(self):
        problems = []
        for path in surface_files():
            surface = json.loads(path.read_text())
            for item in surface["entries"] + surface["behaviours"] + surface.get("derived", []):
                if not grounded(item):
                    problems.append(f"{path.stem}: {item.get('key', item.get('text'))!r} not at {item['file']}:{item['line']}")
            for entry in surface["entries"]:
                if not value_in_snippet(entry):
                    problems.append(f"{path.stem}: {entry['key']}={entry['value']!r} not in {entry['snippet']!r}")
        self.assertEqual(problems, [], "\n".join(problems[:40]))


class LoadSurface(unittest.TestCase):
    def test_load_surface_returns_values_by_key(self):
        from generate.chart import load_surface
        bar = load_surface("bar")
        self.assertEqual(bar["section"], "bar")
        self.assertIn("entries", bar)
        self.assertTrue(all("key" in e and "value" in e for e in bar["entries"]))
