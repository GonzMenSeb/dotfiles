import contextlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from generate.lockbump import (
    bump_abi,
    bumped_copr,
    bumped_source,
    copr_project,
    fedora_sha512,
    kwin_coupled,
    main,
    pins_other_kwin,
    plasma_source_rows,
    read_rows,
)
from tests.unit.helpers import REPO

PA = ("plasma-pa-source", "6.8.4", "https://download.kde.org/stable/plasma/6.8.4/plasma-pa-6.8.4.tar.xz", "a" * 64)
KLASSY = ("klassy-source", "6.7.4", "https://github.com/paulmcauley/klassy/archive/v6.7.4/klassy-6.7.4.tar.gz", "b" * 64)
FONT = ("nerd-monaspace", "v3.5.1", "https://github.com/ryanoasis/nerd-fonts/releases/download/v3.5.1/Monaspace.tar.xz", "c" * 64)
ROUNDED = ("roundcorners-rpm", "0.11.0.13-6.8.4.fc45",
           "https://download.copr.fedorainfracloud.org/results/matinlotfali/KDE-Rounded-Corners/fedora-45-x86_64/11480007-kwin-effect-roundcorners/"
           "kwin-effect-roundcorners-0.11.0.13-6.8.4.fc45.x86_64.rpm", "d" * 64)
ROUNDED_NEW = ("https://download.copr.fedorainfracloud.org/results/matinlotfali/KDE-Rounded-Corners/fedora-45-x86_64/Packages/k/"
               "kwin-effect-roundcorners-0.11.0.14-6.8.5.fc45.x86_64.rpm")
GHOSTTY_REQUIRES = ["libc.so.6()(64bit)", "gtk4", "libkwindowsystem.so.6()(64bit)", "kwin-wayland-extras"]
ROUNDCORNERS_REQUIRES = ["kwin(x86-64) = 6.8.4", "libkwin.so.6()(64bit)"]
BETTER_BLUR_REQUIRES = ["libkwin.so.6()(64bit)", "kf6-kconfig"]


class Abi(unittest.TestCase):
    def test_each_line_takes_the_newest_evr_of_its_name(self):
        lines = ["kwin-6.8.4-2.fc45", "qt6-qtbase-6.12.1-1.fc45", "kf6-krunner-devel-6.33.0-1.fc45"]
        newest = {"kwin": "6.8.5-1.fc45", "qt6-qtbase": "6.12.1-1.fc45", "kf6-krunner-devel": "6.34.0-1.fc45", "other": "1-1"}
        self.assertEqual(bump_abi(lines, newest), ["kwin-6.8.5-1.fc45", "qt6-qtbase-6.12.1-1.fc45", "kf6-krunner-devel-6.34.0-1.fc45"])

    def test_a_missing_name_raises_it(self):
        with self.assertRaises(LookupError) as raised:
            bump_abi(["kwin-6.8.4-2.fc45", "libplasma-6.8.4-2.fc45"], {"kwin": "6.8.5-1.fc45"})
        self.assertEqual(raised.exception.args, ("libplasma",))

    def test_the_real_lock_names_all_split_cleanly(self):
        lines = (REPO / "lock" / "abi.tested").read_text().split()
        newest = {line.rsplit("-", 2)[0]: "9-1.fc45" for line in lines}
        self.assertEqual(len(bump_abi(lines, newest)), len(lines))


