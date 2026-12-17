import json
import re
import shlex
import statistics
import unittest

from generate.chart import load_surface
from generate.claudechart import GLYPHS, strips
from tests.render import ansicells
from tests.vm import vm
from tests.vm.bench import exit_code, first_install, run_install
from tests.vm.sections import section

CC = load_surface("cc")
CC_SL = load_surface("cc-sl")
CC_THEME = load_surface("cc-theme")

STATUSLINE_BUDGET_MS = 85
RUNS = 20
SECOND_FOLDER = "~/.claude-account2"
FOLDER_STAMP = 'printf %s "$HOME/.claude-account2" | sha256sum | cut -d" " -f1'
FORGET_SECOND_FOLDER = (f"rm -rf {SECOND_FOLDER} && "
                        f"rm -f ~/.local/state/ichor/claude/$({FOLDER_STAMP}).applied")
SOURCE = "cd ~/dotfiles && ICHOR_REPO=$PWD bash -c 'source lib/common.sh; source lib/claudecode.sh; claude_code_ichor_dir'"
STATE_RUN = """cd {work}
NOW=$(sed -n 's/^NOW=\\([0-9]*\\).*/\\1/p' test/run.sh)
jq -c {filter} --argjson now $NOW test/out/{state}.json |
  env ICHOR_SL_NOW=$NOW ICHOR_SL_NOCACHE=1 LC_ALL=C.UTF-8 ICHOR_SL_STYLE=ledger COLUMNS={columns} {env} ./statusline.sh"""
TIMING = """cd {work}
export ICHOR_SL_NOW=$(sed -n 's/^NOW=\\([0-9]*\\).*/\\1/p' test/run.sh) ICHOR_SL_NOCACHE=1 ICHOR_SL_PULSE=0 ICHOR_SL_STYLE=ledger COLUMNS=124 LC_ALL=C.UTF-8
for _ in $(seq {runs}); do
  t0=$EPOCHREALTIME
  ./statusline.sh < test/out/mid.json >/dev/null
  t1=$EPOCHREALTIME
  echo $(( ${{t1/./}} - ${{t0/./}} ))
done"""


def theme_file():
    return json.loads(vm.ssh("cat ~/.claude/themes/ichor.json").stdout)


def overrides_by_lowercase():
    return {name.lower(): colour.lower() for name, colour in theme_file()["overrides"].items()}


def spec_theme_tokens():
    return {key.split(".")[2]: colour for key, colour in CC_THEME.items() if re.fullmatch(r"cc-theme\.token\.[a-z_]+", key)}


def spec_spinner_verbs():
    return [CC_THEME[key] for key in sorted(CC_THEME) if re.fullmatch(r"cc-theme\.spinner_verb\.\d+", key)]


def hexes(css):
    return re.findall(r"#[0-9a-f]{6}", css.lower())


def blend(top, under, share):
    return "#" + "".join(f"{round(int(under[i:i + 2], 16) + (int(top[i:i + 2], 16) - int(under[i:i + 2], 16)) * share):02x}" for i in (1, 3, 5))


def near(first, second, tolerance):
    return all(abs(int(first[i:i + 2], 16) - int(second[i:i + 2], 16)) <= tolerance for i in (1, 3, 5))


def text_of(row):
    return "".join(cell.ch for cell in row)


def span(row, text, start=0):
    at = text_of(row).index(text, start)
    return row[at:at + len(text)]


def inks(cells):
    return {cell.fg for cell in cells if cell.ch.strip()}


def bar_after(row, label):
    cells = []
    for cell in row[text_of(row).index(f"{label} ") + len(label) + 1:]:
        if cell.ch not in (GLYPHS["on"], GLYPHS["off"]):
            break
        cells.append(cell)
    return cells


def filled(percent, cells):
    return int(percent * cells / 100 + 0.5)


