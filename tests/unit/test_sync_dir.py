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


class ContentHash(unittest.TestCase):
    def tree(self):
        root = Path(tempfile.mkdtemp())
        (root / "symbolic").mkdir()
        (root / "symbolic" / "ichor-bell.svg").write_text("#d9cfcf")
        (root / "symbolic" / "notifications.svg").symlink_to("ichor-bell.svg")
        (root / "index.theme").write_text("[Icon Theme]")
        return root

    def content_hash(self, directory):
        script = f'source "{REPO}/lib/common.sh"; set -eu; content_hash "{directory}"'
        result = subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stdout, r"^[0-9a-f]{64}\n$")
        return result.stdout

    def test_same_contents_anywhere_give_the_same_hash(self):
        self.assertEqual(self.content_hash(self.tree()), self.content_hash(self.tree()))

    def test_a_same_size_edit_changes_the_hash(self):
        tree = self.tree()
        before = self.content_hash(tree)
        (tree / "symbolic" / "ichor-bell.svg").write_text("#00ff00")
        self.assertNotEqual(self.content_hash(tree), before)

    def test_a_retargeted_link_changes_the_hash(self):
        tree = self.tree()
        before = self.content_hash(tree)
        (tree / "symbolic" / "ichor-bolt.svg").write_text("#d9cfcf")
        with_bolt = self.content_hash(tree)
        (tree / "symbolic" / "notifications.svg").unlink()
        (tree / "symbolic" / "notifications.svg").symlink_to("ichor-bolt.svg")
        self.assertNotIn(self.content_hash(tree), (before, with_bolt))


if __name__ == "__main__":
    unittest.main()


class StageDir(unittest.TestCase):
    def stage(self, fresh, kept):
        script = f'source "{REPO}/lib/common.sh"; set -eu; stage_dir "{fresh}" "{kept}"'
        result = subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    def tree(self, text):
        root = Path(tempfile.mkdtemp()) / "package"
        (root / "contents").mkdir(parents=True)
        (root / "contents" / "main.qml").write_text(text)
        return root

    def test_the_same_content_leaves_the_kept_copy_untouched(self):
        kept = Path(tempfile.mkdtemp()) / "state" / "package"
        self.stage(self.tree("a"), kept)
        os.utime(kept / "contents" / "main.qml", (1, 1))
        os.utime(kept, (1, 1))
        self.stage(self.tree("a"), kept)
        self.assertEqual((os.stat(kept).st_mtime, os.stat(kept / "contents" / "main.qml").st_mtime), (1, 1))

    def test_a_change_replaces_the_kept_copy(self):
        kept = Path(tempfile.mkdtemp()) / "state" / "package"
        self.stage(self.tree("a"), kept)
        self.stage(self.tree("b"), kept)
        self.assertEqual((kept / "contents" / "main.qml").read_text(), "b")
