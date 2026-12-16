import math
import re
import unittest
import xml.etree.ElementTree as ElementTree

from generate import greeter, panorama, png, shadow, symbolic
from generate.chart import load_surface
from generate.panorama import Screen, canvas_rect
from tests.unit.helpers import REPO

LOCK = load_surface("lock")
MENUS = load_surface("menus")
SVG = "{http://www.w3.org/2000/svg}"
OVERLAY = "rgba(6,5,6,.35)"
GLOW = "0 0 14px rgba(212,42,53,.75),0 0 3px #ff4545"


class Crop(unittest.TestCase):
    def test_crop_of_a_1280x720_stage_is_wallC(self):
        self.assertEqual(greeter.crop(1280, 720), ((2880 - 960) * 0.75, 0, 1920 * 0.75, 810))

    def test_crop_equals_04b_canvas_rect_for_a_lone_screen(self):
        scale = greeter.image_scale()
        for width, height in ((1920, 1080), (2560, 1080), (1080, 1920)):
            screen = Screen(0, 0, 0, width, height, 1)
            wanted = [value * scale for value in canvas_rect(screen, screen)]
            for got, expected in zip(greeter.crop(width, height), wanted):
                self.assertAlmostEqual(got, expected, msg=(width, height))

    def test_the_scale_comes_from_the_asset_header(self):
        self.assertEqual(greeter.jpeg_width(panorama.PANORAMA), 4320)
        self.assertEqual(greeter.image_scale(), 4320 / LOCK["lock.wallpaper.image.width"])


class Backdrop(unittest.TestCase):
    def test_reference_backdrop_stacks_floor_image_grain_overlay(self):
        svg = greeter.reference_backdrop_svg(1920, 1080, OVERLAY)
        ElementTree.fromstring(svg)
        markers = (f'fill="{LOCK["lock.wallpaper.floor_fill"]}"', "<image ", 'fill="url(#grain0)"', f'fill="{OVERLAY}"')
        positions = [svg.index(marker) for marker in markers]
        self.assertEqual(positions, sorted(positions))
        image = re.search(r"<image [^>]*/>", svg).group()
        self.assertEqual(re.findall(r'\bopacity="([^"]*)"', image), ["0.6"])
        self.assertLess(svg.index(f'fill="{OVERLAY}"'), svg.rindex("</svg>"))

    def test_grain_tile_matches_the_chart_filter(self):
        svg = greeter.grain_svg()
        root = ElementTree.fromstring(svg)
        turbulence = root.find(f"{SVG}filter/{SVG}feTurbulence")
        self.assertEqual((turbulence.get("baseFrequency"), turbulence.get("numOctaves"), turbulence.get("stitchTiles")),
                         ("0.9", "2", "stitch"))
        self.assertEqual(root.find(f"{SVG}filter/{SVG}feColorMatrix").get("values"), "0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 0 0 0 1 0")
        self.assertEqual((root.get("width"), root.get("height")), ("160", "160"))


class Glyphs(unittest.TestCase):
    def test_avatar_glyph_keeps_the_chart_stroke(self):
        svg = greeter.glyph("user", "#d9cfcf", 1.2)
        self.assertIn('stroke-width="1.2"', svg)
        self.assertIn('stroke="#d9cfcf"', svg)

    def test_the_offline_glyph_is_drawn_from_the_derived_set(self):
        self.assertIn("<path", greeter.glyph(greeter.OFFLINE, "#8f8589"))

    def test_network_glyph_table(self):
        got = {name: greeter.network_glyph(name) for name in (
            "network-wired-activated", "network-wireless-100", "network-wireless-80", "network-wireless-60",
            "network-wireless-40", "network-wireless-20", "network-wireless-0", "network-mobile-60-lte",
            "network-unavailable", "network-wired-disconnected", "network-flightmode-on")}
        self.assertEqual(got["network-wired-activated"], "net")
        self.assertEqual((got["network-wireless-100"], got["network-wireless-80"]), ("wifi", "wifi"))
        self.assertEqual((got["network-wireless-60"], got["network-wireless-40"]), ("wifi2", "wifi2"))
        self.assertEqual((got["network-wireless-20"], got["network-wireless-0"]), ("wifi1", "wifi1"))
        self.assertEqual(got["network-mobile-60-lte"], "net")
        for offline in ("network-unavailable", "network-wired-disconnected", "network-flightmode-on"):
            self.assertEqual(got[offline], greeter.OFFLINE)
        self.assertIn("network-offline", symbolic.NAMES[f"ichor-{greeter.OFFLINE}"])
        self.assertIn(f"ichor-{greeter.OFFLINE}", symbolic.glyphs())


