import tempfile
import unittest
from pathlib import Path

from tests.render import scenes
from tests.render.checks_syntax import SyntaxChecks
from tests.render.host import HostCase


class Scheme(SyntaxChecks, HostCase):
    def test_a_users_own_settings_win(self):
        grid = self.grid({"rows": 10, "cols": 60, "config": {"init.lua": "vim.o.tabstop = 8\nvim.cmd.colorscheme('habamax')\n"},
                          "setup": [scenes.report_step({"tabstop": "vim.o.tabstop", "scheme": "vim.g.colors_name",
                                                        "numberwidth": "vim.o.numberwidth"})]})
        self.assertEqual(scenes.read_report(grid), {"tabstop": "8", "scheme": "habamax", "numberwidth": "4"})

    def test_a_plain_file_in_a_small_terminal_is_quiet(self):
        with tempfile.TemporaryDirectory(prefix="ichor-plain-") as directory:
            (Path(directory) / "note.txt").write_text("one plain line\n")
            scene = {"rows": 24, "cols": 80, "cwd": directory, "args": ["note.txt"], "setup": []}
            screen = self.grid(scene)
            quiet = self.grid({**scene, "setup": [scenes.report_step({"messages": scenes.MESSAGES})]})
        self.assertEqual(scenes.read_report(quiet)["messages"], "")
        self.assertEqual([row for row in range(screen.rows) if "E5" in screen.text(row) or "rror" in screen.text(row)], [])
        self.assertTrue(any("one plain line" in screen.text(row) for row in range(screen.rows)))


if __name__ == "__main__":
    unittest.main()
