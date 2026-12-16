import unittest

from tests.vm import vm
from tests.vm.bench import exit_code, first_install, run_install
from tests.vm.pictures import luminance, settle, shot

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


def primary_centre():
    output = next(o for o in vm.outputs() if o["primary"])
    return output["x"] + output["width"] // 2, output["y"] + output["height"] // 2


def centre_grey():
    return luminance(shot("centre").pixel(*primary_centre()))


def overview_watch():
    before = centre_grey()
    return lambda: abs(centre_grey() - before) > 8


class Handover(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install(outputs=OUTPUTS)

    def test_meta_w_belongs_to_the_fork(self):
        self.assertEqual(vm.owner_of("Meta+W"), "Overview")
        opened = overview_watch()
        vm.invoke_shortcut("Overview")
        settle(opened, "the overview opening")
        vm.invoke_shortcut("Overview")
        settle(lambda: not opened(), "the overview closing")

    def test_top_left_corner_opens_the_overview(self):
        opened = overview_watch()
        vm.pointer(1, 1)
        settle(opened, "the overview opening from the corner")
        vm.key("tap", "esc")
        settle(lambda: not opened(), "the overview closing")

    def test_second_install_changes_nothing(self):
        output = run_install()
        self.assertEqual(exit_code(output), 0, output)
        self.assertIn("ichor: session changed=0", output)
