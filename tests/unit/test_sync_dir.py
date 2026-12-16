import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.unit.helpers import REPO


class SyncDir(unittest.TestCase):
    def sync(self, source, target):
        script = f'source "{REPO}/lib/common.sh"; set -e; ICHOR_TALLY=$(mktemp); sync_dir "{source}" "{target}" cursor'
        return subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=30)

    def test_copies_once_then_reports_ok(self):
        source, home = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        (source / "cursors").mkdir()
        (source / "cursors" / "left_ptr").write_text("x")
        target = home / ".local/share/icons/Bibata"
        first, second = self.sync(source, target), self.sync(source, target)
        self.assertEqual((first.returncode, second.returncode), (0, 0), first.stderr + second.stderr)
        self.assertEqual((target / "cursors" / "left_ptr").read_text(), "x")
        self.assertIn("changed  cursor", first.stdout)
        self.assertIn("ok       cursor", second.stdout)
        self.assertEqual(os.stat(target).st_uid, os.getuid())


if __name__ == "__main__":
    unittest.main()