def alpha_at(data, x, y):
    width, _, rgba = png.decode(data)
    return rgba[4 * (y * width + x) + 3]


class BoxShadow(unittest.TestCase):
    def test_colon_glow_alpha_follows_the_css(self):
        data, margins = greeter.box_shadow_png(7, 7, 3.5, LOCK["lock.clock.colon.dot_glow"], LOCK["lock.clock.colon.dot_color"])
        self.assertEqual(margins, shadow.Margins(14, 14, 14, 14))
        width, height, rgba = png.decode(data)
        self.assertEqual((width, height), (35, 35))
        centre = 4 * (17 * width + 17)
        self.assertEqual(rgba[centre:centre + 4].hex(), "d42a35ff")
        box = (14, 14, 21, 21)
        layers = [shadow.BoxShadow(0, 14, 0, 0.75, (212, 42, 53)), shadow.BoxShadow(0, 3, 0, 1.0, (255, 69, 69))]
        for x in (24, 28, 31):
            clear = 1.0
            for layer in layers:
                clear *= 1 - shadow.alpha(layer, box, 3.5, x + 0.5, 17.5)
            self.assertAlmostEqual(alpha_at(data, x, 17), round(255 * (1 - clear)), delta=1, msg=x)

    def test_the_first_listed_shadow_paints_on_top(self):
        data, _ = greeter.box_shadow_png(10, 10, 0, "0 0 4px rgba(255,0,0,1),0 0 4px rgba(0,0,255,1)")
        width, _, rgba = png.decode(data)
        edge = 4 * (9 * width + 2)
        self.assertGreater(rgba[edge], rgba[edge + 2])

    def test_pill_shadow_matches_the_css_and_leaves_the_box_clear(self):
        css = LOCK["lock.glass.shadow"]
        data, margins = greeter.box_shadow_png(120, 44, 22, css)
        self.assertEqual(margins, shadow.Margins(18, 36, 54, 36))
        width, _, rgba = png.decode(data)
        layer = greeter.layers(css)[0]
        box = (36, 18, 156, 62)
        for x, y in ((60, 80), (100, 70), (20, 40), (170, 90), (96, 30)):
            self.assertAlmostEqual(alpha_at(data, x, y), round(255 * shadow.alpha(layer, box, 22, x + 0.5, y + 0.5)), delta=1, msg=(x, y))
        self.assertEqual(alpha_at(data, 96, 40), 0)

    def test_the_inset_highlight_is_not_a_drop_shadow(self):
        self.assertEqual(len(greeter.layers(LOCK["lock.glass.shadow"])), 1)
        self.assertEqual(greeter.glass_highlight(), "rgba(255,255,255,.04)")

    def test_horizontal_offsets_are_refused(self):
        with self.assertRaises(ValueError):
            greeter.layers("4px 0 8px rgba(0,0,0,.5)")


class Metrics(unittest.TestCase):
    DIRECT = {"floor": "lock.wallpaper.floor_fill", "grainOpacity": "lock.grain.opacity", "grainTile": "lock.grain.tile_size",
              "cropSliceHeight": "lock.wallpaper.slice_height", "glassFill": "lock.glass.background.gpop",
              "glassBorder": "lock.glass.border_color.gline", "glassBlur": "lock.glass.blur", "glassSaturate": "lock.glass.saturate",
              "glassRadius": "lock.glass.radius", "fontFamily": "lock.stage.font_family", "stageLineHeight": "lock.stage.line_height",
              "ghostWidth": "lock.corner_right.button.width", "ghostHeight": "lock.button.height", "ghostRadius": "lock.button.radius",
              "ghostColour": "lock.corner_right.button.color.bone"}
    MENU = {"menuFill": "menus.menu.background", "menuRadius": "menus.menu.radius", "menuPadding": "menus.menu.padding",
            "menuRowHeight": "menus.row.height", "menuRowRadius": "menus.row.radius", "menuRowGap": "menus.row_item.gap",
            "menuRowSize": "menus.row_item.font_size", "menuRowColour": "menus.row_item.color_bone",
            "menuHoverFill": "menus.row_hover.background", "menuHoverColour": "menus.row_hover.color_ivory"}

    def test_metrics_read_only_entries(self):
        metrics = greeter.common_metrics()
        for key, entry in self.DIRECT.items():
            self.assertEqual(metrics[key], LOCK[entry], key)
        for key, entry in self.MENU.items():
            self.assertEqual(metrics[key], MENUS[entry], key)

    def test_computed_metrics_follow_their_entries(self):
        metrics = greeter.common_metrics()
        low, high = LOCK["lock.wallpaper.center_monitor_x_range"].split("..")
        self.assertEqual(metrics["cropCentre"], (int(low) + int(high)) / 2)
        self.assertEqual(metrics["imageScale"], 0.75)
        self.assertIn(metrics["glassHighlight"], LOCK["lock.glass.shadow"])
        self.assertIn(f'inset 0 {metrics["glassHighlightWidth"]}px 0 {metrics["glassHighlight"]}', LOCK["lock.glass.shadow"])
        self.assertTrue(LOCK["lock.glass.border"].startswith(f'{metrics["glassBorderWidth"]}px '))
        self.assertEqual(metrics["menuRowPadding"], int(re.search(r"(\d+)px", MENUS["menus.row_item.padding"]).group(1)))

    def test_padding_shorthand(self):
        self.assertEqual(greeter.padding_of("0 6px 0 18px"), (0, 6, 0, 18))
        self.assertEqual(greeter.padding_of("0 10px"), (0, 10, 0, 10))
        self.assertEqual(greeter.padding_of("5px"), (5, 5, 5, 5))


