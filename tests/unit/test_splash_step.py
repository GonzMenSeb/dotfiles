import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.unit.helpers import REPO
from tests.unit.test_kconfig import FAKE
from tests.unit.test_lockscreen_step import LOGGING, RSVG, tree

PACKAGE, EFFECT = "org.ichor.desktop", "ichor_login"
SWAP = ["busctl --user call org.kde.KWin /Effects org.kde.kwin.Effects unloadEffect s login",
        "busctl --user call org.kde.KWin /Effects org.kde.kwin.Effects loadEffect s ichor_login",
        "busctl --user call org.kde.KWin /Effects org.kde.kwin.Effects reconfigureEffect s ichor_login"]


class Steps(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.fakes = self.root / "fakes"
        self.fakes.mkdir()
        tools = {"sudo": '#!/bin/sh\n[ "$1" = -n ] && shift\nexec "$@"\n', "rpm": "#!/bin/sh\nexit 0\n", "dnf": LOGGING,
                 "restorecon": LOGGING, "busctl": LOGGING, "rsvg-convert": RSVG,
                 "kreadconfig6": FAKE.format(python=sys.executable), "kwriteconfig6": FAKE.format(python=sys.executable)}
        for name, body in tools.items():
            (self.fakes / name).write_text(body)
            (self.fakes / name).chmod(0o755)
        (self.fakes / "python3").symlink_to(sys.executable)
        self.calls = self.root / "calls"
        self.look_and_feel, self.effects, self.state = self.root / "look-and-feel", self.root / "effects", self.root / "state" / "ichor"
        self.env = {**os.environ, "PATH": f"{self.fakes}:{os.environ['PATH']}", "ICHOR_REPO": str(REPO), "CALLS": str(self.calls),
                    "FAKES": str(self.fakes), "HOME": str(self.root / "home"), "XDG_STATE_HOME": str(self.root / "state"),
                    "ICHOR_LOCAL_LOOK_AND_FEEL": str(self.look_and_feel), "ICHOR_LOCAL_EFFECTS": str(self.effects)}

    def start_step(self, part):
        tally = self.root / f"tally-{part}"
        script = (f'source "{REPO}/lib/common.sh"; source "{REPO}/steps/{part}/47-splash.sh"; set -eu; '
                  f'ICHOR_TALLY="{tally}"; : >"$ICHOR_TALLY"; step_main')
        return subprocess.run(["bash", "-c", script], env=self.env, capture_output=True, text=True, timeout=120), tally

    def run_step(self, part):
        result, tally = self.start_step(part)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout, tally.read_text().split()

    def calls_made(self):
        return self.calls.read_text().splitlines() if self.calls.exists() else []

    def store(self):
        return json.loads((self.fakes / "kconfig.json").read_text())

    def test_first_run_places_the_package_the_effect_and_the_keys(self):
        output, _ = self.run_step("system")
        package = self.look_and_feel / PACKAGE
        self.assertTrue((package / "metadata.json").is_file())
        self.assertTrue((package / "contents" / "splash" / "Splash.qml").is_file())
        self.assertEqual((package / "contents" / "splash" / "images" / "grain.png").read_text(), "png")
        self.assertTrue((self.effects / EFFECT / "contents" / "code" / "main.js").is_file())
        self.assertEqual(self.store(), {"ksplashrc|KSplash|Engine": "KSplashQML", "ksplashrc|KSplash|Theme": PACKAGE,
                                        "kwinrc|Plugins|loginEnabled": "false", "kwinrc|Plugins|ichor_loginEnabled": "true"})
        calls = self.calls_made()
        for path in (package, self.effects / EFFECT):
            self.assertTrue(any(call.startswith("restorecon -R") and str(path) in call for call in calls), path)
        self.assertIn(f"changed  splash package {PACKAGE}", output)
        self.assertIn(f"changed  login effect {EFFECT}", output)

    def test_the_global_theme_is_never_applied_and_no_lookandfeel_key_is_written(self):
        self.run_step("system")
        self.assertFalse(any(slot.startswith(("kdeglobals", "plasmarc", "kcminputrc")) or "LookAndFeelPackage" in slot for slot in self.store()))

    def test_the_build_is_staged_in_the_state_directory(self):
        self.run_step("system")
        self.assertEqual(tree(self.state / "build" / PACKAGE), tree(self.look_and_feel / PACKAGE))
        self.assertEqual(tree(self.state / "build" / EFFECT), tree(self.effects / EFFECT))

    def test_second_splash_step_changes_nothing(self):
        self.run_step("system")
        before = len(self.calls_made())
        stamp = (self.state / "splash.wanted").read_text()
        output, tally = self.run_step("system")
        self.assertNotIn("changed", output)
        self.assertNotIn("changed", tally)
        self.assertEqual(self.calls_made()[before:], [])
        self.assertEqual((self.state / "splash.wanted").read_text(), stamp)

    def test_a_drifted_package_is_synced_and_relabelled_and_the_stamp_is_unchanged(self):
        self.run_step("system")
        stamp = (self.state / "splash.wanted").read_text()
        (self.look_and_feel / PACKAGE / "contents" / "splash" / "Splash.qml").write_text("drifted")
        before = len(self.calls_made())
        output, _ = self.run_step("system")
        self.assertIn(f"changed  splash package {PACKAGE}", output)
        later = self.calls_made()[before:]
        self.assertEqual([call.split()[0] for call in later], ["restorecon"])
        self.assertIn(str(self.look_and_feel / PACKAGE), later[0])
        self.assertEqual((self.state / "splash.wanted").read_text(), stamp)

    def test_session_step_swaps_effects_once(self):
        self.run_step("system")
        output, tally = self.run_step("session")
        self.assertEqual([call for call in self.calls_made() if call.startswith("busctl")], SWAP)
        self.assertIn("changed  splash fade swapped", output)
        self.assertEqual(tally, ["changed"])
        self.assertEqual((self.state / "splash.applied").read_text(), (self.state / "splash.wanted").read_text())
        before = len(self.calls_made())
        output, tally = self.run_step("session")
        self.assertEqual(self.calls_made()[before:], [])
        self.assertIn("ok       splash fade already swapped", output)
        self.assertEqual(tally, ["ok"])

    def test_session_step_swaps_again_after_the_package_changes(self):
        self.run_step("system")
        self.run_step("session")
        (self.state / "splash.wanted").write_text("a newer build\n")
        before = len(self.calls_made())
        self.run_step("session")
        self.assertEqual(self.calls_made()[before:], SWAP)

    def test_session_step_without_a_system_step_does_nothing(self):
        output, tally = self.run_step("session")
        self.assertEqual(self.calls_made(), [])
        self.assertEqual(tally, ["ok"])
        self.assertIn("ok       splash fade already swapped", output)

    def test_a_failing_compositor_call_fails_the_step_and_keeps_the_swap_pending(self):
        self.run_step("system")
        (self.fakes / "busctl").write_text("#!/bin/sh\nexit 1\n")
        result, _ = self.start_step("session")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.state / "splash.applied").exists())


if __name__ == "__main__":
    unittest.main()
