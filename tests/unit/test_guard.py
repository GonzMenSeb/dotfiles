import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from generate import guard, look
from tests.unit.helpers import REPO, held_lock, run_install

EXPECTED = {"tested": ["6.8.3-1.fc45", "6.8.4-2.fc45"], "target": "6.8.4-2.fc45", "decoration": "org.kde.klassy", "widget_style": "Darkly"}
HEALTHY = {
    "os": ("fedora", "45"),
    "kwin_installed": "6.8.4-2.fc45",
    "kwin_running": "6.8.4",
    "decoration": "org.kde.klassy",
    "enabled": ["better_blur_dx", "ichor-screens", "ichor_overview"],
    "available": ["better_blur_dx", "ichor_overview", "blur"],
    "supported": {"better_blur_dx": True, "ichor-screens": False, "ichor_overview": True},
    "loaded": ["better_blur_dx", "ichor_overview"],
    "shipped": ["better_blur_dx", "ichor_overview"],
    "newest": "6.8.4-2.fc45",
    "widget_style": "Darkly",
}


def facts(**changes):
    return {**copy.deepcopy(HEALTHY), **changes}


def found(**changes):
    return guard.findings(facts(**changes), EXPECTED)


class Findings(unittest.TestCase):
    def test_healthy_has_no_findings(self):
        self.assertEqual(found(), [])

    def test_not_fedora_45_is_named(self):
        self.assertEqual(len(found(os=("fedora", "44"))), 1)
        self.assertIn("fedora 44", found(os=("fedora", "44"))[0])

    def test_untested_kwin_says_upgrade(self):
        lines = found(kwin_installed="6.9.0-1.fc45", kwin_running="6.9.0")
        self.assertEqual(len(lines), 1)
        self.assertIn("6.9.0-1.fc45", lines[0])
        self.assertIn("./upgrade", lines[0])

    def test_older_tested_kwin_says_install(self):
        lines = found(kwin_installed="6.8.3-1.fc45", kwin_running="6.8.3")
        self.assertEqual(len(lines), 1)
        self.assertIn("run ./install", lines[0])

    def test_running_differs_says_relogin(self):
        lines = found(kwin_running="6.8.3")
        self.assertEqual(len(lines), 1)
        self.assertIn("log out and back in", lines[0])

    def test_an_unreadable_running_kwin_is_not_a_finding(self):
        self.assertEqual(found(kwin_running=""), [])

    def test_enabled_effect_not_loaded_is_named(self):
        lines = found(loaded=["ichor_overview"])
        self.assertEqual(len(lines), 1)
        self.assertIn("better_blur_dx", lines[0])

    def test_enabled_but_unsupported_effect_is_ignored(self):
        self.assertEqual(found(loaded=["ichor_overview"], supported={"better_blur_dx": False, "ichor_overview": True}), [])

    def test_shipped_effect_missing_from_kwin_is_reported(self):
        lines = found(available=["better_blur_dx", "blur"], loaded=["better_blur_dx"])
        self.assertEqual(len(lines), 1)
        self.assertIn("ichor_overview", lines[0])

    def test_enabled_script_key_is_ignored(self):
        self.assertEqual(found(enabled=[*HEALTHY["enabled"], "ichor-screens", "somebodys-script"]), [])

    def test_wrong_decoration(self):
        lines = found(decoration="org.kde.breeze")
        self.assertEqual(len(lines), 1)
        self.assertIn("org.kde.breeze", lines[0])
        self.assertIn("org.kde.klassy", lines[0])

    def test_wrong_widget_style(self):
        lines = found(widget_style="Breeze")
        self.assertEqual(len(lines), 1)
        self.assertIn("Breeze", lines[0])
        self.assertIn("Darkly", lines[0])

    def test_a_held_newer_kwin_is_named(self):
        lines = found(newest="6.9.0-1.fc45")
        self.assertEqual(lines, [guard.held_line("6.9.0-1.fc45")])

    def test_a_newer_tested_kwin_is_not_held(self):
        self.assertEqual(found(kwin_installed="6.8.3-1.fc45", kwin_running="6.8.3", newest="6.8.4-2.fc45")[1:], [])

    def test_expected_values_come_from_look_rows(self):
        rows = {(s.file, s.group, s.key): s.value for s in look.settings()}
        wanted = guard.expected()
        self.assertEqual(wanted["decoration"], rows[("kwinrc", "org.kde.kdecoration2", "library")])
        self.assertEqual(wanted["widget_style"], rows[("kdeglobals", "KDE", "widgetStyle")])
        source = Path(guard.__file__).read_text()
        self.assertNotIn("klassy", source)
        self.assertNotIn("Darkly", source)

    def test_expected_tested_and_target_come_from_the_lock(self):
        wanted = guard.expected()
        self.assertEqual(wanted["tested"], (REPO / "lock/kwin.tested").read_text().split())
        self.assertEqual(wanted["target"], wanted["tested"][-1])


