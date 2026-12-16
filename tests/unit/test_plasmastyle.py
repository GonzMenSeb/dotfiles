import base64
import configparser
import filecmp
import functools
import json
import math
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from generate import look, plasmastyle, png, shadow
from generate.chart import js_object, load_surface
from tests.unit.helpers import REPO

SIDES = ("top", "right", "bottom", "left")
PARTS = ("topleft", "top", "topright", "left", "center", "right", "bottomleft", "bottom", "bottomright")
XLINK = "{http://www.w3.org/1999/xlink}href"
DIALOGS = ("dialogs/background", "solid/dialogs/background")
TOOLTIPS = ("widgets/tooltip", "solid/widgets/tooltip")
TAB_EDGES = ("north", "south", "east", "west")
CHECK = js_object("desktop.html", "I")["check"]


def named(prefix, name):
    return f"{prefix}-{name}" if prefix else name


def FRAME(prefix):
    return {named(prefix, part) for part in PARTS}


def MASK(prefix):
    return {f"mask-{name}" for name in FRAME(prefix)}


def HINTS(prefix):
    return {named(prefix, f"hint-{side}-margin") for side in SIDES}


def INSETS(prefix):
    return {named(prefix, f"hint-{side}-inset") for side in SIDES}


REQUIRED = {
    "widgets/panel-background": FRAME("") | MASK("") | HINTS("") | {"thick-center"} | HINTS("thick"),
    "widgets/tabbar": set().union(*(FRAME(f"{d}-active-tab") | HINTS(f"{d}-active-tab") for d in TAB_EDGES)),
    "widgets/tooltip": FRAME("") | MASK("") | HINTS(""),
    "solid/widgets/tooltip": FRAME("") | MASK("") | HINTS("") | FRAME("shadow") | {f"shadow-hint-{s}-margin" for s in SIDES},
    "widgets/button": set().union(*(FRAME(p) | HINTS(p) for p in ("normal", "hover", "pressed", "focus", "toolbutton-hover",
                                                                   "toolbutton-pressed", "toolbutton-focus", "shadow"))) | MASK("normal"),
    "widgets/lineedit": set().union(*(FRAME(p) | HINTS(p) for p in ("base", "hover", "focus", "focusframe"))) | {"hint-focus-over-base"},
    "widgets/scrollbar": set().union(*(FRAME(p) | INSETS(p) for p in ("background-vertical", "background-horizontal", "slider",
                                                                       "mouseover-slider"))) | {"hint-scrollbar-size"},
    "widgets/slider": FRAME("groove") | FRAME("groove-highlight") | {"hint-handle-size"}
                      | {f"{o}-slider-{e}" for o in ("horizontal", "vertical") for e in ("handle", "shadow", "hover", "focus")},
    "widgets/switch": {f"{s}-{p}" for s in ("inactive", "active") for p in ("left", "center", "right")}
                      | {"handle", "handle-active", "handle-hover", "handle-pressed", "handle-shadow", "handle-focus",
                         "hint-bar-size", "hint-stretch-borders"},
    "widgets/bar_meter_horizontal": FRAME("bar-inactive") | FRAME("bar-active") | {"hint-bar-size"},
    "widgets/viewitem": FRAME("normal") | FRAME("hover") | FRAME("selected") | FRAME("selected+hover"),
    "widgets/listitem": set().union(*(FRAME(p) | HINTS(p) for p in ("normal", "hover", "pressed", "section"))),
    "widgets/line": {"horizontal-line", "vertical-line"},
    "widgets/radiobutton": {"normal", "checked", "hover", "focus", "shadow", "symbol", "hint-size"},
    "widgets/checkmarks": {"checkbox", "radiobutton"},
    "widgets/plasmoidheading": FRAME("header") | FRAME("footer") | HINTS("") | {"hint-stretch-borders"},
}


@functools.cache
def files():
    return plasmastyle.files()


def local(tag):
    return tag.rsplit("}", 1)[-1]


