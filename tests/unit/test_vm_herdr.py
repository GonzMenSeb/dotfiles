import unittest
from unittest import mock

from tests.vm import herdr


class Launch(unittest.TestCase):
    def setUp(self):
        self.vm = mock.MagicMock()
        self.vm.wait_until.side_effect = lambda predicate, seconds: predicate()
        patch = mock.patch.object(herdr, "vm", self.vm)
        patch.start()
        self.addCleanup(patch.stop)

    def launch(self, reports):
        closed = []
        queue = list(reports)
        with mock.patch.object(herdr, "status", side_effect=lambda: queue.pop(0) if len(queue) > 1 else queue[0]), \
                mock.patch.object(herdr, "cli", side_effect=lambda *args: closed.append(args) or ""):
            herdr.launch()
        return closed

    def test_a_drawn_window_without_overlays_needs_no_close(self):
        self.assertEqual(self.launch([{"layout": "ichor", "overlays": []}, {"layout": "ichor", "overlays": []}]), [])

    def test_overlays_are_closed_until_none_is_left(self):
        shown = {"layout": "ichor", "overlays": ["layout"]}
        clear = {"layout": "ichor", "overlays": []}
        closed = self.launch([shown, shown, shown, clear])
        self.assertEqual(closed, [("do", "overlay.close")] * 2)

    def test_a_window_that_never_draws_is_an_error(self):
        self.vm.wait_until.side_effect = lambda predicate, seconds: False
        with self.assertRaises(RuntimeError):
            self.launch([None])

    def test_an_overlay_that_will_not_close_is_an_error(self):
        with self.assertRaises(RuntimeError):
            self.launch([{"layout": "ichor", "overlays": ["layout"]}])


class Strip:
    def __init__(self, colours):
        self.colours = colours

    def pixel(self, x, y):
        return self.colours[x] if 0 <= x < len(self.colours) else "#000000"


class Pixels(unittest.TestCase):
    def test_blend_rounds_each_channel_half_up(self):
        self.assertEqual(herdr.blend("#ffffff", 0.5, "#000000"), "#808080")
        self.assertEqual(herdr.blend("#ff0000", 0, "#121014"), "#121014")

    def test_runs_merge_colours_within_the_tolerance(self):
        strip = Strip(["#121014", "#131014", "#1a171b", "#060506", "#060506"])
        self.assertEqual(herdr.runs(strip, 0, 0, 1, 0, 5), [("#121014", 2), ("#1a171b", 1), ("#060506", 2)])

    def test_runs_walk_backwards_too(self):
        strip = Strip(["#060506", "#1a171b", "#1a171b"])
        self.assertEqual(herdr.runs(strip, 2, 0, -1, 0, 3), [("#1a171b", 2), ("#060506", 1)])

    def test_the_ink_box_wraps_what_differs_from_the_background(self):
        strip = Strip(["#000000", "#000000", "#ffffff", "#ffffff", "#000000"])
        self.assertEqual(herdr.box_of_ink(strip, (0, 0, 5, 1), "#000000", 2), (2, 0, 4, 1))
        self.assertIsNone(herdr.box_of_ink(strip, (0, 0, 2, 1), "#000000", 2))


class Seeds(unittest.TestCase):
    def test_a_done_agent_works_first_and_the_others_report_once(self):
        self.assertEqual(herdr.agent_script("blocked").count("7501"), 1)
        done = herdr.agent_script("done")
        self.assertEqual(done.count("7501"), 2)
        self.assertLess(done.index("state=working"), done.index("state=done"))
        self.assertTrue(herdr.agent_script("idle").endswith("sleep 3600"))


class Report(unittest.TestCase):
    def test_a_frame_needs_a_layout_name(self):
        self.assertFalse(herdr.drawn(None))
        self.assertFalse(herdr.drawn({"layout": None}))
        self.assertTrue(herdr.drawn({"layout": "ichor"}))

    def test_mod_names_are_the_ichor_mods_of_the_archive(self):
        members = ["top/", "top/mods/", "top/mods/ichor-side/main.js", "top/mods/ichor-side/", "top/mods/ichor-tabs/mod.json",
                   "top/mods/other/x", "top/layouts/ichor.json"]
        self.assertEqual(herdr.mod_names(members), ["ichor-side", "ichor-tabs"])


if __name__ == "__main__":
    unittest.main()