class Reading(unittest.TestCase):
    def test_support_information_gives_the_running_kwin_and_decoration(self):
        text = "Version\n=======\nKWin version: 6.8.4\nQt Version: 6.9\n\nDecoration\n==========\nPlugin: org.kde.klassy\nTheme: Klassy\n"
        self.assertEqual(guard.parse_support(text), ("6.8.4", "org.kde.klassy"))
        self.assertEqual(guard.parse_support(""), ("", ""))

    def test_enabled_effects_keep_true_enabled_keys_only(self):
        path = Path(tempfile.mkdtemp()) / "kwinrc"
        path.write_text("[Plugins]\nblurEnabled=false\nbetter_blur_dxEnabled=true\nichor-screensEnabled=true\nfoo=true\n"
                        "[Plugins]\nzoomEnabled=true\n[Effect-x]\nA:B=1\n")
        self.assertEqual(guard.enabled_effects(path), ["better_blur_dx", "ichor-screens", "zoom"])
        self.assertEqual(guard.enabled_effects(path.parent / "missing"), [])


class NotifyOnce(unittest.TestCase):
    def setUp(self):
        self.state = Path(tempfile.mkdtemp()) / "ichor" / "held.notified"
        self.sent = []

    def send(self, lines):
        self.sent.append(lines)
        return len(self.sent)

    def notify(self, **changes):
        facts_ = facts(**changes)
        return guard.notify_once(guard.findings(facts_, EXPECTED), guard.held_kwin(facts_, EXPECTED), self.state, self.send)

    def test_held_kwin_notifies_once_per_evr(self):
        self.assertEqual(self.notify(newest="6.9.0-1.fc45"), 1)
        self.assertIsNone(self.notify(newest="6.9.0-1.fc45"))
        self.assertEqual(self.notify(newest="6.9.1-1.fc45"), 2)
        self.assertEqual(len(self.sent), 2)

    def test_every_other_finding_notifies_at_every_login(self):
        self.assertEqual(self.notify(widget_style="Breeze"), 1)
        self.assertEqual(self.notify(widget_style="Breeze"), 2)

    def test_a_held_kwin_next_to_another_finding_still_notifies(self):
        self.notify(newest="6.9.0-1.fc45")
        self.assertEqual(self.notify(newest="6.9.0-1.fc45", widget_style="Breeze"), 2)

    def test_a_failed_notification_is_not_remembered(self):
        facts_ = facts(newest="6.9.0-1.fc45")
        lines = guard.findings(facts_, EXPECTED)
        self.assertIsNone(guard.notify_once(lines, "6.9.0-1.fc45", self.state, lambda _: None))
        self.assertFalse(self.state.exists())


FAKE_BUSCTL = """#!/bin/sh
case "$*" in
  *Notify*) printf '%s\\0' "$*" >> "$FAKES/notifications"; echo '{"type":"u","data":[7]}' ;;
  *supportInformation*) cat "$FAKES/support.json" ;;
  *listOfEffects*) echo '{"type":"as","data":["better_blur_dx"]}' ;;
  *loadedEffects*) echo '{"type":"as","data":[]}' ;;
  *isEffectSupported*) echo '{"type":"b","data":[true]}' ;;
esac
"""
SUPPORT = "Version\n=======\nKWin version: 6.8.4\n\nDecoration\n==========\nPlugin: org.kde.breeze\n"


class Session:
    def __init__(self):
        self.root = Path(tempfile.mkdtemp(prefix="ichor-guard-"))
        self.fakes = self.root / "fakes"
        self.fakes.mkdir()
        for name, body in {"busctl": FAKE_BUSCTL, "pgrep": "#!/bin/sh\nexit 0\n", "dnf5": "#!/bin/sh\necho 6.9.0-1.fc45\n"}.items():
            (self.fakes / name).write_text(body)
            (self.fakes / name).chmod(0o755)
        (self.fakes / "python3").symlink_to(sys.executable)
        (self.fakes / "support.json").write_text(json.dumps({"type": "s", "data": [SUPPORT]}))
        self.config = self.root / "config"
        self.config.mkdir()
        (self.config / "kwinrc").write_text("[Plugins]\nbetter_blur_dxEnabled=true\nichor-screensEnabled=true\n")
        (self.config / "kdeglobals").write_text("[KDE]\nwidgetStyle=Breeze\n")
        (self.root / "repo").mkdir()
        self.env = {"PATH": f"{self.fakes}:{os.environ['PATH']}", "FAKES": str(self.fakes), "XDG_CONFIG_HOME": str(self.config),
                    "XDG_STATE_HOME": str(self.root / "state"), "ICHOR_LOCAL_REPO": str(self.root / "repo"),
                    "WAYLAND_DISPLAY": "wayland-0", "DBUS_SESSION_BUS_ADDRESS": "unix:path=/nonexistent"}

    def notifications(self):
        log = self.fakes / "notifications"
        return log.read_text().split("\0")[:-1] if log.exists() else []


