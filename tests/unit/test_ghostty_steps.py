import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from generate import ghostty
from tests.unit.helpers import REPO
from tests.unit.test_kconfig import FAKE

LOGGING = """#!/bin/sh
echo "$(basename "$0") $*" >> "$FAKES/calls"
"""
BUSCTL = """#!/bin/sh
echo "busctl $*" >> "$FAKES/calls"
case "$*" in
  *" status "*) [ -e "$FAKES/ghostty-running" ] ;;
  *shortcutKeys*) cat "$FAKES/shortcut-keys" ;;
  *isEffectLoaded*) cat "$FAKES/effect-loaded" ;;
esac
"""
GHOSTTY = """#!/bin/sh
echo "Ghostty $(cat "$FAKES/ghostty-version")"
"""
RPM = """#!/bin/sh
[ -e "$FAKES/no-ghostty" ] && exit 1
exit 0
"""
REGISTERED = '{"type":"a(ai)","data":[[[[16777275]]]]}'
UNREGISTERED = '{"type":"a(ai)","data":[[]]}'


class Bench(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.fakes = self.root / "fakes"
        self.fakes.mkdir()
        (self.fakes / "kreadconfig6").write_text(FAKE.format(python=sys.executable))
        (self.fakes / "kwriteconfig6").write_text(FAKE.format(python=sys.executable))
        (self.fakes / "ghostty").write_text(GHOSTTY)
        (self.fakes / "rpm").write_text(RPM)
        (self.fakes / "busctl").write_text(BUSCTL)
        (self.fakes / "kbuildsycoca6").write_text(LOGGING)
        for tool in self.fakes.iterdir():
            tool.chmod(0o755)
        (self.fakes / "python3").symlink_to(sys.executable)
        (self.fakes / "calls").touch()
        (self.fakes / "ghostty-version").write_text("1.4.0\n")
        (self.fakes / "shortcut-keys").write_text(REGISTERED)
        (self.fakes / "effect-loaded").write_text("b true\n")
        self.home = self.root / "home"
        self.home.mkdir()
        self.config = self.home / ".config/ghostty"
        self.state = self.home / ".local/state/ichor"

    def run_step(self, part, name="61-ghostty", **extra):
        script = (f'source "{REPO}/lib/common.sh"; source "{REPO}/steps/{part}/{name}.sh"; set -e; '
                  'ICHOR_TALLY=$(mktemp); step_main; echo "changed=$(tally changed)"')
        env = {**os.environ, "PATH": f"{self.fakes}:{os.environ['PATH']}", "FAKES": str(self.fakes), "ICHOR_REPO": str(REPO),
               "HOME": str(self.home), "XDG_CONFIG_HOME": str(self.home / ".config"), "XDG_STATE_HOME": str(self.home / ".local/state"),
               "XDG_DATA_HOME": str(self.home / ".local/share"), **extra}
        return subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=60)

    def succeed(self, part, **extra):
        result = self.run_step(part, **extra)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def calls(self, prefix=""):
        return [line for line in (self.fakes / "calls").read_text().splitlines() if line.startswith(prefix)]


