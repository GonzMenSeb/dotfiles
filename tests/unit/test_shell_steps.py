import hashlib
import io
import os
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path

from generate import shell
from tests.unit.helpers import REPO

STARSHIP_BODY = b"#!/bin/sh\necho starship\n"
LOCK_URL = "https://example.invalid/starship-x86_64-unknown-linux-musl.tar.gz"
FOREIGN = b"alias old=1\nexport OLD_ZSHRC=1\n"

LOGGED = """#!/bin/sh
echo "$(basename "$0") $*" >> "$FAKES/calls"
"""
SUDO = """#!/bin/sh
if [ "$1" = -n ]; then shift; exec "$@"; fi
echo "sudo $*" >> "$FAKES/calls"
exec "$@"
"""
FASTFETCH = """#!/bin/sh
echo "fastfetch $(cat "$FAKES/fastfetch-version") (x86_64)"
"""
GETENT = """#!/bin/sh
echo "user:x:1000:1000::/home/user:$(cat "$FAKES/login-shell")"
"""
USERMOD = """#!/bin/sh
echo "usermod $*" >> "$FAKES/calls"
printf '%s\\n' "$2" > "$FAKES/login-shell"
"""
FAILING_CURL = """#!/bin/sh
echo "curl $*" >> "$FAKES/calls"
exit 22
"""


def starship_tarball():
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        info = tarfile.TarInfo("starship")
        info.size, info.mode = len(STARSHIP_BODY), 0o755
        archive.addfile(info, io.BytesIO(STARSHIP_BODY))
    return buffer.getvalue()


class Bench(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.fakes = self.root / "fakes"
        self.fakes.mkdir()
        for name, body in (("rpm", "#!/bin/sh\nexit 0\n"), ("sudo", SUDO), ("fastfetch", FASTFETCH), ("getent", GETENT),
                           ("usermod", USERMOD), ("curl", FAILING_CURL), ("dnf", LOGGED)):
            (self.fakes / name).write_text(body)
            (self.fakes / name).chmod(0o755)
        (self.fakes / "calls").touch()
        (self.fakes / "fastfetch-version").write_text("2.68.1\n")
        (self.fakes / "login-shell").write_text("/bin/bash\n")
        self.home = self.root / "home"
        self.home.mkdir()
        self.user = subprocess.run(["id", "-un"], capture_output=True, text=True).stdout.strip()
        self.starship = self.root / "bin" / "starship"
        self.starship.parent.mkdir()
        tarball = starship_tarball()
        cache = self.root / "cache" / "downloads" / "starship-v1.28.0"
        cache.mkdir(parents=True)
        (cache / LOCK_URL.rsplit("/", 1)[1]).write_bytes(tarball)
        self.lock = self.root / "downloads.tsv"
        self.lock.write_text(f"starship\tv1.28.0\t{LOCK_URL}\t{hashlib.sha256(tarball).hexdigest()}\n")

    def run_step(self):
        script = (f'source "{REPO}/lib/common.sh"; source "{REPO}/steps/system/62-shell.sh"; set -e; '
                  'ICHOR_TALLY=$(mktemp); step_main; echo "changed=$(tally changed)"')
        env = {**os.environ, "PATH": f"{self.fakes}:{os.environ['PATH']}", "FAKES": str(self.fakes), "ICHOR_REPO": str(REPO),
               "HOME": str(self.home), "XDG_CONFIG_HOME": str(self.home / ".config"), "ICHOR_CACHE": str(self.root / "cache"),
               "ICHOR_DOWNLOADS_LOCK": str(self.lock), "ICHOR_STARSHIP_BIN": str(self.starship)}
        return subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=120)

    def succeed(self):
        result = self.run_step()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def calls(self, prefix=""):
        return [line for line in (self.fakes / "calls").read_text().splitlines() if line.startswith(prefix)]


