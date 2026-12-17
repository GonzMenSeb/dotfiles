import shutil
import tempfile
import unittest
from pathlib import Path

from tests.render.checks_review import ReviewChecks
from tests.render.host import HostCase


class Review(ReviewChecks, HostCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.bin = Path(tempfile.mkdtemp(prefix="ichor-bin-"))
        (cls.bin / "git").symlink_to(shutil.which("git"))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.bin, ignore_errors=True)
        super().tearDownClass()

    def bare_path(self):
        return {"PATH": str(self.bin)}


if __name__ == "__main__":
    unittest.main()
