import tempfile
import unittest
from pathlib import Path

from generate.chart import load_surface
from tests.vm import greeters, vm
from tests.vm.bench import first_install
from tests.vm.pixels import Picture, close_to

LOGIN = load_surface("lock")
BACKDROP_POINTS = [(column, row) for column in (0.08, 0.22, 0.36, 0.64, 0.78, 0.92) for row in (0.10, 0.45, 0.70, 0.90)]


def guest(command):
    return vm.ssh(command, check=False).stdout.strip()


class Sddm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = first_install()

    def test_1_switched_for_the_next_boot(self):
        self.assertEqual(guest("systemctl is-enabled sddm.service"), "enabled")
        self.assertEqual(guest("systemctl is-enabled plasmalogin.service"), "disabled")
        written = int(guest("stat -c %Y /etc/sddm.conf.d/90-ichor.conf"))
        if int(guest("date -d \"$(uptime -s)\" +%s")) < written:
            self.assertEqual(guest("systemctl is-active plasmalogin.service"), "active")
            started = int(guest("date -d \"$(systemctl show -p ActiveEnterTimestamp --value plasmalogin.service)\" +%s"))
            self.assertLess(started, written, "plasmalogin was restarted after the switch")
        self.assertIn("sddm-wayland-plasma", guest("sudo dnf versionlock list"))

    def test_2_reboot_shows_the_ichor_greeter(self):
        vm.reboot(login=False)
        shot = vm.screendump(Path(tempfile.mkdtemp()) / "greeter.png")
        picture = Picture(shot)
        reference = greeters.reference_backdrop(picture.width, picture.height, LOGIN["lock.login.overlay.background"])
        for column, row in BACKDROP_POINTS:
            x, y = int(column * picture.width), int(row * picture.height)
            self.assertTrue(close_to(picture.pixel(x, y), reference.pixel(x, y), 4), (x, y, picture.pixel(x, y), reference.pixel(x, y)))

    def test_3_greeter_uses_bibata_and_reads_its_facts(self):
        pid = guest("pgrep -u sddm -x kwin_wayland").split()[0]
        environment = dict(line.split("=", 1) for line in guest(f"sudo cat /proc/{pid}/environ | tr '\\0' '\\n'").splitlines() if "=" in line)
        self.assertEqual(environment.get("XCURSOR_THEME"), "Bibata-Modern-Classic")
        self.assertEqual(environment.get("XCURSOR_SIZE"), "24")
        for directory in environment.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":"):
            if guest(f"test -e {directory}/icons/Bibata-Modern-Classic/cursors/left_ptr && echo yes") == "yes":
                break
        else:
            self.fail("the greeter compositor cannot see Bibata-Modern-Classic in its XDG_DATA_DIRS")
        kernel = ".".join(guest("uname -r").split(".")[:2])
        self.assertEqual(guest("cat /etc/ichor/greeter-facts.conf"), f"[General]\nos=fedora\nkernel={kernel}")

    def test_5_password_logs_in(self):
        vm.login()
        self.assertTrue(guest("pgrep -x plasmashell"), "no plasmashell after the greeter login")

    def test_6_no_denials(self):
        denials = guest("sudo ausearch -m avc -ts boot 2>/dev/null")
        for line in denials.splitlines():
            self.assertNotRegex(line, r'comm="(sddm|kwin_wayland)', line)


if __name__ == "__main__":
    unittest.main()
