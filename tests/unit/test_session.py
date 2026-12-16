import os
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from tests.unit.helpers import REPO, run_install


class SessionPart(unittest.TestCase):
    def test_session_part_skips_without_session(self):
        r = run_install("--session", steps={"session/10-a.sh": 'step_main(){ changed "needs a session"; }'})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("needs a session", r.stdout)
        self.assertTrue(r.stdout.rstrip().endswith("ichor: session skipped (no Plasma session)"), r.stdout)

    def test_full_run_does_system_then_skips_session(self):
        r = run_install(steps={"system/10-a.sh": 'step_main(){ ok "system item"; }',
                               "session/10-a.sh": 'step_main(){ changed "needs a session"; }'})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("ichor: system changed=0 ok=1", r.stdout)
        self.assertIn("ichor: session skipped (no Plasma session)", r.stdout)


if __name__ == "__main__":
    unittest.main()


class KWinMove(unittest.TestCase):
    def run_session(self, running, installed="6.8.4"):
        fakes = Path(tempfile.mkdtemp())
        reply = f"s \"Version\\n=======\\nKWin version: {running}\\nQt Version: 6.9.0\\n\"" if running else ""
        tools = {"pgrep": "exit 0", "busctl": f"printf '%s\\n' '{reply}'", "rpm": f"echo {installed}"}
        for name, body in tools.items():
            (fakes / name).write_text(f"#!/bin/sh\n{body}\n")
            (fakes / name).chmod(0o755)
        env = {"PATH": f"{fakes}:{os.environ['PATH']}", "WAYLAND_DISPLAY": "wayland-0", "DBUS_SESSION_BUS_ADDRESS": "unix:path=/nonexistent"}
        return run_install("--session", steps={"session/10-a.sh": 'step_main(){ changed "ran"; }'}, env=env)

    def test_session_part_waits_for_a_relogin_after_a_kwin_move(self):
        r = self.run_session("6.8.3")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("ichor: session skipped (log out and back in to load KWin 6.8.4)", r.stdout)
        self.assertNotIn("ran", r.stdout)

    def test_session_part_runs_when_the_running_kwin_is_the_installed_one(self):
        r = self.run_session("6.8.4")
        self.assertIn("ichor: session changed=1 ok=0", r.stdout)

    def test_session_part_runs_when_the_running_kwin_cannot_be_read(self):
        r = self.run_session("")
        self.assertIn("ichor: session changed=1 ok=0", r.stdout)


class SessionUnit(unittest.TestCase):
    def run_step(self, home):
        step = (REPO / "steps/system/90-session-unit.sh").read_text()
        return run_install("--system", steps={"system/90-session-unit.sh": step},
                           env={"HOME": home, "XDG_CONFIG_HOME": f"{home}/.config"})

    def test_unit_is_installed_and_enabled_once(self):
        home = tempfile.mkdtemp()
        first = self.run_step(home)
        self.assertEqual(first.returncode, 0, first.stderr)
        user_units = Path(home) / ".config/systemd/user"
        self.assertIn(f"ExecStart={REPO}/install --session", (user_units / "ichor-session.service").read_text())
        self.assertTrue((user_units / "plasma-workspace.target.wants/ichor-session.service").is_symlink())
        self.assertIn("ichor: system changed=1 ok=0", first.stdout)
        second = self.run_step(home)
        self.assertIn("ichor: system changed=0 ok=1", second.stdout)


class CallerSession(unittest.TestCase):
    def test_skips_even_when_the_caller_runs_plasma(self):
        fake = Path(tempfile.mkdtemp()) / "plasmashell"
        shutil.copy("/bin/sleep", fake)
        process = subprocess.Popen([str(fake), "30"])
        try:
            with mock.patch.dict(os.environ, {"WAYLAND_DISPLAY": "wayland-0", "DBUS_SESSION_BUS_ADDRESS": "unix:path=/nonexistent"}):
                r = run_install("--session", steps={"session/10-a.sh": 'step_main(){ changed "ran"; }'})
        finally:
            process.kill()
            process.wait()
        self.assertIn("ichor: session skipped (no Plasma session)", r.stdout)


class SessionEnvironment(unittest.TestCase):
    def run_session_env(self, caller_env):
        fakes = Path(tempfile.mkdtemp())
        (fakes / "pgrep").write_text("#!/bin/sh\nexit 0\n")
        (fakes / "systemctl").write_text("#!/bin/sh\nprintf 'DISPLAY=:0\\nXAUTHORITY=/run/user/1000/xauth_abc\\nLANG=C.UTF-8\\n'\n")
        runtime = Path(tempfile.mkdtemp())
        (runtime / "wayland-0").touch()
        for tool in fakes.iterdir():
            tool.chmod(0o755)
        script = f'source "{REPO}/lib/session.sh"; set -e; session_env || true; echo "DISPLAY=${{DISPLAY:-}} XAUTHORITY=${{XAUTHORITY:-}}"'
        env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "XAUTHORITY", "WAYLAND_DISPLAY")}
        env.update({"PATH": f"{fakes}:{os.environ['PATH']}", "XDG_RUNTIME_DIR": str(runtime), "WAYLAND_DISPLAY": "wayland-0", **caller_env})
        return subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=30).stdout.strip()

    def test_x_display_comes_from_the_session(self):
        self.assertEqual(self.run_session_env({}), "DISPLAY=:0 XAUTHORITY=/run/user/1000/xauth_abc")

    def test_the_callers_display_wins(self):
        self.assertEqual(self.run_session_env({"DISPLAY": ":5"}), "DISPLAY=:5 XAUTHORITY=/run/user/1000/xauth_abc")