class SourceRows(unittest.TestCase):
    def test_only_plasma_rows_at_the_old_version_are_listed(self):
        elsewhere = ("old-source", "6.8.3", "https://download.kde.org/stable/plasma/6.8.3/old-6.8.3.tar.xz", "e" * 64)
        self.assertEqual(plasma_source_rows([PA, KLASSY, FONT, elsewhere], "6.8.4"), [PA])

    def test_kde_row_moves_version_url_and_sha(self):
        self.assertEqual(
            bumped_source(PA, "6.8.5", "f" * 64),
            ("plasma-pa-source", "6.8.5", "https://download.kde.org/stable/plasma/6.8.5/plasma-pa-6.8.5.tar.xz", "f" * 64))

    def test_a_tarball_named_after_another_package_keeps_its_name(self):
        row = ("ichor-overview-source", "6.8.4", "https://download.kde.org/stable/plasma/6.8.4/kwin-6.8.4.tar.xz", "a" * 64)
        self.assertEqual(bumped_source(row, "6.8.5", "b" * 64)[2], "https://download.kde.org/stable/plasma/6.8.5/kwin-6.8.5.tar.xz")

    def test_non_plasma_rows_untouched(self):
        rows = read_rows(REPO / "lock" / "downloads.tsv")
        selected = {row[0] for row in plasma_source_rows(rows, "6.8.4")}
        for name in ("klassy-source", "darkly-source", "bibata-modern-classic", "monaspace-static", "nerd-monaspace", "ghostty-rpm"):
            self.assertNotIn(name, selected)
        self.assertIn("plasma-pa-source", selected)


class FedoraSources(unittest.TestCase):
    TEXT = "SHA512 (plasma-workspace-6.8.4.tar.xz) = 0a1b2c\nSHA512 (other.tar.xz) = ffee\nb4d0 *not-a-line\n"

    def test_finds_the_entry_for_a_file(self):
        self.assertEqual(fedora_sha512(self.TEXT, "plasma-workspace-6.8.4.tar.xz"), "0a1b2c")

    def test_a_file_without_an_entry_is_none(self):
        self.assertIsNone(fedora_sha512(self.TEXT, "plasma-workspace-6.8.5.tar.xz"))


class Copr(unittest.TestCase):
    def test_project_from_a_results_url(self):
        self.assertEqual(copr_project(ROUNDED[2]), ("matinlotfali", "KDE-Rounded-Corners"))
        self.assertIsNone(copr_project(PA[2]))

    def test_the_row_takes_the_rpm_files_version_and_release(self):
        row = bumped_copr(ROUNDED, ROUNDED_NEW, "9" * 64)
        self.assertEqual(row, ("roundcorners-rpm", "0.11.0.14-6.8.5.fc45", ROUNDED_NEW, "9" * 64))

    def test_a_git_snapshot_release_stays_whole(self):
        location = "https://x/Packages/k/kwin-effects-better-blur-dx-2.6.0-1.20261209_133349git811bce8.fc45.x86_64.rpm"
        self.assertEqual(bumped_copr(ROUNDED, location, "1" * 64)[1], "2.6.0-1.20261209_133349git811bce8.fc45")

    def test_coupling_is_a_kwin_requirement(self):
        self.assertTrue(kwin_coupled(ROUNDCORNERS_REQUIRES))
        self.assertTrue(kwin_coupled(["kwin = 6.8.4"]))
        self.assertTrue(kwin_coupled(BETTER_BLUR_REQUIRES))

    def test_ghostty_like_rpm_without_kwin_is_left(self):
        self.assertFalse(kwin_coupled(GHOSTTY_REQUIRES))

    def test_roundcorners_like_rpm_for_old_kwin_stops(self):
        self.assertTrue(pins_other_kwin(ROUNDCORNERS_REQUIRES, "6.8.5-1.fc45"))

    def test_roundcorners_like_rpm_for_the_new_kwin_goes_on(self):
        self.assertFalse(pins_other_kwin(["kwin(x86-64) = 6.8.5", "libkwin.so.6()(64bit)"], "6.8.5-1.fc45"))
        self.assertFalse(pins_other_kwin(["kwin = 6.8.5-1.fc45"], "6.8.5-1.fc45"))
        self.assertTrue(pins_other_kwin(["kwin = 6.8.5-1.fc45"], "6.8.5-2.fc45"))

    def test_better_blur_like_rpm_without_pin_is_coupled_and_bumped(self):
        self.assertTrue(kwin_coupled(BETTER_BLUR_REQUIRES))
        self.assertFalse(pins_other_kwin(BETTER_BLUR_REQUIRES, "6.8.5-1.fc45"))


