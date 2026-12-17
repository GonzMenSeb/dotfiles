import json
import math
import re
import time
import unittest

from generate.chart import load_surface
from tests.vm import herdr, vm
from tests.vm.bench import HERDR_PROGRAMS, HERDR_SETTINGS, exit_code, first_install, run_install
from tests.vm.pictures import channels, close_to, luminance

LOCK = vm.REPO / "lock" / "downloads.tsv"
INSTALL = load_surface("herdr-install")
TOKENS = load_surface("herdr-tokens")
HERDR = load_surface("herdr")
AGENTS = load_surface("herdr-agents")
SIDEBAR = load_surface("herdr-sidebar")
STATES = load_surface("herdr-states")
VIEWS = load_surface("herdr-views")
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


def css_hex(css):
    return re.search(r"#[0-9a-f]{6}", css).group()


def layout_node(node, ident):
    if node.get("id") == ident:
        return node
    for child in node.get("children", []):
        found = layout_node(child, ident)
        if found:
            return found
    return None


def builtin_programs():
    lines = guest(f"tar -xOzf {pin('herdr-app')[1]} herdr-app/herdr-app | grep -a -o '\"[a-z0-9_-]*\": *{{\"name\":\"[^}}]*}}'")
    entries = (json.loads("{" + line + "}") for line in lines.splitlines())
    return {name: entry for found in entries for name, entry in found.items()}


def agent_ids():
    return sorted({key.split(".")[2] for key in AGENTS if re.fullmatch(r"herdr-agents\.agent\.[a-z]+\.name", key)})


class Chart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install()
        cls.home = HOME.replace("~", guest("echo $HOME"), 1)

    def layout(self):
        return guest_json(f"{HOME}/layouts/ichor.json")

    def test_layout_sizes_are_the_charts(self):
        layout = self.layout()
        size = lambda ident: layout_node(layout, ident)["size"]
        self.assertEqual(size("sidebar")["px"], SIDEBAR["herdr-sidebar.column.width"])
        self.assertEqual(size("sidebar-top")["px"], SIDEBAR["herdr-sidebar.top-row.height.caption"])
        self.assertEqual(size("sidebar-footer")["px"], SIDEBAR["herdr-sidebar.footer.height.caption"])
        self.assertEqual(size("tabs")["px"], HERDR["herdr.tabbar.height.caption"])
        self.assertEqual(size("panel")["px"], HERDR["herdr.panel.width"])
        self.assertEqual(size("spaces"), size("agents"))
        self.assertIn("share the height equally", SIDEBAR["herdr-sidebar.column.layout.rule"])
        pane = layout_node(layout, "main")["content"]["pane"]
        self.assertEqual(pane["gap"], HERDR["herdr.canvas.gap"])
        self.assertEqual(layout_node(layout, "work-body")["padding"], HERDR["herdr.canvas.padding"])
        self.assertEqual(pane["header"]["height"], HERDR["herdr.pane.header.height"])
        self.assertEqual(pane["corners"]["radii"], [HERDR["herdr.pane.radius"]] * 4)
        self.assertEqual(layout["titlebar"], "none")

    def test_layout_colours_are_the_charts(self):
        layout = self.layout()
        colours = layout["colors"]
        pane = layout_node(layout, "main")["content"]["pane"]
        self.assertEqual(colours[pane["focus"]["color"]].lower(), HERDR["herdr.pane.focused.border-color"])
        self.assertEqual(colours[pane["border"]["color"]].lower(), HERDR["herdr.pane.unfocused.border-color"])
        self.assertEqual(pane["focus"]["width"], int(re.match(r"(\d+) px", HERDR["herdr.pane.focused.outline.caption"]).group(1)))
        self.assertEqual(colours["canvas"].lower(), HERDR["herdr.canvas.background"])
        self.assertEqual(colours["chrome"].lower(), SIDEBAR["herdr-sidebar.column.background"])
        self.assertEqual(colours["background"].lower(), HERDR["herdr.pane.background"])
        self.assertEqual(colours["selection"].lower(), HERDR["herdr.terminal.selection.background"])
        self.assertEqual(colours["cursor"].lower(), HERDR["herdr.terminal.cursor.focused.background"])
        self.assertEqual(colours["terminal_foreground"].lower(), HERDR["herdr.terminal.color"])
        self.assertEqual(colours["ansi1"].lower(), HERDR["herdr.key.deletion"])
        self.assertEqual(colours["blocked"].lower(), STATES["herdr-states.needs-you.text.color"])
        self.assertEqual(colours["ansi10"].lower(), SIDEBAR["herdr-sidebar.machine-card.dot.color"])

    def test_the_agent_table_is_the_charts(self):
        built_in = builtin_programs()
        ours = guest_json(f"{HOME}/programs.json")["programs"]
        ids = agent_ids()
        self.assertEqual(len(ids), 20)
        for agent in ids:
            with self.subTest(agent=agent):
                entry = {**built_in.get(agent, {}), **ours.get(agent, {})}
                prefix = f"herdr-agents.agent.{agent}"
                self.assertEqual(entry["name"], AGENTS[f"{prefix}.name"])
                self.assertEqual(entry["run"][0], AGENTS[f"{prefix}.process.run"])
                self.assertEqual(entry["icon"], AGENTS[f"{prefix}.icon"])
                if f"{prefix}.process.match" in AGENTS:
                    self.assertIn(AGENTS[f"{prefix}.process.match"], entry["match"])

    def test_the_repo_agents_and_the_generic_mark_are_in_place(self):
        built_in = builtin_programs()
        generic = AGENTS["herdr-agents.logo.generic.file"]
        self.assertEqual(built_in[AGENTS["herdr-agents.logo.fallback"]]["icon"], generic)
        self.assertTrue(exists(f"{HOME}/{AGENTS['herdr-agents.programs.merge.target'].rsplit('/', 1)[1]}"))
        self.assertTrue(unpacked("herdr-ichor-source", f"test -e {AGENTS['herdr-agents.programs.file']} && echo yes", strip=1))
        for agent in agent_ids():
            icon = AGENTS[f"herdr-agents.agent.{agent}.icon"]
            if icon.startswith(AGENTS["herdr-agents.logo.repo.dir"]):
                self.assertTrue(exists(f"{HOME}/{icon}"), icon)


