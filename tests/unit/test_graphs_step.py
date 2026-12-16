import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from generate import graphs
from tests.unit.helpers import REPO

SUDO = """#!/bin/sh
if [ "$1" = -n ]; then shift; exec "$@"; fi
exec "$@"
"""


class Bench(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.fakes = self.root / "fakes"
        self.fakes.mkdir()
        (self.fakes / "sudo").write_text(SUDO)
        (self.fakes / "sudo").chmod(0o755)
        self.home = self.root / "home"
        self.home.mkdir()
        self.shared = self.root / "shared"

    def run_step(self):
        script = (f'source "{REPO}/lib/common.sh"; source "{REPO}/steps/system/69-graphs.sh"; set -e; '
                  'ICHOR_TALLY=$(mktemp); step_main; echo "changed=$(tally changed)"')
        env = {**os.environ, "PATH": f"{self.fakes}:{os.environ['PATH']}", "ICHOR_REPO": str(REPO), "HOME": str(self.home),
               "XDG_CONFIG_HOME": str(self.home / ".config"), "XDG_STATE_HOME": str(self.home / ".state"),
               "ICHOR_GRAPHS_DIR": str(self.shared)}
        return subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=120)

    def succeed(self):
        result = self.run_step()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    @property
    def ichor_gp(self):
        return self.home / ".config" / "gnuplot" / "ichor.gp"


class Gnuplot(Bench):
    def test_first_run_places_ichor_gp_and_the_samples(self):
        output = self.succeed()
        self.assertEqual(self.ichor_gp.read_text(), graphs.ichor_gp())
        self.assertEqual((self.shared / "latency.gp").read_text(), graphs.latency_gp())
        self.assertEqual((self.shared / "p95.dat").read_text(), graphs.p95_dat())
        self.assertIn("changed  Ichor graph samples", output)
        self.assertIn("changed  ~/.config/gnuplot/ichor.gp", output)

    def test_second_run_changes_nothing(self):
        self.succeed()
        again = self.succeed()
        self.assertIn("changed=0", again)
        self.assertIn("ok       Ichor graph samples", again)
        self.assertIn("ok       ~/.config/gnuplot/ichor.gp", again)

    def test_a_later_edit_of_the_users_is_kept(self):
        self.succeed()
        self.ichor_gp.write_text("set terminal qt\n")
        self.assertIn("changed=0", self.succeed())
        self.assertEqual(self.ichor_gp.read_text(), "set terminal qt\n")
        self.assertEqual(list(self.ichor_gp.parent.glob("*.ichor-backup-*")), [])

    def test_the_samples_are_world_readable(self):
        self.succeed()
        for name in ("latency.gp", "p95.dat"):
            self.assertTrue((self.shared / name).stat().st_mode & 0o004, name)


if __name__ == "__main__":
    unittest.main()
