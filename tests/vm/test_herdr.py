import json
import re
import unittest

from generate.chart import load_surface
from tests.vm import herdr, vm
from tests.vm.bench import HERDR_PROGRAMS, HERDR_SETTINGS, exit_code, first_install, run_install

LOCK = vm.REPO / "lock" / "downloads.tsv"
INSTALL = load_surface("herdr-install")
TOKENS = load_surface("herdr-tokens")
ANSI = json.loads((vm.REPO / "spec" / "tokens.json").read_text())["ansi"]
HOME = INSTALL["herdr-install.config.root"]
STATE = "~/.local/state/ichor"
SWITCH = '{"name":"%s"}'


def pin(name):
    for row in LOCK.read_text().splitlines():
        row_name, version, url, _ = row.split("\t")
        if row_name == name:
            return version, f"~/.cache/ichor/downloads/{name}-{version}/{url.rsplit('/', 1)[1]}"
    raise KeyError(name)


def guest(command):
    return vm.ssh(command, check=False).stdout.strip()


def guest_json(path):
    return json.loads(vm.ssh(f"cat {path}").stdout)


def exists(path):
    return vm.ssh(f"test -e {path}", check=False).returncode == 0


def unpacked(name, command, strip=0):
    archive = pin(name)[1]
    return guest(f'work=$(mktemp -d) && tar -xzf {archive} -C "$work" --strip-components={strip} && cd "$work" && {command}')


def token_values():
    wanted = {}
    for key, tokens in TOKENS.items():
        match = re.fullmatch(r"herdr-tokens\.token\.([^.]+)\.herdr-token", key)
        if match:
            for name in tokens.split(", "):
                wanted[name] = TOKENS[f"herdr-tokens.token.{match[1]}.hex"].lower()
    return wanted


def theme_token(theme, name):
    if name.startswith("ansi"):
        return theme["ansi"][int(name[4:])].lower()
    return theme["colors"].get(name, theme.get(name, "")).lower()


def set_shared_layout(name):
    vm.ssh("python3 - <<'PY'\nimport json, pathlib\n"
           "path = pathlib.Path.home() / '.config/herdr-app/shared.json'\n"
           "shared = json.loads(path.read_text()) if path.exists() else {}\n"
           f"shared['layout'] = '{name}'\npath.write_text(json.dumps(shared))\nPY")


def installs_changing_nothing(output):
    return re.findall(r"ichor: (system|session) changed=(\d+)", output) == [("system", "0"), ("session", "0")]


