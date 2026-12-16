import json
import re
import time
import unittest

from generate import spicetify
from generate.chart import load_surface
from tests.vm import vm
from tests.vm.bench import exit_code, first_install, run_install

BUILD = load_surface("spbuild")
REF = BUILD["spbuild.install.flatpak.app.id"]
DEPLOY = f"~/.local/share/flatpak/app/{REF}/x86_64/stable/active/files/extra/share/spotify"
PREFS = f"~/.var/app/{REF}/config/spotify/prefs"
THEME = "~/.config/spicetify/Themes/Ichor"
TOOL = "~/.local/share/ichor/spicetify"
DEBUG_PORT = 9222
CLIENT_SECONDS = 90
SETTLE_SECONDS = 10


def table(path):
    rows = [line.split("\t") for line in (vm.REPO / "lock" / path).read_text().splitlines()]
    return {row[0]: row[1:] for row in rows}


def pinned_download(name):
    version, _, sha = table("downloads.tsv")[name]
    return version, sha


def guest(command):
    return vm.ssh(command, check=False).stdout.strip()


def guest_text(command):
    return vm.ssh(command).stdout


def exists(path):
    return vm.ssh(f"test -e {path}", check=False).returncode == 0


def installs_changing_nothing(output):
    return re.findall(r"ichor: (system|session) changed=(\d+)", output) == [("system", "0"), ("session", "0")]


def pages():
    try:
        listed = json.loads(vm.ssh(f"curl -s http://127.0.0.1:{DEBUG_PORT}/json/list", check=False).stdout)
    except ValueError:
        return []
    return listed if isinstance(listed, list) else []


def instances():
    return vm.in_session("flatpak ps --columns=application").split().count(REF)


def stop_client():
    vm.in_session(f"flatpak kill {REF}")
    if not vm.wait_until(lambda: instances() == 0, 20):
        vm.in_session("pkill -u $(id -u) -x spotify")


def start_client():
    vm.in_session(f"(nohup flatpak run {REF} --remote-debugging-port={DEBUG_PORT} '--remote-allow-origins=*' "
                  ">/tmp/spotify.log 2>&1 </dev/null &)")
    if not vm.wait_until(pages, CLIENT_SECONDS):
        raise RuntimeError(f"Spotify listed no page in {CLIENT_SECONDS} s: {guest('tail -n 20 /tmp/spotify.log')}")


class Applied(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install()
        cls.deploy = guest(f"echo {DEPLOY}")
        cls.prefs = guest(f"echo {PREFS}")

    def test_applied_colours_are_the_eighteen_chart_values(self):
        colors = guest_text(f"cat {DEPLOY}/Apps/xpui/colors.css")
        for key in spicetify.COLOR_KEYS:
            with self.subTest(key=key):
                self.assertIn(f"--spice-{key}: #{BUILD[f'spbuild.colorini.{key}.hex']};", colors)
        self.assertEqual(len(re.findall(r"--spice-rgb-[\w-]+:", colors)), len(spicetify.COLOR_KEYS))

    def test_client_starts_and_stays_up_logged_out(self):
        self.addCleanup(stop_client)
        since = guest("uptime -s")
        try:
            start_client()
        except RuntimeError as error:
            self.fail(str(error))
        time.sleep(SETTLE_SECONDS)
        self.assertTrue(pages(), "the client went away")
        self.assertEqual(guest(f"coredumpctl list --no-pager --since '{since}' 2>&1 | grep -ciE 'spotify|cef' || true"), "0")
        self.assertEqual(instances(), 1)
        self.assertEqual(guest(f"pgrep -u $(id -u) -f '^{self.deploy}/spotify' || true"), "")

    def test_config_holds_the_chart_values(self):
        config = guest_text("cat ~/.config/spicetify/config-xpui.ini")
        for key, value in spicetify.config(self.deploy, self.prefs):
            with self.subTest(key=key):
                self.assertRegex(config, rf"(?m)^{key}\s*=\s*{re.escape(value)}$")

    def test_every_hook_exists_in_the_applied_client(self):
        for hook in spicetify.hooks():
            with self.subTest(hook=hook):
                found = vm.ssh(f"grep -qF -- {hook} {DEPLOY}/Apps/xpui/*.css {DEPLOY}/Apps/xpui/xpui-modules.js", check=False)
                self.assertEqual(found.returncode, 0, f"{hook} is in no applied css and not in xpui-modules.js")

    def test_flatpak_is_at_the_pinned_commit_and_masked(self):
        _, version, commit = table("flatpaks.tsv")[REF]
        self.assertEqual(guest(f"flatpak info --user --show-commit {REF}"), commit)
        self.assertIn(REF, guest("flatpak mask --user").split())
        self.assertRegex(guest(f"flatpak info --user {REF}"), rf"Version:\s+{re.escape(version)}")

    def test_geist_is_visible_inside_the_sandbox(self):
        self.assertTrue(guest(f"flatpak run --command=fc-match {REF} Geist").startswith("Geist"))

    def test_restore_then_install_reapplies(self):
        before = guest("pgrep -u $(id -u) -x spotify | sort")
        vm.ssh("HTTPS_PROXY=http://127.0.0.1:9 ~/.local/bin/spicetify -n restore")
        self.assertTrue(exists(f"{DEPLOY}/Apps/xpui.spa"), "restore did not bring the stock deploy back")
        output = run_install()
        self.assertEqual(exit_code(output), 0, output)
        self.assertTrue(exists(f"{DEPLOY}/Apps/xpui/user.css"), output)
        self.assertFalse(exists(f"{DEPLOY}/Apps/xpui.spa"), output)
        self.assertNotIn(("session", "0"), re.findall(r"ichor: (system|session) changed=(\d+)", output))
        self.assertEqual(guest("pgrep -u $(id -u) -x spotify | sort"), before)

    def test_second_install_changes_nothing(self):
        stamp = f"stat -c '%y' {DEPLOY}/Apps/xpui/user.css"
        before = (guest(stamp), guest(f"flatpak info --user --show-commit {REF}"),
                  guest(f"readlink ~/.local/share/flatpak/app/{REF}/x86_64/stable/active"))
        output = run_install()
        self.assertEqual(exit_code(output), 0, output)
        self.assertTrue(installs_changing_nothing(output), output)
        self.assertEqual((guest(stamp), guest(f"flatpak info --user --show-commit {REF}"),
                          guest(f"readlink ~/.local/share/flatpak/app/{REF}/x86_64/stable/active")), before)

    def test_theme_files_equal_the_generators(self):
        self.assertEqual(guest_text(f"cat {THEME}/color.ini"), spicetify.color_ini())
        self.assertEqual(guest_text(f"cat {THEME}/user.css"), spicetify.user_css())

    def test_tool_and_css_map_are_the_pinned_files(self):
        _, map_sha = pinned_download("spicetify-css-map")
        self.assertEqual(guest(f"sha256sum {TOOL}/css-map.json").split()[0], map_sha)
        self.assertIn(pinned_download("spicetify")[0], guest("~/.local/bin/spicetify -v 2>&1"))

    def test_user_css_is_applied_and_linked(self):
        self.assertEqual(guest_text(f"cat {DEPLOY}/Apps/xpui/user.css"), spicetify.user_css())
        index = guest_text(f"cat {DEPLOY}/Apps/xpui/index.html")
        self.assertRegex(index, r"<link[^>]*href='colors\.css'[^>]*>\s*<link[^>]*href='user\.css'[^>]*>")


if __name__ == "__main__":
    unittest.main()
