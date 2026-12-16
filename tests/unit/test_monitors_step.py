import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from generate import monitors
from tests.unit.helpers import REPO

LOGGED = """#!/bin/sh
echo "$(basename "$0") $*" >> "$FAKES/calls"
"""
SUDO = """#!/bin/sh
if [ "$1" = -n ]; then shift; exec "$@"; fi
echo "sudo $*" >> "$FAKES/calls"
exec "$@"
"""
HTOP = """#!/bin/sh
echo "htop $(cat "$FAKES/htop-version")"
"""


class Bench(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.fakes = self.root / "fakes"
        self.fakes.mkdir()
        for name, body in (("rpm", "#!/bin/sh\nexit 0\n"), ("sudo", SUDO), ("dnf", LOGGED), ("htop", HTOP)):
            (self.fakes / name).write_text(body)
            (self.fakes / name).chmod(0o755)
        (self.fakes / "calls").touch()
        (self.fakes / "htop-version").write_text("3.5.3\n")
        self.home = self.root / "home"
        self.home.mkdir()

    def run_step(self):
        script = (f'source "{REPO}/lib/common.sh"; source "{REPO}/steps/system/68-monitors.sh"; set -e; '
                  'ICHOR_TALLY=$(mktemp); step_main; echo "changed=$(tally changed)"')
        env = {**os.environ, "PATH": f"{self.fakes}:{os.environ['PATH']}", "FAKES": str(self.fakes), "ICHOR_REPO": str(REPO),
               "HOME": str(self.home), "XDG_CONFIG_HOME": str(self.home / ".config"), "XDG_STATE_HOME": str(self.home / ".state")}
        return subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=120)

    def succeed(self):
        result = self.run_step()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    @property
    def htoprc(self):
        return self.home / ".config" / "htop" / "htoprc"

    @property
    def btop(self):
        return self.home / ".config" / "btop"


class Htop(Bench):
    def test_first_run_places_htoprc(self):
        output = self.succeed()
        self.assertEqual(self.htoprc.read_text(), monitors.htoprc())
        self.assertIn("changed  ~/.config/htop/htoprc", output)

    def test_second_run_changes_nothing(self):
        self.succeed()
        again = self.succeed()
        self.assertIn("changed=0", again)
        self.assertIn("ok       ~/.config/htop/htoprc", again)

    def test_a_later_edit_of_the_users_is_kept(self):
        self.succeed()
        self.htoprc.write_text(self.htoprc.read_text() + "delay=5\n")
        self.assertIn("changed=0", self.succeed())
        self.assertIn("delay=5", self.htoprc.read_text())
        self.assertEqual(list(self.htoprc.parent.glob("*.ichor-backup-*")), [])

    def test_old_htop_is_refused_and_nothing_written(self):
        (self.fakes / "htop-version").write_text("3.4.1\n")
        result = self.run_step()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("3.5.0", result.stderr)
        self.assertFalse(self.htoprc.exists())


class Btop(Bench):
    def test_step_places_both_btop_files(self):
        output = self.succeed()
        self.assertEqual((self.btop / "btop.conf").read_text(), monitors.btop_conf())
        self.assertEqual((self.btop / "themes" / "ichor.theme").read_text(), monitors.btop_theme())
        self.assertIn("changed  ~/.config/btop/btop.conf", output)
        self.assertIn("changed  ~/.config/btop/themes/ichor.theme", output)

    def test_second_run_changes_nothing(self):
        self.succeed()
        again = self.succeed()
        self.assertIn("changed=0", again)
        self.assertIn("ok       ~/.config/btop/btop.conf", again)
        self.assertIn("ok       ~/.config/btop/themes/ichor.theme", again)

    def test_a_btop_the_user_edited_is_kept(self):
        self.succeed()
        (self.btop / "btop.conf").write_text("update_ms = 500\n")
        self.assertIn("changed=0", self.succeed())
        self.assertEqual((self.btop / "btop.conf").read_text(), "update_ms = 500\n")

    def test_btop_is_installed_with_htop(self):
        (self.fakes / "rpm").write_text("#!/bin/sh\nexit 1\n")
        self.succeed()
        self.assertIn("dnf install -y -q htop btop", (self.fakes / "calls").read_text())

    def test_old_htop_leaves_btop_alone_too(self):
        (self.fakes / "htop-version").write_text("3.4.1\n")
        self.run_step()
        self.assertFalse(self.btop.exists())


if __name__ == "__main__":
    unittest.main()
