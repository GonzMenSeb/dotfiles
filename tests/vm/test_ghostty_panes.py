import time
import unittest

from generate import ghostty as chart
from generate.chart import load_surface
from tests.vm import ghostty as window, vm
from tests.vm.bench import first_install
from tests.vm.ghostty import blend, near, over, spec
from tests.vm.pictures import close_to, luminance, settle, shot

CAPTION = "ic2"
TABS = 4
FLOOR_ROW = 6
DIM_AREA = (80, 40, 16, 8)
CURSOR_SEARCH = (8, 330)
CURSOR_TOLERANCE = 12
RING_TOLERANCE = 6
BLOOD_TOLERANCE = 3
PILL_REACH = 120
LEFT_PANE_CLICK = (100, 200)


def setUpModule():
    first_install()


def splits_size():
    return spec("gs.window.width"), spec("gs.window.height")


def window_background(backdrop):
    return blend(spec("gc.win.background.void"), chart.setting("background-opacity"), backdrop)


class Splits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(window.unstage)
        cls.addClassCleanup(window.close_all)
        window.stage()
        cls.frame = window.open_window(CAPTION, splits_size(), cwd="/tmp")
        for keys in (("ctrl", "shift", "o"), ("ctrl", "shift", "e")):
            vm.chord(*keys)
            time.sleep(window.PANE_SETTLE)
        top = cls.frame["y"] + spec("gc.header.height")
        vm.pointer(cls.frame["x"] + LEFT_PANE_CLICK[0], top + LEFT_PANE_CLICK[1], click=True)
        time.sleep(window.PANE_SETTLE)
        vm.pointer(*window.park(cls.frame))
        cls.picture = shot("splits")
        cls.backdrop = window.backdrop_grey(cls.picture, cls.frame)
        cls.floor = cls.frame["y"] + cls.frame["height"] - FLOOR_ROW
        cls.divider = window.seam_columns(cls.picture, cls.frame, cls.floor, spec("gs.divider.color.seam"))
        cls.top = top

    def test_divider_is_one_px_seam(self):
        self.assertEqual(len(self.divider), spec("gs.divider.vertical.width"), self.divider)

    def test_unfocused_pane_dims_to_84(self):
        right, up, width, height = DIM_AREA
        x = self.frame["x"] + self.frame["width"] - right
        y = self.frame["y"] + self.frame["height"] - up
        seen = self.picture.mean(x, y, width, height)
        want = blend(spec("gc.win.background.void"), 1 - spec("gs.unfocused-pane.opacity.css"), window_background(self.backdrop))
        self.assertTrue(near(seen, want, 3), f"{seen} against {want}")

    def test_unfocused_cursor_is_hollow(self):
        ffterm = load_surface("ffterm")
        cell = (ffterm["ffterm.session.cell.width"], ffterm["ffterm.session.cell.height"] - chart.setting("adjust-cell-height"))
        ring = blend(spec("gc.win.background.void"), 1 - spec("gs.unfocused-pane.opacity.css"), spec("gc.cursor.background.art"))
        left, reach = self.divider[0] + CURSOR_SEARCH[0], CURSOR_SEARCH[1]
        found = window.find_hollow_cell(self.picture, left, self.top, self.frame["x"] + self.frame["width"] - left, reach,
                                        ring, CURSOR_TOLERANCE, cell)
        self.assertIsNotNone(found, "no hollow cursor cell in the unfocused pane")
        inside = self.picture.pixel(found[0] + cell[0] // 2, found[1] + cell[1] // 2)
        self.assertFalse(close_to(inside, ring, CURSOR_TOLERANCE), inside)
        self.assertLess(luminance(inside), luminance(ring) - 20)

    def test_zoom_mark_prefixes_the_tab_title(self):
        vm.chord("ctrl", "shift", "ret")
        try:
            settle(lambda: any(w["caption"].startswith("🔍 ") for w in window.windows(f'w.resourceClass === "{window.APP_CLASS}"')),
                   "the zoom mark in the title")
        finally:
            vm.chord("ctrl", "shift", "ret")


class SplitMenu(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(window.unstage)
        cls.addClassCleanup(window.close_all)
        window.stage()
        cls.frame = window.open_window(CAPTION, splits_size(), command=window.IDLE_COMMAND)
        arrow = (cls.frame["x"] + window.pixels(spec("gc.header.padding").split()[3]) + spec("gc.newtab-button.arrow.x")
                 + spec("gc.newtab-button.arrow.size") // 2,
                 cls.frame["y"] + spec("gc.header.height") // 2)
        vm.pointer(*arrow, click=True)
        settle(lambda: window.windows("w.popupWindow"), "the split menu")
        cls.popup = window.windows("w.popupWindow")[0]
        time.sleep(window.PANE_SETTLE)
        vm.pointer(*window.park(cls.frame))
        cls.picture = shot("menu")
        cls.backdrop = window.backdrop_grey(cls.picture, cls.frame)
        cls.middle = cls.popup["x"] + cls.popup["width"] // 2
        cls.rows = [cls.popup["y"] + spec("gs.menu.padding") + spec("gs.menu.item.height") * n + spec("gs.menu.item.height") // 2
                    for n in range(4)]
        vm.pointer(cls.middle, cls.rows[3])
        time.sleep(window.PANE_SETTLE)
        cls.hover = shot("menu-hover")
        cls.glass = over(spec("gs.menu.background.gmenu"), window_background(cls.backdrop))

    def menu_body(self):
        half = window.brightness(self.backdrop) / 2
        middle = self.popup["y"] + self.popup["height"] // 2
        left = next(x for x in range(self.popup["x"], self.popup["x"] + 40) if luminance(self.picture.pixel(x, middle)) < half)
        column = [y for y in range(self.popup["y"], self.popup["y"] + self.popup["height"])
                  if luminance(self.picture.pixel(left + 20, y)) < half]
        return {"x": left, "y": column[0], "width": 0, "height": column[-1] - column[0] + 1}

    def test_menu_lists_the_four_splits(self):
        wanted = 4 * spec("gs.menu.item.height") + 2 * spec("gs.menu.padding")
        self.assertAlmostEqual(self.menu_body()["height"], wanted, delta=2, msg=self.popup)

    def test_menu_glass(self):
        seen = self.picture.pixel(self.middle, self.rows[0])
        self.assertTrue(near(seen, self.glass, 3), f"{seen} against {self.glass}")

    def test_hovered_row_is_rose(self):
        seen = self.hover.pixel(self.middle, self.rows[3])
        self.assertTrue(near(seen, over(spec("gs.menu.item.hover.background"), self.glass), 3), f"{seen} against {self.glass}")

    def test_menu_corners_are_10(self):
        fitted = window.corner_radius(self.picture, self.menu_body(), self.backdrop, self.glass, "left")
        self.assertAlmostEqual(fitted, spec("gs.menu.radius"), delta=2)


class Overview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(window.unstage)
        cls.addClassCleanup(window.close_all)
        window.stage()
        cls.frame = window.open_window(CAPTION, (spec("gs.overview.window.width"), spec("gs.overview.window.height")), tabs=TABS)
        vm.chord("ctrl", "shift", "a")
        time.sleep(window.OVERVIEW_SETTLE)
        vm.pointer(*window.park(cls.frame))
        cls.picture = shot("overview")

    def test_overview_background(self):
        seen = self.picture.mean(self.frame["x"] + 16, self.frame["y"] + self.frame["height"] // 2, 24, 24)
        self.assertTrue(near(seen, spec("gs.overview.background"), 2), seen)

    @unittest.expectedFailure
    def test_selected_card_is_ringed_in_arterial(self):
        gap = spec("gs.overview.card.selected.ring.gap-color")
        art = spec("gs.overview.card.selected.ring.color.art")
        edges = window.ring_edges(self.picture, self.frame, art, RING_TOLERANCE)
        self.assertEqual(len(edges), 2, edges)
        top, bottom = edges
        for edge in edges:
            self.assertAlmostEqual(len(edge), 2, delta=1, msg=edges)
        columns = [x for x in range(self.frame["x"], self.frame["x"] + self.frame["width"])
                   if close_to(self.picture.pixel(x, top[0]), art, RING_TOLERANCE)]
        centre = (columns[0] + columns[-1]) // 2
        for row in (top[-1] + 1, top[-1] + 2, bottom[0] - 1, bottom[0] - 2):
            colour = self.picture.pixel(centre, row)
            self.assertTrue(close_to(colour, gap, 3), f"row {row}: {colour}")

    def test_new_tab_pill_is_blood(self):
        height, bottom = spec("gs.overview.new-tab.height"), spec("gs.overview.new-tab.bottom")
        floor = self.frame["y"] + self.frame["height"]
        box = window.extent(self.picture, self.frame["x"], floor - PILL_REACH, self.frame["width"], PILL_REACH,
                            spec("gs.overview.new-tab.background.blood"), BLOOD_TOLERANCE)
        self.assertIsNotNone(box, "no blood pill above the window's bottom")
        left, top, right, last = box
        self.assertAlmostEqual(last - top + 1, height, delta=1, msg=box)
        self.assertAlmostEqual((left + right) / 2, self.frame["x"] + (self.frame["width"] - 1) / 2, delta=2, msg=box)
        self.assertAlmostEqual(floor - 1 - last, bottom, delta=2, msg=box)


class QuickTerminal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(window.close_all)

    def test_f12_is_registered(self):
        self.assertTrue(window.f12_registered())

    def test_f12_drops_the_quick_terminal(self):
        window.assert_quick_terminal(self)

    def test_quick_terminal_slides(self):
        loaded, supported = window.effect_state("slidingpopups")
        self.assertEqual(loaded, supported)
        self.assertEqual(vm.ssh("kreadconfig6 --file kwinrc --group Plugins --key slidingpopupsEnabled").stdout.strip(), "true")


if __name__ == "__main__":
    unittest.main()
