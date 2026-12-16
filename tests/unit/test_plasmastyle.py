import base64
import configparser
import filecmp
import functools
import json
import math
import re
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from generate import look, plasmastyle, png, shadow
from generate.chart import load_surface
from tests.unit.helpers import REPO

SIDES = ("top", "right", "bottom", "left")
PARTS = ("topleft", "top", "topright", "left", "center", "right", "bottomleft", "bottom", "bottomright")
XLINK = "{http://www.w3.org/1999/xlink}href"
DIALOGS = ("dialogs/background", "solid/dialogs/background")


def FRAME(prefix):
    return {f"{prefix}-{part}" if prefix else part for part in PARTS}


def MASK(prefix):
    return {f"mask-{name}" for name in FRAME(prefix)}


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

    def test_build_is_deterministic(self):
        first, second = built(self), built(self)
        self.assertEqual(written(first), written(second))
        _, mismatch, errors = filecmp.cmpfiles(first, second, written(first), shallow=False)
        self.assertEqual((mismatch, errors), ([], []))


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


if __name__ == "__main__":
    unittest.main()
