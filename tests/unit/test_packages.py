import hashlib
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

from generate import bar
from generate.versionlock import merge
from tests.unit.helpers import REPO

FAKES = {
    "rpm": """#!/bin/sh
case $1 in
  -qp) for f; do case $f in *.rpm) case $3 in *EVR*) basename "$f" .rpm ;; *) basename "$f" .rpm | sed 's/-[0-9].*//' ;; esac ;; esac; done ;;
  -qa) cat "$FAKES/qa" ;;
  -q) if [ "$2" = --qf ] && [ "$3" = '%{EVR}' ]; then
        cat "$FAKES/evr-$4"
      elif [ "$2" = --qf ] && [ "$4" = kwin ] && [ "$#" = 4 ]; then
        echo 6.8.4
      elif [ "$2" = --qf ]; then
        shift 3
        status=0
        for p; do
          case $p in *-devel) [ -e "$FAKES/evr-$p" ] || { echo "package $p is not installed"; status=1; continue; } ;; esac
          echo "$p-$(cat "$FAKES/evr-$p" 2>/dev/null || echo 1.0-1)"
        done
        exit $status
      else
        grep -qx "$2" "$FAKES/installed" 2>/dev/null
      fi ;;
esac
""",
    "createrepo_c": """#!/bin/sh
echo "$*" >> "$FAKES/log-createrepo_c"
mkdir -p "$3/repodata"
""",
    "rpmbuild": """#!/bin/sh
echo "$*" >> "$FAKES/log-rpmbuild"
[ -e "$FAKES/fail-rpmbuild" ] && exit 1
while [ $# -gt 0 ]; do
  case $1 in --define) case $2 in _topdir*) topdir=${2#_topdir } ;; esac; shift 2 ;; *) shift ;; esac
done
mkdir -p "$topdir/RPMS/x86_64"
ls "$topdir/SOURCES" > "$FAKES/sources"
(cd "$topdir/SOURCES" && find . -type f | sort) >> "$FAKES/source-tree"
: > "$topdir/RPMS/x86_64/demo-1-1.x86_64.rpm"
: > "$topdir/RPMS/x86_64/demo-debuginfo-1-1.x86_64.rpm"
: > "$topdir/RPMS/x86_64/demo-debugsource-1-1.x86_64.rpm"
""",
    "dnf5": """#!/bin/sh
echo "$*" >> "$FAKES/log-dnf5"
[ "$1" = builddep ] && [ -e "$FAKES/builddep-moves-qt" ] && echo 6.12.2-1.fc45 > "$FAKES/evr-qt6-qtbase"
[ "$1" = builddep ] && [ -e "$FAKES/builddep-installs-devel" ] && echo 6.8.4-2.fc45 | tee "$FAKES/evr-libplasma-devel" > "$FAKES/evr-plasma-workspace-devel"
exit 0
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
        (self.fakes / "python3").symlink_to(sys.executable)
        self.repo = self.root / "repo"
        self.package = self.repo / "packages" / "demo"
        self.package.mkdir(parents=True)
        (self.repo / "generate").symlink_to(REPO / "generate")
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
                  f'source "{REPO}/lib/lock.sh"; set -e; '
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

    def test_every_package_spec_carries_the_cache_key_in_its_release(self):
        for spec in sorted((REPO / "packages").glob("*/*.spec")):
            release = next(line for line in spec.read_text().splitlines() if line.startswith("Release:"))
            self.assertIn("%{?ichor_key:.%{ichor_key}}", release, spec.name)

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

    def test_missing_pinned_rpm_stops_with_the_upgrade_hint(self):
        gone = self.bench.root / "gone" / "addon-1-1.fc45.x86_64.rpm"
        self.bench.lock.write_text(f"addon-rpm\t1-1.fc45\t{gone.as_uri()}\t{'0' * 64}\n")
        r = self.bench.run("fetch_pinned addon-rpm")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("./upgrade", r.stderr)

    def test_the_cache_key_reaches_the_release(self):
        r = self.bench.build()
        key = self.built_dir(r).name.removeprefix("demo-")
        self.assertIn(f"ichor_key {key}", self.bench.log("rpmbuild")[0])

    def test_a_build_after_builddep_moved_qt_is_filed_under_the_new_key(self):
        (self.bench.fakes / "builddep-moves-qt").touch()
        first = self.bench.build()
        (self.bench.fakes / "builddep-moves-qt").unlink()
        second = self.bench.build()
        self.assertEqual(self.built_dir(first), self.built_dir(second))
        self.assertEqual(len(self.bench.log("rpmbuild")), 1)

    def listed_abi(self, text="libplasma plasma-workspace-libs\n"):
        (self.bench.package / "abi.rpms").write_text(text)

    def test_package_key_includes_listed_abi_rpms(self):
        self.listed_abi()
        before = self.bench.key()
        (self.bench.fakes / "evr-libplasma").write_text("6.8.5-1.fc45")
        self.assertNotEqual(self.bench.key(), before)
        (self.bench.fakes / "evr-libplasma").unlink()
        (self.bench.fakes / "evr-plasma-workspace-libs").write_text("6.8.5-1.fc45")
        self.assertNotEqual(self.bench.key(), before)

    def test_package_key_unchanged_for_packages_without_abi_list(self):
        before = self.bench.key()
        (self.bench.fakes / "evr-libplasma").write_text("6.8.5-1.fc45")
        self.assertEqual(self.bench.key(), before)
        for name in ("klassy", "darkly"):
            self.assertFalse((REPO / "packages" / name / "abi.rpms").exists())

    def test_package_key_is_the_same_before_and_after_builddep(self):
        self.listed_abi()
        (self.bench.fakes / "builddep-installs-devel").touch()
        first = self.bench.build()
        second = self.bench.build()
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(self.built_dir(first), self.built_dir(second))
        self.assertEqual(len(self.bench.log("rpmbuild")), 1)
        self.assertIn("(cached)", second.stdout)

    def test_the_bell_lists_only_runtime_libraries_as_abi(self):
        listed = (REPO / "packages/ichor-notifications/abi.rpms").read_text().split()
        self.assertEqual(listed, ["libplasma", "plasma-workspace-libs"])
        tested = (REPO / "lock/abi.tested").read_text().split()
        for name in listed:
            self.assertTrue(any(row.startswith(name + "-") for row in tested), name)

    def test_non_spec_files_reach_sources(self):
        (self.bench.package / "extra.qml").write_text("Item {}\n")
        (self.bench.package / "abi.rpms").write_text("libplasma\n")
        self.assertEqual(self.bench.build().returncode, 0)
        shipped = (self.bench.fakes / "sources").read_text().split()
        self.assertEqual(sorted(shipped), ["abi.rpms", "demo-1.tar.gz", "extra.qml", "ichor.patch"])

    def test_files_directory_is_staged_into_sources(self):
        (self.bench.package / "files/qml").mkdir(parents=True)
        (self.bench.package / "files/qml/a.qml").write_text("Item {}\n")
        self.assertEqual(self.bench.build().returncode, 0)
        tree = (self.bench.fakes / "source-tree").read_text().split()
        self.assertIn("./files/qml/a.qml", tree)
        self.assertIn("./ichor.patch", tree)

    def test_key_changes_when_a_staged_file_changes(self):
        (self.bench.package / "files").mkdir()
        (self.bench.package / "files/a.qml").write_text("Item {}\n")
        before = self.bench.key()
        (self.bench.package / "files/a.qml").write_text("Rectangle {}\n")
        self.assertNotEqual(self.bench.key(), before)

    def test_build_keeps_nested_package_files_in_sources(self):
        (self.bench.package / "overlay" / "a").mkdir(parents=True)
        (self.bench.package / "overlay" / "a" / "b.txt").write_text("nested\n")
        self.assertEqual(self.bench.build().returncode, 0)
        shipped = (self.bench.fakes / "source-tree").read_text().split()
        self.assertIn("./overlay/a/b.txt", shipped)
        self.assertNotIn("./demo.spec", shipped)

    def test_packaged_qml_matches_the_generated_constants(self):
        package = REPO / "packages/ichor-notifications"
        self.assertEqual((package / "ichor.js").read_text(), bar.qml_constants())
        for name in ("IchorGlyph.qml", "main.xml"):
            self.assertEqual((package / name).read_bytes(), (REPO / "plasmoids/common" / name).read_bytes())

    def test_build_jobs_are_capped(self):
        self.bench.build(ICHOR_BUILD_JOBS="2")
        self.assertIn("_smp_ncpus_max 2", self.bench.log("rpmbuild")[0])


class LocalRepo(unittest.TestCase):
    def setUp(self):
        self.bench = Bench()
        self.repo_dir = self.bench.root / "var-lib-ichor-repo"
        self.repo_file = self.bench.root / "ichor-local.repo"
        self.env = {"ICHOR_LOCAL_REPO": str(self.repo_dir), "ICHOR_LOCAL_REPO_FILE": str(self.repo_file),
                    "ICHOR_VERSIONLOCK": str(self.bench.root / "versionlock.toml")}
        self.rpms = []
        for nevra in ("klassy-6.7.4-1.ichor1.fc45.x86_64", "darkly-0.5.49-1.ichor1.fc45.x86_64"):
            rpm = self.bench.root / f"{nevra}.rpm"
            rpm.write_text(nevra)
            self.rpms.append(rpm)

    def publish(self, rpms):
        return self.bench.run("publish_local_repo " + " ".join(map(str, rpms)), **self.env)

    def test_publish_copies_once_and_runs_createrepo_once(self):
        first = self.publish(self.rpms)
        second = self.publish(self.rpms)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(sorted(p.name for p in self.repo_dir.glob("*.rpm")), sorted(p.name for p in self.rpms))
        self.assertEqual(len(self.bench.log("createrepo_c")), 1)
        self.assertIn("baseurl=file://" + str(self.repo_dir), self.repo_file.read_text())
        self.assertIn("skip_if_unavailable=1", self.repo_file.read_text())
        self.assertNotIn("changed", second.stdout)

    def test_publish_heals_after_an_interrupted_run(self):
        self.publish(self.rpms)
        (self.repo_dir / "extra.rpm").write_text("copied before an interruption")
        (self.repo_dir / ".published").unlink()
        self.publish(self.rpms)
        self.assertEqual(len(self.bench.log("createrepo_c")), 2)
        self.assertFalse((self.repo_dir / "extra.rpm").exists())

    def test_publish_drops_packages_no_longer_pinned(self):
        self.publish(self.rpms)
        self.publish(self.rpms[:1])
        self.assertEqual([p.name for p in self.repo_dir.glob("*.rpm")], [self.rpms[0].name])
        self.assertEqual(len(self.bench.log("createrepo_c")), 2)

    def test_install_local_rpms_skips_installed_nevras(self):
        (self.bench.fakes / "installed").write_text("klassy-6.7.4-1.ichor1.fc45.x86_64\n")
        r = self.bench.run("install_local_rpms " + " ".join(map(str, self.rpms)), **self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        installs = [line for line in self.bench.log("dnf5") if line.startswith("install")]
        self.assertEqual(len(installs), 1)
        self.assertIn("darkly-0.5.49-1.ichor1.fc45.x86_64", installs[0])
        self.assertNotIn("klassy", installs[0])

    def test_install_releases_the_ichor_lock_of_what_it_replaces(self):
        lock = self.bench.root / "versionlock.toml"
        lock.write_text(merge("", [("darkly", "0.5.48-1.ichor1.fc45"), ("kwin", "6.8.4-2.fc45")]))
        (self.bench.fakes / "installed").write_text("klassy-6.7.4-1.ichor1.fc45.x86_64\n")
        r = self.bench.run("install_local_rpms " + " ".join(map(str, self.rpms)), **self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([e["name"] for e in tomllib.loads(lock.read_text())["packages"]], ["kwin"])

    def test_a_failed_merge_keeps_the_existing_lock(self):
        lock = self.bench.root / "versionlock.toml"
        lock.write_text("not = [valid toml\n")
        r = self.bench.run("release_versionlock darkly", **self.env)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(lock.read_text(), "not = [valid toml\n")

    def test_a_failed_release_stops_the_install(self):
        (self.bench.root / "versionlock.toml").write_text("not = [valid toml\n")
        r = self.bench.run(f"install_local_rpms {self.rpms[1]}", **self.env)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.bench.log("dnf5"), [])

    def test_hold_keeps_existing_pins_and_adds_the_plasma_release(self):
        lock = self.bench.root / "versionlock.toml"
        lock.write_text(merge("", [("klassy", "6.7.4-1.ichor1.fc45"), ("kwin", "6.8.4-2.fc45")]))
        (self.bench.fakes / "qa").write_text("6.8.4 kwin 6.8.4-2.fc45\n6.8.4 plasma-workspace 6.8.4-2.fc45\n6.33.0 kf6-kconfig 6.33.0-1.fc45\n")
        first = self.bench.run("hold_plasma_release", **self.env)
        self.assertEqual(first.returncode, 0, first.stderr)
        pins = {e["name"]: e["conditions"][0]["value"] for e in tomllib.loads(lock.read_text())["packages"]}
        self.assertEqual(pins, {"klassy": "6.7.4-1.ichor1.fc45", "kwin": "6.8.4-2.fc45", "plasma-workspace": "6.8.4-2.fc45"})
        second = self.bench.run("hold_plasma_release", **self.env)
        self.assertIn("ok       Plasma release held", second.stdout)

    def test_nothing_to_install_runs_no_dnf(self):
        (self.bench.fakes / "installed").write_text("".join(p.stem + "\n" for p in self.rpms))
        r = self.bench.run("install_local_rpms " + " ".join(map(str, self.rpms)), **self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.bench.log("dnf5"), [])


class SddmInstall(unittest.TestCase):
    def test_sddm_packages_install_after_the_hold_and_before_the_lock(self):
        bench = Bench()
        (bench.fakes / "evr-plasma-workspace").write_text("6.8.4-2.fc45")
        (bench.fakes / "dnf").write_text('#!/bin/sh\necho "dnf $*" >> "$FAKES/order"\n')
        (bench.fakes / "dnf").chmod(0o755)
        stubs = "; ".join(f'{name}() {{ echo {name} >> "$FAKES/order"; }}' for name in (
            "follow_tested_release", "hold_plasma_release", "build_package", "fetch_pinned", "publish_local_repo", "install_local_rpms", "apply_versionlock"))
        result = bench.run(f'source "{REPO}/steps/system/20-packages.sh"; {stubs}; step_main', ICHOR_REPO=str(REPO))
        self.assertEqual(result.returncode, 0, result.stderr)
        order = (bench.fakes / "order").read_text().splitlines()
        sddm = "dnf install -y -q sddm kde-settings-sddm sddm-wayland-plasma-6.8.4-2.fc45"
        self.assertIn(sddm, order)
        self.assertLess(order.index("hold_plasma_release"), order.index(sddm))
        self.assertLess(order.index(sddm), order.index("apply_versionlock"))


GNUPLOT_RPMS = ("gnuplot", "gnuplot-wx", "gnuplot-minimal", "gnuplot-common", "gnuplot-latex", "gnuplot-debuginfo", "gnuplot-debugsource")


class RpmsToInstall(unittest.TestCase):
    def setUp(self):
        self.bench = Bench()
        self.dir = self.bench.root / "gnuplot"
        self.dir.mkdir()
        for name in GNUPLOT_RPMS:
            (self.dir / f"{name}-6.0.4-3.ichor1.fc45.x86_64.rpm").touch()

    def wanted(self, *installed):
        (self.bench.fakes / "installed").write_text("".join(f"{name}\n" for name in installed))
        r = self.bench.run(f"rpms_to_install {self.dir} gnuplot-minimal gnuplot-common")
        self.assertEqual(r.returncode, 0, r.stderr)
        return [Path(line).name.split("-6.0.4")[0] for line in r.stdout.splitlines()]

    def test_rpms_to_install_takes_named_and_installed_siblings(self):
        self.assertEqual(sorted(self.wanted("gnuplot-wx")), ["gnuplot-common", "gnuplot-minimal", "gnuplot-wx"])

    def test_rpms_to_install_takes_only_the_named_on_a_clean_machine(self):
        self.assertEqual(sorted(self.wanted()), ["gnuplot-common", "gnuplot-minimal"])

    def test_rpms_to_install_never_takes_debug_rpms(self):
        self.assertEqual(sorted(self.wanted("gnuplot-debuginfo", "gnuplot-debugsource", "gnuplot", "gnuplot-latex")),
                         ["gnuplot", "gnuplot-common", "gnuplot-latex", "gnuplot-minimal"])

    def test_rpms_to_install_in_an_empty_directory_prints_nothing(self):
        empty = self.bench.root / "empty"
        empty.mkdir()
        r = self.bench.run(f"rpms_to_install {empty} gnuplot-minimal")
        self.assertEqual((r.returncode, r.stdout), (0, ""))


class PackagesStep(unittest.TestCase):
    def run_step(self, installed=()):
        bench = Bench()
        work = bench.root / "built"
        for name in ("klassy", "darkly", "ichor-notifications"):
            (work / name).mkdir(parents=True)
            (work / name / f"{name}.rpm").touch()
        (work / "gnuplot").mkdir()
        for name in GNUPLOT_RPMS:
            (work / "gnuplot" / f"{name}-6.0.4-3.ichor1.fc45.x86_64.rpm").touch()
        (bench.fakes / "installed").write_text("".join(f"{name}\n" for name in installed))
        script = f'''source "{REPO}/lib/common.sh"; source "{REPO}/steps/system/20-packages.sh"
        ensure_rpms() {{ echo "ensure $*"; }}
        follow_tested_release() {{ :; }}
        hold_plasma_release() {{ :; }}
        build_package() {{ BUILT_DIR={work}/$1; }}
        fetch_pinned() {{ echo "{work}/$1.rpm"; }}
        publish_local_repo() {{ echo "publish $*"; }}
        install_local_rpms() {{ echo "install $*"; }}
        apply_versionlock() {{ echo "lock $*"; }}
        step_main'''
        env = {**os.environ, "PATH": f"{bench.fakes}:{os.environ['PATH']}", "FAKES": str(bench.fakes), "ICHOR_REPO": str(REPO)}
        result = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        return work, {line.split()[0]: line for line in result.stdout.splitlines()}

    def test_packages_step_publishes_ghostty_without_locking_it(self):
        work, lines = self.run_step()
        ghostty = f"{work}/ghostty-rpm.rpm"
        self.assertIn(ghostty, lines["publish"])
        self.assertIn(ghostty, lines["install"])
        self.assertNotIn(ghostty, lines["lock"])
        self.assertIn(f"{work}/roundcorners-rpm.rpm", lines["lock"])

    def test_packages_step_publishes_all_gnuplot_and_installs_the_wanted(self):
        work, lines = self.run_step(installed=["gnuplot-wx"])
        built = work / "gnuplot"
        for name in ("gnuplot", "gnuplot-wx", "gnuplot-minimal", "gnuplot-common", "gnuplot-latex"):
            self.assertIn(f"{built}/{name}-6.0.4", lines["publish"], name)
        for name in ("gnuplot-wx", "gnuplot-minimal", "gnuplot-common"):
            self.assertIn(f"{built}/{name}-6.0.4", lines["install"], name)
            self.assertIn(f"{built}/{name}-6.0.4", lines["lock"], name)
        for name in ("gnuplot", "gnuplot-latex"):
            self.assertNotIn(f"{built}/{name}-6.0.4", lines["install"], name)
            self.assertNotIn(f"{built}/{name}-6.0.4", lines["lock"], name)
        self.assertNotIn("debuginfo", lines["install"])

    def test_packages_step_takes_gtk4_layer_shell_from_fedora(self):
        _, lines = self.run_step()
        self.assertIn("ensure gtk4-layer-shell", lines.values())


if __name__ == "__main__":
    unittest.main()
