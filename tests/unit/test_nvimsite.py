import json
import re
import stat
import tarfile
import tempfile
import unittest
from pathlib import Path

from generate import nvimsite
from tests.unit.helpers import REPO

FAKE_COMPILER = '#!/bin/sh\necho "$@" >> "$(dirname "$0")/log"\nwhile [ $# -gt 1 ]; do shift; done\nprintf fake > "$1"\n'
SCANNERS = {"ts-hcl"}


def make_tarball(directory, name):
    top = directory / f"{name}-0123abc"
    members = {"README": name, "src/parser.c": "parser", "src/tree_sitter/parser.h": "header"}
    if name in SCANNERS:
        members["src/scanner.c"] = "scanner"
        members["dialects/terraform/src/parser.c"] = "terraform parser"
    if name == nvimsite.QUERIES:
        members = {f"runtime/queries/{language}/highlights.scm": f"; {language}" for language in nvimsite.PARSERS}
    for relative, text in members.items():
        file = top / relative
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)
    archive = directory / f"{name}.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(top, arcname=top.name)
    return archive


class Fixture(unittest.TestCase):
    def setUp(self):
        self.work = Path(tempfile.mkdtemp())
        self.sources = {name: make_tarball(self.work, name) for name in nvimsite.source_names()}
        self.compiler = self.work / "gcc"
        self.compiler.write_text(FAKE_COMPILER)
        self.compiler.chmod(self.compiler.stat().st_mode | stat.S_IXUSR)

    def build(self, name="site"):
        target = self.work / name
        nvimsite.build(target, self.sources, compiler=self.compiler)
        return target

    def compiler_lines(self):
        return (self.work / "log").read_text().splitlines()


class Lock(unittest.TestCase):
    def test_lock_rows_are_complete(self):
        rows = {line.split("\t")[0]: line.split("\t") for line in (REPO / "lock/downloads.tsv").read_text().splitlines()}
        names = nvimsite.source_names()
        self.assertEqual(len(names), 14)
        for name in names:
            _, version, url, sha = rows[name]
            self.assertRegex(sha, r"^[0-9a-f]{64}$", name)
            self.assertRegex(url, r"^https://github\.com/[\w.-]+/[\w.-]+/archive/[0-9a-f]{40}\.tar\.gz$", name)
            self.assertEqual(version, url.rsplit("/", 1)[1][:7], name)


class Palette(unittest.TestCase):
    def test_palette_values_come_from_the_spec(self):
        text = nvimsite.palette_lua()
        named = dict(re.findall(r'^  (\w+) = "(#[0-9a-f]{6})"', text, re.M))
        tokens = json.loads((REPO / "spec/tokens.json").read_text())
        for name, value in tokens["palette"].items():
            self.assertEqual(named[name], value)
        self.assertEqual(len(tokens["palette"]), 24)
        self.assertEqual(named["hairline"], "#1d191e")
        self.assertEqual([named[key] for key in ("diff_add", "diff_change", "diff_text", "diff_delete")],
                         ["#1a2019", "#17181f", "#272a38", "#110d10"])
        ansi = dict(re.findall(r'^    \[(\d+)\] = "(#[0-9a-f]{6})"', text, re.M))
        self.assertEqual(len(ansi), 16)
        self.assertEqual((ansi["0"], ansi["15"]), ("#121014", "#f2ebe9"))

    def test_static_sources_hold_no_hex_literal(self):
        for file in nvimsite.SITE.rglob("*"):
            if file.is_file():
                self.assertIsNone(re.search(r"#[0-9a-fA-F]{6}", file.read_text()), file)


class LuaSources(unittest.TestCase):
    def test_palette_names_used_in_lua_exist(self):
        known = set(re.findall(r"^  (\w+) = ", nvimsite.palette_lua(), re.M))
        used = 0
        for file in nvimsite.SITE.rglob("*.lua"):
            text = file.read_text()
            for alias in re.findall(r"local (\w+) = require\('ichor\.palette'\)", text):
                names = set(re.findall(rf"\b{alias}\.(\w+)", text))
                self.assertLessEqual(names, known, file)
                used += len(names)
        self.assertGreater(used, 20)

    def test_plugins_are_set_up_in_the_pinned_order(self):
        text = (nvimsite.SITE / "lua/ichor/plugins.lua").read_text()
        self.assertEqual(re.findall(r"^  \{ '([\w-]+)'", text, re.M), [directory for directory, _ in nvimsite.PLUGINS])


class GoQueries(unittest.TestCase):
    def test_go_queries_are_the_charts_sets(self):
        text = nvimsite.go_queries()
        blocks = text.split("\n\n")
        self.assertTrue(text.startswith(";; extends"))
        self.assertEqual(text.count("(#set! priority 130)"), 2)
        types = next(block for block in blocks if "field_identifier" in block)
        mods = next(block for block in blocks if "operand:" in block)
        self.assertIn('"Client"', types)
        self.assertNotIn('"http"', types)
        self.assertIn('"http"', mods)
        self.assertNotIn('"Client"', mods)


class Build(Fixture):
    def test_build_lays_out_the_tree(self):
        target = self.build()
        for directory, _ in nvimsite.PLUGINS:
            self.assertTrue((target / "pack/ichor/opt" / directory / "README").is_file(), directory)
        for language in nvimsite.PARSERS:
            self.assertTrue((target / "queries" / language / "highlights.scm").is_file(), language)
            self.assertEqual((target / "parser" / f"{language}.so").read_text(), "fake")
        self.assertTrue((target / "lua/ichor/palette.lua").is_file())
        self.assertTrue((target / "after/queries/go/highlights.scm").is_file())
        self.assertTrue((target / "lua/ichor/init.lua").is_file())

    def test_scanner_is_compiled_only_when_the_grammar_has_one(self):
        self.build()
        lines = {line.rsplit("parser/", 1)[1]: line for line in self.compiler_lines()}
        self.assertNotIn("scanner.c", lines["go.so"])
        self.assertIn("scanner.c", lines["hcl.so"])

    def test_terraform_compiles_from_the_dialect_directory(self):
        self.build()
        line = next(line for line in self.compiler_lines() if line.endswith("terraform.so"))
        self.assertRegex(line, r"-I \S+/dialects/terraform/src ")
        self.assertIn("-shared -fPIC -O2 -g0 -ffile-prefix-map=", line)
        hcl = next(line for line in self.compiler_lines() if line.endswith("hcl.so"))
        self.assertNotIn("dialects", hcl)

    def test_build_is_deterministic(self):
        first, second = self.build("one"), self.build("two")
        tree = lambda root: {path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file()}
        self.assertEqual(tree(first), tree(second))


class RealCompiler(unittest.TestCase):
    def test_parser_bytes_do_not_depend_on_where_the_grammar_was_unpacked(self):
        outputs = []
        for name in ("first", "second-longer-name"):
            grammar = Path(tempfile.mkdtemp()) / name
            (grammar / "src").mkdir(parents=True)
            (grammar / "src" / "parser.c").write_text("#include <assert.h>\nint check(int x) { assert(x); return x; }\n")
            output = grammar / "out.so"
            nvimsite.compile_parser("gcc", grammar, "", output)
            outputs.append(output.read_bytes())
        self.assertEqual(outputs[0], outputs[1])


if __name__ == "__main__":
    unittest.main()
