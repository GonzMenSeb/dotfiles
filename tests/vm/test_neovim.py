import base64
import json
import re
import shlex
import unittest
from pathlib import Path

from tests.render import scenes
from tests.render.checks_chrome import ChromeChecks
from tests.render.checks_review import ReviewChecks
from tests.render.checks_syntax import SyntaxChecks
from tests.render.nvimui import Grid
from tests.render.scenes import PALETTE as P
from tests.vm import vm
from tests.vm.bench import exit_code, first_install, run_install

ROOT = Path("/tmp/ichor-render")
USER_INIT = "vim.o.tabstop = 8\nvim.cmd.colorscheme('habamax')\n"
GUEST_GIT = " ".join(f"{name}={value}" for name, value in scenes.GIT_ENV.items())


def installed_version():
    banner = vm.ssh("nvim --version | head -n1").stdout
    return tuple(int(part) for part in re.search(r"v(\d+)\.(\d+)", banner).groups())


def section(output, step):
    lines = output.splitlines()
    start = lines.index(step) + 1
    end = next((index for index in range(start, len(lines)) if not lines[index].startswith("  ")), len(lines))
    return lines[start:end]


class Neovim(SyntaxChecks, ChromeChecks, ReviewChecks, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = first_install()
        cls.root = ROOT
        vm.ssh(f"rm -rf {ROOT} && cd ~/dotfiles && python3 -c 'from tests.render import scenes; scenes.prepare(\"{ROOT}\")'")
        cls.project = ROOT / scenes.chart()["tree"][0]["n"]
        cls.grids = {}

    def grid(self, scene, env=None):
        key = json.dumps([scene, env], sort_keys=True)
        if key not in self.grids:
            variables = " ".join(f"{name}={shlex.quote(value)}" for name, value in {**(env or {})}.items())
            payload = base64.b64encode(json.dumps(scene).encode()).decode()
            run = vm.ssh(f"cd ~/dotfiles && echo {payload} | base64 -d | env {GUEST_GIT} {variables} python3 -m tests.render.scene")
            self.grids[key] = Grid.from_json(run.stdout)
        return self.grids[key]

    def bare_path(self):
        return {"PATH": "/usr/bin:/bin"}

    def test_neovim_is_fedoras_and_new_enough(self):
        self.assertEqual(exit_code(self.first), 0, self.first)
        self.assertEqual(vm.ssh("rpm -q neovim", check=False).returncode, 0)
        self.assertGreaterEqual(installed_version(), (0, 11))

    def test_the_users_init_lua_is_untouched_and_wins(self):
        probe = ("nvim --headless '+lua io.stdout:write(table.concat({vim.o.tabstop, vim.g.colors_name, tostring(vim.o.cursorline), "
                 "tostring(package.loaded.lualine ~= nil)}, \" \"))' +qa")
        vm.ssh(f"mkdir -p ~/.config/nvim && printf %s {shlex.quote(USER_INIT)} > ~/.config/nvim/init.lua")
        try:
            before = vm.ssh("sha256sum ~/.config/nvim/init.lua").stdout
            again = run_install()
            self.assertEqual(exit_code(again), 0, again)
            self.assertEqual(vm.ssh("sha256sum ~/.config/nvim/init.lua").stdout, before)
            self.assertEqual(vm.ssh(probe).stdout.strip(), "8 habamax true true")
        finally:
            vm.ssh("rm -f ~/.config/nvim/init.lua && rmdir --ignore-fail-on-non-empty ~/.config/nvim")

    def test_tui_paints_truecolour_in_a_pty(self):
        red, green, blue = bytes.fromhex(P["bone"][1:])
        run = vm.ssh(f"cd ~/dotfiles && env {GUEST_GIT} TERM=xterm-256color COLORTERM=truecolor python3 -m tests.render.tui "
                     f"--cwd {self.project} --rows 40 --cols 150 -- nvim internal/proxy/health.go")
        result = json.loads(run.stdout)
        self.assertRegex(result["output"], rf"\x1b\[[0-9;]*38;2;{red};{green};{blue}[;m]")
        self.assertEqual(result["exit"], 0)

    def test_second_install_changes_nothing_here(self):
        history = "dnf history list 2>/dev/null | wc -l"
        before = vm.ssh(history).stdout
        again = run_install()
        self.assertEqual(exit_code(again), 0, again)
        lines = section(again, "66-neovim")
        self.assertTrue(lines)
        self.assertEqual([line for line in lines if not line.startswith("  ok ")], [])
        self.assertEqual(vm.ssh(history).stdout, before)


if __name__ == "__main__":
    unittest.main()
