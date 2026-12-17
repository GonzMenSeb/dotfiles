import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.vm.ptyfixture import Fixture

GIT = shutil.which("git")


def status(repo):
    lines = subprocess.run(["git", "-C", repo, "status", "--porcelain=v2", "-b"], capture_output=True, text=True, check=True).stdout.splitlines()
    ahead = next(line for line in lines if line.startswith("# branch.ab")).split()[2:]
    return ahead, sorted(line.split()[0] + line.split()[1] if line[0] == "1" else line[0] for line in lines if not line.startswith("#"))


@unittest.skipUnless(GIT, "git is not installed on this host")
class Fixtures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory(prefix="ichor-fixture-")
        cls.addClassCleanup(work.cleanup)
        cls.root = str(Path(work.name).resolve() / "pty")
        cls.fixture = Fixture(cls.root)

    def setUp(self):
        subprocess.run(["bash", "-c", self.fixture.script()], check=True, capture_output=True)

    def bare(self, command):
        env = {"PATH": os.environ["PATH"], "HOME": self.fixture.home}
        subprocess.run(["sh", "-c", command], env=env, check=True, capture_output=True)

    def test_every_repo_has_an_upstream_and_only_the_dotfiles_are_dirty(self):
        self.assertEqual(status(self.fixture.k8s), (["+0", "-0"], []))
        self.assertEqual(status(self.fixture.edge), (["+0", "-0"], []))
        self.assertEqual(status(self.fixture.dotfiles), (["+0", "-0"], ["1.M", "1.M", "?"]))

    def test_the_terraform_workspace_is_staging_and_untracked_state_stays_clean(self):
        self.assertEqual((Path(self.fixture.edge) / ".terraform" / "environment").read_text(), "staging\n")
        self.assertEqual(status(self.fixture.edge)[1], [])

    def test_the_kubeconfig_starts_in_staging_and_can_move_to_prod(self):
        config = Path(self.fixture.kubeconfig)
        self.assertIn("current-context: staging\n", config.read_text())
        self.bare(self.fixture.use_context("prod-co"))
        self.assertIn("current-context: prod-co\n", config.read_text())
        self.assertEqual(config.read_text().count("namespace: proxies"), 2)

    def test_state_fragments_work_without_any_git_identity(self):
        self.bare(self.fixture.ahead(self.fixture.k8s))
        self.assertEqual(status(self.fixture.k8s)[0], ["+1", "-0"])
        self.bare(self.fixture.dirty(self.fixture.k8s, "deploy.yaml"))
        self.assertEqual(status(self.fixture.k8s)[1], ["1.M"])
        self.bare(self.fixture.commit_all(self.fixture.dotfiles))
        self.assertEqual(status(self.fixture.dotfiles), (["+1", "-0"], []))

    def test_rebuilding_starts_from_scratch(self):
        self.bare(self.fixture.ahead(self.fixture.k8s))
        subprocess.run(["bash", "-c", self.fixture.script()], check=True, capture_output=True)
        self.assertEqual(status(self.fixture.k8s)[0], ["+0", "-0"])

    def test_the_config_directory_is_the_real_one(self):
        link = Path(self.fixture.home) / ".config"
        self.assertTrue(link.is_symlink())
        self.assertEqual(os.readlink(link), str(Path.home() / ".config"))


if __name__ == "__main__":
    unittest.main()
