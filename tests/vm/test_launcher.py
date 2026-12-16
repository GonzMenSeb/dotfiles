import contextlib
import json
import shlex
import unittest

from generate import launcher
from tests.vm import vm
from tests.vm.bench import first_install, run_install
from tests.vm.pictures import close_to, settle, shot

ACTIVATE = "busctl --user call org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell activateLauncherMenu"
KRUNNER_APP = "busctl --user call org.kde.krunner /App org.kde.krunner.App"
KRUNNER_BINARY = "/usr/bin/ichor-krunner"
STOCK_KRUNNER_BINARY = "/usr/bin/krunner"
GLOBALACCEL = "busctl --user call org.kde.kglobalaccel /kglobalaccel org.kde.KGlobalAccel"
LAUNCHER_ACTION = ("plasmashell", "activate application launcher", "", "")
KRUNNER_ACTION = ("org.kde.krunner.desktop", "_launch", "", "")
APPLIED_STAMP = "~/.local/state/ichor/launcher.applied"
KRUNNER_WINDOW = ('workspace.windowList().filter(w => w.caption === "KRunner")'
                  '.map(w => ({x: w.frameGeometry.x, y: w.frameGeometry.y, width: w.frameGeometry.width}))')
GEOMETRY_TOLERANCE = (1, 2)
APPLICATION_DIRECTORIES = ("/usr/share/applications", "/var/lib/flatpak/exports/share/applications",
                           "~/.local/share/flatpak/exports/share/applications")
FIELD_TOLERANCE = 3
BONE_TOLERANCE = 24
GLYPH_ASPECT = (0.6, 1.7)
GLYPH_SIDE = (10, 26)
ROWS_SHOWN = 2


@contextlib.contextmanager
def opened():
    vm.in_session(ACTIVATE, check=True)
    try:
        yield
    finally:
        vm.in_session(ACTIVATE, check=True)


@contextlib.contextmanager
def krunner_shown():
    vm.in_session(f"{KRUNNER_APP} display", check=True)
    try:
        yield
    finally:
        vm.in_session(f"{KRUNNER_APP} toggleDisplay")


def owner_executable():
    status = vm.in_session("busctl --user status org.kde.krunner")
    return next((line.partition("=")[2] for line in status.splitlines() if line.startswith("Exe=")), "")


def action_keys(action):
    text = vm.in_session(f"{GLOBALACCEL} shortcutKeys as 4 {' '.join(shlex.quote(part) for part in action)}", check=True)
    return {sequence[0] for sequence in launcher.parse_busctl_keys(text)}


def pointer_output():
    x, y = vm.cursor()
    return next(o for o in vm.outputs() if o["x"] <= x < o["x"] + o["width"] and o["y"] <= y < o["y"] + o["height"])


def installed(candidates):
    return any(vm.ssh(f"test -e {directory}/{candidate}", check=False).returncode == 0
               for candidate in candidates for directory in APPLICATION_DIRECTORIES)


