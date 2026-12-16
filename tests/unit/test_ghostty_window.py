import shlex
import subprocess
import unittest
from unittest import mock

from generate import ghostty as chart
from generate.shadow import alpha
from tests.vm import ghostty as window, vm

FRAME = {"x": 80, "y": 60, "width": 1280, "height": 822}


class Chord(unittest.TestCase):
    def keys(self, *qcodes):
        with mock.patch.object(vm, "key") as key:
            vm.chord(*qcodes)
        return [call.args for call in key.call_args_list]

    def test_modifiers_are_held_around_the_last_key_and_released_in_reverse(self):
        self.assertEqual(self.keys("ctrl", "shift", "t"),
                         [("down", "ctrl", "shift"), ("tap", "t"), ("up", "shift", "ctrl")])

    def test_a_single_key_is_only_tapped(self):
        self.assertEqual(self.keys("f12"), [("tap", "f12")])


class Launch(unittest.TestCase):
    def test_title_working_directory_and_command_follow_the_flags(self):
        line = window.launch_command("ic1", "/tmp/work dir", "sh -c 'sleep 1'")
        self.assertEqual(shlex.split(line), ["systemd-run", "--user", "--collect", "ghostty", "--gtk-single-instance=false",
                                             "--title=ic1", "--working-directory=/tmp/work dir", "-e", "sh", "-c", "sleep 1"])

    def test_no_caption_leaves_the_shell_title_to_show(self):
        self.assertNotIn("--title", window.launch_command(None))

    def test_fixture_waits_for_the_go_file_and_is_valid_shell(self):
        words = shlex.split(window.fixture_command())
        self.assertEqual(words[:2], ["sh", "-c"])
        self.assertIn(window.GO_FILE, words[2])
        self.assertEqual(subprocess.run(["sh", "-n", "-c", words[2]]).returncode, 0)

    def test_window_query_runs_the_condition_in_kwin_and_reads_the_json_back(self):
        with mock.patch.object(vm, "kwin_eval", return_value='[{"id": "{a}", "caption": "ic1", "x": 80, "y": 60, "width": 1, "height": 2}]') as evaluate:
            found = window.windows('w.caption === "ic1"')
        self.assertIn('if (w.caption === "ic1")', evaluate.call_args.args[0])
        self.assertEqual(found[0]["id"], "{a}")

    def test_an_integer_backdrop_mode_is_a_split_column_on_the_output(self):
        outputs = [{"name": "A", "x": 0, "y": 0, "width": 1920, "height": 1080, "primary": True}]
        with mock.patch.object(vm, "outputs", return_value=outputs), mock.patch.object(vm, "in_session") as session, \
                mock.patch.object(vm, "kwin_script"), mock.patch.object(window, "stop_backdrop"), \
                mock.patch.object(window, "settle"), mock.patch.object(window.time, "sleep"):
            window.start_backdrop(1040)
            window.start_backdrop(window.BACKDROP_GREY)
        self.assertEqual([call.args[0].split("backdrop.py ")[1].split(" ")[0] for call in session.call_args_list], ["1040", "grey"])

    def test_fixture_has_one_line_per_chart_row(self):
        self.assertEqual(len(window.fixture_lines()), window.CURSOR_ROW)


class Geometry(unittest.TestCase):
    def test_content_starts_below_the_header_and_only_with_several_tabs_the_bar(self):
        header, bar = chart.lookup("gc.header.height"), chart.lookup("gc.tabbar.height")
        self.assertEqual(window.content_origin(FRAME, 1), (80, 60 + header))
        self.assertEqual(window.content_origin(FRAME, 4), (80, 60 + header + bar))

    def test_clusters_split_on_gaps(self):
        self.assertEqual(window.clusters([30, 7, 8, 9, 31, 12], 3), [[7, 8, 9, 12], [30, 31]])

    def test_band_ends_where_the_stripes_go_flat(self):
        stripes = [10, 25] * 6
        flat = [17] * 20
        self.assertEqual(window.band_width(stripes + flat), len(stripes))
        self.assertEqual(window.band_width(flat), 0)
        self.assertEqual(window.band_width(stripes), len(stripes))

    def test_blend_and_near_take_hex_or_channels(self):
        self.assertEqual(window.blend("#000000", 0.5, [100, 100, 100]), [50, 50, 50])
        self.assertTrue(window.near("#101010", [17, 17, 17], 1))
        self.assertFalse(window.near("#101010", [19, 17, 17], 1))


class Shadow(unittest.TestCase):
    css = chart.lookup("gc.win.shadow")

    def test_only_the_blurred_outer_layer_counts(self):
        layers = window.blurred_layers(self.css)
        self.assertEqual([(layer.y, layer.blur, layer.spread) for layer in layers], [(28, 70, -14)])

    def test_alpha_is_that_layers_alpha(self):
        box = (0, 0, 1280, 822)
        [layer] = window.blurred_layers(self.css)
        self.assertAlmostEqual(window.shadow_alpha(self.css, box, 10, 640, 870), alpha(layer, box, 10, 640, 870))

    def test_margin_is_the_widest_blurred_reach(self):
        self.assertEqual(window.shadow_margin(self.css), 56)


class Picture:
    def __init__(self, frame, radius, outside="#6e6e6e", inside="#121014"):
        self.frame, self.radius, self.outside, self.inside = frame, radius, outside, inside

    def pixel(self, x, y):
        frame, radius = self.frame, self.radius
        left, top, right, bottom = frame["x"], frame["y"], frame["x"] + frame["width"], frame["y"] + frame["height"]
        px, py = x + 0.5, y + 0.5
        if not (left <= px <= right and top <= py <= bottom):
            return self.outside
        centre_x = min(max(px, left + radius), right - radius)
        centre_y = min(max(py, top + radius), bottom - radius)
        inside = (px - centre_x) ** 2 + (py - centre_y) ** 2 <= radius ** 2
        return self.inside if inside else self.outside


class Corners(unittest.TestCase):
    frame = {"x": 100, "y": 100, "width": 300, "height": 300}

    def fit(self, radius, side):
        picture = Picture(self.frame, radius)
        return window.corner_radius(picture, self.frame, [110, 110, 110], "#121014", side)

    def test_the_fit_recovers_the_radius_on_both_sides(self):
        for radius in (6, 10, 14):
            for side in ("left", "right"):
                self.assertAlmostEqual(self.fit(radius, side), radius, delta=1, msg=f"{side} {radius}")


if __name__ == "__main__":
    unittest.main()