SIDE = SIDEBAR["herdr-sidebar.column.width"] + SIDEBAR["herdr-sidebar.column.border-right.width"]
ART = HERDR["herdr.pane.focused.border-color"]
ALARM = STATES["herdr-states.needs-you.text.color"]
CLAUDE_ORANGE = "#d97757"


def spans(picture, x, y, dx, dy, count, tolerance=1):
    found, at = [], 0
    for colour, length in herdr.runs(picture, x, y, dx, dy, count, tolerance):
        found.append((colour, at, length))
        at += length
    return found


def logo_clusters(picture, region):
    left, top, right, bottom = region
    points = sorted((y, x) for y in range(top, bottom) for x in range(left, right) if close_to(picture.pixel(x, y), CLAUDE_ORANGE, 70))
    groups = []
    for y, x in points:
        if groups and y - groups[-1][-1][0] <= 3:
            groups[-1].append((y, x))
        else:
            groups.append([(y, x)])
    return [(min(x for _, x in group), group[0][0], max(x for _, x in group) + 1, group[-1][0] + 1) for group in groups]


def lift(picture, box, background):
    left, top, right, bottom = box
    values = [luminance(picture.pixel(x, y)) - luminance(background) for y in range(top, bottom) for x in range(left, right)]
    return sum(values) / len(values)