def find_field(picture):
    ash = launcher.spec()["launcher.input.base.background.ash"]
    for y in range(picture.height // 3):
        run = 0
        for x in range(picture.width // 2):
            run = run + 1 if close_to(picture.pixel(x, y), ash, FIELD_TOLERANCE) else 0
            if run == launcher.kickoff_values()["width"] // 2:
                left = x - run + 1
                probe = left + run
                bottom = y
                while close_to(picture.pixel(probe, bottom + 1), ash, FIELD_TOLERANCE):
                    bottom += 1
                return left, y, bottom
    return None


def glyph_clusters(picture, left, top, width, height):
    bone = launcher.palette()["bone"]
    mask = {(x, y) for y in range(top, top + height) for x in range(left, left + width)
            if close_to(picture.pixel(x, y), bone, BONE_TOLERANCE)}
    clusters = []
    while mask:
        stack, found = [mask.pop()], []
        while stack:
            x, y = stack.pop()
            found.append((x, y))
            near = [(x + dx, y + dy) for dx in range(-3, 4) for dy in range(-3, 4) if (x + dx, y + dy) in mask]
            mask.difference_update(near)
            stack.extend(near)
        xs, ys = [p[0] for p in found], [p[1] for p in found]
        clusters.append((max(xs) - min(xs) + 1, max(ys) - min(ys) + 1))
    return [(w, h) for w, h in clusters
            if GLYPH_SIDE[0] <= w <= GLYPH_SIDE[1] and GLYPH_SIDE[0] <= h <= GLYPH_SIDE[1]
            and GLYPH_ASPECT[0] <= w / h <= GLYPH_ASPECT[1]]


class Kickoff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install()

    def test_plasmoid_is_in_the_bar(self):
        count = vm.plasma_eval('print(panels().reduce((n, p) => n + p.widgets("org.ichor.launcher").length, 0))')
        self.assertGreaterEqual(int(count), 1)

    def test_opens_from_activate_launcher_menu(self):
        self.assertIsNone(find_field(shot("kickoff-closed")))
        with opened():
            settle(lambda: find_field(shot("kickoff-open")) is not None, "the launcher's search field")

    def test_pinned_slots_match_installed_apps(self):
        expected = sum(installed(slot["candidates"]) for slot in launcher.pinned())
        with opened():
            settle(lambda: find_field(shot("kickoff-pinned")) is not None, "the launcher's search field")
            picture = shot("kickoff-pinned")
            left, _, bottom = find_field(picture)
            values = launcher.kickoff_values()
            cell = values["cellPadding"] * 2 + values["tileSize"] + values["cellGap"] + values["labelFontSize"] * 2
            region = sum(values["pinnedHeaderMargins"]) + values["sectionFontSize"] * 2 + ROWS_SHOWN * (cell + values["rowGap"])
            found = glyph_clusters(picture, left, bottom, values["width"] - 2 * values["padding"], region)
        self.assertEqual(len(found), expected, found)

    def test_no_qml_warnings(self):
        with opened():
            settle(lambda: find_field(shot("kickoff-log")) is not None, "the launcher's search field")
        log = vm.in_session("journalctl --user -b -o cat | grep -E 'org[.]ichor[.]launcher.*[.](qml|js):[0-9]+' | head -n 20")
        self.assertEqual(log, "")


class KRunnerPackage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install()

    def test_package_owns_only_its_binary(self):
        files = vm.ssh("rpm -ql ichor-krunner").stdout.split()
        self.assertIn("/usr/bin/ichor-krunner", files)
        owned = ("/usr/bin/ichor-krunner", "/usr/share/licenses/ichor-krunner", "/usr/lib/.build-id")
        self.assertEqual([path for path in files if not path.startswith(owned)], [])

    def test_plasma_workspace_is_untouched(self):
        self.assertEqual(vm.ssh("rpm -V plasma-workspace", check=False).stdout.strip(), "")

    def test_fork_lists_the_stock_runners(self):
        listing = vm.in_session("ichor-krunner --list", check=True)
        self.assertIn("krunner_services", listing)


class KRunnerActivation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install()

    def test_krunner_owner_is_the_fork(self):
        with krunner_shown():
            settle(lambda: owner_executable() == KRUNNER_BINARY, "ichor-krunner to own org.kde.krunner")

    def test_shortcuts_follow_the_chart(self):
        chart = set(launcher.krunner_keys())
        self.assertEqual(action_keys(KRUNNER_ACTION), chart)
        self.assertEqual(action_keys(LAUNCHER_ACTION) & chart, set())

    def test_meta_opens_krunner(self):
        output = pointer_output()
        vm.key("tap", "meta_l")
        try:
            settle(lambda: json.loads(vm.kwin_eval(KRUNNER_WINDOW)), "the KRunner window")
            frame = json.loads(vm.kwin_eval(KRUNNER_WINDOW))[0]
        finally:
            vm.in_session(f"{KRUNNER_APP} toggleDisplay")
        self.assertAlmostEqual(frame["x"] + frame["width"] / 2, output["x"] + output["width"] / 2, delta=GEOMETRY_TOLERANCE[0])
        self.assertAlmostEqual(frame["y"], output["y"] + output["height"] // 3, delta=GEOMETRY_TOLERANCE[1])

    def test_a_running_stock_krunner_is_replaced(self):
        vm.in_session("systemctl --user start plasma-krunner.service", check=True)
        settle(lambda: owner_executable() == STOCK_KRUNNER_BINARY, "the stock krunner to own the name")
        vm.ssh(f"rm -f {APPLIED_STAMP}")
        vm.ssh("~/dotfiles/install --session", check=True)
        with krunner_shown():
            settle(lambda: owner_executable() == KRUNNER_BINARY, "ichor-krunner to replace the stock owner")

    def test_second_install_changes_nothing(self):
        shell = vm.in_session("pgrep -u $(id -u) -x plasmashell")
        output = run_install()
        self.assertIn("ichor: system changed=0", output)
        self.assertIn("ichor: session changed=0", output)
        self.assertEqual(vm.in_session("pgrep -u $(id -u) -x plasmashell"), shell)


if __name__ == "__main__":
    unittest.main()
