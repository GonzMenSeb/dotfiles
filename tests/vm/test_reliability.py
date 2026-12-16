import re
import unittest

from tests.vm import vm

INSTALL = "~/dotfiles/install"
FONT_LISTING = "find /usr/local/share/fonts/ichor -printf '%p %T@\\n' | sort"


def run_install(extra_env=""):
    return vm.ssh(f"{extra_env} {INSTALL} 2>&1; echo EXIT=$?", check=False).stdout


def exit_code(output):
    return int(re.search(r"EXIT=(\d+)\s*$", output).group(1))


class Reliability(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        vm.reset()
        cls.addClassCleanup(vm.halt)
        vm.boot()
        vm.session()
        vm.push(vm.REPO)
        vm.push_cache()
        cls.first = run_install()

    @classmethod
    def tearDownClass(cls):
        vm.pull_cache()

    def test_1_fresh_install_succeeds(self):
        self.assertEqual(exit_code(self.first), 0, self.first)
        changed = int(re.search(r"ichor: system changed=(\d+)", self.first).group(1))
        self.assertGreaterEqual(changed, 1, self.first)
        self.assertIn("ichor: session changed=0 ok=0", self.first)

    def test_2_second_install_changes_nothing(self):
        history = "dnf history list 2>/dev/null | wc -l"
        before = vm.ssh(history).stdout
        second = run_install()
        self.assertEqual(exit_code(second), 0, second)
        self.assertRegex(second, r"ichor: system changed=0 ok=\d+")
        self.assertIn("ichor: session changed=0", second)
        self.assertEqual(vm.ssh(history).stdout, before)

    def test_3_untested_kwin_is_refused_untouched(self):
        before = vm.ssh(FONT_LISTING).stdout
        refused = run_install("ICHOR_KWIN_VERSION=9.9.9-1.fc45")
        self.assertEqual(exit_code(refused), 3, refused)
        self.assertIn("9.9.9-1.fc45", refused)
        self.assertEqual(vm.ssh(FONT_LISTING).stdout, before)

    def test_4_fonts_visible(self):
        families = vm.ssh("fc-list : family").stdout
        for family in ("Geist", "Geist Mono", "Monaspace Neon", "MonaspiceNe Nerd Font"):
            self.assertRegex(families, rf"(?m)^(.*,)?{re.escape(family)}(,.*)?$", family)

    def test_5_session_unit_runs_at_login(self):
        vm.reboot()
        ran = vm.ssh("systemctl --user show ichor-session -p ExecMainStartTimestampMonotonic -p ExecMainStatus").stdout
        self.assertNotIn("ExecMainStartTimestampMonotonic=0\n", ran + "\n", "the login unit never ran")
        self.assertIn("ExecMainStatus=0", ran)
        journal = vm.ssh("journalctl --user -b -u ichor-session --no-pager").stdout
        self.assertIn("ichor: session changed=0", journal)


if __name__ == "__main__":
    unittest.main()