class Check(unittest.TestCase):
    def test_check_runs_without_preflight(self):
        session = Session()
        runtime = Path(tempfile.mkdtemp())
        with held_lock(runtime):
            r = run_install("--check", kwin="9.9.9-1.fc45", runtime_dir=runtime, env=session.env)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("ichor: KWin 9.9.9-1.fc45 has not passed the Ichor tests", r.stdout)
        self.assertIn("ichor: notified 7", r.stdout)

    def test_one_notification_for_many_findings(self):
        session = Session()
        r = run_install("--check", kwin="9.9.9-1.fc45", env=session.env)
        lines = r.stdout.count("ichor: ") - 1
        self.assertGreaterEqual(lines, 4, r.stdout)
        self.assertEqual(len(session.notifications()), 1)
        call = session.notifications()[0]
        for text in ("Ichor", "dialog-warning", "Ichor: the desktop is off its tested state", "susssasa{sv}i"):
            self.assertIn(text, call)

    def test_check_without_a_session_is_skipped(self):
        session = Session()
        (session.fakes / "pgrep").write_text("#!/bin/sh\nexit 1\n")
        r = run_install("--check", kwin="9.9.9-1.fc45", env=session.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("ichor: guard skipped (no Plasma session)", r.stdout)
        self.assertEqual(session.notifications(), [])

    def test_a_healthy_desktop_says_ok_and_notifies_nothing(self):
        session = Session()
        wanted = guard.expected()
        (session.config / "kdeglobals").write_text(f"[KDE]\nwidgetStyle={wanted['widget_style']}\n")
        (session.config / "kwinrc").write_text("[Plugins]\n")
        (session.fakes / "support.json").write_text(json.dumps({"type": "s", "data": [SUPPORT.replace("org.kde.breeze", wanted["decoration"])]}))
        (session.fakes / "dnf5").write_text(f"#!/bin/sh\necho {wanted['target']}\n")
        r = run_install("--check", kwin=wanted["target"], env=session.env)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "ichor: guard ok"), r.stderr)
        self.assertEqual(session.notifications(), [])

    def test_usage_lists_the_check_mode(self):
        r = run_install("--bogus")
        self.assertEqual(r.returncode, 2)
        self.assertIn("--check", r.stderr)


class SessionUnits(unittest.TestCase):
    def run_step(self, home):
        step = (REPO / "steps/system/90-session-unit.sh").read_text()
        return run_install("--system", steps={"system/90-session-unit.sh": step},
                           env={"HOME": home, "XDG_CONFIG_HOME": f"{home}/.config"})

    def test_session_unit_step_places_both_units(self):
        home = tempfile.mkdtemp()
        r = self.run_step(home)
        self.assertEqual(r.returncode, 0, r.stderr)
        units = Path(home) / ".config/systemd/user"
        self.assertIn(f"ExecStart={REPO}/install --check", (units / "ichor-guard.service").read_text())
        self.assertIn(f"ExecStart={REPO}/install --session", (units / "ichor-session.service").read_text())
        for name in ("ichor-session", "ichor-guard"):
            self.assertTrue((units / "plasma-workspace.target.wants" / f"{name}.service").is_symlink(), name)
        self.assertIn("ichor: system changed=2 ok=0", r.stdout)

    def test_second_placement_is_ok(self):
        home = tempfile.mkdtemp()
        self.run_step(home)
        second = self.run_step(home)
        self.assertIn("ichor: system changed=0 ok=2", second.stdout)

    def test_a_missing_guard_unit_is_placed_alone(self):
        home = tempfile.mkdtemp()
        self.run_step(home)
        (Path(home) / ".config/systemd/user/ichor-guard.service").unlink()
        third = self.run_step(home)
        self.assertIn("ichor: system changed=1 ok=1", third.stdout)

    def test_the_guard_unit_is_a_oneshot_that_tolerates_findings(self):
        unit = (REPO / "systemd/ichor-guard.service").read_text()
        for line in ("Type=oneshot", "SuccessExitStatus=1", "ExecStart=@ICHOR_REPO@/install --check",
                     "After=ichor-session.service plasma-plasmashell.service", "PartOf=graphical-session.target",
                     "WantedBy=plasma-workspace.target"):
            self.assertIn(line, unit)


if __name__ == "__main__":
    unittest.main()
