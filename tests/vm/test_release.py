import unittest

from generate.release import tested_kwin, tested_set
from tests.vm import vm
from tests.vm.bench import first_install


class TestedRelease(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = first_install()

    def test_installed_release_is_the_tested_one(self):
        tested = tested_set()
        installed = dict(line.split() for line in vm.ssh("bash -c 'source ~/dotfiles/lib/lock.sh; plasma_release'").stdout.splitlines())
        self.assertEqual(installed.get("kwin"), tested["kwin"])
        fedora = {name: evr for name, evr in installed.items() if ".ichor" not in evr}
        self.assertEqual({name: evr for name, evr in fedora.items() if tested.get(name) != evr}, {})

    def test_a_tested_release_is_kept(self):
        self.assertIn(f"ok       Plasma release {tested_kwin()}", self.first)
        self.assertNotIn("Plasma moved", self.first)


if __name__ == "__main__":
    unittest.main()