class LoginMetrics(unittest.TestCase):
    def test_login_metrics_are_the_charts(self):
        metrics = greeter.login_metrics()
        self.assertEqual((metrics["fieldRing"], metrics["fieldRingWidth"]), ("rgba(212,42,53,.18)", 3))
        self.assertEqual((metrics["columnTop"], metrics["avatarRingOuterWidth"], metrics["avatarRingInnerWidth"]), (180, 7, 2))
        self.assertEqual((metrics["fieldPaddingLeft"], metrics["fieldPaddingRight"]), (18, 6))
        self.assertEqual(metrics["dateFormat"], greeter.QT_DATE_FORMATS["login"])

    def test_the_avatar_gradient_is_the_css_radial_gradient(self):
        metrics = greeter.login_metrics()
        size = LOCK["lock.login.avatar.size"]
        self.assertAlmostEqual(metrics["avatarCentreX"], 0.35 * size)
        self.assertAlmostEqual(metrics["avatarCentreY"], 0.30 * size)
        farthest = math.hypot(size - 0.35 * size, size - 0.30 * size)
        self.assertAlmostEqual(metrics["avatarGradientRadius"], 0.70 * farthest, places=2)

    def test_the_avatar_shadow_follows_the_css_outside_the_disc_and_is_clear_inside(self):
        data, margins = greeter.avatar_shadow()
        width, height, _ = png.decode(data)
        size = LOCK["lock.login.avatar.size"]
        self.assertEqual((width, height), (margins.left + size + margins.right, margins.top + size + margins.bottom))
        self.assertEqual((margins.left, margins.top), (greeter.login_metrics()["avatarShadowLeft"], greeter.login_metrics()["avatarShadowTop"]))
        box = (margins.left, margins.top, margins.left + size, margins.top + size)
        layer = greeter.layers(LOCK["lock.login.avatar.shadow"])[0]
        self.assertEqual(alpha_at(data, margins.left + size // 2, margins.top + size // 2), 0)
        for x, y in ((margins.left + size // 2, margins.top + size + 10), (margins.left + 5, margins.top + size + 25)):
            self.assertAlmostEqual(alpha_at(data, x, y), round(255 * shadow.alpha(layer, box, size / 2, x + 0.5, y + 0.5)), delta=1, msg=(x, y))


class LockMetrics(unittest.TestCase):
    def test_lock_metrics_are_the_charts(self):
        metrics = greeter.lock_metrics()
        self.assertAlmostEqual(metrics["digitTracking"], -4.34, delta=0.001)
        self.assertAlmostEqual(metrics["dateTracking"], 4.08, delta=0.001)
        self.assertEqual((metrics["colonPeriod"], metrics["colonFrom"], metrics["colonTo"]), (1000, 1.0, 0.45))
        self.assertEqual((metrics["hairlineWidth"], metrics["pillFill"]), (170, "rgba(18,16,20,.7)"))

    def test_gradient_stops_follow_the_css_and_the_flat_colour_is_the_middle(self):
        metrics = greeter.lock_metrics()
        self.assertEqual(metrics["hoursStops"], [(0.0, "#f2ebe9"), (0.5, "#e4dad9"), (1.0, "#9a8f93")])
        self.assertEqual(metrics["minutesStops"], [(0.0, "#a99ea2"), (1.0, "#6a6166")])
        self.assertEqual(metrics["hoursFlat"], "#e4dad9")
        self.assertEqual(metrics["minutesFlat"], "#8a8084")

    def test_gradient_at_interpolates_between_the_surrounding_stops(self):
        stops = greeter.gradient_stops("linear-gradient(180deg,#000000 0%,#646464 50%,#ffffff 100%)")
        self.assertEqual(greeter.gradient_at(stops, 0.25), "#323232")
        self.assertEqual(greeter.gradient_at(stops, 1.0), "#ffffff")

    def test_the_hairline_fades_to_its_own_colour_at_zero_alpha(self):
        self.assertEqual(greeter.lock_metrics()["hairlineEdge"], "rgba(212,42,53,0)")

    def test_the_hint_names_the_methods_the_chart_names(self):
        metrics = greeter.lock_metrics()
        self.assertEqual(metrics["hintMethods"], "fingerprint or password")
        self.assertEqual(metrics["hintPasswordOnly"], "password")

    def test_the_glow_and_pill_shadow_margins_match_their_images(self):
        metrics = greeter.lock_metrics()
        _, glow = greeter.colon_glow()
        _, pill = greeter.lock_pill_shadow()
        self.assertEqual((metrics["colonGlow"], metrics["pillShadowLeft"], metrics["pillShadowTop"]), (glow.left, pill.left, pill.top))


class LockCorners(unittest.TestCase):
    def test_corner_metrics_are_the_charts(self):
        metrics = greeter.lock_metrics()
        self.assertEqual((metrics["cornerLeft"], metrics["cornerLeftBottom"], metrics["cornerGap"], metrics["cornerIconSize"]), (28, 24, 18, 15))
        self.assertEqual((metrics["cornerRight"], metrics["cornerRightBottom"], metrics["cornerRightGap"], metrics["cornerButtonIconSize"]),
                         (28, 20, 6, 16))
        self.assertEqual(metrics["menuIconSize"], MENUS["menus.icon.size"])

    def test_the_prefix_table_the_qml_walks_agrees_with_network_glyph(self):
        metrics = greeter.lock_metrics()

        def looked_up(icon):
            return next((glyph for prefix, glyph in metrics["networkGlyphs"].items() if icon.startswith(prefix)), metrics["networkOffline"])

        for icon in ("network-wired-activated", "network-wireless-100", "network-wireless-80", "network-wireless-60", "network-wireless-40",
                     "network-wireless-20", "network-wireless-0", "network-mobile-60-lte", "network-mobile-0", "network-mobile-100-5g",
                     "network-unavailable", "network-wired-disconnected", "network-wireless-disconnected", "network-wireless-bluetooth-symbolic",
                     "network-flightmode-on", "network-mobile-available"):
            self.assertEqual(looked_up(icon), greeter.network_glyph(icon), icon)

    def test_every_glyph_the_lock_screen_can_choose_is_baked(self):
        baked = set(greeter.lock_glyphs())
        metrics = greeter.lock_metrics()
        self.assertGreaterEqual(baked, {*metrics["networkGlyphs"].values(), metrics["networkOffline"], "kbd", "user", "moon", "power", "chev",
                                        "menu-restart", "menu-restart-hot", "menu-power", "menu-power-hot"})


class CommonQml(unittest.TestCase):
    def test_common_qml_uses_only_metrics_the_generator_provides(self):
        used = {key for qml in (REPO / "greeters" / "common").glob("*.qml") for key in re.findall(r"\bMetrics\.(\w+)", qml.read_text())}
        self.assertLessEqual(used, set(greeter.common_metrics()))

    def test_every_common_type_is_a_qml_file_named_for_its_type(self):
        names = {path.stem for path in (REPO / "greeters" / "common").glob("*.qml")}
        self.assertEqual(names, {"Backdrop", "CssText", "GhostButton", "GlassMenu", "GlassPill", "Glyph", "Shake"})


class Cli(unittest.TestCase):
    def test_grain_and_reference_backdrop_print_svg(self):
        import subprocess
        import sys
        for args in (["--grain"], ["--reference-backdrop", "1280", "720", OVERLAY]):
            result = subprocess.run([sys.executable, "-m", "generate.greeter", *args], cwd=REPO, capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
            ElementTree.fromstring(result.stdout)


if __name__ == "__main__":
    unittest.main()
