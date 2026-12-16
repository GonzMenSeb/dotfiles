import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.unit.helpers import REPO, run_install

SYSTEM_STEP = 'source "$ICHOR_REPO/steps/system/60-launcher.sh"'
LOGGING = """#!/bin/sh
echo "$(basename "$0") $*" >> "$FAKES/calls"
"""


def fake_tools(names, scripts=None):
    fakes = Path(tempfile.mkdtemp())
    for name in names:
        (fakes / name).write_text((scripts or {}).get(name, LOGGING))
        (fakes / name).chmod(0o755)
    (fakes / "python3").symlink_to(sys.executable)
    return fakes


def run_session_step(home, fakes):
    script = (f'source "{REPO}/lib/common.sh"; source "{REPO}/steps/session/60-launcher.sh"; set -eu; '
              'ICHOR_TALLY=$(mktemp); step_main')
    env = {**os.environ, "PATH": f"{fakes}:{os.environ['PATH']}", "FAKES": str(fakes), "ICHOR_REPO": str(REPO), "HOME": str(home),
           "XDG_STATE_HOME": str(home / ".local/state"), "XDG_DATA_HOME": str(home / ".local/share"),
           "XDG_CONFIG_HOME": str(home / ".config")}
    result = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout


def calls(fakes):
    log = fakes / "calls"
    return log.read_text().splitlines() if log.exists() else []


class SystemStep(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.fakes = fake_tools([])

    def install(self):
        env = {"HOME": str(self.home), "XDG_STATE_HOME": str(self.home / ".local/state"),
               "XDG_DATA_HOME": str(self.home / ".local/share"), "PATH": f"{self.fakes}:{os.environ['PATH']}"}
        result = run_install("--system", steps={"system/60-launcher.sh": SYSTEM_STEP}, env=env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def test_install_is_idempotent(self):
        wanted = self.home / ".local/state/ichor/launcher.wanted"
        first = self.install()
        self.assertIn("changed  plasmoid org.ichor.launcher", first)
        text = wanted.read_text()
        self.assertRegex(text, r"^plasmoid [0-9a-f]{64}\n$")
        installed = self.home / ".local/share/plasma/plasmoids/org.ichor.launcher"
        self.assertTrue((installed / "contents/ui/Chart.qml").is_file())
        self.assertTrue((installed / "contents/images/mark.svg").is_file())
        self.assertIn("ichor: system changed=0", self.install())
        self.assertEqual(wanted.read_text(), text)

    def test_the_stamp_follows_the_staged_files(self):
        self.install()
        wanted = self.home / ".local/state/ichor/launcher.wanted"
        before = wanted.read_text()
        (self.home / ".local/share/plasma/plasmoids/org.ichor.launcher/contents/ui/Chart.qml").write_text("stale\n")
        self.assertIn("changed  plasmoid org.ichor.launcher", self.install())
        self.assertEqual(wanted.read_text(), before)


class SessionStep(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.state = self.home / ".local/state/ichor"
        self.state.mkdir(parents=True)
        self.fakes = fake_tools(["systemctl"])

    def test_plasmashell_restarts_only_when_the_plasmoid_changed(self):
        (self.state / "launcher.wanted").write_text("plasmoid new\n")
        (self.state / "launcher.applied").write_text("plasmoid old\n")
        output = run_session_step(self.home, self.fakes)
        self.assertEqual(calls(self.fakes), ["systemctl --user restart plasma-plasmashell.service"])
        self.assertIn("changed  launcher applied to this session", output)
        self.assertEqual((self.state / "launcher.applied").read_text(), "plasmoid new\n")
        run_session_step(self.home, self.fakes)
        self.assertEqual(len(calls(self.fakes)), 1)

    def test_a_first_login_applies_the_plasmoid(self):
        (self.state / "launcher.wanted").write_text("plasmoid new\n")
        run_session_step(self.home, self.fakes)
        self.assertEqual(calls(self.fakes), ["systemctl --user restart plasma-plasmashell.service"])

    def test_nothing_wanted_does_nothing(self):
        self.assertIn("ok       launcher already applied", run_session_step(self.home, self.fakes))
        self.assertEqual(calls(self.fakes), [])


if __name__ == "__main__":
    unittest.main()
