import json
import unittest

from generate.chart import load_surface
from tests.unit.helpers import REPO

TOKENS = json.loads((REPO / "spec" / "tokens.json").read_text())
CONFLICTS = {c["topic"]: c for c in json.loads((REPO / "spec" / "conflicts.json").read_text())}
LATENCY_COLOURS = {"background": "void", "facets.color": "crypt", "floor.color": "mute", "grid.color": "seam",
                   "ticks.color": "fog", "peak.color": "art"}
LATENCY_STOPS = (("ash", 0), ("mute", 0.34), ("fog", 0.66), ("bone", 0.85), ("blood", 0.88), ("arterial", 1))


class TerminalSpec(unittest.TestCase):
    def test_btop_gradient_ends_are_grounded(self):
        btop = load_surface("btop")
        for name, token in (("cached", "ansi_12"), ("free", "ansi_7"), ("download", "ansi_10"), ("upload", "ansi_13")):
            self.assertEqual(btop[f"btop.gradient.{name}.stop2"], btop[f"btop.token.{token}"], name)

    def test_btop_background_is_empty_and_interval_is_the_title(self):
        btop = load_surface("btop")
        self.assertEqual(btop["btop.theme.main_bg"], "")
        self.assertEqual(btop["btop.cpu.title.interval.ms"], 1500)
        self.assertEqual(btop["btop.cpu.title.clock.sample"], "22:40:12")

    def test_htop_columns(self):
        htop = load_surface("htop")
        wanted = (("LeftCPUs, Memory", "Bar Bar"), ("RightCPUs, Swap", "Bar Bar"),
                  ("CPU, Tasks, Load, Uptime, Host, Clock", "Graph Text"))
        for column, (meters, modes) in enumerate(wanted):
            self.assertEqual(htop[f"htop.screen.columns.{column}.meters"], meters)
            self.assertEqual(htop[f"htop.screen.columns.{column}.modes"], modes)

    def test_gnuplot_colours_and_positions(self):
        gr = load_surface("gr")
        for name, token in LATENCY_COLOURS.items():
            self.assertEqual(gr[f"gr.latency.{name}"], TOKENS["palette"][token], name)
        self.assertEqual([gr[f"gr.latency.palette.{name}.position"] for name, _ in LATENCY_STOPS],
                         [position for _, position in LATENCY_STOPS])
        self.assertEqual([gr[f"gr.latency.palette.{name}.color"] for name, _ in LATENCY_STOPS],
                         [TOKENS["palette"][name if name != "arterial" else "art"] for name, _ in LATENCY_STOPS])

    def test_gnuplot_labels_and_animation_offsets(self):
        gr = load_surface("gr")
        self.assertEqual(gr["gr.latency.labels.font.family"], "MonaspiceNe Nerd Font")
        self.assertIn("scrolls away", gr["gr.latency.image.scrolls"])
        self.assertEqual((gr["gr.torus.anim.offset"], gr["gr.mesh.anim.offset"]), (1.3, 2.857))

    def test_cava_pulse_stops(self):
        cava = load_surface("gr-cava")
        pulse = [cava[f"gr-cava.gradient.pulse.stop.{n}"] for n in range(1, 9)]
        self.assertEqual(pulse[:6], [cava[f"gr-cava.gradient.stop.{n}"] for n in range(1, 7)])
        self.assertEqual(pulse[6:], [cava["gr-cava.gradient.stop.8"]] * 2)

    def test_both_conflicts_are_recorded(self):
        for topic in ("bold default colour", "torus minor radius"):
            self.assertEqual(len(CONFLICTS[topic]["sides"]), 2, topic)
            self.assertTrue(CONFLICTS[topic]["ruling"], topic)


if __name__ == "__main__":
    unittest.main()