class Style:
    def __init__(self, text):
        self.root = ET.fromstring(text)
        self.by_id = {e.get("id"): e for e in self.root.iter() if e.get("id")}

    def ids(self):
        return set(self.by_id)

    def shapes(self, id):
        element = self.by_id[id]
        return [element] if local(element.tag) in ("rect", "image") else list(element)

    def box(self, id):
        first = next(e for e in self.shapes(id) if local(e.tag) in ("rect", "image"))
        return float(first.get("width")), float(first.get("height"))

    def painted(self, id):
        return [e for e in self.shapes(id) if "fill:" in (e.get("style") or "")]

    def paints(self, id):
        pairs = []
        for child in self.painted(id):
            style = dict(item.split(":", 1) for item in child.get("style").split(";") if item)
            colour = child.get("class") if style["fill"] == "currentColor" else style["fill"]
            pairs.append((colour, float(style.get("fill-opacity", "1"))))
        return pairs

    def paint(self, id):
        return self.paints(id)[0]

    def images(self, id):
        return [e for e in self.shapes(id) if local(e.tag) == "image"]

    def circles(self, id):
        return [(float(e.get("cx")), float(e.get("cy")), float(e.get("r")), pair)
                for e, pair in zip(self.painted(id), self.paints(id)) if local(e.tag) == "circle"]

    def valid_hint(self, name, axis):
        hint = self.by_id.get(name)
        if hint is None or not (float(hint.get("width")) > 0 and float(hint.get("height")) > 0):
            return None
        return round(float(hint.get(axis)), 3)

    def margin(self, prefix, side):
        """FrameSvg reads a hint only when its rect is valid, else the edge element's size (ksvg framesvg.cpp:946-1030)."""
        axis = "width" if side in ("left", "right") else "height"
        hinted = self.valid_hint(named(prefix, f"hint-{side}-margin"), axis)
        if hinted is not None:
            return hinted
        edge = named(prefix, side)
        return round(self.box(edge)[0 if axis == "width" else 1], 3) if edge in self.by_id else 0

    def margins(self, prefix):
        return [self.margin(prefix, side) for side in SIDES]

    def inset(self, prefix, side):
        return self.valid_hint(named(prefix, f"hint-{side}-inset"), "width" if side in ("left", "right") else "height")

    def tile(self, id):
        uri = self.images(id)[0].get(XLINK)
        return png.decode(base64.b64decode(uri.split(",", 1)[1]))


def outline(shape):
    return local(shape.tag), {k: v for k, v in shape.attrib.items() if k not in ("class", "style")}


def arcs(path_data):
    current, found = None, []
    for command, values in re.findall(r"([MLAZ])([^MLAZ]*)", path_data):
        numbers = [float(n) for n in re.findall(r"-?[\d.]+", values)]
        if command == "A":
            radius, _, _, large, sweep, x, y = numbers
            half_x, half_y = (current[0] - x) / 2, (current[1] - y) / 2
            reach = math.sqrt(max(0.0, radius * radius / (half_x * half_x + half_y * half_y) - 1))
            reach *= 1 if large != sweep else -1
            centre = ((current[0] + x) / 2 + reach * half_y, (current[1] + y) / 2 - reach * half_x)
            found.append((radius, tuple(round(c, 3) for c in centre)))
        if numbers:
            current = numbers[-2:]
    return found


def style(path):
    return Style(files()[path + ".svg"])


def alpha_at(tile, x, y):
    width, _, rgba = tile
    return rgba[4 * (y * width + x) + 3] / 255


def blend(top, alpha, bottom):
    return [alpha * t + (1 - alpha) * b for t, b in zip(look.channels(top)[0], look.channels(bottom)[0])]


def points(path_data):
    x = y = 0
    found = []
    for command, values in re.findall(r"([MLml])([^MLml]*)", path_data):
        numbers = [float(n) for n in re.findall(r"-?[\d.]+", values)]
        for dx, dy in zip(numbers[::2], numbers[1::2]):
            x, y = (x + dx, y + dy) if command.islower() else (dx, dy)
            found.append((x, y))
    return found


def built(test):
    directory = tempfile.TemporaryDirectory(prefix="ichor-style-")
    test.addCleanup(directory.cleanup)
    target = Path(directory.name) / plasmastyle.THEME
    plasmastyle.build(target)
    return target


def written(target):
    return sorted(str(p.relative_to(target)) for p in target.rglob("*") if p.is_file())


