import re
import unittest

from generate import monitors
from generate.chart import load_surface
from generate.termchart import committed
from tests.unit.helpers import REPO

BTOP_KEYS = ("main_bg main_fg title hi_fg selected_bg selected_fg inactive_fg graph_text meter_bg proc_misc "
             "cpu_box mem_box net_box proc_box div_line").split()
BTOP_KEYS += [f"{name}_{part}" for name in "temp cpu free cached available used download upload process".split()
              for part in ("start", "mid", "end")]
BTOP_KEYS += "proc_pause_bg proc_follow_bg proc_banner_bg proc_banner_fg followed_bg followed_fg".split()
THEME_LINE = re.compile(r'theme\[(\w+)\]="([^"]*)"')


def lines(text):
    return text.splitlines()


class Htoprc(unittest.TestCase):
    def setUp(self):
        self.text = monitors.htoprc()
        self.lines = lines(self.text)

    def value(self, key):
        found = [line.split("=", 1)[1] for line in self.lines if line.startswith(f"{key}=")]
        self.assertEqual(len(found), 1, key)
        return found[0]

    def test_htoprc_scheme_and_layout(self):
        self.assertEqual(self.value("color_scheme"), str(load_surface("htop")["htop.scheme.number"]))
        self.assertEqual(self.value("color_scheme"), "7")
        self.assertEqual(self.value("header_layout"), "three_33_34_33")
        self.assertLess(self.lines.index("header_layout=three_33_34_33"), min(
            i for i, line in enumerate(self.lines) if line.startswith("column_meters_")))
        self.assertEqual(self.lines[0], "config_reader_min_version=3")

    def test_htoprc_columns(self):
        self.assertEqual(self.value("column_meters_0"), "LeftCPUs Memory")
        self.assertEqual(self.value("column_meter_modes_0"), "1 1")
        self.assertEqual(self.value("column_meters_1"), "RightCPUs Swap")
        self.assertEqual(self.value("column_meter_modes_1"), "1 1")
        self.assertEqual(self.value("column_meters_2"), "CPU Tasks LoadAverage Uptime Hostname Clock")
        self.assertEqual(self.value("column_meter_modes_2"), "3 2 2 2 2 2")
        for column in range(3):
            self.assertEqual(len(self.value(f"column_meters_{column}").split()), len(self.value(f"column_meter_modes_{column}").split()))
        self.assertFalse(any(line.startswith("column_meters_3") for line in self.lines))

    def test_htoprc_screen_follows_the_chart_header(self):
        screen = self.lines.index("screen:Main=PID USER PRIORITY NICE M_RESIDENT M_PRIV STATE PERCENT_CPU PERCENT_MEM TIME Command")
        tail = self.lines[screen + 1:]
        self.assertTrue(all(line.startswith(".") for line in tail), tail)
        self.assertEqual(sorted(tail), sorted([".sort_key=PERCENT_CPU", ".tree_sort_key=PERCENT_CPU", ".sort_direction=-1",
                                               ".tree_sort_direction=-1", ".tree_view=1", ".tree_view_always_by_pid=0"]))

    def test_htoprc_rulings(self):
        wanted = {"hide_kernel_threads": 1, "hide_userland_threads": 1, "shadow_other_users": 1, "show_program_path": 0,
                  "highlight_base_name": 1, "highlight_megabytes": 1, "highlight_threads": 1, "header_margin": 1,
                  "screen_tabs": 0, "detailed_cpu_time": 0, "cpu_count_from_one": 0, "show_cpu_usage": 1,
                  "show_cpu_frequency": 0, "show_cpu_temperature": 0, "show_cached_memory": 1, "account_guest_in_cpu_meter": 0}
        for key, number in wanted.items():
            self.assertEqual(self.value(key), str(number), key)

    def test_no_key_is_written_twice(self):
        keys = [line.split("=")[0] for line in self.lines]
        self.assertEqual(len(keys), len(set(keys)))


class Btop(unittest.TestCase):
    def setUp(self):
        self.btop = load_surface("btop")
        self.theme = dict(THEME_LINE.findall(monitors.btop_theme()))

    def test_theme_covers_every_key_btop_knows(self):
        self.assertEqual(len(BTOP_KEYS), 48)
        names = [match.group(1) for match in map(THEME_LINE.fullmatch, monitors.btop_theme().splitlines())]
        self.assertEqual(sorted(names), sorted(BTOP_KEYS))

    def test_one_theme_key_per_line(self):
        for line in monitors.btop_theme().splitlines():
            self.assertTrue(THEME_LINE.fullmatch(line), line)

    def test_theme_values_come_from_the_spec(self):
        plain = [key for key in self.btop if key.startswith("btop.theme.")]
        self.assertEqual(len(plain), 15)
        for key in plain:
            self.assertEqual(self.theme[key.removeprefix("btop.theme.")], self.btop[key], key)
        for name in monitors.BTOP_GRADIENTS:
            for position, part in enumerate(("start", "mid", "end")):
                self.assertEqual(self.theme[f"{name}_{part}"], self.btop[f"btop.gradient.{name}.stop{position}"], name)
        for key in ("proc_pause_bg", "proc_follow_bg", "proc_banner_bg", "followed_bg"):
            self.assertEqual(self.theme[key], self.btop["btop.token.smoke"], key)
        for key in ("proc_banner_fg", "followed_fg"):
            self.assertEqual(self.theme[key], self.btop["btop.token.ivory"], key)
        self.assertEqual(self.theme["main_bg"], "")

    def test_btop_gradients_reproduce_the_chart(self):
        chart = committed()["btop"]["gradients"]
        self.assertEqual(sorted(chart), sorted(monitors.BTOP_GRADIENTS))
        for name, wanted in chart.items():
            ramp = monitors.btop_gradient([self.btop[f"btop.gradient.{name}.stop{n}"] for n in range(3)])
            self.assertEqual(len(ramp), 101, name)
            for step, (got, want) in enumerate(zip(ramp, wanted)):
                self.assertLessEqual(max(abs(a - b) for a, b in zip(monitors.channels(got), monitors.channels(want))), 1, f"{name} {step}")

    def test_gradient_truncates_towards_zero_like_btop(self):
        falling = monitors.btop_gradient(["#000009", "#000000", "#000000"])
        self.assertEqual((falling[0], falling[1], falling[49], falling[50]), ("#000009", "#000009", "#000001", "#000000"))
        rising = monitors.btop_gradient(["#000000", "#000000", "#000009"])
        self.assertEqual((rising[50], rising[51], rising[99], rising[100]), ("#000000", "#000000", "#000008", "#000009"))

    def test_btop_conf_rulings(self):
        lines = monitors.btop_conf().splitlines()
        for want in ('color_theme = "ichor"', "theme_background = false", "truecolor = true", 'graph_symbol = "braille"',
                     "rounded_corners = true", "update_ms = 1500", 'clock_format = "%H:%M:%S"', "cpu_single_graph = true",
                     "show_swap = false", "swap_disk = false", "show_io_stat = false", "io_mode = false",
                     "show_battery = false", "show_cpu_watts = false", "save_config_on_exit = false"):
            self.assertIn(want, lines)
        self.assertEqual(len(lines), 15)
        self.assertFalse(any(line.startswith("#?") for line in lines))
        self.assertEqual(self.btop["btop.files.theme"], "ichor.theme")


class NothingTyped(unittest.TestCase):
    def test_no_hex_or_chart_number_is_typed(self):
        source = (REPO / "generate" / "monitors.py").read_text()
        self.assertIsNone(re.search(r"#[0-9a-fA-F]{6}", source))


if __name__ == "__main__":
    unittest.main()
