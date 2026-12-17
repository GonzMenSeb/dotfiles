import re
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path, PurePosixPath

from generate.chart import load_surface
from tests.unit.helpers import REPO
from tests.unit.test_plasmoids import pinned

PACKAGE = REPO / "packages/htop"
SPEC = (PACKAGE / "htop.spec").read_text()
PATCH = (PACKAGE / "ichor-cpu-caption.patch").read_text()
HTOP = load_surface("htop")


def lock_row(name):
    return next(line.split("\t") for line in (REPO / "lock/downloads.tsv").read_text().splitlines() if line.startswith(name + "\t"))


class HtopPackage(unittest.TestCase):
    def test_release_carries_the_ichor_key(self):
        release = re.search(r"^Release:\s*(.*)$", SPEC, re.M).group(1)
        self.assertEqual(release, "1.ichor1%{?ichor_key:.%{ichor_key}}%{?dist}")

    def test_source_matches_the_lock(self):
        _, version, url, sha = lock_row("htop-source")
        source = re.search(r"^Source0:\s*(\S+)", SPEC, re.M).group(1)
        self.assertEqual(re.search(r"^Version:\s*(\S+)", SPEC, re.M).group(1), version)
        self.assertEqual(source.replace("%{name}", "htop").replace("%{version}", version), url)
        self.assertRegex(sha, r"^[0-9a-f]{64}$")

    def test_the_version_floor_is_met_by_the_pinned_source(self):
        floor = [int(part) for part in HTOP["htop.files.htop.min_version"].split(".")]
        self.assertGreaterEqual([int(part) for part in lock_row("htop-source")[1].split(".")], floor)

    def test_the_only_patch_is_declared_and_applied(self):
        declared = re.findall(r"^Patch(\d+):\s*(\S+)", SPEC, re.M)
        self.assertEqual(declared, [("0", "ichor-cpu-caption.patch")])
        self.assertEqual(PurePosixPath(declared[0][1]).name, declared[0][1])
        self.assertEqual(sorted(path.name for path in PACKAGE.glob("*.patch")), [declared[0][1]])
        self.assertRegex(SPEC.split("%prep")[1].split("%build")[0], r"%autosetup\b.*-p1")

    def test_the_patch_drops_the_hardcoded_caption_and_nothing_else(self):
        lines = PATCH.splitlines()
        self.assertEqual(re.findall(r"^\+\+\+ b/(\S+)", PATCH, re.M), ["CPUMeter.c"])
        self.assertEqual([line for line in lines if line.startswith("-") and not line.startswith("---")],
                         ["-   if (cpu == 0) {", '-      Meter_setCaption(this, "Avg");', "-   } else if (host->activeCPUs > 1) {"])
        self.assertEqual([line for line in lines if line.startswith("+") and not line.startswith("+++")],
                         ["+   if (cpu != 0 && host->activeCPUs > 1) {"])

    def test_the_chart_captions_the_graph_with_the_class_caption(self):
        self.assertEqual(HTOP["htop.screen.graph.caption"], "CPU")

    def test_the_packages_step_builds_it(self):
        loop = re.search(r"for name in ([\w -]+); do\n\s+build_package", (REPO / "steps/system/20-packages.sh").read_text())
        self.assertIn("htop", loop.group(1).split())


@unittest.skipUnless(pinned("htop-source"), "the pinned htop source is not in ichor_cache")
class PatchedSource(unittest.TestCase):
    def test_the_patched_meter_keeps_the_class_caption_the_chart_shows(self):
        work = Path(tempfile.mkdtemp(prefix="ichor-htop-"))
        self.addCleanup(subprocess.run, ["find", str(work), "-delete"])
        with tarfile.open(pinned("htop-source")) as archive:
            member = next(name for name in archive.getnames() if name.endswith("/CPUMeter.c"))
            (work / "CPUMeter.c").write_bytes(archive.extractfile(member).read())
        subprocess.run(["patch", "-p1", "--batch", "-s", "-i", str(PACKAGE / "ichor-cpu-caption.patch")], cwd=work, check=True)
        text = (work / "CPUMeter.c").read_text()
        self.assertNotIn('"Avg"', text)
        self.assertIn(f'.caption = "{HTOP["htop.screen.graph.caption"]}",', text.split("CPUMeter_class = {")[1].split("};")[0])


if __name__ == "__main__":
    unittest.main()
