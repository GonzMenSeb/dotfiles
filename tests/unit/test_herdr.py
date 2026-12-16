import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from generate.herdr import desktop_entry, merge_file, merge_programs, merge_settings, merge_shared
from tests.unit.helpers import REPO

SIX = ("qwen", "cline", "devin", "kilo", "aider", "droid")
OURS = {"programs": {name: {"command": name} for name in SIX}}


class Merges(unittest.TestCase):
    def test_programs_merge_adds_the_six_and_keeps_everything_else(self):
        existing = {"programs": {"mytool": {"command": "mine"}}, "shells": ["xonsh"]}
        merged = merge_programs(existing, OURS)
        self.assertEqual(merged["shells"], ["xonsh"])
        self.assertEqual(merged["programs"]["mytool"], {"command": "mine"})
        self.assertEqual(set(merged["programs"]) - {"mytool"}, set(SIX))
        self.assertEqual(list(merged["programs"])[0], "mytool")

    def test_programs_merge_overwrites_only_our_keys(self):
        existing = {"programs": {"aider": {"command": "changed"}, "mytool": {"command": "mine"}}}
        merged = merge_programs(existing, OURS)
        self.assertEqual(merged["programs"]["aider"], OURS["programs"]["aider"])
        self.assertEqual(merged["programs"]["mytool"], {"command": "mine"})

    def test_programs_merge_does_not_alter_its_input(self):
        existing = {"programs": {"mytool": {}}}
        merge_programs(existing, OURS)
        self.assertEqual(existing, {"programs": {"mytool": {}}})

    def test_settings_merge_keeps_zoom_and_sounds(self):
        merged = merge_settings({"zoom": 1.25, "sounds": {"done": True}, "updates": "auto"})
        self.assertEqual(merged, {"zoom": 1.25, "sounds": {"done": True}, "updates": "off"})

    def test_shared_merge_sets_the_layout_and_keeps_welcome_state(self):
        merged = merge_shared({"welcome": {"seen": True}, "layout": "default"})
        self.assertEqual(merged, {"welcome": {"seen": True}, "layout": "ichor"})


class Files(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="ichor-herdr-"))
        self.path = self.dir / "settings.json"

    def test_merge_file_creates_a_missing_file(self):
        self.assertEqual(merge_file(self.path, merge_settings), "created")
        self.assertEqual(self.path.read_text(), '{\n  "updates": "off"\n}\n')

    def test_merge_file_second_run_is_ok_and_leaves_bytes_and_mtime(self):
        self.path.write_text('{"zoom": 1.25}\n')
        self.assertEqual(merge_file(self.path, merge_settings), "changed")
        stamp = os.stat(self.path)
        self.assertEqual(merge_file(self.path, merge_settings), "ok")
        again = os.stat(self.path)
        self.assertEqual((again.st_mtime_ns, again.st_ino), (stamp.st_mtime_ns, stamp.st_ino))
        self.assertEqual(json.loads(self.path.read_text()), {"zoom": 1.25, "updates": "off"})

    def test_merge_file_leaves_invalid_json_alone(self):
        for body in (b'{"zoom": ', b'["a"]', b""):
            self.path.write_bytes(body)
            self.assertEqual(merge_file(self.path, merge_settings), "invalid")
            self.assertEqual(self.path.read_bytes(), body)

    def test_merge_file_keeps_a_0600_mode(self):
        self.path.write_text('{"zoom": 1}\n')
        self.path.chmod(0o600)
        merge_file(self.path, merge_settings)
        self.assertEqual(self.path.stat().st_mode & 0o7777, 0o600)

    def test_merge_file_leaves_no_temporary_file(self):
        merge_file(self.path, merge_settings)
        self.assertEqual(os.listdir(self.dir), ["settings.json"])

    def test_merge_file_keeps_non_ascii_text(self):
        self.path.write_text('{"name": "café"}\n', encoding="utf-8")
        merge_file(self.path, merge_settings)
        self.assertIn("café", self.path.read_text(encoding="utf-8"))


class Entry(unittest.TestCase):
    def test_desktop_entry_matches_the_upstream_installer(self):
        self.assertEqual(desktop_entry("/home/p/.local/bin/herdr-app --flag").splitlines(), [
            "[Desktop Entry]",
            "Type=Application",
            "Name=Herdr",
            "Comment=Terminals and coding agents that keep running",
            "Exec=/home/p/.local/bin/herdr-app --flag",
            "Icon=herdr-app",
            "Terminal=false",
            "Categories=Development;",
            "StartupWMClass=herdr-app",
        ])
        self.assertTrue(desktop_entry("x").endswith("\n"))


class Cli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(["python3", "-m", "generate.herdr", *args], cwd=REPO, capture_output=True, text=True)

    def test_merge_prints_the_word_and_programs_reads_its_source(self):
        directory = Path(tempfile.mkdtemp(prefix="ichor-herdr-"))
        source = directory / "programs.ichor.json"
        source.write_text(json.dumps(OURS))
        target = directory / "programs.json"
        self.assertEqual(self.run_cli("--merge", "programs", str(target), str(source)).stdout, "created\n")
        self.assertEqual(self.run_cli("--merge", "programs", str(target), str(source)).stdout, "ok\n")
        self.assertEqual(set(json.loads(target.read_text())["programs"]), set(SIX))

    def test_desktop_prints_the_entry(self):
        self.assertIn("Exec=herdr-app\n", self.run_cli("--desktop", "herdr-app").stdout)

    def test_values_are_what_the_merges_write(self):
        self.assertEqual(self.run_cli("--values").stdout, "updates=off\nlayout=ichor\n")


if __name__ == "__main__":
    unittest.main()
