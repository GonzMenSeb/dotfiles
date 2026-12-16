import hashlib
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.unit.helpers import REPO


class UserConf(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.state = self.home / "state"
        self.source = self.home / "generated"
        self.target = self.home / ".config" / "htop" / "htoprc"

    def run_bash(self, body):
        script = f'source "{REPO}/lib/common.sh"; source "{REPO}/lib/userconf.sh"; ICHOR_TALLY=$(mktemp); {body}'
        env = {**os.environ, "HOME": str(self.home), "XDG_STATE_HOME": str(self.state)}
        return subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=30, env=env)

    def place(self, content=None, target=None, mode=None):
        if content is not None:
            self.source.write_text(content)
        result = self.run_bash(f'place_user_config "{self.source}" "{target or self.target}" {mode or ""}')
        return result

    def outcome(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.split()[0]

    def backups(self, target=None):
        target = target or self.target
        return sorted(target.parent.glob(target.name + ".ichor-backup-*"))

    def test_first_write_into_an_empty_home(self):
        result = self.place("generated\n")
        self.assertEqual(self.outcome(result), "changed")
        self.assertIn("~/.config/htop/htoprc", result.stdout)
        self.assertEqual(self.target.read_text(), "generated\n")
        self.assertEqual(self.target.stat().st_mode & 0o777, 0o644)
        stamp = self.state / "ichor" / "files" / hashlib.sha256(str(self.target).encode()).hexdigest()
        self.assertEqual(stamp.read_text().strip(), hashlib.sha256(b"generated\n").hexdigest())
        self.assertEqual(self.backups(), [])

    def test_the_mode_argument_is_applied(self):
        self.place("#!/bin/sh\n", mode="755")
        self.assertEqual(self.target.stat().st_mode & 0o777, 0o755)

    def test_second_run_changes_nothing(self):
        self.place("generated\n")
        before = self.target.stat().st_mtime_ns
        self.assertEqual(self.outcome(self.place()), "ok")
        self.assertEqual(self.target.stat().st_mtime_ns, before)
        self.assertEqual(self.backups(), [])

    def test_existing_file_is_backed_up_once_then_replaced(self):
        self.target.parent.mkdir(parents=True)
        self.target.write_text("mine\n")
        self.assertEqual(self.outcome(self.place("generated\n")), "changed")
        self.assertEqual(self.target.read_text(), "generated\n")
        backups = self.backups()
        self.assertEqual([path.read_text() for path in backups], ["mine\n"])
        self.assertEqual(self.outcome(self.place()), "ok")
        self.assertEqual(self.backups(), backups)

    def test_an_existing_file_with_the_wanted_content_is_not_backed_up(self):
        self.target.parent.mkdir(parents=True)
        self.target.write_text("generated\n")
        self.assertEqual(self.outcome(self.place("generated\n")), "ok")
        self.assertEqual(self.backups(), [])

    def test_a_later_user_edit_is_kept(self):
        self.place("generated\n")
        self.target.write_text("edited\n")
        self.assertEqual(self.outcome(self.place()), "ok")
        self.assertEqual(self.target.read_text(), "edited\n")
        self.assertEqual(self.backups(), [])

    def test_new_generated_content_is_written_again_with_a_backup_of_the_edit(self):
        self.place("generated\n")
        self.target.write_text("edited\n")
        self.assertEqual(self.outcome(self.place("generated v2\n")), "changed")
        self.assertEqual(self.target.read_text(), "generated v2\n")
        self.assertEqual([path.read_text() for path in self.backups()], ["edited\n"])
        self.assertEqual(self.outcome(self.place()), "ok")

    def test_a_symlinked_config_keeps_its_link(self):
        theirs = self.home / "dotfiles" / "htoprc"
        theirs.parent.mkdir()
        theirs.write_text("theirs\n")
        self.target.parent.mkdir(parents=True)
        self.target.symlink_to(theirs)
        self.assertEqual(self.outcome(self.place("generated\n")), "changed")
        self.assertTrue(self.target.is_symlink())
        self.assertEqual(os.readlink(self.target), str(theirs))
        self.assertEqual(theirs.read_text(), "generated\n")
        backups = self.backups()
        self.assertEqual([(path.is_symlink(), path.read_text()) for path in backups], [(False, "theirs\n")])
        theirs.write_text("their later edit\n")
        self.assertEqual(self.outcome(self.place()), "ok")
        self.assertEqual(theirs.read_text(), "their later edit\n")
        self.assertEqual(self.backups(), backups)

    def test_a_deleted_file_comes_back(self):
        self.place("generated\n")
        self.target.unlink()
        self.assertEqual(self.outcome(self.place()), "changed")
        self.assertEqual(self.target.read_text(), "generated\n")
        self.assertEqual(self.backups(), [])

    @unittest.skipIf(os.getuid() == 0, "root writes anywhere")
    def test_unwritable_target_is_reported(self):
        self.target.parent.mkdir(parents=True)
        self.target.parent.chmod(0o555)
        self.addCleanup(self.target.parent.chmod, 0o755)
        result = self.place("generated\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("~/.config/htop/htoprc", result.stderr)
        self.assertFalse(self.target.exists())
        self.assertFalse((self.state / "ichor").exists())

    @unittest.skipIf(os.getuid() == 0, "root writes anywhere")
    def test_unwritable_existing_file_is_left_untouched(self):
        self.target.parent.mkdir(parents=True)
        self.target.write_text("mine\n")
        self.target.chmod(0o444)
        result = self.place("generated\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("~/.config/htop/htoprc", result.stderr)
        self.assertEqual(self.target.read_text(), "mine\n")
        self.assertEqual(self.backups(), [])
        self.assertFalse((self.state / "ichor").exists())

    def link(self, link):
        return self.run_bash(f'link_user_file "{self.source}" "{link}"')

    def test_link_user_file_cases(self):
        link = self.home / "bin" / "torus.py"
        self.assertEqual(self.outcome(self.link(link)), "changed")
        self.assertEqual(os.readlink(link), str(self.source))
        self.assertEqual(self.outcome(self.link(link)), "ok")
        own = self.home / "bin" / "mesh.py"
        own.write_text("mine\n")
        result = self.link(own)
        self.assertEqual(self.outcome(result), "ok")
        self.assertIn("~/bin/mesh.py is yours; left alone", result.stdout)
        self.assertEqual((own.is_symlink(), own.read_text()), (False, "mine\n"))
        elsewhere = self.home / "bin" / "braille.py"
        elsewhere.symlink_to(self.home / "somewhere")
        self.assertIn("is yours", self.link(elsewhere).stdout)
        self.assertEqual(os.readlink(elsewhere), str(self.home / "somewhere"))


if __name__ == "__main__":
    unittest.main()
