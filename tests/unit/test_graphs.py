import configparser
import re
import unittest

from generate import graphs
from generate.chart import load_surface
from generate.termchart import committed

GR = load_surface("gr")
CAVA = load_surface("gr-cava")
HEX = re.compile(r"#[0-9a-fA-F]{6}")


def setting(text, prefix):
    found = [line for line in text.splitlines() if line.startswith(prefix)]
    assert len(found) == 1, (prefix, found)
    return found[0]


class IchorGp(unittest.TestCase):
    def setUp(self):
        self.text = graphs.ichor_gp()

    def test_terminal_line(self):
        self.assertEqual(setting(self.text, "set terminal"),
                         'set terminal kittycairo scroll size 900,560 enhanced font "MonaspiceNe Nerd Font,9" background rgb "#0b0a0c"')
        self.assertEqual(GR["gr.latency.background"], "#0b0a0c")

    def test_palette_is_the_charts_six_stops(self):
        stops = re.findall(r'([\d.]+) "(#[0-9a-f]{6})"', setting(self.text, "set palette defined"))
        wanted = [(GR[f"gr.latency.palette.{name}.position"], GR[f"gr.latency.palette.{name}.color"])
                  for name in ("ash", "mute", "fog", "bone", "blood", "arterial")]
        self.assertEqual([(float(position), colour) for position, colour in stops], [(float(p), c) for p, c in wanted])

    def test_line_colours(self):
        for prefix, key in (("set border", "floor"), ("set grid", "grid"), ("set pm3d border", "facets"),
                            ("set xtics", "ticks"), ("set ytics", "ticks"), ("set ztics", "ticks"), ("set cbtics", "ticks")):
            self.assertIn(f'rgb "{GR[f"gr.latency.{key}.color"]}"', setting(self.text, prefix), prefix)

    def test_every_colour_comes_from_the_spec(self):
        spec = {value.lower() for value in GR.values() if isinstance(value, str)}
        for text in (self.text, graphs.latency_gp()):
            self.assertLessEqual({colour.lower() for colour in HEX.findall(text)}, spec)


class LatencyGp(unittest.TestCase):
    def setUp(self):
        self.text = graphs.latency_gp()

    def test_red_starts_at_215(self):
        low, high = map(int, re.search(r"set cbrange \[(\d+):(\d+)\]", self.text).groups())
        self.assertAlmostEqual(low + GR["gr.latency.palette.blood.position"] * (high - low), GR["gr.latency.image.red-threshold"], delta=0.5)

    def test_view_follows_the_mesh(self):
        self.assertEqual(setting(self.text, "set view"), "set view 60, 326")
        self.assertIn("set pm3d interpolate 4,4", self.text)

    def test_the_peak_is_labelled_where_the_data_has_it(self):
        label = setting(self.text, "set label 3")
        self.assertIn('"Wed 10:00  233 ms" at 10,2,233', label)
        self.assertIn(f'rgb "{GR["gr.latency.peak.color"]}"', label)

    def test_the_sample_reads_the_installed_data_file(self):
        self.assertIn("splot 'p95.dat'", self.text)

    def test_contours_are_one_colour_on_the_floor_colour(self):
        self.assertIn("set cntrlabel onecolor", self.text)
        self.assertRegex(setting(self.text, "splot"), rf'nocontours.*linecolor rgb "{GR["gr.latency.floor.color"]}" nosurface')


class P95Dat(unittest.TestCase):
    def setUp(self):
        self.blocks = [block.splitlines() for block in graphs.p95_dat().strip("\n").split("\n\n")]

    def test_p95_dat_shape_and_peak(self):
        self.assertEqual(len(self.blocks), 24)
        self.assertTrue(all(len(block) == 7 for block in self.blocks))
        rows = [tuple(map(float, line.split())) for block in self.blocks for line in block]
        hour, day, value = max(rows, key=lambda row: row[2])
        self.assertEqual((hour, day, round(value)), (10, 2, 233))

    def test_values_are_the_charts_to_two_decimals(self):
        lat = committed()["graphs"]["lat"]
        for hour, block in enumerate(self.blocks):
            for day, line in enumerate(block):
                self.assertEqual(line, f"{hour} {day} {lat[hour][day]:.2f}")


