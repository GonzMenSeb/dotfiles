import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tests.render import pinned, scenes
from tests.render.nvimui import run_scene
from tests.render.site import built_site


class HostCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.nvim = pinned.host_nvim()
        cls.env = {"XDG_DATA_DIRS": str(built_site()), **scenes.GIT_ENV}
        cls.root = Path(tempfile.mkdtemp(prefix="ichor-hero-"))
        cls.project = scenes.hero_project(cls.root)
        cls.grids = {}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def grid(self, scene, env=None):
        key = json.dumps([scene, env], sort_keys=True)
        if key not in self.grids:
            self.grids[key] = run_scene(scene, self.nvim, env={**self.env, **(env or {})})
        return self.grids[key]
