import json
import time
import unittest

from generate.chart import load_surface
from tests.vm.bench import first_install
from tests.vm.test_spotify import DEBUG_PORT, DEPLOY, SETTLE_SECONDS, guest, guest_text, start_client, stop_client

SP = load_surface("sp")
BUILD = load_surface("spbuild")
PIXEL_TOLERANCE = 8


def rgb(hex_):
    return "rgb({}, {}, {})".format(*(int(hex_.lstrip("#")[index:index + 2], 16) for index in (0, 2, 4)))


def px(value):
    return f"{value}px"


class Cascade(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install()
        deploy = guest(f"echo {DEPLOY}")
        cls.addClassCleanup(stop_client)
        start_client()
        time.sleep(SETTLE_SECONDS)
        probe = f"cd ~/dotfiles && python3 -m tests.vm.spotify_probe {DEBUG_PORT} {deploy}/Apps/xpui"
        cls.report = json.loads(guest_text(probe))

    def measured(self, probe, name):
        return self.report[probe][name]

    def assertColour(self, probe, hex_, name="background-color"):
        self.assertEqual(self.measured(probe, name), rgb(hex_), f"{probe} {name}")

    def test_frame_and_panels(self):
        self.assertColour("frame", SP["sp.frame.surface"])
        self.assertColour("library", SP["sp.library.background.crypt"])
        self.assertColour("main", SP["sp.main.background.void"])
        self.assertColour("playerbar", SP["sp.app.background"])
        for panel in ("library", "main"):
            self.assertEqual(self.measured(panel, "border-radius"), px(SP["sp.panel.radius"]), panel)

    def test_play_button(self):
        blood = SP["sp.play.button.background.blood"]
        self.assertColour("play", blood)
        self.assertColour("play:hover", blood)
        self.assertColour("play:active", f"#{BUILD['spbuild.colorini.button-active.hex']}")
        self.assertColour("play", SP["sp.play.button.glyph.colour.ivory"], "color")

    def test_tracks(self):
        self.assertColour("row-rest:hover", SP["sp.tracklist.row.hover.background.ash"])
        self.assertColour("row-selected", SP["sp.tracklist.row.selected.background.clot"])
        self.assertColour("row-selected-title", SP["sp.tracklist.row.selected.title.colour.ivory"], "color")
        self.assertColour("row-playing-title", SP["sp.tracklist.row.playing.title.colour.art"], "color")

    def test_header(self):
        gradient = self.measured("header", "background-image")
        top, bottom = rgb(BUILD["spbuild.usercss.header.gradient.from"]), rgb(BUILD["spbuild.usercss.header.gradient.to"])
        self.assertIn(top, gradient)
        self.assertIn(bottom, gradient)
        self.assertLess(gradient.index(top), gradient.index(bottom))
        self.assertEqual(self.measured("overlay", "background-image"), "none")
        self.assertEqual(self.measured("homeheader", "background-image"), "none")
        fade = self.measured("actionbar", "background-image")
        self.assertTrue(fade.startswith(f"linear-gradient({rgb(BUILD['spbuild.usercss.actionbar.gradient.from'])}"), fade)
        self.assertIn("rgba(0, 0, 0, 0)", fade)

    def test_progress(self):
        bar = "progress-fill:hover"
        self.assertEqual(self.measured("progress-fill", "--progress-bar-height"), px(SP["sp.progress.height"]))
        for name in ("--fg-color", "--is-active-fg-color"):
            self.assertEqual(self.measured("progress-fill", name).lower(), SP["sp.progress.fill.colour.bone"], name)
        self.assertEqual(self.measured("progress-fill", "--bg-color").lower(), SP["sp.progress.track.colour.seam"])
        self.assertColour(bar, SP["sp.progress.fill.colour.bone"])
        self.assertColour("knob", SP["sp.progress.knob.colour.art"])

    def test_cards_and_chips(self):
        self.assertEqual(self.measured("card", "background-color"), "rgba(0, 0, 0, 0)")
        self.assertColour("card:hover", SP["sp.card.hover.fill"])
        self.assertEqual(self.measured("card", "border-radius"), px(SP["sp.card.radius"]))
        self.assertColour("chip-active", SP["sp.chip.active.background.seam"])
        self.assertColour("chip-active", SP["sp.chip.active.colour.ivory"], "color")

    def test_focus_ring(self):
        ring = self.report["focusable:focus-visible"]
        self.assertEqual((ring["outline-width"], ring["outline-style"], ring["outline-offset"]),
                         (px(BUILD["spbuild.usercss.focus.outline.width"]), "solid", px(BUILD["spbuild.usercss.focus.outline.offset"])))
        self.assertEqual(ring["outline-color"], rgb(f"#{BUILD['spbuild.colorini.button-active.hex']}"))

    def test_fonts(self):
        for probe in ("body", "focusable", "input"):
            with self.subTest(probe=probe):
                self.assertTrue(self.measured(probe, "font-family").lstrip("\"'").startswith(SP["sp.font.family"]))

    def test_nowplaying_panel_radius(self):
        self.assertEqual(self.measured("nowplaying", "border-radius"), px(SP["sp.panel.radius"]))
        self.assertColour("nowplaying", SP["sp.nowplaying.background.crypt"])

    def test_pixels_through_the_compositor(self):
        wanted = {"play-button": SP["sp.play.button.background.blood"], "header-top": BUILD["spbuild.usercss.header.gradient.from"],
                  "header-bottom": BUILD["spbuild.usercss.header.gradient.to"]}
        for name, hex_ in wanted.items():
            with self.subTest(pixel=name):
                expected = [int(hex_.lstrip("#")[index:index + 2], 16) for index in (0, 2, 4)]
                got = self.report["pixels"][name]
                self.assertTrue(all(abs(a - b) <= PIXEL_TOLERANCE for a, b in zip(got, expected)), f"{name}: {got} vs {expected}")


if __name__ == "__main__":
    unittest.main()
