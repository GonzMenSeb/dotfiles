import unittest

from tests.vm import ghostty as window, vm
from tests.vm.bench import first_install
from tests.vm.pictures import settle


def setUpModule():
    first_install()


class QuickTerminalReboot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(window.close_all)

    def test_f12_and_ctrl_alt_t_survive_a_reboot(self):
        vm.reboot()
        window.wait_for_desktop()
        settle(window.f12_registered, "F12 to be registered after the reboot")
        settle(window.ctrl_alt_t_is_ghosttys, "Ctrl+Alt+T to belong to Ghostty after the reboot")
        window.assert_quick_terminal(self)


if __name__ == "__main__":
    unittest.main()
