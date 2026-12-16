import hashlib
import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

from generate import nvimsite
from tests.unit.helpers import REPO
from tests.unit.test_nvimsite import FAKE_COMPILER, make_tarball

COPIED = ("generate", "lib", "nvim", "spec", "chart", "lock", "steps/system/66-neovim.sh")
FAKES = {
    "rpm": '#!/bin/sh\nif [ "$2" = --qf ]; then shift 3; for name; do echo "$name-1.0"; done; fi\n',
    "dnf": '#!/bin/sh\necho "dnf $*" >> "$(dirname "$0")/dnf-log"\n',
    "sudo": '#!/bin/sh\n[ "$1" = -n ] && shift\nexec "$@"\n',
    "curl": '#!/bin/sh\nwhile [ $# -gt 0 ]; do [ "$1" = -o ] && out=$2; shift; done\necho garbage > "$out"\n',
    "gcc": FAKE_COMPILER,
}


def fake_nvim(version):
    return f'#!/bin/sh\necho "NVIM v{version}"\n'


class NeovimStep(unittest.TestCase):
    def setUp(self):
        self.work = Path(tempfile.mkdtemp())
        self.repo = self.work / "repo"
        for relative in COPIED:
            source, target = REPO / relative, self.repo / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            if source.is_dir():
                shutil.copytree(source, target)
            else:
                shutil.copy(source, target)
        self.bin = self.work / "bin"
        self.bin.mkdir()
        self.install_fakes(nvim=fake_nvim("0.13.0"))
        self.cache, self.target = self.work / "cache", self.work / "site"
        rows = []
        for name in nvimsite.source_names():
            archive = make_tarball(self.work, name)
            sha = hashlib.sha256(archive.read_bytes()).hexdigest()
            cached = self.cache / "downloads" / f"{name}-0123abc" / archive.name
            cached.parent.mkdir(parents=True)
            shutil.copy(archive, cached)
            rows.append(f"{name}\t0123abc\thttps://example.invalid/{archive.name}\t{sha}\n")
        (self.repo / "lock" / "downloads.tsv").write_text("".join(rows))

    def install_fakes(self, **extra):
        for name, body in {**FAKES, **extra}.items():
            (self.bin / name).write_text(body)
            (self.bin / name).chmod(0o755)

    def run_step(self):
        script = (f'source "{self.repo}/lib/common.sh"; source "{self.repo}/steps/system/66-neovim.sh"; set -e; '
                   'ICHOR_TALLY=$(mktemp); step_main')
        env = {**os.environ, "PATH": f"{self.bin}:{os.environ['PATH']}", "ICHOR_REPO": str(self.repo), "ICHOR_CACHE": str(self.cache),
               "ICHOR_NVIM_SITE": str(self.target)}
        return subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=120)

    def compiler_calls(self):
        log = self.bin / "log"
        return len(log.read_text().splitlines()) if log.exists() else 0

    def test_first_run_builds_and_installs(self):
        result = self.run_step()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("changed", result.stdout)
        self.assertEqual((self.target / "parser" / "go.so").read_text(), "fake")
        self.assertTrue((self.target / "lua" / "ichor" / "palette.lua").is_file())
        self.assertFalse((self.target / ".complete").exists())
        self.assertEqual(self.compiler_calls(), 4)

    def test_second_run_changes_nothing_and_compiles_nothing(self):
        self.run_step()
        result = self.run_step()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("changed", result.stdout)
        self.assertEqual(self.compiler_calls(), 4)

    def test_an_old_neovim_is_refused_and_nothing_is_written(self):
        self.install_fakes(nvim=fake_nvim("0.10.4"))
        result = self.run_step()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("0.10.4 is older than 0.11", result.stderr)
        self.assertFalse(self.target.exists())
        self.assertFalse((self.cache / "nvim-site").exists())
        self.assertEqual(self.compiler_calls(), 0)

    def test_a_changed_static_file_rebuilds(self):
        self.run_step()
        with (self.repo / "nvim" / "site" / "colors" / "ichor.lua").open("a") as scheme:
            scheme.write("-- edited\n")
        result = self.run_step()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("changed", result.stdout)
        self.assertEqual(self.compiler_calls(), 8)
        self.assertIn("-- edited", (self.target / "colors" / "ichor.lua").read_text())

    def test_a_pin_with_the_wrong_sha_stops_the_step(self):
        corrupt = next((self.cache / "downloads").glob("nvim-lualine-*/*.tar.gz"))
        corrupt.write_bytes(b"not the pinned archive")
        result = self.run_step()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("does not match its pinned sha256", result.stderr)
        self.assertFalse(self.target.exists())
        self.assertEqual(self.compiler_calls(), 0)


if __name__ == "__main__":
    unittest.main()
