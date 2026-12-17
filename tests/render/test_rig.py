import json
import subprocess
import sys
import unittest

from tests.render import pinned
from tests.render.nvimui import Cell, Grid, run_scene

NORMAL = "vim.api.nvim_set_hl(0, 'Normal', {fg='#d9cfcf', bg='#121014'})"


def scene(*setup, **extra):
    return {"rows": 6, "cols": 20, "setup": list(setup), **extra}


class Rig(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.nvim = pinned.host_nvim()

    def test_a_cell_carries_its_highlight(self):
        grid = run_scene(scene({"lua": NORMAL}, {"ex": "call setline(1, 'hi')"}), self.nvim)
        self.assertEqual(grid.cell(0, 0), Cell("h", "#d9cfcf", "#121014", None, False, False, False, False, False))
        self.assertEqual(grid.text(0)[:2], "hi")

    def test_bold_and_undercurl_flags(self):
        grid = run_scene(scene(
            {"lua": "vim.api.nvim_set_hl(0, 'Mark', {fg='#aa0000', sp='#00aa00', bold=true, undercurl=true})"},
            {"lua": "vim.api.nvim_buf_set_lines(0, 0, -1, false, {'ab'})"},
            {"lua": "vim.api.nvim_buf_add_highlight(0, -1, 'Mark', 0, 0, 1)"},
        ), self.nvim)
        marked, plain = grid.cell(0, 0), grid.cell(0, 1)
        self.assertEqual((marked.fg, marked.sp, marked.bold, marked.undercurl), ("#aa0000", "#00aa00", True, True))
        self.assertEqual((plain.bold, plain.undercurl), (False, False))

    def test_late_redraws_are_waited_for(self):
        grid = run_scene(scene({"lua": "vim.defer_fn(function() vim.fn.setline(1, 'late') end, 200)"}), self.nvim)
        self.assertEqual(grid.text(0)[:4], "late")

    def test_scene_cli_prints_the_same_grid(self):
        wanted = scene({"lua": NORMAL}, {"ex": "call setline(1, 'cli')"})
        done = subprocess.run([sys.executable, "-m", "tests.render.scene", "--nvim", str(self.nvim)],
                              input=json.dumps(wanted), capture_output=True, text=True, cwd=pinned.REPO)
        self.assertEqual(done.returncode, 0, done.stderr)
        printed, direct = Grid.from_json(done.stdout), run_scene(wanted, self.nvim)
        self.assertEqual(printed.to_json(), direct.to_json())
        self.assertEqual(printed.text(0)[:3], "cli")


if __name__ == "__main__":
    unittest.main()
