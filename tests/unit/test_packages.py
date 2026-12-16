import hashlib
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.unit.helpers import REPO

FAKES = {
    "rpm": """#!/bin/sh
for p; do case $p in -*|*%*) ;; *) echo "$p-$(cat "$FAKES/evr-$p" 2>/dev/null || echo 1.0-1)" ;; esac; done
""",
    "rpmbuild": """#!/bin/sh
echo "$*" >> "$FAKES/log-rpmbuild"
[ -e "$FAKES/fail-rpmbuild" ] && exit 1
while [ $# -gt 0 ]; do
  case $1 in --define) case $2 in _topdir*) topdir=${2#_topdir } ;; esac; shift 2 ;; *) shift ;; esac
done
mkdir -p "$topdir/RPMS/x86_64"
: > "$topdir/RPMS/x86_64/demo-1-1.x86_64.rpm"
: > "$topdir/RPMS/x86_64/demo-debuginfo-1-1.x86_64.rpm"
: > "$topdir/RPMS/x86_64/demo-debugsource-1-1.x86_64.rpm"
""",
    "dnf5": """#!/bin/sh
echo "$*" >> "$FAKES/log-dnf5"
""",
    "sudo": """#!/bin/sh
[ "$1" = -n ] && shift
exec "$@"
""",
}


class Bench:
    def __init__(self):
        self.root = Path(tempfile.mkdtemp(prefix="ichor-packages-"))
        self.fakes = self.root / "fakes"
        self.fakes.mkdir()
        for name, body in FAKES.items():
            (self.fakes / name).write_text(body)
            (self.fakes / name).chmod(0o755)
        self.repo = self.root / "repo"
        self.package = self.repo / "packages" / "demo"
        self.package.mkdir(parents=True)
        (self.package / "demo.spec").write_text("Name: demo\nVersion: 1\n")
        (self.package / "ichor.patch").write_text("--- a\n+++ b\n")
        tarball = self.root / "demo-1.tar.gz"
        tarball.write_bytes(b"demo source")
        sha = hashlib.sha256(tarball.read_bytes()).hexdigest()
        self.lock = self.root / "downloads.tsv"
        self.lock.write_text(f"demo-source\tv1\t{tarball.as_uri()}\t{sha}\n")
        self.cache = self.root / "cache"

    def log(self, tool):
        path = self.fakes / f"log-{tool}"
        return path.read_text().splitlines() if path.exists() else []

    def run(self, command, **env):
        script = (f'source "{REPO}/lib/common.sh"; source "{REPO}/lib/download.sh"; source "{REPO}/lib/packages.sh"; '
                  f'ICHOR_TALLY=$(mktemp); {command}')
        full_env = {**os.environ, "PATH": f"{self.fakes}:{os.environ['PATH']}", "FAKES": str(self.fakes),
                    "ICHOR_REPO": str(self.repo), "ICHOR_DOWNLOADS_LOCK": str(self.lock),
                    "ICHOR_CACHE": str(self.cache), **env}
        return subprocess.run(["bash", "-c", script], env=full_env, capture_output=True, text=True, timeout=60)

    def build(self, **env):
        return self.run('build_package demo && echo "BUILT_DIR=$BUILT_DIR"', **env)

    def key(self):
        return self.run("package_key demo").stdout.strip()


class PackageBuilder(unittest.TestCase):
    def setUp(self):
        self.bench = Bench()

    def built_dir(self, result):
        line = next(line for line in result.stdout.splitlines() if line.startswith("BUILT_DIR="))
        return Path(line.removeprefix("BUILT_DIR="))

    def test_first_build_runs_builddep_and_rpmbuild_and_caches_without_debuginfo(self):
        r = self.bench.build()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("builddep -y", self.bench.log("dnf5")[0])
        self.assertEqual(len(self.bench.log("rpmbuild")), 1)
        built = self.built_dir(r)
        self.assertEqual(sorted(p.name for p in built.glob("*.rpm")), ["demo-1-1.x86_64.rpm"])
        self.assertTrue((built / ".complete").exists())
        self.assertIn("changed  built demo", r.stdout)

    def test_second_build_is_a_cache_hit_with_no_dnf_or_rpmbuild(self):
        first = self.bench.build()
        second = self.bench.build()
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(self.built_dir(first), self.built_dir(second))
        self.assertEqual(len(self.bench.log("dnf5")), 1)
        self.assertEqual(len(self.bench.log("rpmbuild")), 1)
        self.assertIn("ok       demo (cached)", second.stdout)

    def test_key_changes_when_a_patch_changes(self):
        before = self.bench.key()
        (self.bench.package / "ichor.patch").write_text("--- a\n+++ b\n@@ changed @@\n")
        self.assertNotEqual(self.bench.key(), before)

    def test_key_changes_when_qt_changes(self):
        before = self.bench.key()
        (self.bench.fakes / "evr-qt6-qtbase").write_text("6.12.2-1.fc45")
        self.assertNotEqual(self.bench.key(), before)

    def test_failed_rpmbuild_leaves_no_cache_entry(self):
        (self.bench.fakes / "fail-rpmbuild").touch()
        r = self.bench.build()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("could not build demo", r.stderr)
        rpms = self.bench.cache / "rpms"
        self.assertEqual(list(rpms.iterdir()) if rpms.exists() else [], [])

    def test_failed_builddep_stops_before_rpmbuild(self):
        (self.bench.fakes / "dnf5").write_text("#!/bin/sh\necho 'No match for argument: kwin-devel'\nexit 1\n")
        r = self.bench.build()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("No match for argument: kwin-devel", r.stderr)
        self.assertEqual(self.bench.log("rpmbuild"), [])

    def test_build_leaves_the_callers_exit_trap_alone(self):
        r = self.bench.run('trap "echo caller-trap-ran" EXIT; build_package demo')
        self.assertIn("caller-trap-ran", r.stdout)

    def test_build_jobs_are_capped(self):
        self.bench.build(ICHOR_BUILD_JOBS="2")
        self.assertIn("_smp_ncpus_max 2", self.bench.log("rpmbuild")[0])


if __name__ == "__main__":
    unittest.main()