class Theme(unittest.TestCase):
    def test_metadata_names_the_directory_and_api(self):
        metadata = json.loads((built(self) / "metadata.json").read_text())
        self.assertEqual(plasmastyle.THEME, "ichor")
        self.assertEqual(metadata["KPlugin"]["Id"], "ichor")
        self.assertEqual(metadata["X-Plasma-API"], "5.0")

    def test_theme_plasmarc_has_no_adaptive_transparency_or_contrast(self):
        target = built(self)
        plasmarc = configparser.ConfigParser()
        plasmarc.read(target / "plasmarc")
        self.assertEqual(plasmarc.sections(), ["BlurBehindEffect"])
        self.assertEqual(dict(plasmarc["BlurBehindEffect"]), {"enabled": "true"})
        self.assertFalse((target / "colors").exists())

    def test_build_writes_every_file_and_replaces_the_target(self):
        target = built(self)
        (target / "stale.svg").write_text("<svg/>")
        plasmastyle.build(target)
        self.assertEqual(written(target), sorted(set(files()) | {"metadata.json", "plasmarc"}))
        self.assertTrue({"dialogs/background.svg", "solid/dialogs/background.svg"} <= set(files()))

    def test_cli_builds_the_theme(self):
        directory = tempfile.TemporaryDirectory(prefix="ichor-style-cli-")
        self.addCleanup(directory.cleanup)
        target = Path(directory.name) / plasmastyle.THEME
        subprocess.run([sys.executable, "-m", "generate.plasmastyle", "--build", str(target)], cwd=REPO, check=True)
        reference = built(self)
        self.assertEqual(written(target), written(reference))
        _, mismatch, errors = filecmp.cmpfiles(target, reference, written(target), shallow=False)
        self.assertEqual((mismatch, errors), ([], []))

    def test_build_is_deterministic(self):
        first, second = built(self), built(self)
        self.assertEqual(written(first), written(second))
        _, mismatch, errors = filecmp.cmpfiles(first, second, written(first), shallow=False)
        self.assertEqual((mismatch, errors), ([], []))


def rows(settings):
    return [(s.file, s.group, s.key, s.value) for s in settings]


class Settings(unittest.TestCase):
    def test_style_settings_follow_the_chart(self):
        self.assertEqual(rows(plasmastyle.settings()), [
            ("plasmarc", "Theme", "name", "ichor"),
            ("plasmarc", "OSD", "Enabled", "true"),
            ("plasmarc", "OSD", "kbdLayoutChangedEnabled", "true"),
            ("plasmanotifyrc", "Notifications", "PopupPosition", "TopRight"),
            ("plasmanotifyrc", "Notifications", "PopupTimeout", "6000"),
            ("plasmanotifyrc", "Notifications", "ShowPopupTimeout", "false"),
        ])

    def test_night_color_follows_the_power_popup(self):
        self.assertEqual(rows(plasmastyle.night_color()), [
            ("kwinrc", "NightColor", "Active", "true"),
            ("kwinrc", "NightColor", "Mode", "DarkLight"),
            ("kwinrc", "NightColor", "NightTemperature", "3400"),
        ])

    def test_cli_writes_each_table(self):
        for flag, settings in (("--settings", plasmastyle.settings()), ("--night-color", plasmastyle.night_color())):
            printed = subprocess.run([sys.executable, "-m", "generate.plasmastyle", flag], cwd=REPO, capture_output=True,
                                     text=True, check=True).stdout
            self.assertEqual(printed, "".join("\t".join(row) + "\n" for row in rows(settings)), flag)


class Spec(unittest.TestCase):
    def same(self, *values):
        self.assertEqual(len(set(values)), 1, values)

    def test_spec_glass_keys_agree(self):
        tray, notify = load_surface("tray"), load_surface("notify")
        launcher, geometry = load_surface("launcher"), load_surface("geometry")
        self.same(tray["tray.popup.background"], notify["notify.toast.background"], launcher["launcher.glass.background.gpop"],
                  geometry["geometry.glass.tint.popup.color"])
        self.same(tray["tray.popup.radius"], notify["notify.toast.radius"], launcher["launcher.glass.radius"],
                  geometry["geometry.radius.popup"], geometry["geometry.radius.osd"], notify["notify.osd.radius_rule"])
        self.same(tray["tray.popup.shadow"], notify["notify.toast.shadow"], geometry["geometry.glass.mock.shadow"])

    def test_osd_radius_conflict_is_ruled(self):
        conflicts = {c["topic"]: c for c in json.loads((REPO / "spec" / "conflicts.json").read_text())}
        ruling = conflicts["osd radius"]["ruling"]
        self.assertIn("radius ladder", ruling)
        self.assertIn("D8", ruling)


