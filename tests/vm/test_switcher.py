import unittest

from generate import switcher
from tests.vm import vm
from tests.vm.bench import first_install
from tests.vm.pictures import settle

OUTPUTS = 3
TABBOX = "~/.local/share/kwin/tabbox"
KWIN_JOURNAL = "journalctl --user -b -t kwin_wayland --no-pager"


def kwinrc(key):
    return vm.ssh(f"kreadconfig6 --file kwinrc --group TabBox --key {key}").stdout.strip()


def open_and_close_switcher():
    vm.key("down", "alt")
    vm.key("tap", "tab")
    vm.key("up", "alt")


class Selection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install(outputs=OUTPUTS)

    def test_layout_is_the_ichor_package_and_scope_follows_the_chart(self):
        self.assertEqual(kwinrc("LayoutName"), switcher.package_id())
        self.assertEqual([kwinrc(key) for key in ("DesktopMode", "MultiScreenMode", "ShowScreenMode")], ["1", "0", "0"])
        self.assertEqual(vm.ssh(f"ls {TABBOX} | grep -c '^ichor-'").stdout.strip(), "1")
        open_and_close_switcher()
        settle(lambda: vm.ssh("pgrep -x kwin_wayland", check=False).returncode == 0, "KWin after the switcher")
        journal = vm.in_session(KWIN_JOURNAL)
        self.assertNotIn("brokentabbox", journal)
        self.assertNotIn("Could not load window switcher package", journal)
        self.assertNotIn("Component failed to load", journal)


if __name__ == "__main__":
    unittest.main()
