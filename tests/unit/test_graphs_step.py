import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from generate import graphs
from tests.unit.helpers import REPO

LOGGED = """#!/bin/sh
echo "$(basename "$0") $*" >> "$FAKES/calls"
"""
SUDO = """#!/bin/sh
if [ "$1" = -n ]; then shift; exec "$@"; fi
echo "sudo $*" >> "$FAKES/calls"
exec "$@"
"""
CAVA = """#!/bin/sh
echo "cava $(cat "$FAKES/cava-version")"
"""


class Bench(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.fakes = self.root / "fakes"
        self.fakes.mkdir()
        for name, body in (("rpm", "#!/bin/sh\nexit 0\n"), ("sudo", SUDO), ("dnf", LOGGED), ("cava", CAVA)):
            (self.fakes / name).write_text(body)
            (self.fakes / name).chmod(0o755)
        (self.fakes / "calls").touch()
        (self.fakes / "cava-version").write_text("0.10.2\n")
        self.home = self.root / "home"
        self.home.mkdir()
        self.shared = self.root / "shared"

    def run_step(self):
        script = (f'source "{REPO}/lib/common.sh"; source "{REPO}/steps/system/69-graphs.sh"; set -e; '
                  'ICHOR_TALLY=$(mktemp); step_main; echo "changed=$(tally changed)"')
        env = {**os.environ, "PATH": f"{self.fakes}:{os.environ['PATH']}", "ICHOR_REPO": str(REPO), "HOME": str(self.home),
               "XDG_CONFIG_HOME": str(self.home / ".config"), "XDG_STATE_HOME": str(self.home / ".state"),
               "ICHOR_GRAPHS_DIR": str(self.shared), "FAKES": str(self.fakes)}
        return subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=120)

    def succeed(self):
        result = self.run_step()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    @property
    def cava(self):
        return self.home / ".config" / "cava"

    @property
    def ichor_gp(self):
        return self.home / ".config" / "gnuplot" / "ichor.gp"


class Braille(Bench):
    def test_the_scripts_and_their_values_are_installed(self):
        self.succeed()
        for name in ("braille.py", "torus.py", "mesh.py"):
            self.assertEqual((self.shared / name).read_text(), (REPO / "graphs" / name).read_text(), name)
        self.assertEqual((self.shared / "chartvalues.py").read_text(), graphs.script_values())
        self.assertFalse((REPO / "graphs" / "chartvalues.py").exists())

    def test_links_into_bin(self):
        output = self.succeed()
        for name in ("torus.py", "mesh.py"):
            self.assertEqual(os.readlink(self.home / "bin" / name), str(self.shared / name))
            self.assertIn(f"changed  ~/bin/{name}", output)
        again = self.succeed()
        self.assertIn("changed=0", again)
        self.assertIn("ok       ~/bin/torus.py", again)

    def test_a_users_own_torus_is_left_alone(self):
        (self.home / "bin").mkdir()
        (self.home / "bin" / "torus.py").write_text("print('mine')\n")
        output = self.succeed()
        self.assertEqual((self.home / "bin" / "torus.py").read_text(), "print('mine')\n")
        self.assertFalse((self.home / "bin" / "torus.py").is_symlink())
        self.assertIn("ok       ~/bin/torus.py is yours; left alone", output)
        self.assertTrue((self.home / "bin" / "mesh.py").is_symlink())

    def test_the_installed_torus_runs_from_the_link(self):
        self.succeed()
        result = subprocess.run([sys.executable, str(self.home / "bin" / "torus.py"), "--size", "20x6"], capture_output=True,
                                text=True, timeout=30, cwd=self.root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("40 × 24 dots", result.stdout)


class Cava(Bench):
    def test_three_files_are_placed_and_a_second_run_is_ok(self):
        output = self.succeed()
        for variant in graphs.CAVA_VARIANTS:
            self.assertEqual((self.cava / variant).read_text(), graphs.cava_config(variant), variant)
            self.assertIn(f"changed  ~/.config/cava/{variant}", output)
        again = self.succeed()
        self.assertIn("changed=0", again)
        for variant in graphs.CAVA_VARIANTS:
            self.assertIn(f"ok       ~/.config/cava/{variant}", again)

    def test_a_config_the_user_edited_is_kept(self):
        self.succeed()
        (self.cava / "config").write_text("[general]\nbars = 20\n")
        self.assertIn("changed=0", self.succeed())
        self.assertEqual((self.cava / "config").read_text(), "[general]\nbars = 20\n")

    def test_cava_is_installed_when_missing(self):
        (self.fakes / "rpm").write_text("#!/bin/sh\nexit 1\n")
        self.succeed()
        self.assertIn("dnf install -y -q cava", (self.fakes / "calls").read_text())

    def test_another_series_is_refused_and_nothing_written(self):
        (self.fakes / "cava-version").write_text("0.11.0\n")
        result = self.run_step()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("0.10.x", result.stderr)
        self.assertIn("0.11.0", result.stderr)
        self.assertFalse(self.cava.exists())
        self.assertFalse(self.ichor_gp.exists())
        self.assertFalse(self.shared.exists())

    def test_a_patch_release_of_the_series_is_fine(self):
        (self.fakes / "cava-version").write_text("0.10.7\n")
        self.assertEqual(self.run_step().returncode, 0)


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
