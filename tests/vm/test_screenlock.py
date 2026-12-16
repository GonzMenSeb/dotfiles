import tempfile
import unittest
from pathlib import Path

from generate.chart import load_surface
from tests.vm import greeters, vm
from tests.vm.bench import exit_code, first_install, run_install
from tests.vm.pixels import Picture, close_to

LOCK = load_surface("lock")
BACKDROP_POINTS = [(column, row) for column in (0.08, 0.22, 0.36, 0.64, 0.78, 0.92) for row in (0.10, 0.45, 0.70, 0.90)]
PASSWORD = "fedora"


def guest(command):
    return vm.ssh(command, check=False).stdout.strip()


class ScreenLock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = first_install()
        vm.reboot()
        primary = next(output for output in vm.outputs() if output["primary"])
        vm.pointer(primary["x"] + primary["width"] // 2, primary["y"] + primary["height"] // 2)

    def test_10_lock_loads_the_ichor_qml(self):
        vm.lock()
        picture = Picture(vm.screendump(Path(tempfile.mkdtemp()) / "lock.png"))
        reference = greeters.reference_backdrop(picture.width, picture.height, LOCK["lock.lockscreen.overlay.background"])
        for column, row in BACKDROP_POINTS:
            x, y = int(column * picture.width), int(row * picture.height)
            self.assertTrue(close_to(picture.pixel(x, y), reference.pixel(x, y), 4), (x, y, picture.pixel(x, y), reference.pixel(x, y)))
        self.assertEqual(guest("journalctl --user -b --no-pager | grep -c 'Failed to load lockscreen QML'"), "0")

    def test_11_password_unlocks(self):
        vm.type_text(f"{PASSWORD}\n")
        gone = lambda: not vm.is_locked() and vm.ssh(f"pgrep -x {vm.LOCKER_COMM}", check=False).returncode != 0
        self.assertTrue(vm.wait_until(gone, 10), "the session stayed locked after the password")

    def test_12_plasmashell_keeps_its_shell(self):
        shell = guest("kreadconfig6 --file plasmashellrc --group Shell --key ShellPackage")
        self.assertIn(shell, ("", "org.kde.plasma.desktop"))
        plasmashell = "$(pgrep -u $(id -u) -x plasmashell | head -n 1)"
        self.assertEqual(guest(f"tr '\\0' '\\n' </proc/{plasmashell}/environ | grep -c '^PLASMA_DEFAULT_SHELL='"), "0")
        self.assertEqual(guest("ls ~/.config/plasma-*-appletsrc | xargs -n1 basename").split(), ["plasma-org.kde.plasma.desktop-appletsrc"])
        self.assertEqual(int(vm.plasma_eval("print(panels().length)")), len(vm.outputs()))

    def test_13_second_install_changes_nothing(self):
        second = run_install()
        self.assertEqual(exit_code(second), 0, second)
        self.assertIn("ichor: system changed=0", second)
        self.assertIn("ichor: session changed=0", second)


if __name__ == "__main__":
    unittest.main()
