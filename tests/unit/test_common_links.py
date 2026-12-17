import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.unit.helpers import REPO


def run(body):
    script = f'source "{REPO}/lib/common.sh"; set -e; ICHOR_TALLY=$(mktemp); {body}; echo "changed=$(tally changed)"'
    result = subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    return result.stdout


class Links(unittest.TestCase):
    def test_ensure_link_changes_once(self):
        home = Path(tempfile.mkdtemp())
        link = home / "bin" / "herdr-app"
        first = run(f'ensure_link /opt/herdr-app/herdr-app "{link}"')
        second = run(f'ensure_link /opt/herdr-app/herdr-app "{link}"')
        self.assertEqual(os.readlink(link), "/opt/herdr-app/herdr-app")
        self.assertIn("changed=1", first)
        self.assertIn("changed=0", second)

    def test_ensure_link_retargets_a_different_link(self):
        link = Path(tempfile.mkdtemp()) / "hc"
        link.symlink_to("old")
        self.assertIn("changed=1", run(f'ensure_link new "{link}"'))
        self.assertEqual(os.readlink(link), "new")


class Executables(unittest.TestCase):
    def test_place_executable_replaces_by_new_inode(self):
        work = Path(tempfile.mkdtemp())
        source, target = work / "source", work / "bin" / "core"
        source.write_text("one")
        run(f'place_executable "{source}" "{target}"')
        held = open(target)
        source.write_text("two")
        self.assertIn("changed=1", run(f'place_executable "{source}" "{target}"'))
        self.assertEqual((held.read(), target.read_text()), ("one", "two"))
        self.assertTrue(os.access(target, os.X_OK))
        held.close()

    def test_place_executable_leaves_an_identical_file_alone(self):
        work = Path(tempfile.mkdtemp())
        source, target = work / "source", work / "core"
        source.write_text("same")
        run(f'place_executable "{source}" "{target}"')
        before = os.stat(target)
        self.assertIn("changed=0", run(f'place_executable "{source}" "{target}"'))
        self.assertEqual(os.stat(target).st_ino, before.st_ino)

    def test_place_executable_repairs_a_lost_execute_bit(self):
        work = Path(tempfile.mkdtemp())
        source, target = work / "source", work / "core"
        source.write_text("same")
        run(f'place_executable "{source}" "{target}"')
        target.chmod(0o644)
        self.assertIn("changed=1", run(f'place_executable "{source}" "{target}"'))
        self.assertTrue(os.access(target, os.X_OK))


if __name__ == "__main__":
    unittest.main()
