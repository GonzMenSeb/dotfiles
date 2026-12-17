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
