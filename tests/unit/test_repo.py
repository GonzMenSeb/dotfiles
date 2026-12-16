import subprocess
import unittest
from pathlib import Path

from tests.unit.helpers import REPO


def tracked_files():
    names = subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True, text=True, check=True).stdout.split()
    return [REPO / name for name in names if not name.startswith(("chart/", "docs/"))]


class RepoHygiene(unittest.TestCase):
    def test_no_bytecode_is_tracked(self):
        self.assertEqual([p for p in tracked_files() if "__pycache__" in p.parts or p.suffix == ".pyc"], [])

    def test_no_tracked_file_names_this_machines_home(self):
        home = str(Path.home()).encode()
        self.assertEqual([p for p in tracked_files() if p.is_file() and home in p.read_bytes()], [])
