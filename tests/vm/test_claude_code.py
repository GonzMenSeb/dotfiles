import json
import shlex
import statistics
import unittest

from generate.claudechart import strips, theme_tokens
from tests.render import ansicells
from tests.vm import vm
from tests.vm.bench import exit_code, first_install, run_install
from tests.vm.sections import section

STATUSLINE_BUDGET_MS = 85
RUNS = 20
SECOND_FOLDER = "~/.claude-account2"
FOLDER_STAMP = 'printf %s "$HOME/.claude-account2" | sha256sum | cut -d" " -f1'
FORGET_SECOND_FOLDER = (f"rm -rf {SECOND_FOLDER} && "
                        f"rm -f ~/.local/state/ichor/claude/$({FOLDER_STAMP}).applied")
SOURCE = "cd ~/dotfiles && ICHOR_REPO=$PWD bash -c 'source lib/common.sh; source lib/claudecode.sh; claude_code_ichor_dir'"
TIMING = """cd {work}
export ICHOR_SL_NOW=$(sed -n 's/^NOW=\\([0-9]*\\).*/\\1/p' test/run.sh) ICHOR_SL_NOCACHE=1 ICHOR_SL_PULSE=0 ICHOR_SL_STYLE=ledger COLUMNS=124 LC_ALL=C.UTF-8
for _ in $(seq {runs}); do
  t0=$EPOCHREALTIME
  ./statusline.sh < test/out/mid.json >/dev/null
  t1=$EPOCHREALTIME
  echo $(( ${{t1/./}} - ${{t0/./}} ))
done"""


class ClaudeCode(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = first_install()
        cls.work = vm.ssh("mktemp -d").stdout.strip()
        assert cls.work.startswith("/tmp/"), cls.work
        cls.addClassCleanup(vm.ssh, f"rm -rf -- {shlex.quote(cls.work)}")
        source = vm.ssh(SOURCE).stdout.strip()
        run = vm.ssh(f"cp -a {shlex.quote(source)}/. {cls.work} && cd {cls.work} && ICHOR_FIX={cls.work}/fix bash test/run.sh 2>&1; echo EXIT=$?")
        cls.run_output, cls.run_status = run.stdout, exit_code(run.stdout)

    def test_the_folder_is_themed_by_the_first_install(self):
        self.assertEqual(exit_code(self.first), 0, self.first)
        files = vm.ssh("test -f ~/.claude/themes/ichor.json && test -x ~/.claude/ichor/statusline.sh", check=False)
        self.assertEqual(files.returncode, 0)
        self.assertEqual(json.loads(vm.ssh("cat ~/.claude/settings.json").stdout)["theme"], "custom:ichor")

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
        overrides = json.loads(vm.ssh("cat ~/.claude/themes/ichor.json").stdout)["overrides"]
        tokens = theme_tokens()
        self.assertEqual({name: overrides.get(name) for name in tokens}, tokens)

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
        self.assertEqual(settings["theme"], "custom:ichor")
        self.assertEqual(settings["editorMode"], "vim")
        self.assertEqual(settings["statusLine"]["command"], f"{home}/.claude-account2/ichor/statusline.sh")

    def test_second_install_changes_nothing_here(self):
        again = run_install()
        self.assertEqual(exit_code(again), 0, again)
        lines = section(again, "67-claude-code")
        self.assertTrue(lines)
        self.assertEqual([line for line in lines if not line.startswith("  ok ")], [])


if __name__ == "__main__":
    unittest.main()
