import unittest

from tests.vm import vm
from tests.vm.bench import first_install

OUTPUTS = 3
EFFECTS = "busctl --user call org.kde.KWin /Effects org.kde.kwin.Effects isEffectLoaded s "


class InputPlumbing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install(outputs=OUTPUTS)

    def test_input_reaches_the_guest(self):
        vm.pointer(1000, 300)
        self.assertEqual(vm.cursor(), (1000, 300))
        vm.key("tap", "shift")
        self.assertEqual(vm.cursor(), (1000, 300))

    def test_pointer_reaches_every_output(self):
        found = vm.outputs()
        self.assertEqual(len(found), OUTPUTS)
        for output in found:
            target = (output["x"] + output["width"] // 2, output["y"] + output["height"] // 2)
            vm.pointer(*target)
            self.assertEqual(vm.cursor(), target)


class Fork(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install(outputs=OUTPUTS)

    def test_fork_is_installed_loaded_and_the_stock_effect_is_not(self):
        self.assertEqual(vm.in_session(EFFECTS + "ichor_overview"), "b true")
        self.assertEqual(vm.in_session(EFFECTS + "overview"), "b false")
        self.assertEqual(vm.ssh("rpm -q ichor-overview", check=False).returncode, 0)
        self.assertRegex(vm.ssh("dnf5 versionlock list").stdout, r"(?m)^Package name: ichor-overview$")
        journal = vm.in_session("journalctl --user -b -t kwin_wayland --no-pager")
        self.assertNotIn("Failed to load overview", journal)
