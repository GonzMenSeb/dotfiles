import math
import unittest

from generate import png, shadow
from generate.chart import load_surface

POPUP = shadow.parse(load_surface("tray")["tray.popup.shadow"])
SIGMA = POPUP.blur / 2


def alpha_at(tile, x, y):
    return tile.rgba[4 * (y * tile.width + x) + 3] / 255


def gaussian_mass_in_disc(radius, distance, sigma, steps=4000):
    start, width = distance - radius, 2 * radius / steps
    total = 0.0
    for i in range(steps):
        x = start + (i + 0.5) * width
        half_chord = math.sqrt(max(0.0, radius * radius - (x - distance) ** 2))
        density = math.exp(-x * x / (2 * sigma * sigma)) / (sigma * math.sqrt(2 * math.pi))
        total += density * math.erf(half_chord / (sigma * math.sqrt(2))) * width
    return total


def row(tile, y):
    return [alpha_at(tile, x, y) for x in range(tile.width)]


def corners_and_edges(t):
    return [t[f"shadow-{name}"] for name in ("topleft", "topright", "bottomleft", "bottomright", "top", "bottom", "left", "right")]


def drawn_by_kwin(t, pad, width, height, x, y):
    tl, tr, bl, br, top, bottom, left, right = corners_and_edges(t)
    u, v = x + pad.left, y + pad.top
    outer_width, outer_height = width + pad.left + pad.right, height + pad.top + pad.bottom
    corners = ((tl, 0, 0), (tr, outer_width - tr.width, 0), (bl, 0, outer_height - bl.height),
               (br, outer_width - br.width, outer_height - br.height))
    for tile, x0, y0 in corners:
        if x0 <= u < x0 + tile.width and y0 <= v < y0 + tile.height:
            return alpha_at(tile, u - x0, v - y0)
    edges = ((top, tl.width, 0, outer_width - tr.width, top.height),
             (bottom, bl.width, outer_height - bottom.height, outer_width - br.width, outer_height),
             (left, 0, tl.height, left.width, outer_height - bl.height),
             (right, outer_width - right.width, tr.height, outer_width, outer_height - br.height))
    for tile, x0, y0, x1, y1 in edges:
        if x0 <= u < x1 and y0 <= v < y1:
            return alpha_at(tile, min(u - x0, tile.width - 1), min(v - y0, tile.height - 1))
    return 0.0


def kwin_atlas(t):
    tl, tr, bl, br, top, bottom, left, right = corners_and_edges(t)
    inner_left, inner_top = max(tl.width, left.width, bl.width), max(tl.height, top.height, tr.height)
    width = inner_left + max(top.width, bottom.width) + max(tr.width, right.width, br.width)
    height = inner_top + max(left.height, right.height) + max(bl.height, bottom.height, br.height)
    atlas = [[0] * width for _ in range(height)]
    places = ((tl, 0, 0), (top, inner_left, 0), (tr, width - tr.width, 0), (left, 0, inner_top),
              (right, width - right.width, inner_top), (bl, 0, height - bl.height),
              (bottom, inner_left, height - bottom.height), (br, width - br.width, height - br.height))
    for tile, x0, y0 in places:
        for y in range(tile.height):
            for x in range(tile.width):
                atlas[y0 + y][x0 + x] = tile.rgba[4 * (y * tile.width + x) + 3]
    return atlas, inner_left, inner_top


class BoxShadow(unittest.TestCase):
    def test_parse_reads_the_css(self):
        self.assertEqual(POPUP, shadow.BoxShadow(18, 44, -8, 0.7, (0, 0, 0)))

    def test_popup_shadow_padding(self):
        self.assertEqual(shadow.padding(POPUP), shadow.Margins(18, 36, 54, 36))
        tooltip = shadow.parse(load_surface("widgets")["widgets.tooltip.shadow"])
        self.assertEqual(shadow.padding(tooltip), shadow.Margins(12, 20, 28, 20))

    def test_alpha_below_a_tall_box_is_the_css_gaussian(self):
        for d in (1, 10, 30, 50):
            expected = 0.7 * 0.5 * (1 + math.erf((10 - d) / (SIGMA * math.sqrt(2))))
            got = shadow.alpha(POPUP, (0, -math.inf, 2000, 0), 14, 1000, d)
            self.assertAlmostEqual(got, expected, delta=1e-3)

    def test_alpha_is_zero_inside_the_rounded_box(self):
        self.assertEqual(shadow.alpha(POPUP, (0, 0, 400, 300), 14, 200, 150), 0)
        self.assertEqual(shadow.alpha(POPUP, (0, 0, 400, 300), 14, 5, 5), 0)
        self.assertGreater(shadow.alpha(POPUP, (0, 0, 400, 300), 14, 1, 1), 0)

    def test_rounded_shadow_corner_is_lighter_than_a_square_one(self):
        crisp = shadow.BoxShadow(0, 4, 0, 1.0, (0, 0, 0))
        rounded = shadow.alpha(crisp, (0, 0, 400, 300), 14, -1, -1)
        square = shadow.alpha(crisp, (0, 0, 400, 300), 0, -1, -1)
        self.assertLess(rounded, square / 10)

    def test_shadow_corner_radius_grows_with_the_spread(self):
        spread = shadow.BoxShadow(0, 8, 4, 1.0, (0, 0, 0))
        one_sigma_out = 14 - (14 + 4 + 4) / math.sqrt(2)
        got = shadow.alpha(spread, (0, 0, 400, 300), 14, one_sigma_out, one_sigma_out)
        self.assertAlmostEqual(got, gaussian_mass_in_disc(radius=18, distance=22, sigma=4), delta=2e-3)


class Tiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tiles = shadow.tiles(POPUP, 14)

    def test_tiles_form_a_consistent_frame(self):
        t = self.tiles
        for corner, at_least in (("shadow-topleft", (50, 32)), ("shadow-bottomright", (50, 68))):
            self.assertGreaterEqual(t[corner].width, at_least[0], corner)
            self.assertGreaterEqual(t[corner].height, at_least[1], corner)
        self.assertEqual((t["shadow-top"].width, t["shadow-top"].height), (1, 32))
        self.assertEqual((t["shadow-left"].width, t["shadow-left"].height), (50, 1))
        self.assertEqual(alpha_at(t["shadow-topleft"], 49, 31), 0)

    def test_a_tall_window_shadow_drawn_by_kwin_is_the_css(self):
        width, height = 400, 300
        pad = shadow.padding(POPUP)
        pixels = [(x, y) for y in range(-pad.top, height + pad.bottom) for x in (-1, -20, width, width + 19)]
        pixels += [(x, y) for x in range(-pad.left, width + pad.right) for y in (-1, -10, height, height + 30)]
        for x, y in pixels:
            expected = shadow.alpha(POPUP, (0, 0, width, height), 14, x + 0.5, y + 0.5)
            self.assertAlmostEqual(drawn_by_kwin(self.tiles, pad, width, height, x, y), expected, delta=1 / 255, msg=(x, y))

    def test_kwin_filters_each_stretched_edge_tile_against_matching_texels(self):
        atlas, inner_left, inner_top = kwin_atlas(self.tiles)
        top, bottom, left, right = (self.tiles[f"shadow-{name}"] for name in ("top", "bottom", "left", "right"))
        height, width = len(atlas), len(atlas[0])
        rows = [*range(top.height), *range(height - bottom.height, height)]
        for y in rows:
            self.assertAlmostEqual(atlas[y][inner_left - 1], atlas[y][inner_left], delta=1, msg=f"left of row {y}")
            self.assertAlmostEqual(atlas[y][inner_left + 1], atlas[y][inner_left], delta=1, msg=f"right of row {y}")
        for x in [*range(left.width), *range(width - right.width, width)]:
            self.assertAlmostEqual(atlas[inner_top - 1][x], atlas[inner_top][x], delta=1, msg=f"above column {x}")
            self.assertAlmostEqual(atlas[inner_top + 1][x], atlas[inner_top][x], delta=1, msg=f"below column {x}")

    def test_tiles_mirror_left_and_right(self):
        t = self.tiles
        self.assertEqual(row(t["shadow-right"], 0), row(t["shadow-left"], 0)[::-1])
        for y in range(t["shadow-topleft"].height):
            self.assertEqual(row(t["shadow-topright"], y), row(t["shadow-topleft"], y)[::-1])
        for y in range(t["shadow-bottomleft"].height):
            self.assertEqual(row(t["shadow-bottomright"], y), row(t["shadow-bottomleft"], y)[::-1])

    def test_edge_tiles_are_the_css_gaussian_across_the_edge(self):
        shape_edge_inside_the_box = {"shadow-top": 18 + 8, "shadow-bottom": -18 + 8, "shadow-left": 8}
        outside_the_box = {"shadow-top": lambda i: 18 - i - 0.5, "shadow-bottom": lambda i: i + 0.5 - 14,
                           "shadow-left": lambda i: 36 - i - 0.5}
        for name, inset in shape_edge_inside_the_box.items():
            tile = self.tiles[name]
            for i in range(max(tile.width, tile.height)):
                outside = outside_the_box[name](i)
                expected = 0 if outside < 0 else 0.7 * 0.5 * math.erfc((outside + inset) / (SIGMA * math.sqrt(2)))
                got = alpha_at(tile, i, 0) if tile.height == 1 else alpha_at(tile, 0, i)
                self.assertAlmostEqual(got, expected, delta=0.5 / 255 + 1e-3, msg=f"{name} {i}")

    def test_tiles_are_straight_alpha_in_the_shadow_colour(self):
        for name, tile in self.tiles.items():
            self.assertEqual({tile.rgba[i:i + 3] for i in range(0, len(tile.rgba), 4)}, {bytes(POPUP.colour)}, name)


class Png(unittest.TestCase):
    def test_png_round_trip(self):
        self.assertEqual(png.decode(png.encode(2, 1, bytes(range(8)))), (2, 1, bytes(range(8))))

    def test_png_is_rgba_eight_bit(self):
        data = png.encode(3, 2, bytes(24))
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(data[12:26], b"IHDR" + (3).to_bytes(4, "big") + (2).to_bytes(4, "big") + bytes([8, 6]))


if __name__ == "__main__":
    unittest.main()
