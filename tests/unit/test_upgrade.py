import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from generate.release import tested_kwin, tested_kwins
from tests.unit.helpers import REPO

TESTED = tested_kwin()
NEW = "6.8.5-1.fc45"
ROUNDED_BUILD = "https://download.copr.fedorainfracloud.org/results/matinlotfali/KDE-Rounded-Corners/fedora-45-x86_64/Packages/k/kwin-effect-roundcorners-0.11.0.14-6.8.5.fc45.x86_64.rpm"
GHOSTTY_BUILD = "https://download.copr.fedorainfracloud.org/results/scottames/ghostty/fedora-45-x86_64/Packages/g/ghostty-1.5.0-1.fc45.x86_64.rpm"
BLUR_BUILD = "https://download.copr.fedorainfracloud.org/results/infinality/kwin-effects-better-blur-dx/fedora-45-x86_64/Packages/k/kwin-effects-better-blur-dx-2.7.0-1.fc45.x86_64.rpm"

FAKE_DOCKER = r'''#!/usr/bin/env python3
import json, os, re, sys
fakes = os.environ["FAKES"]
config = json.load(open(f"{fakes}/config.json"))
args = sys.argv[1:]
open(f"{fakes}/docker.log", "a").write(json.dumps(args) + "\n")
cmd = args[args.index("fedora:45") + 1:]
def order(a, b):
    key = lambda s: [int(x) for x in re.findall(r"\d+", s)]
    return (key(a) > key(b)) - (key(a) < key(b))
if cmd[:2] == ["rpm", "--eval"]:
    a, b = re.findall(r'"([^"]*)"', cmd[2])
    print(order(a, b))
elif cmd[:2] == ["rpm", "-qp"]:
    print("\n".join(config["old_requires"].get(cmd[-1].rsplit("/", 1)[1], [])))
elif cmd[:2] == ["bash", "-c"]:
    build = config["copr"].get(cmd[-1])
    if build is None:
        sys.exit(1)
    print("\n".join([build["location"], *build["requires"]]))
elif cmd[:2] == ["dnf5", "repoquery"]:
    qf = cmd[cmd.index("--qf") + 1]
    if "%{version}" in qf:
        print("\n".join(config["release_set"]))
    elif qf == "%{evr}\\n":
        print(config["kwin"])
    else:
        names = cmd[cmd.index("--qf") + 2:]
        print("\n".join(f"{name} {config['abi'].get(name, '9.9-1.fc45')}" for name in names if name not in config["abi_missing"]))
'''

FAKE_CURL = r'''#!/usr/bin/env python3
import hashlib, json, os, sys
fakes = os.environ["FAKES"]
config = json.load(open(f"{fakes}/config.json"))
args = sys.argv[1:]
url = args[-1]
output = args[args.index("-o") + 1] if "-o" in args else None
name = url.rsplit("/", 1)[1]
body = lambda file: f"fake {file}\n".encode()
served = f"{fakes}/served"
if url.endswith("/sources"):
    files = open(served).read().split() if os.path.exists(served) else []
    if config["sources"] == "empty":
        files = []
    lines = [f"SHA512 ({file}) = {'0' * 128 if config['sources'] == 'wrong' else hashlib.sha512(body(file)).hexdigest()}" for file in files]
    print("\n".join(lines))
elif name in config["gone"]:
    sys.exit(22)
else:
    open(output, "wb").write(body(name))
    open(served, "a").write(name + "\n")
'''

GATE = r'''#!/usr/bin/env bash
printf '%s|%s|testing=%s|update=%s|%s\n' "$(basename "$0")" "$*" "${ICHOR_PREBUILD_TESTING-unset}" "${ICHOR_VM_UPDATE-unset}" "$(tail -n1 lock/kwin.tested)" >>"$FAKES/gates.log"
exit "$(cat "$FAKES/gate-status-$(basename "$0")-$1" 2>/dev/null || echo 0)"
'''


