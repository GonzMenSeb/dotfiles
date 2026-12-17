import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.unit.helpers import REPO, run_install
from tests.unit.test_kconfig import FAKE

SYSTEM_STEP = 'source "$ICHOR_REPO/steps/system/60-launcher.sh"'
LOGGING = """#!/bin/sh
echo "$(basename "$0") $*" >> "$FAKES/calls"
"""
BUSCTL = """#!{python}
import json, os, shlex, sys
fakes = os.environ["FAKES"]
argv = sys.argv[1:]
open(os.path.join(fakes, "calls"), "a").write("busctl " + shlex.join(argv) + "\\n")
store = os.path.join(fakes, "keys.json")
keys = json.load(open(store)) if os.path.exists(store) else {{}}
if argv[1] == "status":
    status = os.path.join(fakes, "status")
    if not os.path.exists(status):
        sys.exit(1)
    sys.stdout.write(open(status).read())
elif argv[5] == "shortcutKeys":
    codes = keys.get("|".join(argv[8:12]), [])
    print("a(ai)", len(codes), *[f"4 {{code}} 0 0 0" for code in codes])
elif argv[5] == "setForeignShortcutKeys":
    rest = argv[7:]
    action, count, numbers = "|".join(rest[1:5]), int(rest[5]), rest[6:]
    keys[action] = [int(numbers[5 * position + 1]) for position in range(count)]
    json.dump(keys, open(store, "w"))
"""
LAUNCHER_ACTION = "plasmashell|activate application launcher||"
KRUNNER_ACTION = "org.kde.krunner.desktop|_launch||"
META, ALT_F1, ALT_SPACE, ALT_F2 = 16777250, 150994992, 134217760, 150994993
GLOBALACCEL = "busctl --user call org.kde.kglobalaccel /kglobalaccel org.kde.KGlobalAccel"
RESET = "systemctl --user reset-failed plasma-plasmashell.service"
RESTART = "systemctl --user restart plasma-plasmashell.service"
SET_LAUNCHER = f"{GLOBALACCEL} setForeignShortcutKeys 'asa(ai)' 4 plasmashell 'activate application launcher' '' '' 1 4 {ALT_F1} 0 0 0"
SET_KRUNNER = (f"{GLOBALACCEL} setForeignShortcutKeys 'asa(ai)' 4 org.kde.krunner.desktop _launch '' '' "
               f"2 4 {META} 0 0 0 4 {ALT_SPACE} 0 0 0")


def fake_tools(scripts):
    fakes = Path(tempfile.mkdtemp())
    for name, script in scripts.items():
        (fakes / name).write_text(script)
        (fakes / name).chmod(0o755)
    (fakes / "python3").symlink_to(sys.executable)
    return fakes


def logging_tools(*names):
    return {name: LOGGING for name in names}


def kconfig_tools():
    return {tool: FAKE.format(python=sys.executable) for tool in ("kreadconfig6", "kwriteconfig6")}


def run_session_step(home, fakes, wait="0"):
    script = (f'source "{REPO}/lib/common.sh"; source "{REPO}/steps/session/60-launcher.sh"; set -eu; '
              'ICHOR_TALLY=$(mktemp); step_main')
    env = {**os.environ, "PATH": f"{fakes}:{os.environ['PATH']}", "FAKES": str(fakes), "ICHOR_REPO": str(REPO), "HOME": str(home),
           "XDG_STATE_HOME": str(home / ".local/state"), "XDG_DATA_HOME": str(home / ".local/share"),
           "XDG_CONFIG_HOME": str(home / ".config"), "ICHOR_SHORTCUT_WAIT": wait}
    result = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout


def calls(fakes):
    log = fakes / "calls"
    return log.read_text().splitlines() if log.exists() else []


