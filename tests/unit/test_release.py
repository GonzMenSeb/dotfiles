import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

from generate.release import forward_targets, tested_kwin, tested_set
from generate.versionlock import merge
from tests.unit.helpers import REPO

FAKES = {
    "rpm": """#!/bin/sh
qa() { awk -v n="$1" '$2 == n { print $'"$2"' }' "$FAKES/qa"; }
case $1 in
  -qp) basename "$4" | sed 's/-[0-9].*//' ;;
  -qa) cat "$FAKES/qa" ;;
  -q)
    case $2 in
      --requires) cat "$FAKES/requires-$3" 2>/dev/null ;;
      --qf)
        case $3 in
          '%{VERSION}-%{RELEASE}') qa kwin 3 ;;
          '%{VERSION}') qa kwin 1 ;;
          '%{NAME}-%{EVR}.%{ARCH}\\n') shift 3; for p; do echo "$p-$(qa "$p" 3).x86_64"; done ;;
        esac ;;
      *) awk -v n="$2" '$2 == n { found = 1 } END { exit !found }' "$FAKES/qa" ;;
    esac ;;
esac
""",
    "dnf5": """#!/bin/sh
echo "$*" >> "$FAKES/log-dnf5"
[ "$1" = install ] && [ -e "$FAKES/fail-install" ] && case "$*" in *"$(cat "$FAKES/fail-install")"*) exit 1 ;; esac
exit 0
""",
    "sudo": """#!/bin/sh
[ "$1" = -n ] && shift
exec "$@"
""",
}

FOREIGN = '[[packages]]\nname = "firefox"\ncomment = "held by its owner"\n[[packages.conditions]]\nkey = "evr"\ncomparator = "<"\nvalue = "150"\n'
OLD = "6.8.3-1.fc45"
OLD_RELEASE = ("kwin", "plasma-workspace", "plasma-desktop", "kdeplasma-addons")
ADDONS = {"kwin-effect-roundcorners": "kwin(x86-64) = 6.8.3\nlibkwin.so.6()(64bit)\n",
          "kwin-effects-better-blur-dx": "libkwin.so.6()(64bit)\n",
          "ichor-krunner": "plasma-workspace = 6.8.3\n",
          "ghostty": "libc.so.6()(64bit)\n",
          "ichor-themes": "kf6-kwindowsystem >= 6.0\nkwin-wayland-extras\nlibkwindowsystem.so.6()(64bit)\n"}


class Bench:
    def __init__(self, kwin_evr=OLD):
        self.root = Path(tempfile.mkdtemp(prefix="ichor-release-"))
        self.fakes = self.root / "fakes"
        self.fakes.mkdir()
        for name, body in FAKES.items():
            (self.fakes / name).write_text(body)
            (self.fakes / name).chmod(0o755)
        (self.fakes / "python3").symlink_to(sys.executable)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        (self.repo / "generate").symlink_to(REPO / "generate")
        self.local = self.root / "local"
        self.local.mkdir()
        self.versionlock = self.root / "versionlock.toml"
        version = kwin_evr.split("-")[0]
        lines = [f"{version} {name} {kwin_evr}" for name in OLD_RELEASE]
        lines += [f"1.0 {name} 1.0-1.fc45" for name in ADDONS]
        (self.fakes / "qa").write_text("\n".join(lines) + "\n")
        for name, requires in ADDONS.items():
            (self.local / f"{name}-1.0-1.fc45.x86_64.rpm").touch()
            (self.fakes / f"requires-{name}").write_text(requires)
        (self.fakes / "requires-kdeplasma-addons").write_text("kwin(x86-64) = 6.8.3\n")
        pins = [("kwin", kwin_evr), ("plasma-workspace", kwin_evr), *[(name, "1.0-1.fc45") for name in ADDONS]]
        self.versionlock.write_text(merge(FOREIGN, pins))

    def follow(self):
        script = (f'source "{REPO}/lib/common.sh"; source "{REPO}/lib/lock.sh"; set -e; ICHOR_TALLY=$(mktemp); follow_tested_release')
        env = {**os.environ, "PATH": f"{self.fakes}:{os.environ['PATH']}", "FAKES": str(self.fakes), "ICHOR_REPO": str(self.repo),
               "ICHOR_VERSIONLOCK": str(self.versionlock), "ICHOR_LOCAL_REPO": str(self.local)}
        return subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=60)

    def dnf(self):
        log = self.fakes / "log-dnf5"
        return log.read_text().splitlines() if log.exists() else []

    def pins(self):
        return {p["name"]: p["conditions"][0]["value"] for p in tomllib.loads(self.versionlock.read_text())["packages"]}


