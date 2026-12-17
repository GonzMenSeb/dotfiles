import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.unit.helpers import REPO

SYSTEMCTL = """#!/usr/bin/env python3
import json, os, sys
path = os.environ["DM_STATE"]
state = json.load(open(path))
with open(os.environ["DM_CALLS"], "a") as calls:
    calls.write(" ".join(sys.argv[1:]) + "\\n")
command, unit = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ""
link = os.environ["ICHOR_DM_LINK"]
managers = ("sddm.service", "plasmalogin.service")
if command == "is-enabled":
    print("enabled" if unit in state["enabled"] else "disabled")
    sys.exit(0 if unit in state["enabled"] else 1)
keep = os.environ.get("DM_KEEP_LINK")
if command == "enable":
    state["enabled"] = sorted({*state["enabled"], unit})
    if unit in managers and not keep:
        if os.path.islink(link):
            os.unlink(link)
        os.symlink("/usr/lib/systemd/system/" + unit, link)
if command == "disable":
    state["enabled"] = [u for u in state["enabled"] if u != unit]
    if unit in managers and not keep and os.path.islink(link) and os.readlink(link).endswith(unit):
        os.unlink(link)
json.dump(state, open(path, "w"))
"""


class Manager:
    def __init__(self, enabled=("plasmalogin.service",)):
        self.root = Path(tempfile.mkdtemp())
        self.fakes = self.root / "fakes"
        self.fakes.mkdir()
        (self.fakes / "systemctl").write_text(SYSTEMCTL)
        (self.fakes / "systemctl").chmod(0o755)
        (self.fakes / "python3").symlink_to(sys.executable)
        (self.fakes / "sudo").write_text('#!/bin/sh\n[ "$1" = -n ] && shift\nexec "$@"\n')
        (self.fakes / "sudo").chmod(0o755)
        self.state, self.calls, self.link = self.root / "state.json", self.root / "calls", self.root / "display-manager.service"
        self.state.write_text(json.dumps({"enabled": list(enabled)}))
        if "plasmalogin.service" in enabled:
            self.link.symlink_to("/usr/lib/systemd/system/plasmalogin.service")
        self.dropins = self.root / "sddm.conf.d"
        self.dropins.mkdir()
        self.conf = self.root / "sddm.conf"

    def env(self, **extra):
        return {**os.environ, **extra, "PATH": f"{self.fakes}:{os.environ['PATH']}", "DM_STATE": str(self.state), "DM_CALLS": str(self.calls),
                "ICHOR_DM_LINK": str(self.link), "ICHOR_SDDM_CONF": str(self.conf), "ICHOR_SDDM_DROPINS": str(self.dropins)}

    def run(self, command, **env):
        script = (f'source "{REPO}/lib/common.sh"; source "{REPO}/lib/display_manager.sh"; set -e; ICHOR_TALLY=$(mktemp); {command}')
        return subprocess.run(["bash", "-c", script], env=self.env(**env), capture_output=True, text=True, timeout=30)

    def calls_made(self):
        return self.calls.read_text().splitlines() if self.calls.exists() else []

    def changes(self):
        return [call for call in self.calls_made() if not call.startswith("is-enabled")]


class SwitchToSddm(unittest.TestCase):
    def test_switch_disables_then_enables_and_is_idempotent(self):
        manager = Manager()
        first = manager.run("switch_to_sddm")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(manager.changes(), ["disable plasmalogin.service", "enable sddm.service"])
        self.assertIn("changed  display manager: SDDM from the next boot", first.stdout)
        before = len(manager.calls_made())
        second = manager.run("switch_to_sddm")
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertIn("ok       display manager: SDDM", second.stdout)
        self.assertEqual(manager.changes(), ["disable plasmalogin.service", "enable sddm.service"])
        self.assertTrue(all(call.startswith("is-enabled") for call in manager.calls_made()[before:]))

    def test_switch_never_stops_the_running_manager(self):
        manager = Manager()
        manager.run("switch_to_sddm")
        for call in manager.calls_made():
            self.assertFalse({"--now", "stop", "start", "restart"} & set(call.split()), call)

    def test_enabling_sddm_alone_still_repoints_the_link_when_plasma_login_was_never_enabled(self):
        manager = Manager(enabled=())
        result = manager.run("switch_to_sddm")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(manager.changes(), ["enable sddm.service"])

    def test_a_link_that_stays_elsewhere_is_an_error_naming_it(self):
        manager = Manager()
        result = manager.run("switch_to_sddm", DM_KEEP_LINK="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("points at plasmalogin.service, not sddm.service", result.stderr)

    def test_a_missing_link_is_named_as_nothing(self):
        manager = Manager(enabled=())
        result = manager.run("switch_to_sddm", DM_KEEP_LINK="1")
        self.assertIn("points at nothing", result.stderr)


class ThemeChoice(unittest.TestCase):
    def test_a_later_theme_choice_is_reported_not_overwritten(self):
        manager = Manager()
        manager.conf.write_text("[Theme]\nCurrent=breeze\n")
        before = manager.conf.read_bytes()
        result = manager.run("warn_if_theme_overridden")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"{manager.conf} selects the SDDM theme breeze", result.stdout)
        self.assertEqual(manager.conf.read_bytes(), before)

    def test_a_dropin_sorting_after_ours_is_reported_and_one_before_it_is_not(self):
        manager = Manager()
        (manager.dropins / "10-early.conf").write_text("[Theme]\nCurrent=maldives\n")
        (manager.dropins / "95-late.conf").write_text("[Theme]\nCurrent=maya\n")
        output = manager.run("warn_if_theme_overridden").stdout
        self.assertIn("95-late.conf selects the SDDM theme maya", output)
        self.assertNotIn("maldives", output)

    def test_comments_other_sections_and_our_own_theme_are_quiet(self):
        manager = Manager()
        manager.conf.write_text("[General]\nCurrent=elsewhere\n[Theme]\n#Current=breeze\nCurrent=ichor\n")
        self.assertEqual(manager.run("warn_if_theme_overridden").stdout, "")


if __name__ == "__main__":
    unittest.main()