class Look(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install()
        herdr.launch()
        for space in herdr.spaces():
            herdr.cli("do", "space.close", json.dumps({"id": space["id"], "confirmed": True}))
        herdr.seed_agents()
        herdr.select_space(herdr.AGENTS[0][0])
        cls.base = herdr.shot("base")
        cls.height = cls.base.height
        herdr.select_space("judicabot")
        cls.working = herdr.shot("working")
        herdr.select_space("infrastructure")
        cls.idle = herdr.shot("idle")
        herdr.select_space("proxy-pool")
        herdr.cli("do", "layout.show", json.dumps({"id": "panel"}))
        herdr.cli("do", "layout.select", json.dumps({"stack": "panel-body", "child": "files"}))
        time.sleep(2 * herdr.SETTLE)
        cls.panel = herdr.shot("panel")
        herdr.cli("do", "pane.split", json.dumps({"direction": "right"}))
        time.sleep(herdr.SETTLE)
        cls.split = herdr.shot("split")

    @classmethod
    def tearDownClass(cls):
        for space in herdr.spaces():
            herdr.cli("do", "space.close", json.dumps({"id": space["id"], "confirmed": True}))
        herdr.cli("do", "layout.hide", json.dumps({"id": "panel"}))
        herdr.quit_app()

    def column(self, picture, x, top=0, bottom=None, tolerance=1):
        return [(colour, top + start, length) for colour, start, length in spans(picture, x, top, 0, 1, (bottom or picture.height) - top, tolerance)]

    def test_sidebar_is_255_crypt_with_a_1px_ash_line(self):
        runs = spans(self.base, 0, self.height - 60, 1, 0, SIDE + 12)
        crypt, ash = runs[0], runs[1]
        self.assertTrue(close_to(crypt[0], SIDEBAR["herdr-sidebar.column.background"], 2), crypt)
        self.assertAlmostEqual(crypt[2], SIDEBAR["herdr-sidebar.column.width"], delta=1)
        self.assertTrue(close_to(ash[0], css_hex(SIDEBAR["herdr-sidebar.column.border-right"]), 2), ash)
        self.assertEqual(ash[2], SIDEBAR["herdr-sidebar.column.border-right.width"])

    def test_tab_bar_is_43_crypt_with_a_1px_ash_line(self):
        crypt, ash, canvas, border = self.column(self.base, SIDE + 480, 0, 90)[:4]
        self.assertTrue(close_to(crypt[0], HERDR["herdr.tabbar.background"], 2), crypt)
        self.assertAlmostEqual(crypt[2], HERDR["herdr.tabbar.height.caption"], delta=1)
        self.assertTrue(close_to(ash[0], css_hex(HERDR["herdr.tabbar.border-bottom"]), 2), ash)
        self.assertEqual(ash[2], 1)
        self.assertTrue(close_to(canvas[0], HERDR["herdr.canvas.background"], 2), canvas)
        self.assertAlmostEqual(canvas[2], HERDR["herdr.canvas.padding"], delta=1)
        self.assertTrue(close_to(border[0], HERDR["herdr.pane.unfocused.border-color"], 2), border)

    def test_pane_header_is_28_with_a_line_under_it(self):
        runs = self.column(self.base, SIDE + 480, 0, 120)
        void, line = runs[4], runs[5]
        self.assertTrue(close_to(void[0], HERDR["herdr.pane.background"], 2), void)
        self.assertTrue(close_to(line[0], css_hex(HERDR["herdr.pane.header.border-bottom"]), 2), line)
        self.assertAlmostEqual(void[2] + line[2], HERDR["herdr.pane.header.height"], delta=1)
        self.assertTrue(close_to(runs[6][0], HERDR["herdr.pane.background"], 2), runs[6])

    def test_panes_are_void_cards_6px_apart_on_abyss(self):
        runs = spans(self.panel, SIDE, self.height // 2, 1, 0, self.panel.width - SIDE)
        colours = [colour for colour, _, _ in runs]
        self.assertEqual(len(runs), 9, runs)
        for index in (0, 4, 8):
            self.assertTrue(close_to(runs[index][0], HERDR["herdr.canvas.background"], 2), colours)
        self.assertAlmostEqual(runs[0][2], HERDR["herdr.canvas.padding"], delta=1)
        self.assertAlmostEqual(runs[4][2], HERDR["herdr.canvas.gap"], delta=1)
        self.assertAlmostEqual(runs[8][2], HERDR["herdr.canvas.padding"], delta=1)
        self.assertAlmostEqual(runs[5][2] + runs[6][2] + runs[7][2], HERDR["herdr.panel.width"], delta=1)
        self.assertTrue(close_to(runs[2][0], HERDR["herdr.pane.background"], 2), runs[2])

    def test_focused_pane_has_a_1px_arterial_outline(self):
        runs = spans(self.split, SIDE, self.height // 2, 1, 0, self.split.width - SIDE)
        focused = [run for run in runs if close_to(run[0], ART, 2)]
        width = int(re.match(r"(\d+) px", HERDR["herdr.pane.focused.outline.caption"]).group(1))
        self.assertEqual([run[2] for run in focused], [width, width], runs)
        unfocused = [run for run in runs if close_to(run[0], HERDR["herdr.pane.unfocused.border-color"], 2)]
        self.assertEqual(len(unfocused), 4, runs)
        self.assertTrue(all(run[2] == width for run in unfocused), runs)

    def test_pane_corner_radius_is_8(self):
        radius = HERDR["herdr.pane.radius"]
        runs = spans(self.split, SIDE, self.height // 2, 1, 0, self.split.width - SIDE)
        left = SIDE + next(start for colour, start, _ in runs if close_to(colour, ART, 2))
        top = next(y for y in range(40, 90) if close_to(self.split.pixel(left + 40, y), ART, 12))
        distances = [math.hypot(x + 0.5 - (left + radius), y + 0.5 - (top + radius))
                     for y in range(top, top + radius) for x in range(left, left + radius) if close_to(self.split.pixel(x, y), ART, 40)]
        self.assertGreaterEqual(len(distances), 4)
        for distance in distances:
            self.assertAlmostEqual(distance, radius - 0.5, delta=1)

    def test_active_tab_is_a_void_box_30_high(self):
        runs = self.column(self.base, SIDE + 127, 0, 43)
        height = sum(length for colour, _, length in runs if not close_to(colour, HERDR["herdr.tabbar.background"], 2))
        self.assertAlmostEqual(height, HERDR["herdr.tabbar.tab.height"], delta=1, msg=runs)
        self.assertTrue(any(close_to(colour, HERDR["herdr.tabbar.tab.active.background"], 2) for colour, _, _ in runs), runs)
        self.assertTrue(any(close_to(colour, HERDR["herdr.tabbar.tab.active.border-color"], 2) for colour, _, _ in runs), runs)

    def test_active_panel_button_is_smoke_and_28_high(self):
        wanted = HERDR["herdr.tabbar.panel-button.active.background"]
        heights = [length for x in range(self.panel.width - 300, self.panel.width - 230, 3)
                   for colour, _, length in self.column(self.panel, x, 0, 43) if close_to(colour, wanted, 2)]
        self.assertTrue(heights)
        self.assertAlmostEqual(max(heights), HERDR["herdr.tabbar.panel-button.height"], delta=1)

    def test_search_box_is_30_high_ash(self):
        runs = self.column(self.base, 190, 0, 43)
        boxes = [length for colour, _, length in runs if close_to(colour, SIDEBAR["herdr-sidebar.search.background"], 2)]
        self.assertEqual(len(boxes), 1, runs)
        self.assertAlmostEqual(boxes[0], SIDEBAR["herdr-sidebar.search.height"], delta=1)

    def test_footer_is_39_crypt_under_an_ash_line(self):
        runs = spans(self.base, 120, self.height - 1, 0, -1, 60)
        self.assertTrue(close_to(runs[0][0], SIDEBAR["herdr-sidebar.column.background"], 2), runs)
        self.assertAlmostEqual(runs[0][2], SIDEBAR["herdr-sidebar.footer.height.caption"], delta=1)
        self.assertTrue(close_to(runs[1][0], css_hex(SIDEBAR["herdr-sidebar.footer.border-top"]), 2), runs)

    def test_machine_card_header_is_34_with_a_hairline(self):
        runs = self.column(self.base, 150, 43, self.height // 2)
        border = next(run for run in runs if close_to(run[0], css_hex(SIDEBAR["herdr-sidebar.machine-card.border"]), 2))
        self.assertTrue(close_to(runs[runs.index(border) + 1][0], SIDEBAR["herdr-sidebar.machine-card.background"], 2), runs)
        separator = next(run for run in runs[runs.index(border) + 1:] if close_to(run[0], SIDEBAR["herdr-sidebar.machine-card.separator.color"], 2))
        self.assertAlmostEqual(separator[1] - border[1] + 1, SIDEBAR["herdr-sidebar.machine-card.header.height"], delta=1)

    def test_selected_space_row_is_smoke_and_32_high(self):
        runs = self.column(self.base, 200, 43, self.height // 2)
        rows = [length for colour, _, length in runs if length > 5 and close_to(colour, SIDEBAR["herdr-sidebar.space-row.selected.background"], 1)]
        self.assertEqual(len(rows), 1, runs)
        self.assertAlmostEqual(rows[0], SIDEBAR["herdr-sidebar.space-row.height"], delta=1)

    def test_machine_dot_is_9fb889(self):
        runs = self.column(self.base, 150, 43, self.height // 2)
        top = next(run[1] for run in runs if close_to(run[0], css_hex(SIDEBAR["herdr-sidebar.machine-card.border"]), 2))
        want = SIDEBAR["herdr-sidebar.machine-card.dot.color"]
        found = [self.base.pixel(x, y) for y in range(top, top + 34) for x in range(190, 230)]
        self.assertTrue(any(close_to(colour, want, 2) for colour in found))

    def test_space_tiles_wear_the_deep_colours(self):
        tiles = {key.split(".")[2]: SIDEBAR[key] for key in SIDEBAR if re.fullmatch(r"herdr-sidebar\.tile\.ansi\d\.[a-z]+\.background", key)}
        self.assertEqual(len(tiles), 6)
        runs = self.column(self.base, 150, 43, self.height // 2)
        selected = next(run for run in runs if run[2] > 5 and close_to(run[0], SIDEBAR["herdr-sidebar.space-row.selected.background"], 1))
        pitch = SIDEBAR["herdr-sidebar.space-row.height"]
        shown = [self.base.pixel(23, selected[1] + index * pitch + pitch // 2) for index in range(4)]
        self.assertEqual(len(set(shown)), 4, shown)
        for colour in shown:
            self.assertTrue(any(close_to(colour, wanted, 2) for wanted in tiles.values()), colour)
        self.assertTrue(close_to(shown[0], next(value for key, value in SIDEBAR.items() if key.startswith("herdr-sidebar.tile.ansi1.") and key.endswith(".background")), 2))

    def needs_card(self):
        fill = herdr.blend(ALARM, SIDEBAR["herdr-sidebar.needs-you.card.fill.alpha"] / 100, SIDEBAR["herdr-sidebar.column.background"])
        runs = self.column(self.base, 150, self.height // 3, self.height - 40, tolerance=2)
        index = next(i for i, run in enumerate(runs) if close_to(run[0], fill, 3) and run[2] > 20)
        return runs, index, fill

    def test_needs_you_card_is_a_faint_alarm(self):
        runs, index, fill = self.needs_card()
        border = herdr.blend(ALARM, SIDEBAR["herdr-sidebar.needs-you.card.border.alpha"] / 100, fill)
        self.assertTrue(close_to(runs[index - 1][0], border, 3), (runs[index - 1], border))
        self.assertEqual(runs[index - 1][2], 1)
        self.assertAlmostEqual(runs[index][2], SIDEBAR["herdr-sidebar.needs-you.heading.height"], delta=1)
        heading = [self.base.pixel(x, y) for y in range(runs[index][1], runs[index][1] + runs[index][2]) for x in range(18, 90)]
        self.assertTrue(any(close_to(colour, SIDEBAR["herdr-sidebar.needs-you.heading.color"], 12) for colour in heading))

    def test_agent_row_is_42_high_with_a_16_logo_in_an_18_slot(self):
        runs, index, _ = self.needs_card()
        row = runs[index + 1]
        self.assertTrue(close_to(row[0], SIDEBAR["herdr-sidebar.agent-row.selected.background"], 2), row)
        self.assertAlmostEqual(row[2], SIDEBAR["herdr-sidebar.agent-row.height"], delta=1)
        still = logo_clusters(self.base, (14, row[1] + row[2] + 20, 48, self.height - 45))
        self.assertEqual(len(still), 2, still)
        for left, _, right, _ in still:
            self.assertAlmostEqual(right - left, SIDEBAR["herdr-sidebar.agent-row.logo.size"], delta=1)
            self.assertEqual(right - left, AGENTS["herdr-agents.table.logo.size"])

    def test_idle_logo_is_45_percent(self):
        box = herdr.box_of_ink(self.working, (272, 54, 298, 76), HERDR["herdr.pane.background"], 10)
        self.assertEqual(box[2] - box[0], HERDR["herdr.pane.header.logo.size"])
        full = lift(self.working, box, HERDR["herdr.pane.background"])
        dim = lift(self.idle, box, HERDR["herdr.pane.background"])
        self.assertAlmostEqual(dim / full, STATES["herdr-states.idle.logo.opacity.css"], delta=0.05)

    def test_only_the_blocked_logo_beats(self):
        size = SIDEBAR["herdr-sidebar.agent-row.logo.size"]
        peak = round(size * STATES["herdr-states.beat.peak.scale"])
        runs, index, fill = self.needs_card()
        row_top = runs[index][1] + runs[index][2]
        region = (17, row_top + 6, 46, row_top + 28)
        widths, still = [], []
        for _ in range(40):
            picture = herdr.shot("beat")
            box = herdr.box_of_ink(picture, region, fill, 10)
            widths.append(box[2] - box[0])
            still.append(tuple(right - left for left, _, right, _ in logo_clusters(picture, (14, row_top + SIDEBAR["herdr-sidebar.agent-row.height"] + 20, 48, self.height - 45))))
            if max(widths) >= peak - 2 and min(widths) <= size + 1:
                break
        self.assertGreaterEqual(max(widths), peak - 2, widths)
        self.assertLessEqual(min(widths), size + 1, widths)
        self.assertEqual(set(still), {(size, size)}, still)

REPO = f"{herdr.WORK}/views"
FIXTURE = f"""rm -rf {REPO} && mkdir -p {REPO}/src/lib && cd {REPO} && git init -q -b main . &&
git config user.email ichor@example.invalid && git config user.name Ichor &&
printf 'one\\ntwo\\n' > src/a.py && printf 'x\\n' > src/lib/b.py && printf 'readme\\n' > README.md &&
git add -A && git commit -qm init && git commit -q --allow-empty -m second &&
git switch -qc feature && printf 'f\\n' > f.txt && git add f.txt && git commit -qm 'feature work' &&
git switch -q main && git merge -q --no-ff feature -m 'merge feature' &&
printf 'one\\ntwo\\nthree\\n' > src/a.py && rm src/lib/b.py && printf 'new\\n' > src/lib/c.py && printf 'more\\n' >> README.md"""


def over(css, under):
    red, green, blue, alpha = (float(part) for part in re.search(r"rgba\(([^)]*)\)", css).group(1).split(","))
    return herdr.blend("#%02x%02x%02x" % (int(red), int(green), int(blue)), alpha, under)


def nearest(picture, region, colour):
    left, top, right, bottom = region
    return min(sum(abs(a - b) for a, b in zip(channels(picture.pixel(x, y)), channels(colour)))
               for y in range(top, bottom) for x in range(left, right))


def bars(picture, colour, left, top, bottom, width):
    rows = []
    for y in range(top, bottom):
        longest = run = 0
        for x in range(left, picture.width - 4):
            run = run + 1 if close_to(picture.pixel(x, y), colour, 4) else 0
            longest = max(longest, run)
        if longest >= width - 2:
            rows.append((y, longest))
    groups = []
    for y, longest in rows:
        if groups and y - groups[-1][-1][0] <= 1:
            groups[-1].append((y, longest))
        else:
            groups.append([(y, longest)])
    return groups


class Views(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install()
        herdr.launch()
        for space in herdr.spaces():
            herdr.cli("do", "space.close", json.dumps({"id": space["id"], "confirmed": True}))
        vm.ssh(FIXTURE)
        herdr.cli("do", "space.new", json.dumps({"name": "views", "folder": REPO, "argv": ["sh", "-c", "sleep 3600"]}))
        time.sleep(herdr.SETTLE)
        cls.tree = cls.picture("tree", lambda picture: bool(bars(picture, VIEWS["herdr-views.tree.counts.added.color"], cls.left(picture), 90, 400,
                                                                  VIEWS["herdr-views.tree.bar.width"])))
        cls.graph = cls.picture("graph", lambda picture: nearest(picture, (cls.left(picture), 85, picture.width - 6, 200), HERDR["herdr.pane.focused.border-color"]) < 12)

    @classmethod
    def tearDownClass(cls):
        for space in herdr.spaces():
            herdr.cli("do", "space.close", json.dumps({"id": space["id"], "confirmed": True}))
        herdr.cli("do", "layout.hide", json.dumps({"id": "panel"}))
        herdr.quit_app()

    @classmethod
    def left(cls, picture):
        return picture.width - HERDR["herdr.canvas.padding"] - HERDR["herdr.panel.width"]

    @classmethod
    def picture(cls, child, ready):
        for _ in range(20):
            herdr.cli("do", "layout.show", json.dumps({"id": "panel"}))
            herdr.cli("do", "layout.select", json.dumps({"stack": "panel-body", "child": child}))
            time.sleep(herdr.SETTLE)
            picture = herdr.shot(child)
            if ready(picture):
                return picture
        raise RuntimeError(f"the {child} view drew nothing in 30 s")

    def test_tree_rows_are_26_apart_with_a_40_by_2_bar(self):
        left = self.left(self.tree)
        found = bars(self.tree, VIEWS["herdr-views.tree.counts.added.color"], left, 90, 400, VIEWS["herdr-views.tree.bar.width"])
        found += bars(self.tree, VIEWS["herdr-views.tree.counts.removed.color"], left, 90, 400, VIEWS["herdr-views.tree.bar.width"])
        found.sort()
        self.assertEqual(len(found), 4, found)
        starts = [group[0][0] for group in found]
        for before, after in zip(starts, starts[1:]):
            self.assertAlmostEqual(after - before, VIEWS["herdr-views.tree.row.height"], delta=1, msg=starts)
        for group in found:
            self.assertAlmostEqual(len(group), VIEWS["herdr-views.tree.bar.height"], delta=1)
            self.assertAlmostEqual(max(longest for _, longest in group), VIEWS["herdr-views.tree.bar.width"], delta=1)
        removed = bars(self.tree, VIEWS["herdr-views.tree.counts.removed.color"], left, 90, 400, VIEWS["herdr-views.tree.bar.width"])
        self.assertEqual(len(removed), 1)
        self.assertEqual(removed[0][0][0], starts[0])

    def test_tree_marks_files_in_the_charts_status_colours(self):
        left = self.left(self.tree)
        rows = sorted(group[0][0] for group in bars(self.tree, VIEWS["herdr-views.tree.counts.added.color"], left, 90, 400,
                                                    VIEWS["herdr-views.tree.bar.width"]))
        deleted = min(group[0][0] for group in bars(self.tree, VIEWS["herdr-views.tree.counts.removed.color"], left, 90, 400,
                                                    VIEWS["herdr-views.tree.bar.width"]))
        self.assertLess(nearest(self.tree, (left + 45, deleted - 8, left + 66, deleted + 8), VIEWS["herdr-views.tree.status.d.color"]), 36)
        self.assertLess(nearest(self.tree, (left + 28, rows[1] - 8, left + 50, rows[1] + 8), VIEWS["herdr-views.tree.status.m.color"]), 36)
        self.assertLess(nearest(self.tree, (self.tree.width - 95, rows[0] - 8, self.tree.width - 60, rows[0] + 8), VIEWS["herdr-views.tree.counts.added.color"]), 36)
        self.assertLess(nearest(self.tree, (self.tree.width - 95, deleted - 8, self.tree.width - 60, deleted + 8), VIEWS["herdr-views.tree.counts.removed.color"]), 36)

    def test_graph_rows_are_26_apart_and_branch_pills_wear_their_lane(self):
        left, panel = self.left(self.graph), VIEWS["herdr-views.panel.background"]
        fill = over(VIEWS["herdr-views.graph.pill.lane0.fill"], panel)
        lanes = ((over(VIEWS["herdr-views.graph.pill.lane0.ring"], fill), VIEWS["herdr-views.graph.pill.lane0.text"]),
                 (VIEWS["herdr-views.graph.pill.lane1.ring"], VIEWS["herdr-views.graph.pill.lane1.text"]))
        tops = []
        for ring, text in lanes:
            points = [(x, y) for y in range(85, 200) for x in range(left + 40, left + 110) if close_to(self.graph.pixel(x, y), ring, 6)]
            self.assertTrue(points, ring)
            top, bottom = min(y for _, y in points), max(y for _, y in points) + 1
            self.assertAlmostEqual(bottom - top, VIEWS["herdr-views.graph.pill.height"], delta=1, msg=ring)
            self.assertLess(nearest(self.graph, (left + 40, top, left + 110, bottom), text), 40)
            tops.append(top)
        self.assertAlmostEqual(tops[1] - tops[0], VIEWS["herdr-views.graph.row.height"], delta=1)

    def test_graph_lanes_and_the_head_dot_are_the_charts(self):
        left = self.left(self.graph)
        region = (left, 85, left + 40, 200)
        self.assertLess(nearest(self.graph, region, VIEWS["herdr-views.graph.lane.0.color"]), 12)
        self.assertLess(nearest(self.graph, region, VIEWS["herdr-views.graph.lane.1.color"]), 30)
        self.assertLess(nearest(self.graph, region, VIEWS["herdr-views.graph.dot.head.stroke-color"]), 30)


if __name__ == "__main__":
    unittest.main()