class Release(unittest.TestCase):
    def test_target_is_the_last_line(self):
        path = Path(tempfile.mkdtemp()) / "kwin.tested"
        path.write_text("6.8.3-1.fc45\n6.8.4-2.fc45\n\n")
        self.assertEqual(tested_kwin(path), "6.8.4-2.fc45")

    def test_forward_targets_skip_names_not_installed_and_equal_evrs(self):
        tested = {"kwin": "6.8.4-2.fc45", "plasma-desktop": "6.8.4-2.fc45", "kcm-new": "6.8.4-2.fc45", "libplasma": "1:6.8.4-1.fc45"}
        installed = {"kwin": "6.8.3-1.fc45", "plasma-desktop": "6.8.4-2.fc45", "libplasma": "1:6.8.3-1.fc45", "firefox": "150"}
        self.assertEqual(forward_targets(tested, installed), ["kwin-6.8.4-2.fc45", "libplasma-1:6.8.4-1.fc45"])

    def test_plasma_tested_holds_the_tested_kwin(self):
        self.assertEqual(tested_set()["kwin"], tested_kwin())

    def test_cli_prints_the_target_and_the_forward_targets(self):
        run = lambda *args, stdin="": subprocess.run([sys.executable, "-m", "generate.release", *args], cwd=REPO, input=stdin,
                                                     capture_output=True, text=True)
        self.assertEqual(run("--target").stdout.strip(), tested_kwin())
        self.assertEqual(run("--forward", stdin=f"kwin {OLD}\nfirefox 150\n").stdout.split(), [f"kwin-{tested_set()['kwin']}"])


class FollowTestedRelease(unittest.TestCase):
    def test_follow_is_ok_at_the_target(self):
        bench = Bench(tested_kwin())
        r = bench.follow()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"ok       Plasma release {tested_kwin()}", r.stdout)
        self.assertEqual(bench.dnf(), [])

    def test_follow_moves_an_older_tested_release(self):
        bench = Bench()
        r = bench.follow()
        self.assertEqual(r.returncode, 0, r.stderr)
        target = tested_kwin()
        installed = {name: OLD for name in OLD_RELEASE}
        forward = forward_targets(tested_set(), installed)
        self.assertEqual(sorted(name.split("-6.8.4")[0] for name in forward), sorted(OLD_RELEASE))
        remove, install = bench.dnf()
        self.assertEqual(remove, "remove -y ichor-krunner kwin-effect-roundcorners kwin-effects-better-blur-dx")
        self.assertEqual(install.split()[:2], ["install", "-y"])
        self.assertEqual(install.split()[2:], forward)
        self.assertNotIn("--allowerasing", install)
        self.assertEqual(bench.pins(), {"firefox": "150"})
        self.assertIn(f"Plasma moved to {target}: log out and back in", r.stdout)

    def test_follow_failure_rehold_and_message(self):
        bench = Bench()
        (bench.fakes / "fail-install").write_text("6.8.4-")
        r = bench.follow()
        self.assertEqual(r.returncode, 1)
        self.assertIn("./upgrade", r.stderr)
        remove, forward, restore = bench.dnf()
        self.assertTrue(forward.startswith("install -y kdeplasma-addons-6.8.4"))
        self.assertEqual(sorted(restore.split()[2:]), ["ichor-krunner-1.0-1.fc45.x86_64", "kwin-effect-roundcorners-1.0-1.fc45.x86_64",
                                                 "kwin-effects-better-blur-dx-1.0-1.fc45.x86_64"])
        pins = bench.pins()
        self.assertEqual({name: pins[name] for name in OLD_RELEASE}, {name: OLD for name in OLD_RELEASE})
        self.assertEqual(pins["firefox"], "150")
        self.assertEqual(sorted(set(pins) & set(ADDONS)), [])


if __name__ == "__main__":
    unittest.main()