class Installed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install()
        cls.home = HOME.replace("~", guest("echo $HOME"), 1)
        cls.mods = herdr.mod_names(vm.ssh(f"tar -tzf {pin('herdr-ichor-source')[1]}").stdout.split())
        herdr.launch()

    @classmethod
    def tearDownClass(cls):
        herdr.quit_app()

    def hashes(self):
        return guest(f"sha256sum {HOME}/layouts/ichor.json {HOME}/programs.json")

    def test_files_are_where_the_chart_puts_them(self):
        layouts, theme, mods = (INSTALL[f"herdr-install.copy.{part}.dest"] for part in ("layouts", "theme", "mods"))
        for path in (f"{layouts}ichor.json", f"{layouts}ichor.svg", f"{theme}ichor.json"):
            self.assertTrue(exists(path), path)
        self.assertTrue(self.mods)
        for mod in self.mods:
            self.assertTrue(exists(f"{mods}{mod}/mod.json"), mod)
        for tool in ("herdr-app", "herdr-core"):
            self.assertEqual(vm.ssh(f"test -x ~/.local/bin/{tool}", check=False).returncode, 0, tool)
        core = vm.ssh("~/.local/bin/herdr-core --version", check=False)
        self.assertEqual(core.returncode, 0)
        self.assertIn(pin("herdr-core")[0], core.stdout)

    def test_app_and_core_are_the_pinned_files(self):
        self.assertEqual(guest("sha256sum ~/.local/bin/herdr-app").split()[0],
                         unpacked("herdr-app", "sha256sum herdr-app/herdr-app").split()[0])
        self.assertEqual(guest("sha256sum ~/.local/bin/herdr-core").split()[0],
                         unpacked("herdr-core", "sha256sum herdr-core").split()[0])

    def test_status_shows_ichor_and_no_errors(self):
        report = herdr.status()
        self.assertEqual(report["layout"], "ichor")
        self.assertEqual(report["errors"], [])
        self.assertEqual(guest(f"find {HOME} -name '*.error'"), "")

    def test_every_mod_passes_herdr_check(self):
        for mod in self.mods:
            with self.subTest(mod=mod):
                result = herdr.run("check", f"{self.home}/mods/{mod}")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_theme_tokens_equal_the_chart(self):
        theme = guest_json(f"{HOME}/themes/ichor.json")
        colors = guest_json(f"{HOME}/layouts/ichor.json")["colors"]
        for name, wanted in token_values().items():
            with self.subTest(token=name):
                self.assertEqual(theme_token(theme, name), wanted, f"themes/ichor.json {name}")
                self.assertEqual(colors.get(name, "").lower(), wanted, f"layouts/ichor.json colors {name}")
        self.assertEqual([c.lower() for c in theme["ansi"]], ANSI)
        self.assertEqual([colors[f"ansi{i}"].lower() for i in range(16)], ANSI)

    def test_the_persons_files_kept_their_keys(self):
        settings = guest_json(f"{HOME}/settings.json")
        self.assertEqual(settings["zoom"], HERDR_SETTINGS["zoom"])
        self.assertEqual(settings["sounds"], HERDR_SETTINGS["sounds"])
        self.assertEqual(settings["updates"], "off")
        programs = guest_json(f"{HOME}/programs.json")["programs"]
        ours = json.loads(unpacked("herdr-ichor-source", "cat programs.ichor.json", strip=1))["programs"]
        self.assertIn(next(iter(HERDR_PROGRAMS["programs"])), programs)
        self.assertTrue(ours)
        self.assertLessEqual(set(ours), set(programs))
        self.assertEqual(guest_json(f"{HOME}/shared.json")["layout"], "ichor")

    def test_font_ships_inside_the_layout(self):
        layout = guest_json(f"{HOME}/layouts/ichor.json")
        self.assertEqual(layout["font"], INSTALL["herdr-install.credits.font.name"])
        self.assertRegex(guest(f"ls {HOME}/mods/ichor-side/fonts"), r"\.otf")
        self.assertEqual(guest("env -u FONTCONFIG_FILE fc-list : file | grep -c herdr-app || true"), "0")
        self.assertEqual(herdr.status()["errors"], [])

    def test_rerun_after_herdr_ran_changes_nothing(self):
        before = self.hashes()
        output = run_install()
        self.assertEqual(exit_code(output), 0, output)
        self.assertTrue(installs_changing_nothing(output), output)
        self.assertEqual(self.hashes(), before)
        self.assertEqual(guest(f"find {HOME} -name '*.error'"), "")

        self.addCleanup(herdr.cli, "do", "layout.switch", SWITCH % "ichor")
        herdr.cli("do", "layout.switch", SWITCH % "main")
        self.assertEqual(exit_code(run_install()), 0)
        self.assertEqual(herdr.status()["layout"], "main")

    def test_a_running_herdr_is_switched_live(self):
        herdr.quit_app()
        set_shared_layout("main")
        herdr.launch()
        running = herdr.pid()
        self.assertEqual(herdr.status()["layout"], "main")
        vm.ssh(f"rm -f {STATE}/herdr.applied")
        output = run_install()
        self.assertEqual(exit_code(output), 0, output)
        self.assertTrue(vm.wait_until(lambda: herdr.status()["layout"] == "ichor", 20), herdr.status())
        self.assertEqual(herdr.pid(), running)


if __name__ == "__main__":
    unittest.main()
