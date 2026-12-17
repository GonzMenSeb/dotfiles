import re
import unittest

from tests.vm import vm
from tests.vm.bench import exit_code, first_install, run_install, wait_for_session_unit

ICHOR_PACKAGES = ("klassy", "darkly", "darkly-qt6", "kwin-effects-better-blur-dx", "kwin-effect-roundcorners")
PINNED_ADDONS = {"kwin-effects-better-blur-dx": "2.6.0-1.20261209_133349git811bce8.fc45",
                 "kwin-effect-roundcorners": "0.11.0.13-6.8.4.fc45"}
EFFECTS = "busctl --user call org.kde.KWin /Effects org.kde.kwin.Effects isEffectLoaded s "
FONT_LISTING = "find /usr/local/share/fonts/ichor -printf '%p %T@\\n' | sort"


class Reliability(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = first_install()

    def test_1_fresh_install_succeeds(self):
        self.assertEqual(exit_code(self.first), 0, self.first)
        changed = int(re.search(r"ichor: system changed=(\d+)", self.first).group(1))
        self.assertGreaterEqual(changed, 1, self.first)
        self.assertRegex(self.first, r"ichor: session changed=[1-9]")

    def test_1_ichor_packages_installed_at_their_pins(self):
        installed = dict(line.split() for line in vm.ssh(
            "rpm -q --qf '%{NAME} %{EVR}\\n' " + " ".join(ICHOR_PACKAGES)).stdout.splitlines())
        self.assertEqual(sorted(installed), sorted(ICHOR_PACKAGES))
        for name in ("klassy", "darkly", "darkly-qt6"):
            self.assertIn(".ichor", installed[name])
        for name, evr in PINNED_ADDONS.items():
            self.assertEqual(installed[name], evr)
        self.assertIn("klassy (cached)", self.first, "the guest compiled instead of using the bench cache")
        self.assertIn("darkly (cached)", self.first, "the guest compiled instead of using the bench cache")

    def test_2_second_install_changes_nothing(self):
        history = "dnf history list 2>/dev/null | wc -l"
        before = vm.ssh(history).stdout
        second = run_install()
        self.assertEqual(exit_code(second), 0, second)
        self.assertRegex(second, r"ichor: system changed=0 ok=\d+")
        self.assertIn("ichor: session changed=0", second)
        self.assertEqual(vm.ssh(history).stdout, before)
        self.assertNotIn("built", second)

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
        wait_for_session_unit()
        ran = vm.ssh("systemctl --user show ichor-session -p ExecMainStartTimestampMonotonic -p ExecMainStatus").stdout
        self.assertNotIn("ExecMainStartTimestampMonotonic=0\n", ran + "\n", "the login unit never ran")
        self.assertIn("ExecMainStatus=0", ran)
        journal = vm.ssh("journalctl --user -b -u ichor-session --no-pager").stdout
        self.assertIn("ichor: session changed=0", journal)

    def test_5_the_fork_replaces_the_stock_overview_at_login(self):
        self.assertTrue(vm.wait_until(lambda: vm.in_session(EFFECTS + "ichor_overview") == "b true", 60))
        self.assertEqual(vm.in_session(EFFECTS + "overview"), "b false")

    def test_6_lock_covers_the_plasma_release(self):
        locked = vm.ssh("dnf5 versionlock list").stdout
        for name in ("kwin", "kwin-common", "kdecoration", "plasma-workspace", *ICHOR_PACKAGES):
            self.assertRegex(locked, rf"(?m)^Package name: {re.escape(name)}$", name)

    def test_7_dnf_honours_an_ichor_lock(self):
        upgrades = vm.ssh("dnf5 check-upgrade -q 2>/dev/null | awk 'NF==3 && $1 ~ /\\./ {print $1}'", check=False).stdout.split()
        if not upgrades:
            self.skipTest("no pending upgrade to hold")
        name = upgrades[0].rsplit(".", 1)[0]
        evr = vm.ssh(f"rpm -q --qf '%{{EVR}}' {name}").stdout.strip()
        held = vm.ssh(
            "sudo cp /etc/dnf/versionlock.toml /tmp/versionlock.backup && "
            f"cd ~/dotfiles && python3 -c \"import sys; from generate.versionlock import merge, ichor_pins; "
            f"t = open('/etc/dnf/versionlock.toml').read(); sys.stdout.write(merge(t, ichor_pins(t) + [('{name}', '{evr}')]))\" "
            "| sudo tee /etc/dnf/versionlock.toml >/dev/null && "
            "dnf5 check-upgrade -q 2>/dev/null; sudo cp /tmp/versionlock.backup /etc/dnf/versionlock.toml", check=False).stdout
        self.assertNotRegex(held, rf"(?m)^{re.escape(name)}\.", f"{name} {evr} was offered despite the lock")

    def test_8_addon_plugins_resolve(self):
        libraries = vm.ssh("rpm -ql " + " ".join(ICHOR_PACKAGES) + " | grep '\\.so$'").stdout.split()
        self.assertGreaterEqual(len(libraries), 4, libraries)
        unresolved = vm.ssh("ldd " + " ".join(libraries) + " | grep 'not found'", check=False).stdout
        self.assertEqual(unresolved, "")

    def test_9_other_locks_survive(self):
        foreign = '[[packages]]\nname = \"firefox\"\ncomment = \"held by its owner\"\n' \
                  '[[packages.conditions]]\nkey = \"evr\"\ncomparator = \"<\"\nvalue = \"999\"\n'
        vm.ssh(f"printf '\\n{foreign}' | sudo tee -a /etc/dnf/versionlock.toml >/dev/null")
        again = run_install()
        self.assertEqual(exit_code(again), 0, again)
        kept = vm.ssh("python3 -c \"import tomllib; print([p['name'] for p in tomllib.load(open('/etc/dnf/versionlock.toml', 'rb'))['packages'] if p.get('comment') != 'ichor'])\"").stdout
        self.assertIn("firefox", kept)


if __name__ == "__main__":
    unittest.main()
