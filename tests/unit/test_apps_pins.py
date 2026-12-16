import json
import re
import unittest

from generate.chart import js_object, load_surface
from tests.unit.helpers import REPO

APP_DOWNLOADS = ("herdr-app", "herdr-core", "herdr-ichor-source", "spicetify", "spicetify-css-map")


def downloads():
    rows = [line.split("\t") for line in (REPO / "lock" / "downloads.tsv").read_text().splitlines()]
    return {name: (version, url, sha) for name, version, url, sha in rows}


def flatpaks():
    rows = [line.split("\t") for line in (REPO / "lock" / "flatpaks.tsv").read_text().splitlines()]
    return {ref: (branch, version, commit) for ref, branch, version, commit in rows}


class Pins(unittest.TestCase):
    def test_every_app_download_has_https_url_and_64_hex_sha(self):
        for name in APP_DOWNLOADS:
            version, url, sha = downloads()[name]
            self.assertTrue(url.startswith("https://"), name)
            self.assertRegex(sha, r"^[0-9a-f]{64}$", name)

    def test_herdr_app_row_equals_the_charts_requirement(self):
        self.assertEqual(downloads()["herdr-app"][0], load_surface("herdr-install")["herdr-install.requirements.herdr.version"])

    def test_herdr_ichor_row_is_the_chart_commit(self):
        version, url, _ = downloads()["herdr-ichor-source"]
        self.assertTrue(version.startswith(load_surface("herdr")["herdr.plugin.commit"]))
        self.assertRegex(version, r"^[0-9a-f]{40}$")
        self.assertIn(version, url)

    def test_core_is_not_older_than_the_apps_minimum(self):
        version = tuple(int(part) for part in downloads()["herdr-core"][0].split("."))
        self.assertGreaterEqual(version, (0, 1, 11))

    def test_css_map_row_is_pinned_to_a_commit_not_a_branch(self):
        version, url, _ = downloads()["spicetify-css-map"]
        self.assertRegex(version, r"^[0-9a-f]{40}$")
        self.assertIn(version, url)
        self.assertNotIn("/main/", url)

    def test_flatpak_pin_has_a_64_hex_commit_and_the_researched_version(self):
        branch, version, commit = flatpaks()[load_surface("spbuild")["spbuild.install.flatpak.app.id"]]
        self.assertEqual(branch, "stable")
        self.assertTrue(version.startswith("1.2.95."))
        self.assertRegex(commit, r"^[0-9a-f]{64}$")


class ColourIni(unittest.TestCase):
    def test_colorini_hex_entries_cover_the_eighteen_keys_in_chart_order(self):
        chart = js_object("apps.html", "T")
        surface = load_surface("spbuild")
        hexes = {key: value for key, value in surface.items() if key.endswith(".hex")}
        self.assertEqual(list(hexes), [f"spbuild.colorini.{row[0]}.hex" for row in chart])
        self.assertEqual(list(hexes.values()), [row[1] for row in chart])
        self.assertEqual(len(hexes), surface["spbuild.colorini.key.count"])
        self.assertEqual(surface["spbuild.colorini.button.hex"], "a3121f")
        self.assertEqual(surface["spbuild.colorini.button-active.hex"], "d42a35")
        self.assertEqual(surface["spbuild.colorini.shadow.hex"], "000000")


class Conflicts(unittest.TestCase):
    def test_the_four_conflicts_are_recorded(self):
        conflicts = {c["topic"]: c for c in json.loads((REPO / "spec" / "conflicts.json").read_text())}
        for topic in ("herdr machine dot", "spotify header gradient", "spotify card at rest", "spotify card cover radius"):
            self.assertEqual(len(conflicts[topic]["sides"]), 2, topic)


if __name__ == "__main__":
    unittest.main()
