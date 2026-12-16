import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.unit.helpers import REPO
from tests.unit.test_claude_pin import claude_code_dir

KEYS = ["spinnerTipsOverride", "spinnerVerbs", "statusLine", "theme"]


class Installer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pinned = claude_code_dir()

    def setUp(self):
        self.work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.work, ignore_errors=True)
        self.home = self.work / "home"
        self.home.mkdir()
        self.bin = self.work / "bin"
        self.bin.mkdir()
        (self.bin / "rpm").write_text("#!/bin/sh\nexit 0\n")
        (self.bin / "rpm").chmod(0o755)
        self.source = self.pinned
        self.claude = self.home / ".claude"

    def bash(self, call, **env):
        script = f'source "{REPO}/lib/common.sh"; source "{REPO}/steps/system/67-claude-code.sh"; set -e; ICHOR_TALLY="{self.work}/tally"; {call}'
        caller = {k: v for k, v in os.environ.items() if k != "CLAUDE_CONFIG_DIR"}
        environment = {**caller, "HOME": str(self.home), "XDG_STATE_HOME": str(self.work / "state"), "ICHOR_REPO": str(REPO),
                       "ICHOR_CLAUDE_CODE_DIR": str(self.source), "PATH": f"{self.bin}:{os.environ['PATH']}", **env}
        return subprocess.run([shutil.which("bash"), "-c", script], env=environment, capture_output=True, text=True, timeout=120)

    def step(self, **env):
        return self.bash("step_main", **env)

    def changed(self, result):
        return [line.split(None, 1)[1] for line in result.stdout.splitlines() if line.startswith("  changed")]

    def settings(self, folder=None):
        return json.loads(((folder or self.claude) / "settings.json").read_text())

    def seed(self, folder, settings):
        folder.mkdir(exist_ok=True)
        (folder / "settings.json").write_text(settings if isinstance(settings, str) else json.dumps(settings))

    def backups(self, folder=None):
        return sorted((folder or self.claude).glob("settings.json.ichor-backup-*"))

    def test_first_install_into_an_empty_home(self):
        result = self.step()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(sorted(path.name for path in self.claude.iterdir()), ["ichor", "settings.json", "themes"])
        settings = self.settings()
        self.assertEqual(sorted(settings), KEYS)
        self.assertEqual(settings["theme"], "custom:ichor")
        self.assertEqual(settings["statusLine"]["command"], f"{self.home}/.claude/ichor/statusline.sh")
        self.assertEqual(settings["statusLine"]["refreshInterval"], 1)
        script, theme = self.claude / "ichor/statusline.sh", self.claude / "themes/ichor.json"
        self.assertEqual((script.stat().st_mode & 0o777, theme.stat().st_mode & 0o777), (0o755, 0o644))
        self.assertEqual(theme.read_bytes(), (self.pinned / "themes/ichor.json").read_bytes())
        self.assertEqual(script.read_bytes(), (self.pinned / "statusline.sh").read_bytes())

    def test_second_install_changes_nothing(self):
        self.step()
        files = [self.claude / name for name in ("settings.json", "themes/ichor.json", "ichor/statusline.sh")]
        before = [(path.read_bytes(), path.stat().st_mtime_ns) for path in files]
        result = self.step()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.changed(result), [])
        self.assertEqual([(path.read_bytes(), path.stat().st_mtime_ns) for path in files], before)
        self.assertEqual(self.backups(), [])

    def test_other_keys_survive_and_the_old_file_is_backed_up_once(self):
        self.seed(self.claude, {"permissions": {"allow": ["Bash(ls)"]}, "env": {"A": "1"}, "statusLine": {"type": "command", "command": "old"}})
        self.step()
        self.step()
        settings = self.settings()
        self.assertEqual(settings["permissions"], {"allow": ["Bash(ls)"]})
        self.assertEqual(settings["env"], {"A": "1"})
        self.assertEqual(settings["statusLine"]["command"], f"{self.home}/.claude/ichor/statusline.sh")
        (backup,) = self.backups()
        self.assertEqual(json.loads(backup.read_text())["statusLine"]["command"], "old")

    def test_a_later_theme_choice_is_not_fought(self):
        self.step()
        self.seed(self.claude, {**self.settings(), "theme": "dark"})
        result = self.step()
        self.assertEqual(self.changed(result), [])
        self.assertEqual(self.settings()["theme"], "dark")
        self.assertEqual(self.backups(), [])

    def test_new_pinned_content_reapplies(self):
        self.source = self.work / "pinned"
        shutil.copytree(self.pinned, self.source)
        self.step()
        self.seed(self.claude, {**self.settings(), "theme": "dark"})
        wanted = json.loads((self.source / "settings.ichor.json").read_text())
        wanted["spinnerVerbs"]["verbs"].append("Pondering")
        (self.source / "settings.ichor.json").write_text(json.dumps(wanted))
        result = self.step()
        self.assertEqual(self.changed(result), ["~/.claude/settings.json"])
        settings = self.settings()
        self.assertEqual((settings["theme"], settings["spinnerVerbs"]["verbs"][-1]), ("custom:ichor", "Pondering"))
        self.assertEqual(len(self.backups()), 1)

    def test_backups_never_overwrite_each_other(self):
        self.source = self.work / "pinned"
        shutil.copytree(self.pinned, self.source)
        self.seed(self.claude, {"env": {"A": "1"}})
        self.step()
        for label in ("Second", "Third"):
            wanted = json.loads((self.source / "settings.ichor.json").read_text())
            wanted["spinnerTipsOverride"]["label"] = label
            (self.source / "settings.ichor.json").write_text(json.dumps(wanted))
            self.step()
        backups = [json.loads(path.read_text()) for path in self.backups()]
        self.assertEqual(len(backups), 3)
        self.assertEqual(sorted(len(backup) for backup in backups), [1, 5, 5])

    def test_symlinked_settings_keep_their_link(self):
        repo = self.work / "repo"
        repo.mkdir()
        target = repo / "claude-settings.json"
        target.write_text('{"env": {"A": "1"}}')
        self.claude.mkdir()
        (self.claude / "settings.json").symlink_to(target)
        result = self.step()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(os.readlink(self.claude / "settings.json"), str(target))
        merged = json.loads(target.read_text())
        self.assertEqual((merged["env"], merged["theme"]), ({"A": "1"}, "custom:ichor"))
        self.assertEqual(len(self.backups()), 1)

    def test_invalid_json_is_refused(self):
        self.seed(self.claude, "{not json")
        other = self.home / ".claude-account2"
        self.seed(other, {})
        result = self.step()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((self.claude / "settings.json").read_text(), "{not json")
        self.assertIn(str(self.claude / "settings.json"), result.stderr)
        self.assertFalse((self.claude / "themes").exists())
        self.assertEqual(self.settings(other)["theme"], "custom:ichor")
        self.assertTrue((other / "ichor/statusline.sh").is_file())

    def test_a_settings_file_that_is_not_an_object_is_refused(self):
        self.seed(self.claude, "[1, 2]")
        result = self.step()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((self.claude / "settings.json").read_text(), "[1, 2]")

    @unittest.skipIf(os.geteuid() == 0, "root writes to read-only files")
    def test_read_only_settings_are_refused(self):
        self.seed(self.claude, {"env": {"A": "1"}})
        os.chmod(self.claude / "settings.json", 0o444)
        other = self.home / ".claude-account2"
        self.seed(other, {})
        result = self.step()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(str(self.claude / "settings.json"), result.stderr)
        self.assertEqual(self.settings(), {"env": {"A": "1"}})
        self.assertEqual(self.backups(), [])
        self.assertEqual(self.settings(other)["theme"], "custom:ichor")

    def test_deleted_settings_are_applied_again(self):
        self.step()
        (self.claude / "settings.json").unlink()
        result = self.step()
        self.assertEqual(self.changed(result), ["~/.claude/settings.json"])
        self.assertEqual(sorted(self.settings()), KEYS)

    def test_a_script_that_lost_its_mode_is_replaced(self):
        self.step()
        script = self.claude / "ichor/statusline.sh"
        script.chmod(0o644)
        result = self.step()
        self.assertEqual(self.changed(result), ["~/.claude/ichor/statusline.sh"])
        self.assertEqual(script.stat().st_mode & 0o777, 0o755)

    def test_discovery_follows_the_rule(self):
        custom = self.work / "custom"
        self.seed(self.home / ".claude-account2", {})
        (self.home / ".claude-account3").mkdir()
        (self.home / ".claude-account3/.claude.json").write_text("{}")
        (self.home / ".claude-empty").mkdir()
        (self.home / ".claude.json").write_text("{}")
        result = self.bash("claude_config_dirs", CLAUDE_CONFIG_DIR=str(custom))
        self.assertEqual(result.stdout.splitlines(), [str(custom), str(self.claude), str(self.home / ".claude-account2"), str(self.home / ".claude-account3")])

    def test_the_default_folder_is_listed_once(self):
        self.seed(self.claude, {})
        result = self.bash("claude_config_dirs", CLAUDE_CONFIG_DIR=f"{self.claude}/")
        self.assertEqual(result.stdout.splitlines(), [str(self.claude)])

    def test_a_folder_added_later_is_themed(self):
        self.step()
        self.seed(self.home / ".claude-account4", {})
        result = self.step()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(sorted(self.changed(result)), ["~/.claude-account4/ichor/statusline.sh", "~/.claude-account4/settings.json",
                                                        "~/.claude-account4/themes/ichor.json"])

    def test_a_config_dir_outside_home_is_themed_first(self):
        custom = self.work / "custom"
        result = self.step(CLAUDE_CONFIG_DIR=str(custom))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.settings(custom)["statusLine"]["command"], f"{custom}/ichor/statusline.sh")
        self.assertEqual(self.settings()["statusLine"]["command"], f"{self.claude}/ichor/statusline.sh")

    def test_missing_jq_is_reported(self):
        empty = self.work / "empty"
        empty.mkdir()
        result = self.bash(f'install_claude_dir "{self.claude}"', PATH=str(empty))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("jq", result.stderr)
        self.assertIn(str(self.claude / "settings.json"), result.stderr)
        self.assertFalse(self.claude.exists())


if __name__ == "__main__":
    unittest.main()