class Cli(unittest.TestCase):
    def setUp(self):
        self.lock = Path(tempfile.mkdtemp(prefix="ichor-lockbump-"))
        self.addCleanup(shutil.rmtree, self.lock)
        for name in ("abi.tested", "downloads.tsv"):
            shutil.copy(REPO / "lock" / name, self.lock / name)

    def run_cli(self, *args, stdin=""):
        out = io.StringIO()
        saved = sys.stdin
        sys.stdin = io.StringIO(stdin)
        try:
            with contextlib.redirect_stdout(out):
                status = main(["--lock", str(self.lock), *args])
        finally:
            sys.stdin = saved
        return status, out.getvalue()

    def test_abi_rewrites_the_lock_file_and_keeps_its_shape(self):
        status, names = self.run_cli("abi-names")
        self.assertEqual(status, 0)
        newest = "".join(f"{name} 9.9.9-1.fc45\n" for name in names.split())
        self.assertEqual(self.run_cli("abi", stdin=newest)[0], 0)
        lines = (self.lock / "abi.tested").read_text().splitlines()
        self.assertEqual(len(lines), len(names.split()))
        self.assertTrue(all(line.endswith("-9.9.9-1.fc45") for line in lines))

    def test_source_rows_are_rewritten_in_place_and_others_kept(self):
        before = read_rows(self.lock / "downloads.tsv")
        urls = dict(line.split("\t") for line in self.run_cli("source-urls", "6.8.4", "6.8.5")[1].splitlines())
        self.assertEqual(urls["plasma-pa-source"], "https://download.kde.org/stable/plasma/6.8.5/plasma-pa-6.8.5.tar.xz")
        self.run_cli("set-source", "plasma-pa-source", "6.8.5", "1" * 64)
        after = read_rows(self.lock / "downloads.tsv")
        self.assertEqual(len(after), len(before))
        changed = [new for old, new in zip(before, after) if old != new]
        self.assertEqual(changed, [("plasma-pa-source", "6.8.5", urls["plasma-pa-source"], "1" * 64)])

    def test_copr_rows_list_project_and_package(self):
        rows = {line.split("\t")[0]: line.split("\t") for line in self.run_cli("copr-rows")[1].splitlines()}
        self.assertEqual(set(rows), {"better-blur-dx-rpm", "roundcorners-rpm", "ghostty-rpm"})
        self.assertEqual(rows["roundcorners-rpm"][1:3], ["matinlotfali/KDE-Rounded-Corners", "kwin-effect-roundcorners"])
        self.assertEqual(rows["better-blur-dx-rpm"][2], "kwin-effects-better-blur-dx")
        self.assertEqual(rows["ghostty-rpm"][2], "ghostty")

    def test_exit_status_tells_coupling_and_pins(self):
        self.assertEqual(self.run_cli("coupled", stdin="kwin(x86-64) = 6.8.4\n")[0], 0)
        self.assertEqual(self.run_cli("coupled", stdin="gtk4\n")[0], 1)
        self.assertEqual(self.run_cli("pins-other", "6.8.5-1.fc45", stdin="kwin(x86-64) = 6.8.4\n")[0], 0)
        self.assertEqual(self.run_cli("pins-other", "6.8.5-1.fc45", stdin="libkwin.so.6()(64bit)\n")[0], 1)

    def test_sha512_prints_the_digest_or_fails(self):
        self.assertEqual(self.run_cli("sha512", "a.tar.xz", stdin="SHA512 (a.tar.xz) = 00ff\n"), (0, "00ff\n"))
        self.assertEqual(self.run_cli("sha512", "b.tar.xz", stdin="SHA512 (a.tar.xz) = 00ff\n")[0], 1)


if __name__ == "__main__":
    unittest.main()
