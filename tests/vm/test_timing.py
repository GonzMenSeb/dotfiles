import re
import unittest

from tests.vm import perf, vm
from tests.vm.bench import baseline, exit_code, first_install, run_install

FRAMES_RATIO = None
SHELL_CPU_RATIO = None
SHELL_RSS_RATIO = None
LOGIN_RATIO = None
NOOP_INSTALL_S = None

ICHOR_TARGETS = ("/usr/local/share", "/var/lib/ichor", "/etc/dnf/versionlock.toml", "/etc/yum.repos.d/ichor-local.repo",
                 "/etc/sddm.conf.d", "~/.local/state/ichor", "~/.config/systemd/user", "~/.local/share/plasma",
                 "~/.local/share/kwin", "~/.config/ichor")
INSTALL_TIME = re.compile(r"ichor: (?:system|session) changed=\d+ ok=\d+ in ([\d.]+)s")
MARK = "/tmp/ichor-mark"
SHELL_PIDS = "pgrep -x plasmashell"


class Timing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install()
        perf.install_dropin()
        vm.reboot()
        cls.measured = perf.measure()
        cls.stock = baseline()
        print(f"\nichor measured {cls.measured}\nstock measured {cls.stock}")

    def against_stock(self, key, ratio, constant):
        if self.stock is None:
            self.skipTest("no stock baseline (run tests/run --vm-full)")
        ichor, stock = self.measured[key], self.stock[key]
        message = f"{key}: ichor {ichor} against stock {stock} (ratio {ichor / stock if stock else float('inf'):.2f})"
        print(message)
        self.assertIsNotNone(ratio, f"{constant} is None; {message}")
        self.assertLessEqual(ichor, ratio * stock, message)

    def test_frames_against_breeze(self):
        self.against_stock("frames_p95_ms", FRAMES_RATIO, "FRAMES_RATIO")

    def test_shell_idle_cpu_against_breeze(self):
        self.against_stock("shell_cpu", SHELL_CPU_RATIO, "SHELL_CPU_RATIO")

    def test_shell_memory_against_breeze(self):
        self.against_stock("shell_rss_kb", SHELL_RSS_RATIO, "SHELL_RSS_RATIO")

    def test_login_against_breeze(self):
        self.against_stock("login_s", LOGIN_RATIO, "LOGIN_RATIO")

    def test_noop_install_budget(self):
        output = run_install()
        self.assertEqual(exit_code(output), 0, output)
        seconds = sum(float(value) for value in INSTALL_TIME.findall(output))
        print(f"no-op install: {seconds:.1f}s")
        self.assertIsNotNone(NOOP_INSTALL_S, f"NOOP_INSTALL_S is None; measured {seconds:.1f}s")
        self.assertLessEqual(seconds, NOOP_INSTALL_S, f"no-op install took {seconds:.1f}s")

    def test_noop_install_touches_nothing(self):
        vm.ssh(f"touch {MARK}")
        output = run_install()
        self.assertEqual(exit_code(output), 0, output)
        touched = vm.ssh(f"sudo find {' '.join(ICHOR_TARGETS)} -newer {MARK} 2>/dev/null", check=False).stdout
        self.assertEqual(touched.strip(), "")

    def test_noop_install_keeps_plasmashell(self):
        before = vm.ssh(SHELL_PIDS).stdout
        output = run_install()
        self.assertEqual(exit_code(output), 0, output)
        self.assertEqual(vm.ssh(SHELL_PIDS).stdout, before)


if __name__ == "__main__":
    unittest.main()
