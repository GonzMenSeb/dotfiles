import json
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


class SessionLook(unittest.TestCase):
    def setUp(self):
        self.fakes = Path(tempfile.mkdtemp())
        for tool in ("kreadconfig6", "kwriteconfig6"):
            (self.fakes / tool).write_text(FAKE.format(python=sys.executable))
        for tool in ("plasma-apply-colorscheme", "plasma-apply-cursortheme", "plasma-changeicons", "busctl", "dbus-send"):
            (self.fakes / tool).write_text(LOGGING)
        for tool in self.fakes.iterdir():
            tool.chmod(0o755)
        (self.fakes / "python3").symlink_to(sys.executable)
        self.state = Path(tempfile.mkdtemp())
        (self.state / "ichor").mkdir()
        (self.state / "ichor/look.wanted").write_text("new\n")

    def run_step(self, config):
        (self.fakes / "kconfig.json").write_text(json.dumps(config))
        script = (f'source "{REPO}/lib/common.sh"; source "{REPO}/steps/session/30-look.sh"; set -e; '
                  'ICHOR_TALLY=$(mktemp); step_main')
        env = {**os.environ, "PATH": f"{self.fakes}:{os.environ['PATH']}", "FAKES": str(self.fakes), "ICHOR_REPO": str(REPO),
               "XDG_STATE_HOME": str(self.state), "PLASMA_CHANGEICONS": str(self.fakes / "plasma-changeicons")}
        result = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return (self.fakes / "calls").read_text().splitlines()

    def store(self):
        return json.loads((self.fakes / "kconfig.json").read_text())

    def test_names_written_by_the_system_part_are_still_applied_live(self):
        calls = self.run_step({"kdeglobals|General|ColorScheme": "Ichor", "kcminputrc|Mouse|cursorTheme": "Bibata-Modern-Classic",
                               "kdeglobals|Icons|Theme": "Ichor"})
        self.assertEqual([c for c in calls if c.startswith("plasma-apply-colorscheme")],
                         ["plasma-apply-colorscheme BreezeDark", "plasma-apply-colorscheme Ichor"])
        self.assertEqual([c for c in calls if c.startswith("plasma-apply-cursortheme")],
                         ["plasma-apply-cursortheme breeze_cursors", "plasma-apply-cursortheme Bibata-Modern-Classic"])
        self.assertEqual([c for c in calls if c.startswith("plasma-changeicons")], ["plasma-changeicons breeze", "plasma-changeicons Ichor"])

    def test_loaded_effects_reread_their_settings(self):
        calls = [c for c in self.run_step({}) if "Effect" in c]
        for effect in ("better_blur_dx", "kwin4_effect_shapecorners"):
            load = next(i for i, c in enumerate(calls) if c.endswith(f"loadEffect s {effect}") and "unload" not in c)
            reconfigure = next(i for i, c in enumerate(calls) if c.endswith(f"reconfigureEffect s {effect}"))
            self.assertLess(load, reconfigure, calls)

    def test_an_accent_colour_cannot_override_the_scheme(self):
        self.run_step({"kdeglobals|General|AccentColor": "0,170,255"})
        self.assertNotIn("kdeglobals|General|AccentColor", self.store())


if __name__ == "__main__":
    unittest.main()