class Zshrc(Bench):
    def test_foreign_zshrc_moves_to_pre_ichor_and_still_runs(self):
        (self.home / ".zshrc").write_bytes(FOREIGN)
        self.succeed()
        self.assertEqual((self.home / ".zshrc.pre-ichor").read_bytes(), FOREIGN)
        self.assertEqual((self.home / ".zshrc").read_text(), shell.zshrc())
        self.assertIn(".zshrc.pre-ichor", (self.home / ".zshrc").read_text())

    @unittest.skipUnless(shutil.which("zsh"), "zsh is not installed")
    def test_the_moved_file_is_sourced_by_the_new_zshrc(self):
        (self.home / ".zshrc").write_bytes(FOREIGN)
        (self.home / ".zshrc.local").write_text("alias local_one=1\n")
        self.succeed()
        env = {**os.environ, "HOME": str(self.home), "XDG_CONFIG_HOME": str(self.home / ".config")}
        run = subprocess.run(["zsh", "-f", "-c", "source ~/.zshrc; alias old local_one; echo $OLD_ZSHRC"], env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("old=1", run.stdout)
        self.assertIn("local_one=1", run.stdout)
        self.assertTrue(run.stdout.rstrip().endswith("1"))

    def test_existing_pre_ichor_is_never_overwritten(self):
        (self.home / ".zshrc.pre-ichor").write_bytes(b"first\n")
        (self.home / ".zshrc").write_bytes(FOREIGN)
        output = self.succeed()
        self.assertEqual((self.home / ".zshrc.pre-ichor").read_bytes(), b"first\n")
        self.assertEqual((self.home / ".zshrc.pre-ichor.1").read_bytes(), FOREIGN)
        self.assertIn(".zshrc.pre-ichor.1", output)
        self.assertIn("not sourced", output)

    def test_a_third_foreign_file_takes_the_next_free_name(self):
        (self.home / ".zshrc.pre-ichor").write_bytes(b"first\n")
        (self.home / ".zshrc.pre-ichor.1").write_bytes(b"second\n")
        (self.home / ".zshrc").write_bytes(FOREIGN)
        self.succeed()
        self.assertEqual((self.home / ".zshrc.pre-ichor.1").read_bytes(), b"second\n")
        self.assertEqual((self.home / ".zshrc.pre-ichor.2").read_bytes(), FOREIGN)

    def test_zshrc_local_is_untouched(self):
        local = self.home / ".zshrc.local"
        local.write_bytes(b"alias mine=1\n")
        before = local.stat().st_mtime_ns
        self.succeed()
        self.succeed()
        self.assertEqual(local.read_bytes(), b"alias mine=1\n")
        self.assertEqual(local.stat().st_mtime_ns, before)

    def test_symlinked_zshrc_moves_the_link_not_the_target(self):
        target = self.root / "dotfiles-zshrc"
        target.write_bytes(FOREIGN)
        (self.home / ".zshrc").symlink_to(target)
        self.succeed()
        moved = self.home / ".zshrc.pre-ichor"
        self.assertTrue(moved.is_symlink())
        self.assertEqual(moved.resolve(), target)
        self.assertEqual(target.read_bytes(), FOREIGN)
        self.assertFalse((self.home / ".zshrc").is_symlink())
        self.assertEqual((self.home / ".zshrc").read_text(), shell.zshrc())

    def test_a_symlink_to_identical_content_is_still_foreign(self):
        target = self.root / "generated"
        target.write_text(shell.zshrc())
        (self.home / ".zshrc").symlink_to(target)
        self.succeed()
        self.assertTrue((self.home / ".zshrc.pre-ichor").is_symlink())
        self.assertFalse((self.home / ".zshrc").is_symlink())

    def test_an_older_generated_zshrc_is_replaced_in_place(self):
        older = shell.zshrc().splitlines()[0] + "\n# an older generated variant\n"
        (self.home / ".zshrc").write_text(older)
        self.succeed()
        self.assertEqual((self.home / ".zshrc").read_text(), shell.zshrc())
        self.assertEqual([path.name for path in self.home.glob(".zshrc.pre-ichor*")], [])

    def test_ichor_files_are_placed_under_the_config_dir(self):
        self.succeed()
        directory = self.home / ".config/ichor/shell"
        for name in ("ichor.zsh", "starship.toml", "ripgreprc", "fastfetch/config.jsonc", "fastfetch/compact.jsonc", "fastfetch/text.jsonc",
                     "fastfetch/ichor-mark.png", "fastfetch/ichor-mark-small.braille"):
            self.assertTrue((directory / name).is_file(), name)
        self.assertEqual((directory / "ichor.zsh").read_text(), shell.ichor_zsh())


class Install(Bench):
    def test_login_shell_changes_once(self):
        self.succeed()
        self.assertEqual(self.calls("usermod"), [f"usermod --shell /usr/bin/zsh {self.user}"])
        self.succeed()
        self.assertEqual(len(self.calls("usermod")), 1)

    def test_a_zsh_login_shell_is_left_alone(self):
        (self.fakes / "login-shell").write_text("/usr/bin/zsh\n")
        self.succeed()
        self.assertEqual(self.calls("usermod"), [])

    def test_old_fastfetch_stops_the_step(self):
        (self.fakes / "fastfetch-version").write_text("2.67.0\n")
        result = self.run_step()
        self.assertEqual(result.returncode, 1)
        self.assertIn("2.68", result.stderr)
        self.assertFalse((self.home / ".zshrc").exists())
        self.assertFalse(self.starship.exists())

    def test_a_newer_fastfetch_passes(self):
        for version in ("2.68.0", "2.71.0", "2.100.0", "3.0.0"):
            (self.fakes / "fastfetch-version").write_text(version + "\n")
            self.assertEqual(self.run_step().returncode, 0, version)

    def test_starship_is_installed_from_the_cache_with_mode_755(self):
        self.succeed()
        self.assertEqual(self.starship.read_bytes(), STARSHIP_BODY)
        self.assertEqual(stat.S_IMODE(self.starship.stat().st_mode), 0o755)
        self.assertEqual(self.calls("curl"), [])

    def test_a_different_starship_is_replaced(self):
        self.starship.write_bytes(b"old")
        self.succeed()
        self.assertEqual(self.starship.read_bytes(), STARSHIP_BODY)

    def test_second_run_is_all_ok(self):
        self.succeed()
        installed = self.starship.stat().st_mtime_ns
        self.assertEqual(len(self.calls("usermod")), 1)
        output = self.succeed()
        self.assertIn("changed=0", output)
        self.assertEqual(self.starship.stat().st_mtime_ns, installed)
        self.assertEqual(len(self.calls("usermod")), 1)
        self.assertEqual(self.calls("dnf"), [])

    def test_starship_row_is_pinned(self):
        rows = [line.split("\t") for line in (REPO / "lock" / "downloads.tsv").read_text().splitlines()]
        [row] = [row for row in rows if row[0] == "starship"]
        self.assertEqual(row[1], "v1.28.0")
        self.assertIn("/v1.28.0/starship-x86_64-unknown-linux-musl.tar.gz", row[2])
        self.assertRegex(row[3], r"^[0-9a-f]{64}$")


if __name__ == "__main__":
    unittest.main()
