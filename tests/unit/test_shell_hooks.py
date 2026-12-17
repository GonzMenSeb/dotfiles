import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from generate import shell
from generate.shellchart import FIXTURE

ZSH = shutil.which("zsh")
GIT = shutil.which("git")
TABS = json.loads(FIXTURE.read_text())["tabs_and_titles"]
ESC, BEL = b"\x1b", b"\x07"


def run_zsh(script, env=None, cwd=None):
    result = subprocess.run([ZSH, "-f", "-c", script], capture_output=True, cwd=cwd, timeout=30,
                            env={"PATH": os.environ["PATH"], **(env or {})})
    return result


@unittest.skipUnless(ZSH, "zsh is not installed on this host")
class TitleHook(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory(prefix="ichor-title-")
        self.addCleanup(work.cleanup)
        self.home = Path(work.name).resolve() / "h"
        self.home.mkdir()

    def in_directory(self, relative):
        path = self.home / relative
        path.mkdir(parents=True, exist_ok=True)
        return path

    def prompt_title(self, directory):
        out = run_zsh(f"{shell.title_hook()}\n_ichor_title_precmd", {"HOME": str(self.home)}, cwd=directory).stdout
        self.assertTrue(out.startswith(ESC + b"]2;") and out.endswith(BEL), out)
        return out[len(ESC + b"]2;"):-1].decode()

    def running_title(self, directory, command):
        out = run_zsh(f'{shell.title_hook()}\n_ichor_title_preexec "$COMMAND"', {"HOME": str(self.home), "COMMAND": command}, cwd=directory).stdout
        self.assertTrue(out.startswith(ESC + b"]2;") and out.endswith(BEL), out)
        return out[len(ESC + b"]2;"):-1]

    def test_prompt_title_is_the_directory_basename(self):
        self.assertEqual(self.prompt_title(self.in_directory("work/edge")), "edge")
        self.assertEqual(self.prompt_title(self.home), "~")

    def test_a_directory_sharing_the_homes_prefix_keeps_its_name(self):
        sibling = self.home.parent / (self.home.name + "2")
        sibling.mkdir()
        self.assertEqual(self.prompt_title(sibling), self.home.name + "2")

    def test_running_title_is_dir_colon_command(self):
        title = self.running_title(self.in_directory("infra"), "terraform plan -out tf.plan")
        self.assertEqual(title, b"infra : terraform plan -out tf.plan")

    def test_multiline_command_uses_its_first_line(self):
        self.assertEqual(self.running_title(self.in_directory("infra"), "echo one\ntwo"), b"infra : echo one")

    def test_control_characters_never_reach_the_title(self):
        directory = self.in_directory("infra")
        raw = self.running_title(directory, "echo \x1b[31mred\x07\x01\x7f done")
        self.assertEqual(raw, b"infra : echo [31mred done")
        out = run_zsh(f'{shell.title_hook()}\n_ichor_title_preexec "$COMMAND"',
                      {"HOME": str(self.home), "COMMAND": "echo '\\e]0;pwn\\a' \\x07"}, cwd=directory).stdout
        self.assertEqual((out.count(ESC), out.count(BEL)), (1, 1), out)
        self.assertIn(b"\\e]0;pwn\\a", out)

    def test_chart_titles_follow_the_rule(self):
        plain = [window for window in TABS if window["tab"] in ("dotfiles", "edge", "~")]
        self.assertTrue(plain)
        for window in plain:
            directory = self.home if window["tab"] == "~" else self.in_directory(window["tab"])
            self.assertEqual(self.prompt_title(directory), window["tab"])


@unittest.skipUnless(ZSH, "zsh is not installed on this host")
class IchorZsh(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory(prefix="ichor-zsh-")
        self.addCleanup(work.cleanup)
        self.work = Path(work.name).resolve()
        (self.work / "cfg" / "ichor" / "shell").mkdir(parents=True)
        (self.work / "cfg" / "ichor" / "shell" / "ichor.zsh").write_text(shell.ichor_zsh())
        self.env = {"HOME": str(self.work), "XDG_CONFIG_HOME": str(self.work / "cfg")}

    def source_twice(self):
        stub = "compinit() { :; }\n"
        script = f'{stub}source "$XDG_CONFIG_HOME/ichor/shell/ichor.zsh"\nprint -r -- $GIT_CONFIG_COUNT\nsource "$XDG_CONFIG_HOME/ichor/shell/ichor.zsh"\nprint -r -- $GIT_CONFIG_COUNT\nzsh -f -c \'print -r -- ${{ICHOR_ZSH_LOADED-unset}}\''
        result = run_zsh(script, self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.decode().split()

    def test_sourcing_twice_changes_nothing_and_the_flag_stays_in_this_shell(self):
        self.assertEqual(self.source_twice(), ["5", "5", "unset"])

    @unittest.skipUnless(GIT, "git is not installed on this host")
    def test_git_colours_are_appended_after_the_users_own_pairs(self):
        env = {**self.env, "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "user.name", "GIT_CONFIG_VALUE_0": "Mine",
               "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"}
        script = "_ichor_dir=/x\n" + shell.tool_colours() + "\n".join(
            f"git config --get {key}" for key in ("user.name", "color.status.changed", "color.decorate.remoteBranch")) + "\nprint -r -- $GIT_CONFIG_COUNT"
        result = run_zsh(script, env)
        self.assertEqual(result.stdout.decode().split(), ["Mine", "yellow", "brightred", "6"], result.stderr)

    def test_ls_colours_are_appended_to_the_existing_ones(self):
        script = "_ichor_dir=/x\n" + shell.tool_colours() + 'print -r -- "$LS_COLORS"'
        result = run_zsh(script, {**self.env, "LS_COLORS": "rs=0:di=01;34"})
        self.assertTrue(result.stdout.decode().startswith("rs=0:di=01;34:di=34:ln=36:"), result.stdout)

    def test_zshrc_runs_ichor_then_the_old_file_then_local_and_ends_with_status_zero(self):
        log = self.work / "log"
        shell_dir = self.work / "cfg" / "ichor" / "shell"
        (shell_dir / "ichor.zsh").write_text(f"print ichor >> {log}\n")
        (self.work / ".zshrc.pre-ichor").write_text(f"print old >> {log}\n")
        result = run_zsh(shell.zshrc() + "\nprint -r -- status=$?", self.env)
        self.assertEqual(log.read_text().split(), ["ichor", "old"], result.stderr)
        self.assertEqual(result.stdout.decode().split(), ["status=0"])
        (self.work / ".zshrc.local").write_text(f"print local >> {log}\n")
        run_zsh(shell.zshrc(), self.env)
        self.assertEqual(log.read_text().split(), ["ichor", "old", "ichor", "old", "local"])


if __name__ == "__main__":
    unittest.main()