class SystemStep(Bench):
    def test_include_line_is_added_once_and_nothing_else_changes(self):
        self.config.mkdir(parents=True)
        user = self.config / "config.ghostty"
        user.write_bytes(b"theme = Other\nfont-size = 12")
        self.succeed("system")
        self.assertEqual(user.read_bytes(), b"theme = Other\nfont-size = 12\n" + ghostty.INCLUDE_LINE.encode() + b"\n")
        before = user.stat().st_mtime_ns
        output = self.succeed("system")
        self.assertEqual(user.stat().st_mtime_ns, before)
        self.assertRegex(output, r"ok\s+~/\.config/ghostty/config\.ghostty")

    def test_missing_config_is_created_with_only_the_include(self):
        self.succeed("system")
        self.assertEqual((self.config / "config.ghostty").read_text(), ghostty.INCLUDE_LINE + "\n")

    def test_legacy_config_gets_the_line_when_it_is_the_only_file(self):
        self.config.mkdir(parents=True)
        (self.config / "config").write_text("theme = Other\n")
        self.succeed("system")
        self.assertEqual((self.config / "config").read_text(), "theme = Other\n" + ghostty.INCLUDE_LINE + "\n")
        self.assertFalse((self.config / "config.ghostty").exists())

    def test_the_include_notice_is_printed_only_when_the_line_is_added(self):
        self.assertIn("local.ghostty", self.succeed("system"))
        self.assertNotIn("local.ghostty", self.succeed("system"))

    def test_generated_files_are_placed(self):
        self.succeed("system")
        for relative in ("ichor/config.ghostty", "ichor/ichor.css", "themes/Ichor"):
            self.assertTrue((self.config / relative).is_file(), relative)
        self.assertEqual((self.home / ".local/share/applications/ichor-quick-terminal.desktop").read_text(), ghostty.desktop_entry())
        self.assertEqual(json.loads((self.fakes / "kconfig.json").read_text()), {"kwinrc|Plugins|slidingpopupsEnabled": "true"})
        self.assertRegex((self.state / "ghostty.wanted").read_text(), r"^[0-9a-f]{64}\n$")

    def test_second_system_run_is_all_ok(self):
        self.succeed("system")
        self.assertEqual(len(self.calls("kbuildsycoca6")), 1)
        self.assertIn("changed=0", self.succeed("system"))
        self.assertEqual(len(self.calls("kbuildsycoca6")), 1)

    def test_a_changed_generated_file_is_restored_and_restamped(self):
        self.succeed("system")
        stamp = (self.state / "ghostty.wanted").read_text()
        (self.config / "ichor/ichor.css").write_text("stale")
        self.assertIn("changed", self.succeed("system"))
        self.assertEqual((self.state / "ghostty.wanted").read_text(), stamp)

    def test_missing_ghostty_stops_the_step(self):
        (self.fakes / "no-ghostty").touch()
        result = self.run_step("system")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ghostty is not installed", result.stderr)

    def test_another_ghostty_series_stops_the_step(self):
        (self.fakes / "ghostty-version").write_text("1.3.2\n")
        result = self.run_step("system")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("1.4.x", result.stderr)
        self.assertFalse(self.config.exists())


class SessionStep(Bench):
    def setUp(self):
        super().setUp()
        self.state.mkdir(parents=True)
        (self.state / "ghostty.wanted").write_text("new\n")
        (self.fakes / "ghostty-running").touch()

    def test_session_reloads_running_ghostty_once(self):
        self.assertIn("changed=1", self.succeed("session"))
        self.assertEqual(len(self.calls("busctl --user call com.mitchellh.ghostty")), 1)
        self.assertRegex(self.calls("busctl --user call com.mitchellh.ghostty")[0], r"Activate sava\{sv\} reload-config 0 0$")
        self.assertEqual((self.state / "ghostty.applied").read_text(), "new\n")
        self.assertIn("already applied", self.succeed("session"))
        self.assertEqual(len(self.calls("busctl --user call com.mitchellh.ghostty")), 1)

    def test_no_reload_is_sent_when_ghostty_is_not_running(self):
        (self.fakes / "ghostty-running").unlink()
        self.succeed("session")
        self.assertEqual(self.calls("busctl --user call com.mitchellh.ghostty"), [])
        self.assertTrue((self.state / "ghostty.applied").exists())

    def test_session_keeps_the_stamp_when_f12_is_not_registered(self):
        (self.fakes / "shortcut-keys").write_text(UNREGISTERED)
        output = self.succeed("session", ICHOR_SHORTCUT_WAIT="0")
        self.assertIn("F12 waits for the next login", output)
        self.assertFalse((self.state / "ghostty.applied").exists())
        self.assertEqual(len(self.calls("kbuildsycoca6")), 1)

    def test_sliding_popups_are_loaded_only_when_missing(self):
        self.succeed("session")
        self.assertEqual(self.calls("busctl --user call org.kde.KWin /Effects org.kde.kwin.Effects loadEffect"), [])
        (self.state / "ghostty.applied").unlink()
        (self.fakes / "effect-loaded").write_text("b false\n")
        self.succeed("session")
        self.assertEqual(len(self.calls("busctl --user call org.kde.KWin /Effects org.kde.kwin.Effects loadEffect s slidingpopups")), 1)

    def test_the_shortcut_probe_asks_for_the_quick_terminal_launcher(self):
        self.succeed("session")
        probe = self.calls("busctl --user -j call org.kde.kglobalaccel")[0]
        self.assertTrue(re.search(r"shortcutKeys as 4 ichor-quick-terminal\.desktop _launch\s*$", probe), probe)

    def test_nothing_is_done_before_the_system_part_ran(self):
        (self.state / "ghostty.wanted").unlink()
        self.assertIn("already applied", self.succeed("session"))
        self.assertEqual(self.calls("busctl"), [])


if __name__ == "__main__":
    unittest.main()
