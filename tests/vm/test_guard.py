import re
import unittest

from tests.vm import vm
from tests.vm.bench import exit_code, first_install

CHECK = "~/dotfiles/install --check 2>&1; echo EXIT=$?"
EFFECTS = "busctl --user call org.kde.KWin /Effects org.kde.kwin.Effects "
VERSIONLOCK = "/etc/dnf/versionlock.toml"


class Guard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install()

    def test_healthy_session_has_no_findings(self):
        output = vm.in_session(CHECK)
        self.assertEqual(exit_code(output), 0, output)
        self.assertIn("ichor: guard ok", output)

    def test_faked_mismatch_notifies_once(self):
        output = vm.in_session(f"ICHOR_KWIN_VERSION=9.9.9-1.fc45 {CHECK}")
        self.assertEqual(exit_code(output), 1, output)
        notified = re.findall(r"ichor: notified (\d+)", output)
        self.assertEqual(len(notified), 1, output)
        self.assertGreater(int(notified[0]), 0)

    def test_unloaded_effect_is_found(self):
        vm.in_session(EFFECTS + "unloadEffect s better_blur_dx")
        try:
            output = vm.in_session(CHECK)
        finally:
            vm.in_session(EFFECTS + "loadEffect s better_blur_dx")
        self.assertEqual(exit_code(output), 1, output)
        self.assertRegex(output, r"better_blur_dx is enabled but not loaded")
        self.assertEqual(vm.in_session(EFFECTS + "isEffectLoaded s better_blur_dx"), "b true")

    def test_guard_unit_runs_at_login(self):
        vm.in_session("systemctl --user start ichor-guard", check=True)
        journal = vm.in_session("journalctl --user -u ichor-guard --no-pager")
        self.assertIn("ichor: guard ok", journal)

    def test_packagekit_offers_no_held_package(self):
        upgrades = vm.ssh("dnf5 check-upgrade -q 2>/dev/null | awk 'NF==3 && $1 ~ /\\./ {print $1}'", check=False).stdout.split()
        if not upgrades:
            self.skipTest("no pending upgrade to hold")
        name = upgrades[0].rsplit(".", 1)[0]
        evr = vm.ssh(f"rpm -q --qf '%{{EVR}}' {name}").stdout.strip()
        vm.ssh(f"sudo cp {VERSIONLOCK} /tmp/versionlock.backup")
        try:
            vm.ssh(
                f"cd ~/dotfiles && python3 -c \"import sys; from generate.versionlock import merge, ichor_pins; "
                f"t = open('{VERSIONLOCK}').read(); sys.stdout.write(merge(t, ichor_pins(t) + [('{name}', '{evr}')]))\" "
                f"| sudo tee {VERSIONLOCK} >/dev/null")
            offered = vm.ssh("pkcon -p get-updates", check=False).stdout
        finally:
            vm.ssh(f"sudo cp /tmp/versionlock.backup {VERSIONLOCK}")
        self.assertNotRegex(offered, rf"\b{re.escape(name)}-\d", f"PackageKit offered {name} despite the lock")


if __name__ == "__main__":
    unittest.main()
