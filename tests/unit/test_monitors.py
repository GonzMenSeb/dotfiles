import re
import unittest

from generate import monitors
from generate.chart import load_surface
from tests.unit.helpers import REPO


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


class NothingTyped(unittest.TestCase):
    def test_no_hex_or_chart_number_is_typed(self):
        source = (REPO / "generate" / "monitors.py").read_text()
        self.assertIsNone(re.search(r"#[0-9a-fA-F]{6}", source))


if __name__ == "__main__":
    unittest.main()
