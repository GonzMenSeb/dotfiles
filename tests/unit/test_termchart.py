import shutil
import unittest

from generate.chart import load_surface
from generate.termchart import chart_data, committed

CAVA_RAMP_18 = ("#2e292f #453e44 #5c5459 #756c71 #8f8589 #9b9194 #a79da0 #b4aaac #c6bcbd #d9cfcf "
                "#d2b7ad #cb9f8b #c4876a #c4876a #c4876a #c96858 #ce4946 #d42a35").split()
BRAILLE = range(0x2800, 0x2900)


class HtopData(unittest.TestCase):
    def setUp(self):
        self.htop = load_surface("htop")
        self.data = committed()["htop"]

    def colour(self, role):
        return self.data["roles"][role]

    def palette(self, n):
        return self.htop[f"htop.palette.{n}"]

    def test_role_colours_follow_the_legend(self):
        for role in ("HDR", "SEL"):
            self.assertEqual((self.colour(role)["fg"], self.colour(role)["bg"]), (self.palette(0), self.palette(6)), role)
        for role in ("CNORM", "PBASE", "RUN", "L1"):
            self.assertEqual(self.colour(role), {"fg": self.htop["htop.term.fg.bold"], "bg": None, "bold": True}, role)
        for role in ("CSYS", "M1"):
            self.assertEqual(self.colour(role)["fg"], self.palette(11), role)
        for role in ("HOST", "PGIG"):
            self.assertEqual(self.colour(role)["fg"], self.palette(14), role)
        for role in ("PSHD", "L15", "MSHD"):
            self.assertEqual(self.colour(role)["fg"], self.palette(8), role)
        for role in ("CNICE", "L5", "M2"):
            self.assertEqual(self.colour(role), {"fg": self.htop["htop.term.fg"], "bg": None, "bold": False}, role)
        self.assertIsNone(self.colour("FKEY")["bg"])

    def test_slots_keep_the_htop_colour_specs(self):
        self.assertEqual(self.data["slots"]["CSYS"], {"f": 3, "k": None, "bold": True})
        self.assertEqual(self.data["slots"]["HDR"], {"f": 0, "k": 6, "bold": False})
        self.assertEqual(self.data["slots"]["PSHD"], {"f": "g", "k": None, "bold": True})
        self.assertEqual(self.data["slots"]["DEF"], {"f": None, "k": None, "bold": False})

    def test_hero_geometry(self):
        hero = self.data["hero"]
        self.assertEqual(len(hero), self.htop["htop.screen.rows"])
        self.assertTrue(hero[self.htop["htop.screen.colheader.row"]]["text"].startswith("  PID USER"))
        self.assertTrue(hero[39]["text"].startswith("F1Help"))
        self.assertEqual(hero[self.htop["htop.screen.tasks.row"]]["text"][85:92], "Tasks: ")
        header = hero[self.htop["htop.screen.colheader.row"]]
        self.assertEqual(header["roles"][header["text"].index("▽")], "SEL")
        first = self.htop["htop.screen.graph.row"]
        graph = "".join(row["text"][88:] for row in hero[first:first + self.htop["htop.screen.graph.height"]])
        self.assertTrue(any(ord(char) in BRAILLE for char in graph))
        for row in hero:
            self.assertEqual((len(row["text"]), len(row["roles"])), (self.htop["htop.screen.cols"],) * 2)


class BtopAndCavaData(unittest.TestCase):
    def test_btop_gradients(self):
        gradients = committed()["btop"]["gradients"]
        btop = load_surface("btop")
        self.assertEqual(len(gradients), 9)
        for name, colours in gradients.items():
            self.assertEqual(len(colours), 101, name)
        cpu = gradients["cpu"]
        self.assertEqual((cpu[0], cpu[50], cpu[100]), tuple(btop[f"btop.gradient.cpu.stop{n}"] for n in range(3)))

    def test_cava_ramp_matches_the_research(self):
        ramps = committed()["cava"]["ramps"]
        cava = load_surface("gr-cava")
        self.assertEqual(ramps["config"]["18"], CAVA_RAMP_18)
        self.assertEqual(len(ramps["config"]["40"]), 40)
        for variant, last in (("config", "gr-cava.gradient.stop.8"), ("config-pulse", "gr-cava.gradient.pulse.stop.8")):
            ramp = ramps[variant]["18"]
            self.assertEqual((ramp[0], ramp[-1]), (cava["gr-cava.gradient.stop.1"], cava[last]), variant)
        self.assertNotEqual(ramps["config"]["18"], ramps["config-pulse"]["18"])


class GraphData(unittest.TestCase):
    def test_braille_frames(self):
        graphs = committed()["graphs"]
        gr = load_surface("gr")
        red = "#{:02x}{:02x}{:02x}".format(*map(int, gr["gr.canvas.red.rgb"].split(",")))
        for name in ("torus", "mesh"):
            frame = graphs[name]
            self.assertEqual((len(frame), {len(row) for row in frame}), (gr[f"gr.braille.{name}.rows"], {gr[f"gr.braille.{name}.cols"]}))
            self.assertTrue(all((bits == 0) == (colour is None) for row in frame for bits, colour in row), name)
        self.assertTrue(any(colour == red for row in graphs["mesh"] for _, colour in row))

    def test_latency_grid(self):
        lat = committed()["graphs"]["lat"]
        self.assertEqual((len(lat), {len(row) for row in lat}), (24, {7}))
        self.assertEqual(round(lat[10][2]), 233)


@unittest.skipUnless(shutil.which("node"), "node builds the fixture")
class Fixture(unittest.TestCase):
    def test_fixture_matches_generator(self):
        self.assertEqual(chart_data(), committed())


if __name__ == "__main__":
    unittest.main()
