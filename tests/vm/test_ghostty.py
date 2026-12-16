import re
import unittest

from generate import ghostty as chart
from tests.vm import vm
from tests.vm.bench import exit_code, first_install, run_install

CONFIG = "~/.config/ghostty/config.ghostty"
SHORTCUTS = {
    "new-tab": "new_tab",
    "split-right": "new_split:right",
    "split-down": "new_split:down",
    "zoom-pane": "toggle_split_zoom",
    "tab-overview": "toggle_tab_overview",
}


def shown_config():
    return vm.ssh("ghostty +show-config").stdout


def shown(key, text):
    return re.findall(rf"^{re.escape(key)} = (.*)$", text, re.MULTILINE)


class Install(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = first_install()

    def test_ghostty_is_the_pinned_build(self):
        self.assertEqual(vm.ssh("rpm -q ghostty").stdout.strip(), "ghostty-1.4.0-2.fc45.x86_64")
        self.assertRegex(vm.ssh("rpm -q gtk4-layer-shell").stdout.strip(), r"\.fc45\.")
        repo = vm.ssh("dnf5 repoquery --installed --qf '%{from_repo}\\n' gtk4-layer-shell").stdout.strip()
        self.assertNotIn("ichor-local", repo)

    def test_config_validates(self):
        result = vm.ssh("ghostty +validate-config 2>&1", check=False)
        self.assertEqual(result.stdout.strip(), "")

    def test_shown_config_is_ichors(self):
        text = shown_config()
        self.assertEqual(shown("window-theme", text), ["ghostty"])
        self.assertEqual(shown("bold-color", text), ["bright"])
        self.assertEqual(shown("quick-terminal-size", text), [f"{chart.setting('quick-terminal-size')}%"])

    def test_ichor_wins_over_the_users_own_keys(self):
        vm.ssh(f"cp {CONFIG} /tmp/ichor-config.saved")
        try:
            vm.ssh(f"{{ printf 'font-family = DejaVu Sans Mono\\nbackground = #ffffff\\nfont-size = 14\\n'; cat /tmp/ichor-config.saved; }} > {CONFIG}")
            text = shown_config()
        finally:
            vm.ssh(f"cp /tmp/ichor-config.saved {CONFIG}")
        self.assertEqual(shown("font-family", text)[0], chart.setting("font-family"))
        self.assertEqual(shown("background", text), [chart.spec()[chart.CHROME + "win.background.void"]])
        self.assertEqual(shown("font-size", text), [str(chart.setting("font-size"))])

    def test_chart_shortcuts_are_ghostty_defaults(self):
        keybinds = vm.ssh("ghostty +list-keybinds --plain").stdout
        for name, action in SHORTCUTS.items():
            trigger = chart.keybind_trigger(chart.spec()[f"gh-splits.shortcut.{name}"])
            self.assertIn(f"{trigger}={action}", keybinds.replace(" ", ""), name)

    def test_second_install_changes_nothing(self):
        again = run_install()
        self.assertEqual(exit_code(again), 0, again)
        self.assertIn("ichor: system changed=0", again)
        self.assertIn("ichor: session changed=0", again)


if __name__ == "__main__":
    unittest.main()