class Dialog(unittest.TestCase):
    def test_dialog_glass_follows_the_chart(self):
        svg = style("dialogs/background")
        self.assertEqual(svg.paint("center"), ("ColorScheme-Background", 0.8))
        self.assertEqual(svg.box("topleft"), (14, 14))
        self.assertIn(("#f2ebe9", 0.08), svg.paints("top"))
        self.assertIn(("#ffffff", 0.04), svg.paints("top"))
        self.assertNotIn(("#ffffff", 0.04), svg.paints("bottom"))
        self.assertEqual([svg.box(f"hint-{side}-margin") for side in SIDES], [(8, 8)] * 4)
        self.assertEqual([svg.box(f"hint-{side}-inset") for side in SIDES], [(1, 1)] * 4)
        self.assertTrue(FRAME("") | MASK("") <= svg.ids())

    def test_highlight_follows_the_top_arc_only(self):
        svg = style("dialogs/background")
        highlight = ("#ffffff", 0.04)
        self.assertEqual([highlight in svg.paints(part) for part in PARTS],
                         [part in ("topleft", "top", "topright") for part in PARTS])

    def test_ring_runs_round_every_border_part(self):
        svg = style("dialogs/background")
        self.assertEqual([("#f2ebe9", 0.08) in svg.paints(part) for part in PARTS], [part != "center" for part in PARTS])

    def test_corner_arcs_are_centred_on_the_inner_corner(self):
        for path in DIALOGS:
            svg = style(path)
            for part in ("topleft", "topright", "bottomleft", "bottomright"):
                span = svg.by_id[part][0]
                x, y, w, h = (float(span.get(k)) for k in ("x", "y", "width", "height"))
                inner = (x + w if part.endswith("left") else x, y + h if part.startswith("top") else y)
                below = (inner[0], inner[1] + 1)
                fill, *overlays = [arcs(shape.get("d")) for shape in svg.painted(part)]
                ring = [(14, inner), (13, inner)]
                highlight = [(13, inner), (13, below)] if path == "dialogs/background" and part.startswith("top") else []
                self.assertEqual(fill, [(14, inner)], f"{path} {part}")
                self.assertEqual(sorted(sum(overlays, [])), sorted(ring + highlight), f"{path} {part}")

    def test_masks_are_the_fill_shapes_opaque(self):
        for path in DIALOGS:
            svg = style(path)
            for part in PARTS:
                self.assertEqual([opacity for _, opacity in svg.paints(f"mask-{part}")], [1.0], f"{path} {part}")
                self.assertEqual(outline(svg.painted(f"mask-{part}")[0]), outline(svg.painted(part)[0]), f"{path} {part}")

    def test_dialog_shadow_tiles_are_the_sampled_css(self):
        expected = shadow.tiles(shadow.parse(load_surface("tray")["tray.popup.shadow"]), 14)
        for path in DIALOGS:
            svg = style(path)
            margins = [svg.box(f"shadow-hint-{side}-margin") for side in SIDES]
            self.assertEqual(margins, [(18, 18), (36, 36), (54, 54), (36, 36)], path)
            self.assertEqual({name for name in svg.ids() if name.startswith("shadow-") and "hint" not in name}, set(expected))
            for name, tile in expected.items():
                images = svg.images(name)
                self.assertEqual(len(images), 1, name)
                uri = images[0].get(XLINK)
                self.assertTrue(uri.startswith("data:image/png;base64,"), name)
                self.assertEqual(png.decode(base64.b64decode(uri.split(",", 1)[1])), (tile.width, tile.height, tile.rgba), name)
                self.assertEqual(svg.box(name), (tile.width, tile.height))

    def test_solid_dialog_is_opaque_with_a_seam(self):
        svg = style("solid/dialogs/background")
        self.assertEqual(svg.paint("center"), ("ColorScheme-Background", 1.0))
        self.assertIn(("#2e292f", 1.0), svg.paints("top"))
        self.assertNotIn(("#ffffff", 0.04), [pair for name in svg.ids() for pair in svg.paints(name)])
        self.assertEqual(svg.box("topleft"), (14, 14))
        self.assertEqual([svg.box(f"hint-{side}-margin") for side in SIDES], [(8, 8)] * 4)


class Scheme(unittest.TestCase):
    def test_scheme_classes_resolve_to_the_chart_colour(self):
        geometry, widgets = load_surface("geometry"), load_surface("widgets")
        chart = {
            "ColorScheme-Background": ("Colors:Window", "BackgroundNormal", geometry["geometry.glass.tint.popup.color"]),
            "ColorScheme-ViewBackground": ("Colors:View", "BackgroundNormal", geometry["geometry.glass.tint.bar.color"]),
            "ColorScheme-TooltipBackground": ("Colors:Tooltip", "BackgroundNormal", widgets["widgets.tooltip.background"]),
            "ColorScheme-Text": ("Colors:Window", "ForegroundNormal", look.palette()["bone"]),
        }
        scheme = configparser.ConfigParser(interpolation=None)
        scheme.optionxform = str
        scheme.read_string(look.colors())
        used = set()
        for path, text in files().items():
            classes = set(re.findall(r'class="([^"]+)"', text))
            used |= classes
            sheet = re.search(r'<style type="text/css" id="current-color-scheme">(.*?)</style>', text, re.S)
            self.assertIsNotNone(sheet, path)
            for name in classes:
                group, key, colour = chart[name]
                self.assertEqual(scheme[group][key], look.rgb(colour), name)
                hex_colour = "#" + "".join(f"{c:02x}" for c in look.channels(colour)[0])
                self.assertIn(f".{name}{{color:{hex_colour};}}", sheet.group(1), path)
        self.assertIn("ColorScheme-Background", used)
        self.assertEqual(used - set(chart), set())


