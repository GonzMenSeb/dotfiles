import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from generate import greeter, png
from generate.chart import load_surface
from tests.unit.helpers import REPO
from tests.unit.test_kconfig import FAKE

LOCK = load_surface("lock")
SHELL = "org.ichor.lockscreen"
LOGGING = """#!/bin/sh
echo "$(basename "$0") $*" >> "$CALLS"
"""
RSVG = """#!/bin/sh
cat >/dev/null
while [ $# -gt 0 ]; do
  case $1 in -o) out=$2; shift 2 ;; *) shift ;; esac
done
printf 'png' > "$out"
"""
BROKEN_SYSTEMCTL = """#!/bin/sh
echo "$(basename "$0") $*" >> "$CALLS"
exit 1
"""


def tree(root):
    return {str(path.relative_to(root)): path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file()}


class Package(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.package = Path(tempfile.mkdtemp()) / SHELL
        greeter.build_lockscreen(cls.package, SHELL)
        cls.lockscreen = cls.package / "contents" / "lockscreen"

    def test_package_metadata_is_a_shell_with_the_desktop_fallback(self):
        metadata = json.loads((self.package / "metadata.json").read_text())
        self.assertEqual(metadata, {"KPackageStructure": "Plasma/Shell", "KPlugin": {"Id": SHELL, "Name": "Ichor lock screen"},
                                    "X-Plasma-APIVersion": "2", "X-Plasma-FallbackPackage": "org.kde.plasma.desktop"})

    def test_package_holds_only_the_lock_screen(self):
        self.assertEqual(sorted(path.name for path in self.package.iterdir()), ["contents", "metadata.json"])
        self.assertEqual([path.name for path in (self.package / "contents").iterdir()], ["lockscreen"])

    def test_lockscreen_qml_keeps_the_kscreenlocker_contract(self):
        text = (self.lockscreen / "LockScreen.qml").read_text()
        for needle in ("viewVisible", "property string notification", "property bool locked", "signal clearPassword",
                       "signal notificationRepeated", "authenticator.respond(", "authenticator.startAuthenticating()",
                       "authenticator.stopAuthenticating()", "Qt.quit()", "onSucceeded", "onFailed(kind)"):
            self.assertIn(needle, text, needle)

    def test_the_pill_stays_focusable_on_screens_the_pointer_has_not_entered(self):
        text = (self.lockscreen / "LockScreen.qml").read_text()
        pill = text[text.index("GlassPill {"):text.index("TextInput {")]
        self.assertIn("opacity: activeScreen.active", pill)
        self.assertNotIn("visible:", pill)

    def test_a_failed_noninteractive_authenticator_does_not_clear_the_password(self):
        text = (self.lockscreen / "LockScreen.qml").read_text()
        failed = text[text.index("function onFailed(kind)"):text.index("function onSucceeded()")]
        self.assertLess(failed.index("kind !== 0"), failed.index("clearPassword"))

    def test_qml_uses_only_metrics_the_package_defines(self):
        defined = set(re.findall(r"readonly property \w+ (\w+):", (self.lockscreen / "Metrics.qml").read_text()))
        self.assertEqual(defined, set(greeter.lock_metrics()))
        for qml in self.lockscreen.glob("*.qml"):
            if qml.name != "Metrics.qml":
                self.assertLessEqual(set(re.findall(r"\bMetrics\.(\w+)", qml.read_text())), defined, qml.name)

    def test_qmldir_lists_the_singleton_and_every_kit_type_but_not_the_main_script(self):
        listed = (self.lockscreen / "qmldir").read_text().splitlines()
        self.assertEqual(listed[0], "singleton Metrics 1.0 Metrics.qml")
        types = {line.split()[0] for line in listed[1:]}
        self.assertGreaterEqual(types, {"Backdrop", "GlassPill", "CssText", "Glyph"})
        self.assertNotIn("LockScreen", types)

    def test_every_asset_the_qml_names_ships_or_is_the_rendered_grain(self):
        named = {match for qml in self.lockscreen.glob("*.qml") for match in re.findall(r'"((?:glyphs|images)/[^"]+|[\w-]+\.jpg)"', qml.read_text())}
        missing = {path for path in named if not (self.lockscreen / path).exists()}
        self.assertEqual(missing, {"images/grain.png"})
        self.assertTrue((self.lockscreen / "images" / "grain.svg").is_file())

    def test_the_pill_chevron_is_baked_in_the_chart_colour(self):
        self.assertIn(f'stroke="{LOCK["lock.password.submit.color.ivory"]}"', (self.lockscreen / "glyphs" / "chev.svg").read_text())

    def test_the_clock_images_ship_with_the_glow_and_the_pill_shadow_sized_by_the_metrics(self):
        metrics = greeter.lock_metrics()
        width, height, _ = png.decode((self.lockscreen / "images" / "colon-dot.png").read_bytes())
        self.assertEqual((width, height), (metrics["colonDot"] + 2 * metrics["colonGlow"],) * 2)
        width, height, _ = png.decode((self.lockscreen / "images" / "pill-shadow.png").read_bytes())
        self.assertEqual(width, metrics["pillWidth"] + 2 * metrics["pillShadowLeft"])
        self.assertGreater(height, metrics["pillHeight"] + metrics["pillShadowTop"])

    def test_lock_settings_floor_is_abyss(self):
        rows = [(row.file, row.group, row.key, row.value) for row in greeter.lock_settings()]
        red, green, blue = (int(LOCK["lock.wallpaper.floor_fill"][index:index + 2], 16) for index in (1, 3, 5))
        self.assertEqual(rows, [("kscreenlockerrc", "Greeter", "WallpaperPlugin", "org.kde.color"),
                                ("kscreenlockerrc", "Greeter/Wallpaper/org.kde.color/General", "Color", f"{red},{green},{blue}")])
        self.assertEqual(rows[1][3], "6,5,6")

    def test_a_rebuild_is_byte_identical_and_replaces_what_was_there(self):
        other = Path(tempfile.mkdtemp()) / SHELL
        (other / "stale").mkdir(parents=True)
        greeter.build_lockscreen(other, SHELL)
        self.assertFalse((other / "stale").exists())
        self.assertEqual(tree(other), tree(self.package))

    def test_the_command_line_builds_the_package_and_prints_the_settings(self):
        target = Path(tempfile.mkdtemp()) / SHELL
        built = subprocess.run([sys.executable, "-m", "generate.greeter", "--lockscreen", str(target), "--shell-id", SHELL],
                               cwd=REPO, capture_output=True, text=True, timeout=60)
        self.assertEqual(built.returncode, 0, built.stderr)
        self.assertEqual(tree(target), tree(self.package))
        printed = subprocess.run([sys.executable, "-m", "generate.greeter", "--lock-settings"], cwd=REPO, capture_output=True, text=True, timeout=60)
        self.assertEqual(printed.stdout.splitlines()[1], "kscreenlockerrc\tGreeter/Wallpaper/org.kde.color/General\tColor\t6,5,6")


class Steps(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.fakes = self.root / "fakes"
        self.fakes.mkdir()
        tools = {"sudo": '#!/bin/sh\n[ "$1" = -n ] && shift\nexec "$@"\n', "rpm": "#!/bin/sh\nexit 0\n", "dnf": LOGGING,
                 "restorecon": LOGGING, "systemctl": LOGGING, "rsvg-convert": RSVG,
                 "kreadconfig6": FAKE.format(python=sys.executable), "kwriteconfig6": FAKE.format(python=sys.executable)}
        for name, body in tools.items():
            (self.fakes / name).write_text(body)
            (self.fakes / name).chmod(0o755)
        (self.fakes / "python3").symlink_to(sys.executable)
        self.calls = self.root / "calls"
        self.shells, self.config, self.proc = self.root / "shells", self.root / "config", self.root / "proc"
        self.env = {**os.environ, "PATH": f"{self.fakes}:{os.environ['PATH']}", "ICHOR_REPO": str(REPO), "CALLS": str(self.calls),
                    "FAKES": str(self.fakes), "HOME": str(self.root / "home"), "XDG_CONFIG_HOME": str(self.config),
                    "XDG_STATE_HOME": str(self.root / "state"),
                    "ICHOR_LOCAL_SHELLS": str(self.shells), "ICHOR_PROC": str(self.proc)}

    def run_step(self, part, env=None):
        tally = self.root / f"tally-{part}"
        script = (f'source "{REPO}/lib/common.sh"; source "{REPO}/steps/{part}/46-lockscreen.sh"; set -eu; '
                  f'ICHOR_TALLY="{tally}"; : >"$ICHOR_TALLY"; step_main')
        result = subprocess.run(["bash", "-c", script], env={**self.env, **(env or {})}, capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout, tally.read_text().split()

    def calls_made(self):
        return self.calls.read_text().splitlines() if self.calls.exists() else []

    def store(self):
        return json.loads((self.fakes / "kconfig.json").read_text())

    def kwin(self, environment, pid="4242"):
        (self.proc / pid).mkdir(parents=True, exist_ok=True)
        (self.proc / pid / "environ").write_bytes(b"".join(f"{item}\0".encode() for item in environment))
        (self.fakes / "pgrep").write_text(f"#!/bin/sh\necho {pid}\n")
        (self.fakes / "pgrep").chmod(0o755)

    def test_first_run_places_the_package_the_dropin_and_the_abyss_floor(self):
        output, _ = self.run_step("system")
        package = self.shells / SHELL
        self.assertTrue((package / "metadata.json").is_file())
        self.assertTrue((package / "contents" / "lockscreen" / "LockScreen.qml").is_file())
        self.assertEqual((package / "contents" / "lockscreen" / "images" / "grain.png").read_text(), "png")
        dropin = self.config / "systemd" / "user" / "plasma-kwin_wayland.service.d" / "ichor-lockscreen.conf"
        self.assertEqual(dropin.read_text(), f"[Service]\nEnvironment=PLASMA_DEFAULT_SHELL={SHELL}\n")
        calls = self.calls_made()
        self.assertIn("systemctl --user daemon-reload", calls)
        self.assertTrue(any(call.startswith("restorecon -R") and str(package) in call for call in calls))
        store = self.store()
        self.assertEqual(store["kscreenlockerrc|Greeter|WallpaperPlugin"], "org.kde.color")
        self.assertEqual(store["kscreenlockerrc|Greeter|Wallpaper|org.kde.color|General|Color"], "6,5,6")
        self.assertIn(f"changed  lock screen package {SHELL}", output)

    def test_the_build_is_staged_in_the_state_directory(self):
        self.run_step("system")
        staged = self.root / "state" / "ichor" / "build" / SHELL
        self.assertEqual(tree(staged), tree(self.shells / SHELL))

    def test_the_package_never_replaces_the_desktop_shell(self):
        self.run_step("system")
        self.assertEqual([path.name for path in self.shells.iterdir()], [SHELL])
        self.assertNotIn("kscreenlockerrc|Greeter|ShellPackage", self.store())
        self.assertFalse(any("plasmashellrc" in slot for slot in self.store()))

    def test_second_lockscreen_step_changes_nothing(self):
        self.run_step("system")
        before = len(self.calls_made())
        output, tally = self.run_step("system")
        self.assertNotIn("changed", output)
        self.assertNotIn("changed", tally)
        self.assertEqual(self.calls_made()[before:], [])

    def test_a_drifted_package_is_synced_and_relabelled_again(self):
        self.run_step("system")
        (self.shells / SHELL / "contents" / "lockscreen" / "LockScreen.qml").write_text("drifted")
        before = len(self.calls_made())
        output, _ = self.run_step("system")
        self.assertIn(f"changed  lock screen package {SHELL}", output)
        later = self.calls_made()[before:]
        self.assertTrue(any(call.startswith("restorecon -R") for call in later))
        self.assertNotIn("systemctl --user daemon-reload", later)

    def test_a_rewritten_dropin_reloads_the_user_manager(self):
        self.run_step("system")
        dropin = self.config / "systemd" / "user" / "plasma-kwin_wayland.service.d" / "ichor-lockscreen.conf"
        dropin.write_text("[Service]\n")
        before = len(self.calls_made())
        self.run_step("system")
        self.assertEqual(self.calls_made()[before:], ["systemctl --user daemon-reload"])

    def test_an_unreachable_user_manager_does_not_fail_the_step(self):
        (self.fakes / "systemctl").write_text(BROKEN_SYSTEMCTL)
        output, _ = self.run_step("system")
        self.assertIn("applies at the next login", output)
        self.assertTrue((self.shells / SHELL / "metadata.json").is_file())

    def test_session_step_reports_next_login_without_change(self):
        self.kwin(["WAYLAND_DISPLAY=wayland-0", "XDG_SESSION_TYPE=wayland"])
        output, tally = self.run_step("session")
        self.assertIn("ok       lock screen: Ichor from the next login", output)
        self.assertEqual(tally, ["ok"])

    def test_session_step_without_a_running_compositor_also_waits_for_the_next_login(self):
        (self.fakes / "pgrep").write_text("#!/bin/sh\nexit 1\n")
        (self.fakes / "pgrep").chmod(0o755)
        output, tally = self.run_step("session")
        self.assertIn("lock screen: Ichor from the next login", output)
        self.assertEqual(tally, ["ok"])

    def test_session_step_reports_the_running_lock_screen_without_change(self):
        self.kwin(["WAYLAND_DISPLAY=wayland-0", f"PLASMA_DEFAULT_SHELL={SHELL}"])
        output, tally = self.run_step("session")
        self.assertIn("ok       lock screen: Ichor\n", output)
        self.assertEqual(tally, ["ok"])

    def test_another_shell_in_the_environment_is_not_ours(self):
        self.kwin([f"PLASMA_DEFAULT_SHELL={SHELL}-old"])
        output, _ = self.run_step("session")
        self.assertIn("from the next login", output)


if __name__ == "__main__":
    unittest.main()
