import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from generate.claudechart import OUT
from tests.render import ansicells
from tests.unit.helpers import REPO

COMMIT = "f489d630b1974d0b50eec96b68dcf48b55c0076b"
FILES = ("themes/ichor.json", "statusline.sh", "settings.ichor.json", "LICENSE", "test/run.sh")


def claude_code_dir():
    cache = os.environ.get("ICHOR_CACHE") or str(Path.home() / ".cache/ichor-vm")
    script = f'source "{REPO}/lib/common.sh"; source "{REPO}/lib/claudecode.sh"; claude_code_ichor_dir'
    done = subprocess.run(["bash", "-c", script], env={**os.environ, "ICHOR_REPO": str(REPO), "ICHOR_CACHE": cache},
                          capture_output=True, text=True, timeout=300)
    if done.returncode != 0:
        raise RuntimeError(f"claude_code_ichor_dir failed: {done.stderr.strip()}")
    return Path(done.stdout.strip())


class Pinned(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pinned = claude_code_dir()
        cls.chart = json.loads(OUT.read_text())
        cls.work = Path(tempfile.mkdtemp())
        cls.addClassCleanup(shutil.rmtree, cls.work, ignore_errors=True)
        copy = cls.work / "repo"
        shutil.copytree(cls.pinned, copy)
        runner = copy / "test" / "run.sh"
        script = runner.read_text()
        runner.write_text(script[:re.search(r"^# -+ width check$", script, re.M).start()])
        done = subprocess.run(["bash", "test/run.sh"], cwd=copy, env={**os.environ, "ICHOR_FIX": str(cls.work / "fix")},
                              capture_output=True, text=True, timeout=600)
        cls.fixtures = copy / "test" / "out"
        cls.run_output, cls.run_status = done.stdout + done.stderr, done.returncode

    def settings(self):
        return json.loads((self.pinned / "settings.ichor.json").read_text())

    def test_pin_is_the_charted_commit(self):
        row = next(line.split("\t") for line in (REPO / "lock/downloads.tsv").read_text().splitlines() if line.startswith("claude-code-ichor\t"))
        self.assertEqual(row[1], COMMIT[:8])
        self.assertTrue(row[2].endswith(f"/archive/{COMMIT}.tar.gz"), row[2])
        for name in FILES:
            self.assertTrue((self.pinned / name).is_file(), name)
        self.assertEqual(self.pinned.name, f"claude-code-ichor-{COMMIT[:8]}")

    def test_theme_has_the_charts_tokens(self):
        theme = json.loads((self.pinned / "themes/ichor.json").read_text())
        self.assertEqual((theme["name"], theme["base"]), ("Ichor", "dark"))
        for name, colour in self.chart["theme_tokens"].items():
            self.assertEqual(theme["overrides"][name], colour, name)
        for name, colour in theme["overrides"].items():
            self.assertRegex(colour, r"^#[0-9a-fA-F]{6}$", name)

    def test_spinner_verbs_are_the_charts(self):
        verbs = self.settings()["spinnerVerbs"]
        self.assertEqual(verbs["verbs"], self.chart["spinner_verbs"])
        self.assertEqual(verbs["mode"], "replace")

    def test_tips_and_status_line_settings(self):
        settings = self.settings()
        tips = settings["spinnerTipsOverride"]
        self.assertEqual(tips["label"], "Ichor tip")
        self.assertEqual(len(tips["tips"]), 5)
        self.assertEqual(tips["tips"][0]["text"], self.chart["hero_tip"])
        self.assertEqual(settings["theme"], "custom:ichor")
        line = settings["statusLine"]
        self.assertEqual((line["type"], line["refreshInterval"], line["padding"]), ("command", 1, 0))

    def test_every_chart_strip_is_what_the_script_prints(self):
        self.assertEqual(self.run_status, 0, self.run_output[-600:])
        self.assertEqual(len(self.chart["strips"]), 14)
        differences = []
        for name, rows in self.chart["strips"].items():
            printed = ansicells.parse((self.fixtures / f"{name}.ansi").read_text())
            if len(printed) != len(rows):
                differences.append(f"{name}: {len(printed)} rows, the chart has {len(rows)}")
                continue
            for number, (expected, cells) in enumerate(zip(rows, printed)):
                if len(cells) != len(expected):
                    differences.append(f"{name} row {number}: {len(cells)} cells, the chart has {len(expected)}")
                    continue
                for column, ((char, fg, bold), cell) in enumerate(zip(expected, cells)):
                    shown = (cell.ch,) if char == " " else (cell.ch, cell.fg, cell.bold)
                    wanted = (char,) if char == " " else (char, fg, bold)
                    if shown != wanted:
                        differences.append(f"{name} row {number} column {column}: {shown} instead of {wanted}")
        self.assertEqual(differences[:10], [])


if __name__ == "__main__":
    unittest.main()