def pulse_bar(total, lit, tick):
    fill, behind, art, ahead = (CC_SL[f"cc-sl.heartbeat.{name}"] for name in ("fill", "trail", "art", "lead"))
    colours = [fill] * lit
    if lit < CC_SL["cc-sl.heartbeat.pulse_threshold_cells"]:
        names = {"FILL": fill, "TRAIL": behind, "ART": art}
        sequence = [names[name] for name in re.findall(r"[A-Z]+", CC_SL["cc-sl.heartbeat.tip_pulse.js"])]
        colours[-1] = sequence[tick % len(sequence)]
    else:
        at = tick * CC_SL["cc-sl.heartbeat.step"] % lit
        colours[at] = art
        if at:
            colours[at - 1] = behind
        if at + 1 < lit:
            colours[at + 1] = ahead
    return colours + [CC_SL["cc-sl.line2.bar.track_colour"]] * (total - lit)


class ClaudeCode(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.states = {}
        cls.first = first_install()
        cls.work = vm.ssh("mktemp -d").stdout.strip()
        source = vm.ssh(SOURCE).stdout.strip()
        run = vm.ssh(f"cp -a {shlex.quote(source)}/. {cls.work} && cd {cls.work} && ICHOR_FIX={cls.work}/fix bash test/run.sh 2>&1; echo EXIT=$?")
        cls.run_output, cls.run_status = run.stdout, exit_code(run.stdout)

    def test_the_folder_is_themed_by_the_first_install(self):
        self.assertEqual(exit_code(self.first), 0, self.first)
        files = vm.ssh("test -f ~/.claude/themes/ichor.json && test -x ~/.claude/ichor/statusline.sh", check=False)
        self.assertEqual(files.returncode, 0)
        self.assertEqual(json.loads(vm.ssh("cat ~/.claude/settings.json").stdout)["theme"], CC_THEME["cc-theme.name"])

    def test_every_chart_strip_is_what_fedoras_tools_print(self):
        self.assertEqual(self.run_status, 0, self.run_output[-600:])
        charted = strips()
        self.assertEqual(len(charted), 14)
        differences = []
        for name, rows in charted.items():
            printed = vm.ssh(f"cat {self.work}/test/out/{name}.ansi").stdout
            differences += [f"{name} {line}" for line in ansicells.differences(rows, printed)]
        self.assertEqual(differences[:10], [])

    def test_the_width_check_passes_on_fedora(self):
        self.assertEqual(self.run_status, 0, self.run_output[-600:])
        self.assertRegex(self.run_output, r"width check: \d+ lines, all fit")

    def test_status_line_time_is_inside_the_baseline(self):
        timing = TIMING.format(work=self.work, runs=RUNS)
        micros = [int(line) for line in vm.ssh(f"bash -c {shlex.quote(timing)}").stdout.split()]
        self.assertEqual(len(micros), RUNS)
        median = statistics.median(micros) / 1000
        self.assertLess(median, STATUSLINE_BUDGET_MS,
                        f"median {median:.1f} ms over {RUNS} runs; the budget is {STATUSLINE_BUDGET_MS} ms "
                        "and the chart says about 15 to 20 ms a run (terminal.html:2671)")

    def test_the_theme_follows_the_chart(self):
        overrides = overrides_by_lowercase()
        tokens = spec_theme_tokens()
        self.assertEqual(len(tokens), 27)
        self.assertEqual({name: overrides.get(name) for name in tokens}, tokens)
        self.assertEqual(theme_file()["base"], CC_THEME["cc-theme.base"])

    def test_the_settings_carry_the_charts_verbs_and_tips(self):
        settings = json.loads(vm.ssh("cat ~/.claude/settings.json").stdout)
        self.assertEqual(settings["spinnerVerbs"]["verbs"], spec_spinner_verbs())
        self.assertEqual(len(settings["spinnerVerbs"]["verbs"]), 15)
        tips = settings["spinnerTipsOverride"]
        self.assertEqual(tips["label"], CC_THEME["cc-theme.tips.label"])
        self.assertEqual(len(tips["tips"]), CC_THEME["cc-theme.tips.count"])
        self.assertIn(CC_THEME["cc-theme.tips.example"], [tip["text"] for tip in tips["tips"]])
        self.assertEqual(CC["cc.hero.tip.label"].rstrip(": "), tips["label"])
        overrides = overrides_by_lowercase()
        for name in ("spinner_verb.token", "spinner_verb.shimmer_token", "spinner_verb.late.token"):
            self.assertIn(CC_THEME[f"cc-theme.{name}"].lower(), overrides, name)

    def test_the_diff_backgrounds_are_the_charts_lichen_blends_on_void(self):
        overrides, lichen, void = overrides_by_lowercase(), CC["cc.palette.lichen"], CC["cc.palette.void"]
        for token, share in (("diffadded", "cc-theme.diff.added.lichen_blend"), ("diffaddedword", "cc-theme.diff.added_word.lichen_blend")):
            self.assertTrue(near(overrides[token], blend(lichen, void, CC_THEME[share] / 100), 1), token)

    def test_the_sources_hold_the_files_the_chart_names(self):
        source = vm.ssh(SOURCE).stdout.strip()
        for name in ("installer", "theme", "statusline", "settings", "tests"):
            found = vm.ssh(f"test -f {shlex.quote(source)}/{CC_THEME[f'cc-theme.file.{name}']}", check=False)
            self.assertEqual(found.returncode, 0, name)
        requirements = CC_THEME["cc-theme.statusline.requirements"]
        version = vm.ssh("bash -c 'echo ${BASH_VERSINFO[0]}'").stdout.strip()
        self.assertGreaterEqual(int(version), int(re.search(r"bash (\d+)", requirements).group(1)))
        tools = re.findall(r"\b(jq|git)\b", requirements)
        self.assertEqual(len(tools), 2)
        for tool in tools:
            self.assertEqual(vm.ssh(f"command -v {tool}", check=False).returncode, 0, tool)

    def test_every_mode_line_colour_is_a_theme_colour(self):
        overrides = overrides_by_lowercase()
        modes = {key.split(".")[2] for key in CC if re.fullmatch(r"cc\.modes\.[a-z_]+\.token", key)}
        self.assertEqual(len(modes), 6)
        for mode in sorted(modes):
            token = re.findall(r"[A-Za-z]+", CC[f"cc.modes.{mode}.token"])[-1].lower()
            self.assertEqual(overrides[token], CC[f"cc.modes.{mode}.colour"], mode)
        for mode in ("plan", "accept_edits", "auto"):
            self.assertEqual(overrides[CC[f"cc.mode.{mode}.token"].lower()], CC[f"cc.mode.{mode}.colour"], mode)

    def test_the_hero_colours_are_theme_tokens(self):
        overrides = overrides_by_lowercase()
        shimmer = hexes(CC["cc.shimmer.gradient"])
        wanted = {
            "claude": CC["cc.hero.spinner.glyph.colour"], "claudeshimmer": next(c for c in shimmer if c != CC["cc.hero.spinner.glyph.colour"]),
            "usermessagebackground": CC["cc.hero.user_message.background"], "success": CC["cc.hero.tool_call.bullet.colour"],
            "subtle": CC["cc.hero.tool_result.connector.colour"], "promptborder": CC["cc.hero.prompt.rule.colour"],
            "diffadded": CC["cc.hero.diff.added.background"], "diffremoved": CC["cc.hero.diff.removed.background"],
            "diffaddedword": CC["cc.hero.diff.added.word_background"], "diffremovedword": CC["cc.hero.diff.removed.word_background"],
            "error": CC["cc.hero.mode_line.text.colour"], "text": CC["cc.term.colour"], "inactive": CC["cc.hero.tip.colour"],
            "clawd_body": CC["cc.hero.mascot.colour"], "clawd_background": CC["cc.cursor.colour"],
        }
        for token, colour in wanted.items():
            self.assertEqual(overrides[token], colour, token)
        pins = {key.split(".")[3] for key in CC if re.fullmatch(r"cc\.hero\.pin\.[a-z]+\.row", key)} - {"statusline"}
        pins |= {value.lower() for key, value in CC.items() if key.endswith(".also_token")}
        self.assertTrue(pins <= set(overrides), pins - set(overrides))

    def test_a_second_config_folder_is_themed(self):
        home = vm.ssh("echo $HOME").stdout.strip()
        vm.ssh(FORGET_SECOND_FOLDER)
        self.addCleanup(vm.ssh, FORGET_SECOND_FOLDER)
        vm.ssh(f"mkdir -p {SECOND_FOLDER} && echo '{{\"editorMode\":\"vim\"}}' > {SECOND_FOLDER}/settings.json")
        again = run_install()
        self.assertEqual(exit_code(again), 0, again)
        files = vm.ssh(f"test -f {SECOND_FOLDER}/themes/ichor.json && test -x {SECOND_FOLDER}/ichor/statusline.sh", check=False)
        self.assertEqual(files.returncode, 0)
        settings = json.loads(vm.ssh(f"cat {SECOND_FOLDER}/settings.json").stdout)
        self.assertEqual(settings["theme"], CC_THEME["cc-theme.name"])
        self.assertEqual(settings["editorMode"], "vim")
        self.assertEqual(settings["statusLine"]["command"], f"{home}/.claude-account2/ichor/statusline.sh")

    def test_second_install_changes_nothing_here(self):
        again = run_install()
        self.assertEqual(exit_code(again), 0, again)
        lines = section(again, "67-claude-code")
        self.assertTrue(lines)
        self.assertEqual([line for line in lines if not line.startswith("  ok ")], [])

    def state(self, name):
        if name not in self.states:
            self.states[name] = ansicells.parse(vm.ssh(f"cat {self.work}/test/out/{name}.ansi").stdout)
        return self.states[name]

    def payload(self, name):
        return json.loads(vm.ssh(f"cat {self.work}/test/out/{name}.json").stdout)

    def printed(self, state="mid", columns=124, filter=".", env="ICHOR_SL_PULSE=0"):
        command = STATE_RUN.format(work=self.work, filter=shlex.quote(filter), state=state, columns=columns, env=env)
        return ansicells.parse(vm.ssh(f"bash -c {shlex.quote(command)}").stdout)

    def assertInk(self, row, text, colour, bold=None):
        cells = span(row, text)
        self.assertEqual(inks(cells), {colour}, text)
        if bold is not None:
            self.assertEqual({cell.bold for cell in cells if cell.ch.strip()}, {bold}, text)

    def test_the_fixtures_are_the_charts(self):
        payload = self.payload("mid")
        self.assertEqual(payload["context_window"]["used_percentage"], CC_SL["cc-sl.fixture.context.percent"])
        self.assertEqual(f"{payload['context_window']['context_window_size'] // 1000}k", CC_SL["cc-sl.fixture.context.window"])
        self.assertEqual(round(payload["rate_limits"]["five_hour"]["used_percentage"]), CC_SL["cc-sl.fixture.limit5h.percent"])
        self.assertEqual(round(payload["rate_limits"]["seven_day"]["used_percentage"]), CC_SL["cc-sl.fixture.limit7d.percent"])
        self.assertEqual(round(payload["prompt_cache"]["hit_ratio"] * 100), CC_SL["cc-sl.fixture.cache.hit_ratio"])

    def test_the_status_line_is_the_heros_two_rows(self):
        self.assertEqual(len(self.state("mid")), CC["cc.hero.status_line.rows"])

    def test_line_one_names_things_in_the_charts_hues(self):
        row, payload = self.state("mid")[0], self.payload("mid")
        self.assertInk(row, GLYPHS[CC_SL["cc-sl.line1.project.glyph"]], CC_SL["cc-sl.line1.project.glyph_colour"])
        self.assertInk(row, payload["workspace"]["repo"]["name"], CC_SL["cc-sl.line1.project.name_colour"],
                       bold=CC_SL["cc-sl.line1.project.name_weight"] >= 600)
        self.assertInk(row, GLYPHS[CC_SL["cc-sl.line1.branch.glyph"]], CC_SL["cc-sl.line1.branch.glyph_colour"])
        self.assertInk(row, "fix/health-threshold", CC_SL["cc-sl.line1.branch.name_colour"])
        self.assertInk(row, GLYPHS[CC_SL["cc-sl.line1.ahead.glyph"]] + "2", CC_SL["cc-sl.line1.ahead.colour"])
        self.assertInk(row, GLYPHS[CC_SL["cc-sl.line1.behind.glyph"]] + "1", CC_SL["cc-sl.line1.behind.colour"])
        self.assertInk(row, CC_SL["cc-sl.line1.changed.prefix"] + "4", CC_SL["cc-sl.line1.changed.colour"])
        self.assertInk(row, CC_SL["cc-sl.line1.diff.added.prefix"] + str(payload["cost"]["total_lines_added"]), CC_SL["cc-sl.line1.diff.added.colour"])
        self.assertInk(row, CC_SL["cc-sl.line1.diff.removed.prefix"] + str(payload["cost"]["total_lines_removed"]), CC_SL["cc-sl.line1.diff.removed.colour"])
        self.assertInk(row, payload["model"]["display_name"], CC_SL["cc-sl.line1.model.colour"])
        self.assertInk(row, CC_SL["cc-sl.line1.model_effort.separator"], CC_SL["cc-sl.line1.model_effort.separator_colour"])

    def test_effort_takes_its_colour_from_the_level(self):
        stops = hexes(CC_SL["cc-sl.colour.effort.gradient"])
        self.assertEqual(len(stops), 5)
        for level, colour in zip(("low", "medium", "high", "xhigh", "max"), stops):
            row = self.printed(filter=f'.effort.level="{level}"')[0]
            self.assertInk(row, level, colour)
        self.assertInk(self.printed(filter='.effort.level="surprising"')[0], "surprising", stops[1])

    def test_line_two_measures_with_one_red(self):
        row, payload = self.state("mid")[1], self.payload("mid")
        for name in ("ctx", "5h", "7d"):
            self.assertInk(row, CC_SL[f"cc-sl.line2.{name}.label"], CC_SL["cc-sl.line2.label.colour"])
        self.assertInk(row, CC_SL["cc-sl.cache.label"], CC_SL["cc-sl.cache.label.colour"])
        wanted = {"ctx": (CC_SL["cc-sl.line2.bar.context.cells_at_124_columns"], CC_SL["cc-sl.fixture.context.percent"]),
                  "5h": (CC_SL["cc-sl.line2.bar.5h.cells_at_124_columns"], CC_SL["cc-sl.fixture.limit5h.percent"]),
                  "7d": (CC_SL["cc-sl.line2.bar.7d.cells_at_124_columns"], CC_SL["cc-sl.fixture.limit7d.percent"])}
        for label, (cells, percent) in wanted.items():
            bar = bar_after(row, label)
            lit = filled(percent, cells)
            self.assertEqual(len(bar), cells, label)
            self.assertEqual([(cell.ch, cell.fg) for cell in bar],
                             [(GLYPHS[CC_SL["cc-sl.line2.bar.fill_glyph"]], CC_SL["cc-sl.line2.bar.fill_colour"])] * lit
                             + [(GLYPHS[CC_SL["cc-sl.line2.bar.track_glyph"]], CC_SL["cc-sl.line2.bar.track_colour"])] * (cells - lit), label)
            self.assertInk(row, f"{percent}%", CC_SL["cc-sl.line2.percent.colour"])
        window = CC_SL["cc-sl.context.tokens.window_text"]
        self.assertEqual(window, "/" + CC_SL["cc-sl.fixture.context.window"])
        self.assertInk(row, f"{payload['context_window']['total_input_tokens'] // 1000}k", CC_SL["cc-sl.context.tokens.colour"])
        self.assertInk(row, window, CC_SL["cc-sl.context.tokens.window_colour"])
        self.assertInk(row, CC_SL["cc-sl.limit.reset_format.hours_minutes"], CC_SL["cc-sl.limit.normal.reset_colour"])
        self.assertInk(row, CC_SL["cc-sl.limit.reset_format.days_hours"], CC_SL["cc-sl.limit.normal.reset_colour"])

    def test_warm_cache_is_a_lichen_dot_with_its_ratio_and_time(self):
        row = self.state("mid")[1]
        tail = text_of(row).index(CC_SL["cc-sl.cache.label"])
        self.assertInk(row[tail:], GLYPHS["dot"], CC_SL["cc-sl.cache.warm.dot_colour"])
        self.assertInk(row[tail:], f"{CC_SL['cc-sl.fixture.cache.hit_ratio']}%", CC_SL["cc-sl.cache.warm.percent_colour"])
        self.assertInk(row[tail:], "47m", CC_SL["cc-sl.cache.warm.countdown_colour"])

    def test_cache_turns_copper_in_its_last_minutes_then_hollow(self):
        threshold = CC_SL["cc-sl.cache.cooling.threshold"]
        cooling = self.state("cache-cooling")[1]
        self.assertInk(cooling, GLYPHS["dot"], CC_SL["cc-sl.cache.cooling.dot_colour"])
        self.assertInk(cooling, f"{threshold - 1}m", CC_SL["cc-sl.cache.cooling.countdown_colour"])
        later = self.printed(state="cache-cooling", filter=f".prompt_cache.expires_at = ($now + {threshold + 1} * 60)")[1]
        self.assertInk(later, GLYPHS["dot"], CC_SL["cc-sl.cache.warm.dot_colour"])
        self.assertInk(later, f"{threshold + 1}m", CC_SL["cc-sl.cache.warm.countdown_colour"])
        cold = self.state("cache-cold")[1]
        self.assertInk(cold, GLYPHS[CC_SL["cc-sl.cache.cold.glyph"]], CC_SL["cc-sl.cache.cold.glyph_colour"])
        self.assertInk(cold, CC_SL["cc-sl.cache.cold.word"], CC_SL["cc-sl.cache.cold.word_colour"])
        self.assertInk(cold, "88%", CC_SL["cc-sl.cache.cold.percent_colour"])
        tail = text_of(cold).index(CC_SL["cc-sl.cache.cold.word"])
        self.assertInk(cold[tail:], f"{self.payload('cache-cold')['prompt_cache']['recache_tokens_if_cold'] // 1000}k", CC_SL["cc-sl.cache.cold.tokens_colour"])
        self.assertInk(cold[tail:], "·", CC_SL["cc-sl.cache.cold.separator_colour"])

    def test_percentages_turn_alarm_at_the_charts_threshold(self):
        threshold = CC_SL["cc-sl.alarm.threshold"]
        self.assertEqual(CC_SL["cc-sl.alarm.colour"], CC_SL["cc-sl.context.near.percent_colour"])
        for percent, colour in ((threshold - 1, CC_SL["cc-sl.context.warm.percent_colour"]), (threshold, CC_SL["cc-sl.alarm.colour"])):
            row = self.printed(filter=f".context_window.used_percentage = {percent}")[1]
            self.assertInk(row, f"{percent}%", colour)

    def test_context_and_limit_states_use_the_charts_colours(self):
        warm, near = (int(value) for value in re.findall(r"(\d+)%", CC_SL["cc-sl.state.context.title"]))
        self.assertInk(self.state("ctx-warm")[1], f"{warm}%", CC_SL["cc-sl.context.warm.percent_colour"])
        near_row = self.state("ctx-near")[1]
        self.assertInk(near_row, f"{near}%", CC_SL["cc-sl.context.near.percent_colour"])
        self.assertInk(near_row, CC_SL["cc-sl.limit.reset_format.hours_minutes"], CC_SL["cc-sl.context.near.reset_colour_normal"])
        close_row, close = self.state("limit-close")[1], self.payload("limit-close")["rate_limits"]["five_hour"]["used_percentage"]
        self.assertGreaterEqual(round(close), CC_SL["cc-sl.alarm.threshold"])
        self.assertInk(close_row, f"{round(close)}%", CC_SL["cc-sl.limit_close.percent_colour"])
        self.assertInk(close_row, CC_SL["cc-sl.limit.reset_format.minutes"], CC_SL["cc-sl.limit_close.reset_colour"])

    def test_a_fresh_session_shows_only_what_exists(self):
        top, bottom = self.state("fresh")
        self.assertInk(top, CC_SL["cc-sl.line1.main_branch.fresh"], CC_SL["cc-sl.line1.branch.name_colour"])
        self.assertInk(bottom, CC_SL["cc-sl.fresh.context.free_text"], CC_SL["cc-sl.fresh.context.free_text.colour"])
        text = text_of(bottom)
        for gone in (CC_SL["cc-sl.cache.label"], CC_SL["cc-sl.line2.5h.label"], CC_SL["cc-sl.line2.7d.label"]):
            self.assertNotIn(gone, text)
        self.assertEqual(len(bar_after(bottom, CC_SL["cc-sl.line2.ctx.label"])), CC_SL["cc-sl.line2.bar.context.cells_at_124_columns"])

    def test_a_worktree_session_shows_the_plum_tree(self):
        row = self.state("worktree")[0]
        self.assertInk(row, GLYPHS[CC_SL["cc-sl.worktree.glyph"]], CC_SL["cc-sl.worktree.glyph_colour"])
        self.assertInk(row, "health-threshold", CC_SL["cc-sl.worktree.name_colour"])
        for gone in (GLYPHS["up"], GLYPHS["dn"], GLYPHS["branch"]):
            self.assertNotIn(gone, text_of(row))

    def test_the_script_steps_down_at_the_charts_widths(self):
        limits, context = CC_SL["cc-sl.width.limit_bars_hidden_below"], CC_SL["cc-sl.width.context_bar_and_diff_hidden_below"]
        ctx, five_hour = CC_SL["cc-sl.line2.ctx.label"], CC_SL["cc-sl.line2.5h.label"]
        shown, cut = self.printed(columns=limits), self.printed(columns=limits - 1)
        self.assertTrue(bar_after(shown[1], five_hour))
        self.assertEqual(bar_after(cut[1], five_hour), [])
        self.assertIn(five_hour, text_of(cut[1]))
        self.assertTrue(bar_after(cut[1], ctx))
        self.assertIn(CC_SL["cc-sl.line1.diff.added.prefix"], text_of(cut[0]))
        gone = self.printed(columns=context - 1)
        self.assertEqual(bar_after(gone[1], ctx), [])
        self.assertNotIn(CC_SL["cc-sl.line1.diff.added.prefix"], text_of(gone[0]))

    def test_the_narrow_and_tiny_runs_cut_what_the_chart_cuts(self):
        narrow = self.printed(columns=CC_SL["cc-sl.narrow.columns"])
        self.assertIn(CC_SL["cc-sl.line1.diff.added.prefix"], text_of(narrow[0]))
        self.assertNotIn(CC_SL["cc-sl.cache.label"], text_of(narrow[1]))
        tiny = self.printed(columns=CC_SL["cc-sl.tiny.columns"])
        self.assertIn(CC_SL["cc-sl.tiny.branch.truncated"], text_of(tiny[0]))
        self.assertTrue(CC_SL["cc-sl.tiny.branch.truncated"].endswith(CC_SL["cc-sl.tiny.truncation.char"]))
        self.assertNotIn(CC_SL["cc-sl.line1.diff.added.prefix"], text_of(tiny[0]))
        self.assertNotIn("xhigh", text_of(tiny[0]))
        self.assertNotIn(GLYPHS["on"], text_of(tiny[1]))
        self.assertNotIn(CC_SL["cc-sl.cache.label"], text_of(tiny[1]))

    def test_the_heartbeat_steps_one_cell_a_second_and_pulses_short_bars(self):
        cells = CC_SL["cc-sl.bar.context.cells"]
        wanted = {"ctx": (cells, filled(CC_SL["cc-sl.frames.context.percent"], cells)),
                  "5h": (CC_SL["cc-sl.line2.bar.5h.cells_at_124_columns"], CC_SL["cc-sl.bar.5h.cells_filled_in_frames"]),
                  "7d": (CC_SL["cc-sl.line2.bar.7d.cells_at_124_columns"], CC_SL["cc-sl.bar.7d.cells_filled_in_frames"])}
        threshold = CC_SL["cc-sl.heartbeat.pulse_threshold_cells"]
        self.assertLess(wanted["5h"][1], threshold)
        self.assertGreaterEqual(wanted["7d"][1], threshold)
        for tick in range(12):
            row = self.state(f"beat-{tick}")[1]
            for label, (total, lit) in wanted.items():
                self.assertEqual([cell.fg for cell in bar_after(row, label)], pulse_bar(total, lit, tick), f"{label} at second {tick}")

    def test_the_heartbeat_can_be_turned_off_with_the_charts_variable(self):
        off = CC_SL["cc-sl.heartbeat.disable.env"]
        art = CC_SL["cc-sl.heartbeat.art"]
        still = self.printed(state="beat-5", env=off)[1]
        beating = self.printed(state="beat-5", env=off.split("=")[0] + "=1")[1]
        self.assertNotIn(art, {cell.fg for cell in bar_after(still, "ctx")})
        self.assertIn(art, {cell.fg for cell in bar_after(beating, "ctx")})

if __name__ == "__main__":
    unittest.main()
