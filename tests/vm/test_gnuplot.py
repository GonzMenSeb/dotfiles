import re
import tomllib
import unittest

from tests.vm import vm
from tests.vm.bench import exit_code, first_install, run_install

VERSIONLOCK = "/etc/dnf/versionlock.toml"
HELD = ("gnuplot-minimal", "gnuplot-common")
BRAILLE = re.compile("[⠀-⣿]")


def setUpModule():
    first_install()


def terminals():
    return vm.ssh("gnuplot -e 'set term' 2>&1").stdout


class IchorBuild(unittest.TestCase):
    def test_the_ichor_build_is_installed_and_held(self):
        installed = {name: vm.ssh(f"rpm -q --qf '%{{EVR}}' {name}").stdout for name in HELD}
        for name, evr in installed.items():
            self.assertIn(".ichor1.", evr, name)
        lock = tomllib.loads(vm.ssh(f"sudo cat {VERSIONLOCK}").stdout)
        held = {entry["name"]: entry["conditions"][0]["value"] for entry in lock["packages"]}
        for name, evr in installed.items():
            self.assertEqual(held.get(name), evr, name)

    def test_block_and_kittycairo_exist(self):
        listed = terminals()
        self.assertRegex(listed, r"(?m)^\s+block\b")
        self.assertRegex(listed, r"(?m)^\s+kittycairo\b")

    def test_block_braille_draws(self):
        drawn = vm.ssh("gnuplot -e 'set term block braille ansirgb size 73,30; plot sin(x)'").stdout
        self.assertRegex(drawn, BRAILLE)
        self.assertIn("\x1b[38;2;", drawn)

    def test_second_install_reuses_the_cache(self):
        output = run_install()
        self.assertEqual(exit_code(output), 0, output)
        self.assertIn("gnuplot (cached)", output)
        self.assertNotIn("built gnuplot", output)


if __name__ == "__main__":
    unittest.main()
