import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

from generate.versionlock import merge
from tests.unit.helpers import REPO

FOREIGN = '''version = "1.0"

[[packages]]
name = "firefox"
comment = "held by its owner"
[[packages.conditions]]
key = "evr"
comparator = "<"
value = "150"
'''


def entries(text):
    return tomllib.loads(text).get("packages", [])


class Merge(unittest.TestCase):
    def test_empty_file_gets_version_and_ichor_entries(self):
        result = merge("", [("kwin", "6.8.4-2.fc45")])
        parsed = tomllib.loads(result)
        self.assertEqual(parsed["version"], "1.0")
        self.assertEqual(parsed["packages"], [{"name": "kwin", "comment": "ichor",
                                               "conditions": [{"key": "evr", "comparator": "=", "value": "6.8.4-2.fc45"}]}])

    def test_other_entries_survive_unchanged(self):
        result = merge(FOREIGN, [("kwin", "6.8.4-2.fc45")])
        self.assertEqual(entries(result)[0], entries(FOREIGN)[0])

    def test_ichor_entries_are_replaced_not_duplicated(self):
        first = merge(FOREIGN, [("kwin", "6.8.4-2.fc45"), ("klassy", "6.7.4-1.ichor1.fc45")])
        second = merge(first, [("kwin", "6.8.5-1.fc45")])
        names = [(e["name"], e["conditions"][0]["value"]) for e in entries(second)]
        self.assertEqual(names, [("firefox", "150"), ("kwin", "6.8.5-1.fc45")])

    def test_merge_is_idempotent(self):
        ours = [("plasma-workspace", "6.8.4-2.fc45"), ("kwin", "6.8.4-2.fc45")]
        once = merge(FOREIGN, ours)
        self.assertEqual(merge(once, ours), once)

    def test_ichor_entries_are_sorted_by_name(self):
        result = merge("", [("plasma-workspace", "6.8.4-2.fc45"), ("kwin", "6.8.4-2.fc45")])
        self.assertEqual([e["name"] for e in entries(result)], ["kwin", "plasma-workspace"])

    def test_release_all_keeps_foreign_entries(self):
        path = Path(tempfile.mkdtemp()) / "versionlock.toml"
        path.write_text(merge(FOREIGN, [("kwin", "6.8.4-2.fc45"), ("klassy", "6.7.4-1.ichor1.fc45")]))
        r = subprocess.run([sys.executable, "-m", "generate.versionlock", "--merge", str(path), "--release-all"], cwd=REPO,
                           stdin=subprocess.DEVNULL, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(entries(r.stdout), entries(FOREIGN))

    def test_cli_reads_name_evr_lines_and_a_missing_file(self):
        missing = Path(tempfile.mkdtemp()) / "versionlock.toml"
        r = subprocess.run([sys.executable, "-m", "generate.versionlock", "--merge", str(missing)], cwd=REPO,
                           input="kwin 6.8.4-2.fc45\n", capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, merge("", [("kwin", "6.8.4-2.fc45")]))


if __name__ == "__main__":
    unittest.main()
