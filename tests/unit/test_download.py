import hashlib
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.unit.helpers import REPO


def fetch(name, lock_rows, cache):
    lock = Path(tempfile.mkdtemp()) / "downloads.tsv"
    lock.write_text("".join("\t".join(row) + "\n" for row in lock_rows))
    script = f'source "{REPO}/lib/common.sh"; source "{REPO}/lib/download.sh"; fetch_pinned {name}'
    env = {**os.environ, "ICHOR_REPO": str(REPO), "ICHOR_DOWNLOADS_LOCK": str(lock), "ICHOR_CACHE": str(cache)}
    return subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True)


class PinnedDownload(unittest.TestCase):
    def setUp(self):
        self.source_dir = Path(tempfile.mkdtemp())
        self.source = self.source_dir / "demo.bin"
        self.source.write_bytes(b"ichor pinned payload")
        self.sha = hashlib.sha256(self.source.read_bytes()).hexdigest()
        self.row = ("demo", "v1", self.source.as_uri(), self.sha)
        self.cache = Path(tempfile.mkdtemp())
        self.expected = self.cache / "downloads" / "demo-v1" / "demo.bin"

    def test_verified_download_is_cached(self):
        first = fetch("demo", [self.row], self.cache)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(first.stdout.strip(), str(self.expected))
        self.source.unlink()
        second = fetch("demo", [self.row], self.cache)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(self.expected.read_bytes(), b"ichor pinned payload")

    def test_wrong_sha_fails_and_leaves_nothing(self):
        r = fetch("demo", [("demo", "v1", self.source.as_uri(), "0" * 64)], self.cache)
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(self.expected.exists())
        self.assertFalse(self.expected.with_name("demo.bin.part").exists())

    def test_corrupted_cache_is_refetched(self):
        fetch("demo", [self.row], self.cache)
        self.expected.write_bytes(b"tampered")
        r = fetch("demo", [self.row], self.cache)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.expected.read_bytes(), b"ichor pinned payload")

    def test_unknown_name_fails(self):
        r = fetch("missing", [self.row], self.cache)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("missing", r.stderr)


if __name__ == "__main__":
    unittest.main()
