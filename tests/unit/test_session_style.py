import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.unit.helpers import REPO
from tests.unit.test_kconfig import FAKE

LOGGING = """#!/bin/sh
echo "$(basename "$0") $*" >> "$FAKES/calls"
"""

BUSCTL = """#!/bin/sh
echo "busctl $*" >> "$FAKES/calls"
silent=$(cat "$FAKES/silent-pings" 2>/dev/null || echo 0)
if [ "$silent" -gt 0 ]; then
  echo $((silent - 1)) > "$FAKES/silent-pings"
  exit 1
fi
"""

PING = "busctl --user call org.kde.plasmashell /PlasmaShell org.freedesktop.DBus.Peer Ping"
RESET = "systemctl --user reset-failed plasma-plasmashell.service"
RESTART = "systemctl --user restart plasma-plasmashell.service"


class SessionStyle(unittest.TestCase):
    def setUp(self):
        self.fakes = Path(tempfile.mkdtemp())
        for tool in ("kreadconfig6", "kwriteconfig6"):
            (self.fakes / tool).write_text(FAKE.format(python=sys.executable))
        (self.fakes / "systemctl").write_text(LOGGING)
        (self.fakes / "busctl").write_text(BUSCTL)
        for tool in self.fakes.iterdir():
            tool.chmod(0o755)
        (self.fakes / "python3").symlink_to(sys.executable)
        self.state = Path(tempfile.mkdtemp()) / "ichor"
        self.state.mkdir()
        (self.state / "style.wanted").write_text("new\n")

    def run_step(self):
        script = (f'source "{REPO}/lib/common.sh"; source "{REPO}/steps/session/40-plasma-style.sh"; set -eu; '
                  'ICHOR_TALLY=$(mktemp); step_main')
        env = {**os.environ, "PATH": f"{self.fakes}:{os.environ['PATH']}", "FAKES": str(self.fakes), "ICHOR_REPO": str(REPO),
               "XDG_STATE_HOME": str(self.state.parent)}
        result = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def calls(self):
        path = self.fakes / "calls"
        return path.read_text().splitlines() if path.exists() else []

    def writes(self):
        return (self.fakes / "writes").read_text().splitlines()

    def test_an_applied_stamp_restarts_nothing(self):
        (self.state / "style.applied").write_text("new\n")
        self.assertIn("plasma style already applied to this session", self.run_step())
        self.assertEqual(self.calls(), [])

    def test_a_new_stamp_notifies_night_color_then_restarts_plasmashell_once(self):
        output = self.run_step()
        self.assertEqual(self.writes(), ["kwinrc|NightColor|Active notify", "kwinrc|NightColor|Mode notify",
                                         "kwinrc|NightColor|NightTemperature notify"])
        self.assertEqual(self.calls(), [RESET, RESTART, PING])
        self.assertIn("changed  plasma style applied to this session", output)
        self.assertEqual((self.state / "style.applied").read_text(), "new\n")

    def test_the_stamp_waits_until_plasmashell_answers(self):
        (self.fakes / "silent-pings").write_text("2\n")
        self.run_step()
        self.assertEqual(self.calls(), [RESET, RESTART, PING, PING, PING])
        self.assertTrue((self.state / "style.applied").exists())


if __name__ == "__main__":
    unittest.main()