class Upgrade(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="ichor-upgrade-"))
        self.addCleanup(shutil.rmtree, self.root)
        self.repo = self.root / "repo"
        self.fakes = self.root / "fakes"
        self.fakes.mkdir()
        for name, body in (("docker", FAKE_DOCKER), ("curl", FAKE_CURL), ("prebuild-gate", GATE), ("run-gate", GATE)):
            (self.fakes / name).write_text(body)
            (self.fakes / name).chmod(0o755)
        self.config = {
            "kwin": NEW,
            "abi": {},
            "abi_missing": [],
            "release_set": [f"6.8.5 kwin {NEW}", f"6.8.5 plasma-workspace {NEW}", "6.9.0 kwin 6.9.0-1.fc45"],
            "old_requires": {
                "kwin-effect-roundcorners-0.11.0.13-6.8.4.fc45.x86_64.rpm": ["kwin(x86-64) = 6.8.4", "libkwin.so.6()(64bit)"],
                "kwin-effects-better-blur-dx-2.6.0-1.20261209_133349git811bce8.fc45.x86_64.rpm": ["libkwin.so.6()(64bit)"],
                "ghostty-1.4.0-2.fc45.x86_64.rpm": ["gtk4", "libkwindowsystem.so.6()(64bit)"],
            },
            "copr": {
                "kwin-effect-roundcorners": {"location": ROUNDED_BUILD, "requires": ["kwin(x86-64) = 6.8.5", "libkwin.so.6()(64bit)"]},
                "kwin-effects-better-blur-dx": {"location": BLUR_BUILD, "requires": ["libkwin.so.6()(64bit)"]},
                "ghostty": {"location": GHOSTTY_BUILD, "requires": ["gtk4"]},
            },
            "sources": "right",
            "gone": [],
        }
        self.repo.mkdir()
        for path in (".gitignore", "upgrade", "lib", "generate", "lock", "tests/bench/release-set"):
            target = self.repo / path
            target.parent.mkdir(parents=True, exist_ok=True)
            if (REPO / path).is_dir():
                shutil.copytree(REPO / path, target, ignore=shutil.ignore_patterns("__pycache__"))
            else:
                shutil.copy2(REPO / path, target)
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.repo), *args], capture_output=True, text=True,
                              env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})

    def upgrade(self, *args, gate=True):
        (self.fakes / "config.json").write_text(json.dumps(self.config))
        env = {**os.environ, "PATH": f"{self.fakes}:{os.environ['PATH']}", "FAKES": str(self.fakes),
               "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
        if gate:
            env["ICHOR_UPGRADE_PREBUILD"] = str(self.fakes / "prebuild-gate")
            env["ICHOR_UPGRADE_RUN"] = str(self.fakes / "run-gate")
        return subprocess.run([str(self.repo / "upgrade"), *args], cwd=self.repo, env=env, capture_output=True, text=True, timeout=60)

    def status(self):
        return self.git("status", "--porcelain").stdout

    def log(self, name):
        path = self.fakes / name
        return path.read_text().splitlines() if path.exists() else []

    def docker_calls(self):
        return [json.loads(line) for line in self.log("docker.log")]

    def lock(self, name):
        return (self.repo / "lock" / name).read_text()

    def test_dirty_lock_is_refused(self):
        (self.repo / "lock" / "kwin.tested").write_text("6.8.4-2.fc45\n6.8.3-1.fc45\n")
        result = self.upgrade()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("uncommitted", result.stderr)
        self.assertEqual(self.lock("kwin.tested"), "6.8.4-2.fc45\n6.8.3-1.fc45\n")
        self.assertEqual(self.log("docker.log"), [])

    def test_already_tested_is_a_no_op(self):
        self.config["kwin"] = TESTED
        result = self.upgrade()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), f"ichor: KWin {TESTED} is already tested")
        self.assertEqual(self.status(), "")
        self.assertEqual(self.log("gates.log"), [])

    def test_a_kwin_older_than_the_target_is_refused(self):
        self.config["kwin"] = "6.8.3-1.fc45"
        result = self.upgrade()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f"older than the tested {TESTED}", result.stderr)
        self.assertEqual(self.status(), "")

    def test_missing_copr_build_restores_the_lock(self):
        self.config["copr"]["kwin-effect-roundcorners"]["requires"] = ["kwin(x86-64) = 6.8.4"]
        result = self.upgrade()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f"COPR matinlotfali/KDE-Rounded-Corners has no build for KWin {NEW} yet", result.stderr)
        self.assertEqual(self.status(), "")
        self.assertEqual(self.log("gates.log"), [])

    def test_a_pruned_pin_is_judged_by_the_new_build(self):
        self.config["gone"] = ["ghostty-1.4.0-2.fc45.x86_64.rpm", "kwin-effect-roundcorners-0.11.0.13-6.8.4.fc45.x86_64.rpm"]
        result = self.upgrade("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.status(), "")
        self.assertIn("roundcorners-rpm", result.stdout)
        self.assertNotIn("ghostty-rpm", result.stdout)

    def test_a_tarball_that_is_not_fedoras_stops_the_run(self):
        for sources, message in (("wrong", "does not match Fedora's sha512"), ("empty", "has no entry")):
            with self.subTest(sources=sources):
                self.config["sources"] = sources
                result = self.upgrade()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
                self.assertEqual(self.status(), "")
                self.assertEqual(self.log("gates.log"), [])

    def test_a_name_fedora_no_longer_ships_stops_the_run(self):
        self.config["abi_missing"] = ["libplasma"]
        result = self.upgrade()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("libplasma", result.stderr)
        self.assertEqual(self.status(), "")

    def test_dry_run_restores_the_lock(self):
        result = self.upgrade("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"ichor: upgrade to {NEW} passed (dry run)", result.stdout)
        self.assertEqual(self.status(), "")
        self.assertEqual(self.git("rev-list", "--count", "HEAD").stdout.strip(), "1")
        self.assertEqual(self.log("gates.log"), [
            f"prebuild-gate||testing=|update=unset|{NEW}",
            f"run-gate||testing=unset|update=unset|{NEW}",
            f"run-gate|--vm-full|testing=unset|update=stable|{NEW}",
        ])

    def test_failing_gate_restores_the_lock_and_keeps_its_status(self):
        (self.fakes / "gate-status-run-gate---vm-full").write_text("7")
        result = self.upgrade()
        self.assertEqual(result.returncode, 7)
        self.assertIn("failed at vm-full", result.stderr)
        self.assertEqual(self.status(), "")
        self.assertEqual(self.git("rev-list", "--count", "HEAD").stdout.strip(), "1")

    def test_green_run_commits_the_new_lock(self):
        result = self.upgrade()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.status(), "")
        self.assertEqual(self.git("log", "-1", "--format=%s").stdout.strip(), f"Lock: Plasma {NEW} tested")
        self.assertEqual(self.git("show", "--name-only", "--format=").stdout.split(), [
            "lock/abi.tested", "lock/downloads.tsv", "lock/kwin.tested", "lock/plasma.tested"])
        self.assertEqual(self.lock("kwin.tested").split(), [*tested_kwins(), NEW])
        self.assertEqual(self.lock("plasma.tested").splitlines(), [f"kwin {NEW}", f"plasma-workspace {NEW}"])
        self.assertTrue(all(line.rsplit("-", 2)[0] and line.endswith("-9.9-1.fc45") for line in self.lock("abi.tested").split()))
        rows = {line.split("\t")[0]: line.split("\t") for line in self.lock("downloads.tsv").splitlines()}
        self.assertEqual(rows["plasma-pa-source"][1:3], ["6.8.5", "https://download.kde.org/stable/plasma/6.8.5/plasma-pa-6.8.5.tar.xz"])
        self.assertEqual(rows["ichor-overview-source"][2], "https://download.kde.org/stable/plasma/6.8.5/kwin-6.8.5.tar.xz")
        self.assertEqual(rows["roundcorners-rpm"][1:3], ["0.11.0.14-6.8.5.fc45", ROUNDED_BUILD])
        self.assertEqual(rows["better-blur-dx-rpm"][1:3], ["2.7.0-1.fc45", BLUR_BUILD])
        original = {line.split("\t")[0]: line for line in (REPO / "lock" / "downloads.tsv").read_text().splitlines()}
        for untouched in ("ghostty-rpm", "klassy-source", "darkly-source", "nerd-monaspace"):
            self.assertEqual("\t".join(rows[untouched]), original[untouched])

    def test_testing_reaches_the_container_queries_and_the_gate(self):
        result = self.upgrade("--testing", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        queries = [call for call in self.docker_calls() if "repoquery" in call]
        self.assertEqual(len(queries), 3)
        self.assertTrue(all("--enablerepo=updates-testing" in call for call in queries), queries)
        self.assertEqual(self.log("gates.log"), [
            f"prebuild-gate||testing=testing|update=unset|{NEW}",
            f"run-gate||testing=unset|update=unset|{NEW}",
            f"run-gate|--vm-full|testing=unset|update=testing|{NEW}",
        ])

    def test_prebuild_adds_updates_testing_only_when_asked(self):
        text = (REPO / "tests" / "bench" / "prebuild").read_text()
        self.assertIn('[[ -z ${ICHOR_PREBUILD_TESTING:-} ]] || testing=(--enablerepo=updates-testing)', text)
        self.assertIn('"${testing[@]}" install', text)
        self.assertIn("-e ICHOR_PREBUILD_TESTING", text)


if __name__ == "__main__":
    unittest.main()
