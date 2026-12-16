import re
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from tests.unit.helpers import REPO
from tests.vm.spotify_probe import FIXTURE, FORCED, PIXELS, pixel, stylesheet_order, styles

CASCADE = REPO / "tests" / "vm" / "test_spotify_cascade.py"


def png(width, height, color, rows):
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    header = struct.pack(">IIBBBBB", width, height, 8, color, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


class StylesheetOrder(unittest.TestCase):
    names = ["xpui-routes-search.css", "user.css", "colors.css", "xpui-snapshot.css", "dwp-panel-section.css",
             "pip-mini-player-snapshot.css", "xpui-pip-mini-player.css", "xpui-modules.js", "2115.css"]

    def test_the_snapshot_leads_and_the_theme_files_close_in_link_order(self):
        self.assertEqual(stylesheet_order(self.names),
                         ["xpui-snapshot.css", "2115.css", "dwp-panel-section.css", "xpui-routes-search.css", "colors.css", "user.css"])

    def test_the_pip_window_and_scripts_are_left_out(self):
        order = stylesheet_order(self.names)
        self.assertFalse([name for name in order if "pip-mini-player" in name or name.endswith(".js")])

    def test_a_missing_theme_file_is_not_invented(self):
        self.assertEqual(stylesheet_order(["xpui-snapshot.css", "user.css"]), ["xpui-snapshot.css", "user.css"])

    def test_styles_concatenates_in_that_order(self):
        with tempfile.TemporaryDirectory(prefix="ichor-test-") as directory:
            for name in ("user.css", "colors.css", "a.css", "xpui-snapshot.css"):
                (Path(directory) / name).write_text(f"/*{name}*/")
            self.assertEqual(styles(directory).split("\n"), ["/*xpui-snapshot.css*/", "/*a.css*/", "/*colors.css*/", "/*user.css*/"])


class Pixel(unittest.TestCase):
    def test_rgb_and_rgba_single_pixels(self):
        self.assertEqual(pixel(png(1, 1, 2, b"\x00\xa3\x12\x1f")), (163, 18, 31))
        self.assertEqual(pixel(png(1, 1, 6, b"\x00\x25\x21\x26\xff")), (37, 33, 38))

    def test_filter_bytes_do_not_change_a_lone_pixel(self):
        for filter_type in range(5):
            with self.subTest(filter=filter_type):
                self.assertEqual(pixel(png(1, 1, 6, bytes([filter_type, 18, 16, 20, 255]))), (18, 16, 20))

    def test_other_pictures_are_refused(self):
        for bad in (png(2, 1, 2, b"\x00" + bytes(6)), png(1, 1, 0, b"\x00\x10")):
            with self.subTest(bad=len(bad)), self.assertRaises(ValueError):
                pixel(bad)


class FixtureAndTestAgree(unittest.TestCase):
    fixture = FIXTURE.read_text()
    probes = set(re.findall(r'data-probe="([\w-]+)"', fixture))

    def test_the_fixture_takes_the_styles_once_and_wears_the_dark_theme(self):
        self.assertEqual(self.fixture.count("{{STYLES}}"), 1)
        self.assertRegex(self.fixture, r'<html[^>]*class="[^"]*encore-dark-theme')

    def test_forced_states_and_screenshots_name_fixture_probes(self):
        self.assertLessEqual(set(FORCED), self.probes)
        self.assertLessEqual({spec[0] for spec in PIXELS.values()}, self.probes)
        self.assertEqual(len(re.findall(r'data-probe="', self.fixture)), len(self.probes))

    def test_every_probe_the_vm_test_reads_exists_and_forced_states_are_probed(self):
        used = set(re.findall(r'(?:measured|assertColour)\("([\w-]+(?::[\w-]+)?)"', CASCADE.read_text()))
        used |= set(re.findall(r'self\.report\["([\w-]+:[\w-]+)"\]', CASCADE.read_text()))
        self.assertTrue(used)
        for name in used:
            probe, _, state = name.partition(":")
            with self.subTest(probe=name):
                self.assertIn(probe, self.probes)
                if state:
                    self.assertIn(state, FORCED.get(probe, ()))

    def test_hooks_the_fixture_wears_are_the_ones_the_stylesheet_targets(self):
        from generate.spicetify import CLIENT_CLASSES_1_2_95
        for name in ("selected", "active", "card", "nowPlaying", "chipSelected"):
            with self.subTest(hook=name):
                self.assertIn(CLIENT_CLASSES_1_2_95[name], self.fixture)
        self.assertIn("data-npv-root", self.fixture)
        self.assertRegex(self.fixture, r'class="[^"]*legacy-chip__inner--selected[^"]*encore-inverted-set')


if __name__ == "__main__":
    unittest.main()