class Activation(unittest.TestCase):
    def test_service_file_points_at_the_fork_and_its_own_unit(self):
        service = (REPO / "dbus/org.kde.krunner.service").read_text()
        self.assertEqual(service.splitlines(), ["[D-BUS Service]", "Name=org.kde.krunner",
                                                "Exec=/usr/bin/ichor-krunner --daemon", "SystemdService=ichor-krunner.service"])
        unit = (REPO / "systemd/ichor-krunner.service").read_text()
        self.assertIn("ExecStart=/usr/bin/ichor-krunner --daemon", unit)
        self.assertIn("BusName=org.kde.krunner", unit)
        self.assertIn("Type=dbus", unit)
        for text in (service, unit):
            self.assertNotIn("plasma-krunner", text)


class SystemStep(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.fakes = fake_tools(kconfig_tools())

    def install(self):
        env = {"HOME": str(self.home), "XDG_STATE_HOME": str(self.home / ".local/state"),
               "XDG_DATA_HOME": str(self.home / ".local/share"), "XDG_CONFIG_HOME": str(self.home / ".config"),
               "PATH": f"{self.fakes}:{os.environ['PATH']}", "FAKES": str(self.fakes)}
        result = run_install("--system", steps={"system/60-launcher.sh": SYSTEM_STEP}, env=env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def test_install_is_idempotent(self):
        wanted = self.home / ".local/state/ichor/launcher.wanted"
        first = self.install()
        self.assertIn("changed  plasmoid org.ichor.launcher", first)
        text = wanted.read_text()
        self.assertRegex(text, r"^plasmoid [0-9a-f]{64}\nkrunner [0-9a-f]{64}\n$")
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

    def test_activation_files_and_krunner_settings_are_placed(self):
        self.install()
        self.assertEqual((self.home / ".local/share/dbus-1/services/org.kde.krunner.service").read_text(),
                         (REPO / "dbus/org.kde.krunner.service").read_text())
        self.assertEqual((self.home / ".config/systemd/user/ichor-krunner.service").read_text(),
                         (REPO / "systemd/ichor-krunner.service").read_text())
        self.assertEqual((self.fakes / "writes").read_text().splitlines(), ["krunnerrc|General|FreeFloating"])


class SessionStep(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.state = self.home / ".local/state/ichor"
        self.state.mkdir(parents=True)
        self.fakes = fake_tools({**logging_tools("systemctl"), "busctl": BUSCTL.format(python=sys.executable)})
        self.set_keys({LAUNCHER_ACTION: [META, ALT_F1], KRUNNER_ACTION: [ALT_SPACE, ALT_F2]})
        self.stale = []

    def tearDown(self):
        for process in self.stale:
            process.kill()
            process.wait()

    def set_keys(self, keys):
        (self.fakes / "keys.json").write_text(json.dumps(keys))

    def keys(self):
        return json.loads((self.fakes / "keys.json").read_text())

    def want(self, applied="", wanted="plasmoid same\nkrunner new\n"):
        (self.state / "launcher.wanted").write_text(wanted)
        (self.state / "launcher.applied").write_text(applied)

    def owner(self, exe):
        process = subprocess.Popen(["sleep", "60"])
        self.stale.append(process)
        (self.fakes / "status").write_text(f"PID={process.pid}\nExe={exe}\n")
        return process

    def sets(self):
        return [call for call in calls(self.fakes) if "setForeignShortcutKeys" in call]

    def test_plasmashell_restarts_only_when_the_plasmoid_changed(self):
        self.want("plasmoid old\n", "plasmoid new\n")
        output = run_session_step(self.home, self.fakes)
        self.assertEqual(calls(self.fakes), [RESET, RESTART])
        self.assertIn("changed  launcher applied to this session", output)
        self.assertEqual((self.state / "launcher.applied").read_text(), "plasmoid new\n")
        run_session_step(self.home, self.fakes)
        self.assertEqual(len(calls(self.fakes)), 2)

    def test_a_first_login_applies_the_plasmoid_before_the_shortcuts(self):
        self.want("", "plasmoid new\nkrunner new\n")
        run_session_step(self.home, self.fakes)
        log = calls(self.fakes)
        self.assertEqual(log[:2], [RESET, RESTART])
        self.assertEqual(self.sets(), [SET_LAUNCHER, SET_KRUNNER])
        self.assertEqual((self.state / "launcher.applied").read_text(), "plasmoid new\nkrunner new\n")

    def test_a_krunner_change_alone_does_not_restart_plasmashell(self):
        self.want("plasmoid same\n")
        run_session_step(self.home, self.fakes)
        self.assertNotIn(RESTART, calls(self.fakes))
        self.assertEqual(calls(self.fakes)[:2], [
            "systemctl --user daemon-reload",
            "busctl --user call org.freedesktop.DBus /org/freedesktop/DBus org.freedesktop.DBus ReloadConfig"])

    def test_nothing_wanted_does_nothing(self):
        self.assertIn("ok       launcher already applied", run_session_step(self.home, self.fakes))
        self.assertEqual(calls(self.fakes), [])

    def test_session_step_sets_the_chart_shortcuts(self):
        self.want("plasmoid same\n")
        output = run_session_step(self.home, self.fakes)
        self.assertEqual(self.sets(), [SET_LAUNCHER, SET_KRUNNER])
        self.assertEqual(self.keys(), {LAUNCHER_ACTION: [ALT_F1], KRUNNER_ACTION: [META, ALT_SPACE]})
        self.assertEqual((self.state / "launcher.applied").read_text(), "plasmoid same\nkrunner new\n")
        self.assertIn("changed  launcher applied to this session", output)

    def test_a_krunner_change_stops_the_running_fork_so_the_next_activation_loads_the_new_build(self):
        self.want("plasmoid same\n")
        run_session_step(self.home, self.fakes)
        self.assertIn("systemctl --user stop ichor-krunner.service", calls(self.fakes))

    def test_session_step_retires_a_stock_owner(self):
        self.want("plasmoid same\n")
        process = self.owner("/usr/bin/krunner")
        run_session_step(self.home, self.fakes)
        self.assertIn("systemctl --user stop plasma-krunner.service", calls(self.fakes))
        self.assertEqual(process.wait(timeout=10), -15)

    def test_the_fork_as_owner_is_left_alone(self):
        self.want("plasmoid same\n")
        process = self.owner("/usr/bin/ichor-krunner")
        run_session_step(self.home, self.fakes)
        self.assertNotIn("systemctl --user stop plasma-krunner.service", calls(self.fakes))
        self.assertIsNone(process.poll())

    def test_shortcuts_wait_and_keep_the_stamp_when_plasmashell_is_absent(self):
        self.set_keys({LAUNCHER_ACTION: [], KRUNNER_ACTION: [ALT_SPACE, ALT_F2]})
        self.want("plasmoid same\n")
        output = run_session_step(self.home, self.fakes)
        self.assertEqual(self.sets(), [])
        self.assertEqual((self.state / "launcher.applied").read_text(), "plasmoid same\n")
        self.assertIn("ok       shortcuts wait for plasmashell", output)
        self.assertNotIn("changed", output)

    def test_the_stamp_waits_when_the_read_back_differs(self):
        self.want("plasmoid same\n")
        (self.fakes / "keys.json").write_text(json.dumps({LAUNCHER_ACTION: [META, ALT_F1]}))
        (self.fakes / "busctl").write_text((self.fakes / "busctl").read_text().replace(
            'keys[action] = [', 'keys[action] = [] if "krunner" in action else ['))
        run_session_step(self.home, self.fakes)
        self.assertEqual((self.state / "launcher.applied").read_text(), "plasmoid same\n")

    def test_second_session_run_makes_no_calls(self):
        self.want("", "plasmoid new\nkrunner new\n")
        run_session_step(self.home, self.fakes)
        made = len(calls(self.fakes))
        self.assertIn("ok       launcher already applied", run_session_step(self.home, self.fakes))
        self.assertEqual(len(calls(self.fakes)), made)


if __name__ == "__main__":
    unittest.main()