class Form(unittest.TestCase):
    def test_every_element_is_a_group_led_by_an_unpainted_span(self):
        for path, text in files().items():
            svg = Style(text)
            self.assertFalse(any(e.get("transform") for e in svg.root.iter()), path)
            for name, element in svg.by_id.items():
                where = f"{path} {name}"
                if name == "current-color-scheme":
                    continue
                if "hint-" in name:
                    self.assertEqual(local(element.tag), "rect", where)
                    if name.endswith(("-margin", "-inset")):
                        self.assertEqual(element.get("width"), element.get("height"), where)
                    continue
                self.assertEqual(local(element.tag), "g", where)
                self.assertEqual((local(element[0].tag), element[0].get("fill")), ("rect", "none"), where)


class Widgets(unittest.TestCase):
    def test_every_file_has_every_element_its_consumers_use(self):
        for path, required in REQUIRED.items():
            self.assertEqual(required - style(path).ids(), set(), path)

    def test_every_hint_is_a_rect_ksvg_accepts(self):
        for path, text in files().items():
            for name, element in Style(text).by_id.items():
                if "hint-" in name:
                    self.assertGreater(min(float(element.get("width")), float(element.get("height"))), 0, f"{path} {name}")

    def test_panel_is_void_glass_with_a_hairline(self):
        svg = style("widgets/panel-background")
        hairline = ("#f2ebe9", 0.06)
        self.assertEqual(svg.paint("center"), ("ColorScheme-ViewBackground", 0.55))
        self.assertEqual([hairline in svg.paints(part) for part in PARTS], [part.startswith("bottom") for part in PARTS])
        self.assertEqual(svg.box("bottom")[1], 1)
        self.assertEqual(svg.box("topleft"), (1, 1))
        self.assertEqual(svg.margins(""), [0, 0, 1, 0])
        self.assertEqual(svg.margins("thick"), [0, 0, 1, 0])
        self.assertFalse([name for name in svg.ids() if name.startswith("shadow-")])

    def test_hot_pill_is_ivory_at_7_percent(self):
        svg = style("widgets/tabbar")
        for edge in TAB_EDGES:
            prefix = f"{edge}-active-tab"
            self.assertEqual(svg.box(f"{prefix}-topleft"), (7, 7), prefix)
            self.assertEqual(svg.paint(f"{prefix}-topleft"), ("#f2ebe9", 0.07), prefix)
            self.assertEqual(svg.paints(f"{prefix}-center"), [("#f2ebe9", 0.07)], prefix)
            self.assertEqual(svg.margins(prefix), [0, 0, 0, 0], prefix)

    def test_tooltips_are_ash_glass(self):
        for path in TOOLTIPS:
            svg = style(path)
            self.assertEqual(svg.paint("center"), ("ColorScheme-TooltipBackground", 0.96), path)
            self.assertIn(("#f2ebe9", 0.08), svg.paints("top"), path)
            self.assertEqual(svg.box("topleft"), (6, 6), path)
            self.assertEqual(svg.margins(""), [6, 10, 6, 10], path)
            self.assertEqual([opacity for name in MASK("") for _, opacity in svg.paints(name)], [1.0] * 9, path)
        solid = style("solid/widgets/tooltip")
        self.assertEqual([solid.box(f"shadow-hint-{side}-margin") for side in SIDES], [(12, 12), (20, 20), (28, 28), (20, 20)])
        self.assertFalse([name for name in style("widgets/tooltip").ids() if name.startswith("shadow-")])

    def test_in_window_tooltip_shadow_is_a_nine_patch_framesvg_can_lay_out(self):
        svg = style("solid/widgets/tooltip")
        size = {part: svg.box(f"shadow-{part}") for part in PARTS if part != "center"}
        for vertical in ("top", "bottom"):
            for horizontal in ("left", "right"):
                self.assertEqual(size[vertical + horizontal], (size[horizontal][0], size[vertical][1]), vertical + horizontal)
        self.assertEqual(svg.paints("shadow-center"), [])
        self.assertEqual(svg.images("shadow-center"), [])

    def test_in_window_tooltip_shadow_is_the_sampled_css(self):
        sampled = shadow.tiles(shadow.parse(load_surface("widgets")["widgets.tooltip.shadow"]), 6)
        svg = style("solid/widgets/tooltip")
        for name, tile in sampled.items():
            width, height, rgba = svg.tile(name)
            pixels = [rgba[i:i + 4] for i in range(0, len(rgba), 4)]
            sampled_pixels = [tile.rgba[i:i + 4] for i in range(0, len(tile.rgba), 4)]
            if name in ("shadow-top", "shadow-left"):
                kept, extra = pixels[:len(sampled_pixels)], pixels[len(sampled_pixels):]
            elif name in ("shadow-bottom", "shadow-right"):
                extra, kept = pixels[:-len(sampled_pixels)], pixels[-len(sampled_pixels):]
            else:
                kept, extra = pixels, []
            self.assertEqual(kept, sampled_pixels, name)
            self.assertEqual({pixel[3] for pixel in extra} - {0}, set(), name)

    def test_button_states(self):
        svg = style("widgets/button")
        self.assertEqual(svg.paint("normal-center"), ("#1a171b", 1.0))
        self.assertIn(("#2e292f", 1.0), svg.paints("normal-top"))
        self.assertEqual(svg.box("normal-topleft"), (6, 6))
        colour, alpha = svg.paint("hover-center")
        self.assertEqual(colour, "#f2ebe9")
        self.assertTrue(all(abs(round(got) - want) <= 1 for got, want in zip(blend(colour, alpha, "#1a171b"), (37, 33, 38))))
        self.assertEqual([float(svg.painted("hover-top")[0].get(k)) for k in ("y", "height")], [1, 5])
        self.assertEqual(svg.paint("pressed-center"), ("#252126", 1.0))
        self.assertIn(("#2e292f", 1.0), svg.paints("pressed-top"))
        for prefix in ("focus", "toolbutton-focus"):
            self.assertEqual(svg.box(f"{prefix}-hint-top-margin"), (4, 4), prefix)
            self.assertEqual(svg.margins(prefix), [4, 4, 4, 4], prefix)
            self.assertEqual(svg.box(f"{prefix}-topleft"), (10, 10), prefix)
            self.assertEqual(svg.paints(f"{prefix}-top"), [("#d42a35", 1.0), ("#0b0a0c", 1.0)], prefix)
            self.assertEqual(svg.paints(f"{prefix}-center"), [], prefix)
        self.assertEqual(svg.box("normal-hint-left-margin"), (14, 14))
        self.assertEqual(svg.box("normal-hint-top-margin"), (6, 6))
        for prefix in ("normal", "pressed", "toolbutton-hover", "toolbutton-pressed"):
            self.assertEqual(svg.margins(prefix), [6, 14, 6, 14], prefix)
        for prefix in ("hover", "shadow"):
            self.assertEqual(svg.margins(prefix), [0, 0, 0, 0], prefix)
        for prefix in ("toolbutton-hover", "toolbutton-pressed"):
            self.assertEqual(svg.paints(f"{prefix}-top"), [("#252126", 1.0)], prefix)
            self.assertEqual(svg.box(f"{prefix}-topleft"), (6, 6), prefix)
        self.assertEqual([pair for part in FRAME("shadow") for pair in svg.paints(part)], [])

    def test_lineedit_focus_is_arterial_with_a_halo(self):
        svg = style("widgets/lineedit")
        for prefix in ("base", "hover"):
            self.assertEqual(svg.paint(f"{prefix}-center"), ("#1a171b", 1.0), prefix)
            self.assertIn(("#2e292f", 1.0), svg.paints(f"{prefix}-top"), prefix)
            self.assertEqual(svg.box(f"{prefix}-topleft"), (6, 6), prefix)
        for prefix in ("focus", "focusframe"):
            self.assertEqual(svg.paints(f"{prefix}-top"), [("#d42a35", 0.22), ("#d42a35", 1.0)], prefix)
            self.assertEqual(svg.box(f"{prefix}-topleft"), (9, 9), prefix)
            self.assertEqual(svg.margins(prefix), [3, 3, 3, 3], prefix)
            self.assertEqual(svg.paints(f"{prefix}-center"), [], prefix)
        self.assertEqual(svg.margins("base"), [7, 10, 7, 10])
        self.assertEqual(svg.margins("hover"), [0, 0, 0, 0])
        self.assertIn("hint-focus-over-base", svg.ids())

    def test_scrollbar_thumb(self):
        svg = style("widgets/scrollbar")
        self.assertEqual(svg.paint("slider-center"), ("#f2ebe9", 0.18))
        self.assertEqual(svg.paint("mouseover-slider-center"), ("#f2ebe9", 0.38))
        self.assertEqual(svg.inset("slider", "left"), 1)
        self.assertEqual(svg.inset("mouseover-slider", "left"), 0)
        self.assertEqual(svg.paints("background-vertical-center"), [])
        self.assertEqual(svg.paints("background-horizontal-center"), [])

    def test_scrollbar_lane_stays_6_wide_while_the_thumb_grows_on_hover(self):
        svg = style("widgets/scrollbar")
        lane_size = svg.box("hint-scrollbar-size")[0]

        def thumb(prefix):
            return max(lane_size, svg.margin(prefix, "left") + svg.margin(prefix, "right"))

        def lane(prefix):
            return thumb(prefix) + (svg.inset(prefix, "left") or 0) + (svg.inset(prefix, "right") or 0)

        self.assertEqual((lane("slider"), thumb("slider")), (6, 4))
        self.assertEqual((lane("mouseover-slider"), thumb("mouseover-slider")), (6, 6))
        self.assertEqual(svg.box("slider-topleft"), (2, 2))
        self.assertEqual(svg.box("mouseover-slider-topleft"), (3, 3))

    def test_slider_is_bone_on_smoke_with_an_ivory_thumb(self):
        svg = style("widgets/slider")
        self.assertEqual(svg.box("hint-handle-size"), (14, 14))
        self.assertEqual(svg.box("groove-top")[1] + svg.box("groove-bottom")[1], 4)
        self.assertEqual(svg.paint("groove-center"), ("#252126", 1.0))
        self.assertEqual(svg.paint("groove-highlight-center"), ("#d9cfcf", 1.0))
        for orientation in ("horizontal", "vertical"):
            handle = f"{orientation}-slider-handle"
            self.assertEqual(svg.box(handle), (14, 14))
            self.assertEqual(svg.circles(handle), [(7, 7, 7, ("#f2ebe9", 1.0))])
            self.assertEqual(svg.paints(f"{orientation}-slider-hover"), svg.paints(handle))
            self.assertIn(("#d42a35", 1.0), svg.paints(f"{orientation}-slider-focus"))
            self.assertIn(("#d42a35", 0.22), svg.paints(f"{orientation}-slider-focus"))
            self.assertEqual(svg.box(f"{orientation}-slider-focus"), (24, 24))

    def test_slider_thumb_shadow_is_the_sampled_css_centred_on_the_thumb(self):
        svg = style("widgets/slider")
        css = shadow.parse(load_surface("widgets")["widgets.slider.thumb.shadow"])
        for orientation in ("horizontal", "vertical"):
            tile = svg.tile(f"{orientation}-slider-shadow")
            width, height, _ = tile
            centre_x, centre_y = width / 2, height / 2
            inside = [(x, y) for y in range(height) for x in range(width) if math.hypot(x + 0.5 - centre_x, y + 0.5 - centre_y) < 7]
            self.assertEqual({alpha_at(tile, x, y) for x, y in inside}, {0})
            column, below, above = int(centre_x), int(centre_y + 7), int(centre_y - 7) - 1
            self.assertGreater(alpha_at(tile, column, below), alpha_at(tile, column, above))
            box = (centre_x - 7, centre_y - 7, centre_x + 7, centre_y + 7)
            for y in (below, above, below + 2):
                expected = look.byte(shadow.alpha(css, box, 7, column + 0.5, y + 0.5)) / 255
                self.assertEqual(alpha_at(tile, column, y), expected, y)

    def test_switch_geometry_matches_the_toggle(self):
        svg = style("widgets/switch")
        self.assertEqual(svg.box("hint-bar-size"), (34, 18))
        self.assertEqual(svg.paint("inactive-center"), ("#252126", 1.0))
        self.assertEqual(svg.paints("inactive-center").count(("#2e292f", 1.0)), 2)
        self.assertIn(("#2e292f", 1.0), svg.paints("inactive-left"))
        self.assertEqual(svg.paint("active-center"), ("#a3121f", 1.0))
        for state in ("inactive", "active"):
            self.assertEqual([svg.box(f"{state}-{part}") for part in ("left", "right")], [(9, 18), (9, 18)], state)
        self.assertEqual(svg.box("handle"), (18, 18))
        self.assertEqual(svg.circles("handle"), [(9, 9, 6, ("#8f8589", 1.0))])
        self.assertEqual(svg.circles("handle-active"), [(9, 9, 6, ("#f2ebe9", 1.0))])
        self.assertEqual(svg.paints("handle-hover"), svg.paints("handle"))
        self.assertEqual(svg.paints("handle-pressed"), svg.paints("handle"))
        self.assertEqual(svg.paints("handle-shadow"), [])
        self.assertEqual(svg.box("handle-focus"), (18, 18))
        self.assertEqual(svg.paints("handle-focus"), [("#d42a35", 1.0), ("#d42a35", 0.22)])

    def test_bar_meter_is_the_osd_level_bar(self):
        svg = style("widgets/bar_meter_horizontal")
        self.assertEqual(svg.box("hint-bar-size")[1], 4)
        self.assertEqual(svg.paint("bar-inactive-center"), ("#252126", 1.0))
        self.assertEqual(svg.paint("bar-active-center"), ("#f2ebe9", 1.0))
        self.assertEqual(svg.box("bar-active-topleft"), (2, 2))

    def test_list_highlights(self):
        viewitem, listitem = style("widgets/viewitem"), style("widgets/listitem")
        self.assertEqual(viewitem.paint("hover-center"), ("#a3121f", 0.32))
        self.assertEqual(viewitem.paint("selected-center"), ("#3d0c12", 1.0))
        self.assertEqual(viewitem.paint("selected+hover-center"), ("#3d0c12", 1.0))
        self.assertEqual(viewitem.paints("normal-center"), [])
        self.assertEqual(viewitem.box("hover-topleft"), (6, 6))
        self.assertEqual(listitem.paint("hover-center"), ("#252126", 1.0))
        self.assertEqual(listitem.paint("pressed-center"), ("#3d0c12", 1.0))
        for prefix in ("normal", "section"):
            self.assertEqual([pair for part in FRAME(prefix) for pair in listitem.paints(part)], [], prefix)
        for prefix in ("normal", "hover", "pressed", "section"):
            self.assertEqual(listitem.margins(prefix), [0, 10, 0, 10], prefix)

    def test_lines_radio_and_checkbox(self):
        line = style("widgets/line")
        self.assertEqual(line.paint("horizontal-line"), ("#f2ebe9", 0.08))
        self.assertEqual(line.box("horizontal-line"), (16, 1))
        self.assertEqual(line.box("vertical-line"), (1, 16))
        radio = style("widgets/radiobutton")
        self.assertEqual(radio.box("hint-size"), (16, 16))
        self.assertEqual(radio.paints("normal"), [("#8f8589", 1.0)])
        self.assertEqual(radio.circles("checked"), [(8, 8, 3.5, ("#d42a35", 1.0))])
        self.assertEqual(radio.paints("checked"), [("#d42a35", 1.0), ("#d42a35", 1.0)])
        self.assertEqual(radio.paints("hover"), [])
        self.assertEqual(radio.box("focus"), (26, 26))
        checkmarks = style("widgets/checkmarks")
        self.assertEqual(checkmarks.box("checkbox"), (16, 16))
        square = checkmarks.painted("checkbox")[0]
        self.assertEqual((square.get("rx"), checkmarks.paint("checkbox")), ("4", ("#a3121f", 1.0)))
        check = next(e for e in checkmarks.shapes("checkbox") if local(e.tag) == "path")
        self.assertEqual({k: check.get(k) for k in ("fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin")},
                         {"fill": "none", "stroke": "#f2ebe9", "stroke-width": "1.1", "stroke-linecap": "round", "stroke-linejoin": "round"})
        chart = points(re.search(r'd="([^"]+)"', CHECK).group(1))
        self.assertEqual(points(check.get("d")), [(2 + x * 12 / 24, 2 + y * 12 / 24) for x, y in chart])
        self.assertEqual(checkmarks.circles("radiobutton"), [(8, 8, 3.5, ("#d42a35", 1.0))])

    def test_plasmoidheading_is_transparent(self):
        svg = style("widgets/plasmoidheading")
        self.assertEqual([pair for part in FRAME("header") | FRAME("footer") for pair in svg.paints(part)], [])
        for prefix in ("", "header", "footer"):
            self.assertEqual(svg.margins(prefix), [0, 0, 0, 0], prefix)


if __name__ == "__main__":
    unittest.main()