class ScriptValues(unittest.TestCase):
    def setUp(self):
        self.values = {}
        exec(graphs.script_values(), self.values)

    def test_numbers_and_colours_come_from_the_spec(self):
        self.assertEqual(self.values["TORUS_MINOR_RADIUS"], GR["gr.torus.minor.radius"])
        self.assertEqual(self.values["CANVAS_RED_RGB"], (212, 42, 53))
        self.assertEqual(self.values["BRAILLE_MESH_PEAK_MARKER_COLOR"], (212, 42, 53))
        self.assertEqual(self.values["BRAILLE_MESH_PEAK_MARKER_GLYPH"], GR["gr.braille.mesh.peak-marker.glyph"])

    def test_ramps_are_tuples_of_colours(self):
        self.assertEqual(len(self.values["TORUS_DEPTH_RAMP_STOPS"]), 5)
        self.assertEqual(self.values["MESH_DEPTH_RAMP_STOPS"][0], (104, 95, 100))

    def test_the_latency_surface_reaches_the_scripts_whole(self):
        keys = [key for key in GR if key.startswith("gr.mesh.lat.")]
        self.assertEqual(len(keys), 26)
        for key in keys:
            self.assertEqual(self.values[key.removeprefix("gr.").replace(".", "_").replace("-", "_").upper()], GR[key], key)

    def test_sentences_and_css_are_left_out(self):
        self.assertNotIn("BRAILLE_WINDOW_TITLE", self.values)
        self.assertNotIn("BRAILLE_TORUS_COMMAND", self.values)

    def test_weekdays_and_the_z_scale_match_the_gnuplot_sample(self):
        self.assertEqual(self.values["WEEKDAYS"], graphs.WEEKDAYS)
        self.assertEqual(self.values["LATENCY_Z_MAX"], graphs.Z_RANGE[1])


def parsed(variant):
    parser = configparser.ConfigParser(interpolation=None)
    parser.read_string(graphs.cava_config(variant))
    return parser


def value(name):
    return CAVA[f"gr-cava.cava.config.{name}"]


class CavaConfig(unittest.TestCase):
    def test_cava_keys_sit_in_the_sections_cava_reads(self):
        config = parsed("config")
        self.assertEqual(set(config["general"]), {"bars", "bar_width", "bar_spacing", "framerate", "sleep_timer"})
        self.assertEqual(set(config["smoothing"]), {"monstercat", "noise_reduction"})
        self.assertEqual(dict(config["output"]), {"method": "noncurses", "channels": "stereo", "show_idle_bar_heads": "1"})
        self.assertEqual(set(config["color"]), {"gradient", "gradient_count", *(f"gradient_color_{n}" for n in range(1, 9))})
        self.assertEqual(dict(config["input"]), {"method": "pulse", "source": "auto"})
        self.assertNotIn("background", graphs.cava_config("config"))

    def test_values_and_stops_come_from_the_spec(self):
        config = parsed("config")
        for section, names in (("general", ("bars", "bar_width", "bar_spacing", "framerate", "sleep_timer")),
                               ("smoothing", ("monstercat", "noise_reduction")),
                               ("color", ("gradient", "gradient_count")), ("output", ("show_idle_bar_heads", "channels"))):
            for name in names:
                self.assertEqual(config[section][name], str(value(name)), name)
        self.assertEqual([config["color"][f"gradient_color_{n}"] for n in range(1, 9)],
                         [f"'{CAVA[f'gr-cava.gradient.stop.{n}']}'" for n in range(1, 9)])

    def test_three_variants(self):
        self.assertEqual(graphs.CAVA_VARIANTS, ("config", "config-pulse", "config-mono"))
        base = graphs.cava_config("config").splitlines()
        for variant, changed in (("config-pulse", ["gradient_color_7"]), ("config-mono", ["channels"])):
            other = graphs.cava_config(variant).splitlines()
            self.assertEqual([line.split(" = ")[0] for line, wanted in zip(base, other) if line != wanted], changed, variant)
        self.assertIn("channels = mono", graphs.cava_config("config-mono"))
        self.assertIn(f"gradient_color_7 = '{CAVA['gr-cava.gradient.pulse.stop.7']}'", graphs.cava_config("config-pulse"))

    def test_an_unknown_variant_is_refused(self):
        with self.assertRaises(ValueError):
            graphs.cava_config("config-wide")

    def test_the_series_is_the_specs_major_and_minor(self):
        self.assertEqual(graphs.cava_series(), "0.10")


if __name__ == "__main__":
    unittest.main()
