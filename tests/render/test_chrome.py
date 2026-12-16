import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.render import scenes
from tests.render.checks_chrome import ChromeChecks
from tests.render.host import HostCase
from tests.render.site import built_site


class Chrome(ChromeChecks, HostCase):
    def lsp_report(self, executables):
        with tempfile.TemporaryDirectory(prefix="ichor-path-") as directory:
            (Path(directory) / "git").symlink_to(shutil.which("git"))
            for name in executables:
                (Path(directory) / name).write_text("#!/bin/sh\n")
                (Path(directory) / name).chmod(0o755)
            probe = scenes.report_step({"gopls": "vim.lsp.is_enabled('gopls')", "golangci": "vim.lsp.is_enabled('golangci_lint_ls')",
                                        "messages": scenes.MESSAGES})
            return scenes.read_report(self.grid({"rows": 12, "cols": 100, "setup": [probe]}, env={"PATH": directory}))

    def test_lsp_servers_enable_only_when_present(self):
        self.assertEqual(self.lsp_report([]), {"gopls": "false", "golangci": "false", "messages": ""})
        self.assertEqual(self.lsp_report(["gopls"]), {"gopls": "true", "golangci": "false", "messages": ""})
        self.assertEqual(self.lsp_report(["golangci-lint-langserver"]), {"gopls": "false", "golangci": "true", "messages": ""})

    def test_a_broken_plugin_does_not_stop_the_rest(self):
        with tempfile.TemporaryDirectory(prefix="ichor-broken-") as directory:
            share = Path(directory) / "share"
            shutil.copytree(built_site() / "nvim" / "site", share / "nvim" / "site", symlinks=True)
            shutil.rmtree(share / "nvim" / "site" / "pack" / "ichor" / "opt" / "telescope")
            env = {"XDG_DATA_DIRS": str(share)}
            screen = self.grid({"rows": 12, "cols": 100,
                                "setup": [{"keys": "<CR>"}, scenes.report_step({"messages": scenes.MESSAGES})]}, env=env)
            run = subprocess.run([str(self.nvim), "--headless", "+qa"], env={**self.env, **env, "HOME": directory,
                                 "XDG_CONFIG_HOME": directory, "XDG_STATE_HOME": directory, "XDG_DATA_HOME": directory},
                                 capture_output=True)
        self.assertEqual(run.returncode, 0)
        messages = scenes.read_report(screen)["messages"]
        self.assertIn("telescope", messages)
        self.assertNotIn("lualine", messages)
        self.assertIn("NORMAL", screen.text(screen.rows - 1))


if __name__ == "__main__":
    unittest.main()
