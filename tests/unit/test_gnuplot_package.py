import re
import unittest
from pathlib import PurePosixPath

from tests.unit.helpers import REPO

PACKAGE = REPO / "packages/gnuplot"
SPEC = (PACKAGE / "gnuplot.spec").read_text().split("%changelog")[0]


def lock_row(name):
    return next(line.split("\t") for line in (REPO / "lock/downloads.tsv").read_text().splitlines() if line.startswith(name + "\t"))


def build_requires():
    return [item.strip() for line in SPEC.splitlines() if line.startswith("BuildRequires:") for item in line.partition(":")[2].split(",")]


class GnuplotPackage(unittest.TestCase):
    def test_configure_opts_enable_bitmap_terminals(self):
        opts = re.search(r"%global configure_opts (?:.*\\\n)*.*", SPEC).group(0)
        self.assertEqual(opts.count("--with-bitmap-terminals"), 1)
        self.assertEqual(SPEC.count("--with-bitmap-terminals"), 1)

    def test_every_variant_is_configured_with_the_shared_options(self):
        configures = [line for line in SPEC.splitlines() if line.startswith("%configure")]
        self.assertEqual(len(configures), 3)
        self.assertTrue(all("%{configure_opts}" in line for line in configures))

    def test_release_carries_the_ichor_key(self):
        release = re.search(r"^Release:\s*(.*)$", SPEC, re.M).group(1)
        self.assertRegex(release, r"^3\.ichor1%\{\?ichor_key:\.%\{ichor_key\}\}%\{\?dist\}$")

    def test_no_documentation_toolchain(self):
        wanted = build_requires()
        for banned in ("emacs", "tex", "texlive", "texinfo", "texi2dvi", "latex2html"):
            self.assertFalse([item for item in wanted if banned in item], banned)
        self.assertNotIn("%package doc", SPEC)
        self.assertNotIn("%files doc", SPEC)
        self.assertNotIn("docs html", SPEC)
        self.assertNotIn("install-info", SPEC)
        self.assertNotIn("_infodir", SPEC)
        self.assertIn("gcc", wanted)
        self.assertIn("gcc-c++", wanted)

    def test_the_latex_files_need_no_tex_toolchain(self):
        self.assertNotIn("_texmf_vendor", SPEC)
        self.assertIn("%{texdir}/", SPEC.split("%files latex")[1])
        self.assertEqual(SPEC.count("--without-latex"), 1)
        self.assertIn("make -C qt/share/LaTeX install DESTDIR=$RPM_BUILD_ROOT", SPEC.split("%install")[1].split("%post")[0])

    def test_patches_are_present_and_applied(self):
        declared = re.findall(r"^Patch(\d+):\s*(\S+)", SPEC, re.M)
        self.assertEqual(len(declared), 5)
        for number, name in declared:
            self.assertEqual(PurePosixPath(name).name, name, f"Patch{number} names a file, not a URL")
            self.assertTrue((PACKAGE / name).is_file(), name)
            self.assertRegex(SPEC.split("%prep")[1].split("%build")[0], rf"%patch -P{number} ")
        self.assertEqual(sorted(p.name for p in PACKAGE.glob("*.patch")), sorted(name for _, name in declared))

    def test_source_matches_the_lock(self):
        _, version, url, sha = lock_row("gnuplot-source")
        spec_version = ".".join(re.search(rf"^%global {part} (\d+)", SPEC, re.M).group(1) for part in ("major", "minor", "patchlevel"))
        source = re.search(r"^Source0:\s*(\S+)", SPEC, re.M).group(1)
        self.assertEqual(spec_version, version)
        self.assertEqual(source.replace("%{name}", "gnuplot").replace("%{version}", version), url)
        self.assertRegex(sha, r"^[0-9a-f]{64}$")


if __name__ == "__main__":
    unittest.main()
