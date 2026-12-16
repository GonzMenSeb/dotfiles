import argparse
import configparser
import json
import math
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from base64 import b64encode
from functools import cache
from pathlib import Path
from typing import NamedTuple

from generate import png, shadow
from generate.chart import js_object, load_surface
from generate.look import Setting, byte, channels, colors, palette, px

THEME = "ichor"
KIRIGAMI_ICON_SIZE_MEDIUM = 32
# KSvg drops a hint whose rect is empty (ksvg svg.cpp:868, framesvg.cpp:949), so a zero is written as Breeze does.
ZERO_HINT = 1e-8
LINE_SAMPLE = 16
NO_MARGINS = shadow.Margins(0, 0, 0, 0)
SIDES = ("top", "right", "bottom", "left")
SCHEME_ROLES = {
    "ColorScheme-Background": ("Colors:Window", "BackgroundNormal"),
    "ColorScheme-ViewBackground": ("Colors:View", "BackgroundNormal"),
    "ColorScheme-TooltipBackground": ("Colors:Tooltip", "BackgroundNormal"),
    "ColorScheme-Text": ("Colors:Window", "ForegroundNormal"),
}
METADATA = {
    "KPlugin": {"Id": THEME, "Name": "Ichor", "Description": "Ichor Plasma style", "Authors": [{"Name": "Ichor"}],
                "License": "LGPL", "Version": "1.0", "EnabledByDefault": True},
    "X-Plasma-API": "5.0",
}
PLASMARC = "[BlurBehindEffect]\nenabled=true\n"
NIGHT_COLOR_MODES = {"after sunset": "DarkLight"}
SVG = "http://www.w3.org/2000/svg"
XLINK = "http://www.w3.org/1999/xlink"


class Paint(NamedTuple):
    colour: str
    opacity: float


class Layer(NamedTuple):
    paint: Paint
    outer: float = 0
    inner: float | None = None
    sides: tuple[str, ...] = SIDES

    @property
    def depth(self):
        return self.outer if self.inner is None else self.inner

    def corner(self, vertical, horizontal, thickness, radius):
        if self.inner is not None and vertical not in self.sides and horizontal not in self.sides:
            return None
        return corner_layer(thickness, radius, self.outer, self.inner)

    def edge(self, side, x, y, width, height, thickness):
        if self.inner is None:
            return band(side, x, y, width, height, thickness - self.outer, self.outer)
        return band(side, x, y, width, height, self.inner - self.outer, self.outer) if side in self.sides else None

    def centre(self, x, y, width, height):
        return (x, y, width, height) if self.inner is None else None


class Highlight(NamedTuple):
    paint: Paint
    width: float
    inset: float

    @property
    def depth(self):
        return self.inset + self.width

    def corner(self, vertical, horizontal, thickness, radius):
        return corner_highlight(thickness, self.inset, self.width) if vertical == "top" else None

    def edge(self, side, x, y, width, height, thickness):
        return band("top", x, y, width, height, self.width, self.inset) if side == "top" else None

    def centre(self, x, y, width, height):
        return None


def hex_colour(values):
    return "#" + "".join(f"{int(v):02x}" for v in values)


def literal(css):
    values, alpha = channels(css)
    return Paint(hex_colour(values), alpha)


def border(css):
    width, colour = css.split("px solid ")
    return float(width), literal(colour)


def css_sides(css):
    values = px(css)
    return shadow.Margins(*{1: values * 4, 2: values * 2, 3: values + values[1:2], 4: values}[len(values)])


def keys(surface):
    entries = load_surface(surface)
    return lambda key: entries[f"{surface}.{key}"]


def number(value):
    return f"{value:g}"


def painted(paint):
    if paint.colour.startswith("ColorScheme-"):
        return f'class="{paint.colour}" style="fill:currentColor;fill-opacity:{number(paint.opacity)}"'
    return f'style="fill:{paint.colour};fill-opacity:{number(paint.opacity)}"'


def rect(x, y, width, height, paint):
    return f'<rect x="{number(x)}" y="{number(y)}" width="{number(width)}" height="{number(height)}" {painted(paint)}/>'


def circle(cx, cy, radius, paint):
    return f'<circle cx="{number(cx)}" cy="{number(cy)}" r="{number(radius)}" {painted(paint)}/>'


def round_outline(cx, cy, radius, sweep, half=None):
    def at(u, v):
        return f"{number(cx + u)},{number(cy + v)}"

    def arc(large, u, v):
        return f"A{number(radius)},{number(radius)} 0 {large} {sweep} {at(u, v)}"

    if half is None or radius <= half:
        return f"M{at(-radius, 0)}{arc(1, radius, 0)}{arc(1, -radius, 0)}Z"
    reach = math.sqrt(radius * radius - half * half)
    return (f"M{at(half, -reach)}L{at(half, reach)}{arc(0, reach, half)}L{at(-reach, half)}{arc(0, -half, reach)}"
            f"L{at(-half, -reach)}{arc(0, -reach, -half)}L{at(reach, -half)}{arc(0, half, -reach)}Z")


def annulus(cx, cy, outer, inner, paint, half=None):
    return f'<path d="{round_outline(cx, cy, outer, 1, half)}{round_outline(cx, cy, inner, 0)}" {painted(paint)}/>'


def group(id, x, y, width, height, shapes):
    span = f'<rect x="{number(x)}" y="{number(y)}" width="{number(width)}" height="{number(height)}" fill="none"/>'
    return f'<g id="{id}">{span}{"".join(shapes)}</g>'


def hint(id, width, height=None):
    width = width if width > 0 else ZERO_HINT
    height = width if height is None else height
    return f'<rect id="{id}" x="0" y="0" width="{number(width)}" height="{number(height)}" fill="none"/>'


def named(prefix, name):
    return f"{prefix}-{name}" if prefix else name


def corner_path(commands, x, y, size, flip_x, flip_y, paint):
    def at(u, v):
        return f"{number(x + (size - u if flip_x else u))},{number(y + (size - v if flip_y else v))}"

    d, last = [], None
    for command in commands:
        match command:
            case "M", u, v:
                d.append("M" + at(u, v))
            case "A", radius, sweep, u, v if radius > 0:
                d.append(f"A{number(radius)},{number(radius)} 0 0 {sweep ^ flip_x ^ flip_y} {at(u, v)}")
            case _, *_, u, v if (u, v) != last:
                d.append("L" + at(u, v))
        last = (u, v)
    return f'<path d="{"".join(d)}Z" {painted(paint)}/>'


def corner_layer(thickness, radius, outer, inner):
    reach = max(radius, outer)
    commands = [("M", outer, thickness), ("L", outer, reach), ("A", radius - outer, 1, reach, outer), ("L", thickness, outer)]
    if inner is None:
        return commands + [("L", thickness, thickness)]
    reach = max(radius, inner)
    return commands + [("L", thickness, inner), ("L", reach, inner), ("A", radius - inner, 0, inner, reach), ("L", inner, thickness)]


def corner_highlight(thickness, inset, width):
    inner = thickness - inset
    return [("M", inset, thickness), ("A", inner, 1, thickness, inset), ("L", thickness, inset + width),
            ("A", inner, 0, thickness - math.sqrt(inner * inner - width * width), thickness)]


def band(side, x, y, width, height, depth, offset=0):
    return {"top": (x, y + offset, width, depth), "bottom": (x, y + height - offset - depth, width, depth),
            "left": (x + offset, y, depth, height), "right": (x + width - offset - depth, y, depth, height)}[side]


def part_shape(layer, paint, vertical, horizontal, x, y, width, height, thickness, radius):
    if vertical and horizontal:
        commands = layer.corner(vertical, horizontal, thickness, radius)
        return commands and corner_path(commands, x, y, thickness, horizontal == "right", vertical == "bottom", paint)
    if vertical or horizontal:
        geometry = layer.edge(vertical or horizontal, x, y, width, height, thickness)
    else:
        geometry = layer.centre(x, y, width, height)
    return geometry and rect(*geometry, paint)


def frame(prefix, radius, layers, margins=None, insets=None, masked=False):
    thickness = max([radius, *(layer.depth for layer in layers)])
    spans = ((0, thickness), (thickness, thickness), (2 * thickness, thickness))
    elements, masks = [], []
    for vertical, (y, h) in zip(("top", "", "bottom"), spans):
        for horizontal, (x, w) in zip(("left", "", "right"), spans):
            part = named(prefix, vertical + horizontal or "center")
            shapes = [part_shape(layer, layer.paint, vertical, horizontal, x, y, w, h, thickness, radius) for layer in layers]
            elements.append(group(part, x, y, w, h, [shape for shape in shapes if shape]))
            if masked:
                opaque = Paint(layers[0].paint.colour, 1)
                masks.append(group("mask-" + part, x, y, w, h, [part_shape(layers[0], opaque, vertical, horizontal, x, y, w, h,
                                                                            thickness, radius)]))
    hints = [hint(named(prefix, f"hint-{side}-margin"), value) for side, value in zip(SIDES, margins or ())]
    hints += [hint(named(prefix, f"hint-{side}-inset"), value) for side, value in zip(SIDES, insets or ())]
    return elements + masks + hints


def capsule(prefix, width, height, radius, layers):
    parts = {"left": (0, radius), "center": (radius, width - 2 * radius), "right": (width - radius, radius)}
    elements = []
    for part, (x, w) in parts.items():
        shapes = []
        for layer in layers:
            if part != "center":
                shapes += [corner_path(layer.corner(vertical, part, radius, radius), x, y, radius, part == "right",
                                       vertical == "bottom", layer.paint) for vertical, y in (("top", 0), ("bottom", height - radius))]
            elif layer.inner is None:
                shapes.append(rect(x, 0, w, height, layer.paint))
            else:
                shapes += [rect(*layer.edge(side, x, 0, w, height, radius), layer.paint) for side in ("top", "bottom")]
        elements.append(group(f"{prefix}-{part}", x, 0, w, height, shapes))
    return elements


def image(id, tile):
    uri = "data:image/png;base64," + b64encode(png.encode(tile.width, tile.height, tile.rgba)).decode("ascii")
    return group(id, 0, 0, tile.width, tile.height, [f'<image x="0" y="0" width="{tile.width}" height="{tile.height}" xlink:href="{uri}"/>'])


def nine_patch(tiles):
    corner = {"top": tiles["shadow-topleft"].height, "bottom": tiles["shadow-bottomleft"].height,
              "left": tiles["shadow-topleft"].width, "right": tiles["shadow-topright"].width}
    clear = bytes((*tiles["shadow-top"].rgba[:3], 0))
    deep = dict(tiles)
    for side in SIDES:
        tile = tiles[f"shadow-{side}"]
        across = side in ("top", "bottom")
        extra = clear * (corner[side] - (tile.height if across else tile.width))
        rgba = tile.rgba + extra if side in ("top", "left") else extra + tile.rgba
        deep[f"shadow-{side}"] = shadow.Tile(tile.width if across else corner[side], corner[side] if across else tile.height, rgba)
    return deep


@cache
def shadow_frame(box_shadow, radius, framed=False):
    elements = [hint(f"shadow-hint-{side}-margin", value) for side, value in zip(SIDES, shadow.padding(box_shadow))]
    tiles = shadow.tiles(box_shadow, radius)
    if framed:
        tiles = nine_patch(tiles)
    elements += [image(name, tile) for name, tile in tiles.items()]
    if framed:
        elements.append(group("shadow-center", 0, 0, 1, 1, []))
    return tuple(elements)


def centred_shadow(css, diameter):
    s = shadow.parse(css)
    pad = shadow.padding(s)
    width, height = int(diameter + 2 * max(pad.left, pad.right)), int(diameter + 2 * max(pad.top, pad.bottom))
    radius = diameter / 2
    box = (width / 2 - radius, height / 2 - radius, width / 2 + radius, height / 2 + radius)
    rgba = b"".join(bytes((*s.colour, byte(shadow.alpha(s, box, radius, x + 0.5, y + 0.5))))
                    for y in range(height) for x in range(width))
    return shadow.Tile(width, height, rgba)


def desktop_focus(id, diameter, side=None):
    g = keys("geometry")
    ring, halo = g("focus.desktop_control.ring_width"), g("focus.desktop_control.halo_width")
    colour = g("focus.desktop_control.ring_color")
    radius = diameter / 2
    side = side or diameter + 2 * (ring + halo)
    centre = side / 2
    return group(id, 0, 0, side, side, [
        annulus(centre, centre, radius + ring, radius, Paint(colour, 1)),
        annulus(centre, centre, radius + ring + halo, radius + ring, Paint(colour, g("focus.desktop_control.halo_opacity") / 100),
                side / 2),
    ])


def text_margin(height, font_size):
    return (height - int(font_size * keys("widgets")("stage.line_height") + 0.5)) / 2


@cache
def scheme_colours():
    scheme = configparser.ConfigParser(interpolation=None)
    scheme.optionxform = str
    scheme.read_string(colors())
    return {name: hex_colour(scheme[group][key].split(",")) for name, (group, key) in SCHEME_ROLES.items()}


def document(elements):
    body = "\n".join(elements)
    sized = [e for e in ET.fromstring(f'<g xmlns:xlink="{XLINK}">{body}</g>').iter() if e.get("width")]
    width = math.ceil(max(float(e.get("x")) + float(e.get("width")) for e in sized))
    height = math.ceil(max(float(e.get("y")) + float(e.get("height")) for e in sized))
    sheet = "".join(f".{name}{{color:{scheme_colours()[name]};}}" for name in sorted(set(re.findall(r'class="([^"]+)"', body))))
    return (f'<svg xmlns="{SVG}" xmlns:xlink="{XLINK}" width="{width}" height="{height}" viewBox="0 0 {width} {height}">\n'
            f'<defs><style type="text/css" id="current-color-scheme">{sheet}</style></defs>\n{body}\n</svg>\n')


def dialog(solid):
    geometry, notify, tray = load_surface("geometry"), load_surface("notify"), load_surface("tray")
    radius = geometry["geometry.radius.osd"]
    border_width = geometry["geometry.lines.glass.border_width"]
    margin = (notify["notify.osd.height"] - KIRIGAMI_ICON_SIZE_MEDIUM) // 2
    if solid:
        seam = geometry["geometry.lines.solid_surface.seam_color"]
        layers = [Layer(Paint("ColorScheme-Background", 1)), Layer(literal(seam), 0, geometry["geometry.lines.solid_surface.seam_width"])]
    else:
        inset = shadow.parse(geometry["geometry.lines.glass.top_highlight_css"])
        layers = [Layer(Paint("ColorScheme-Background", geometry["geometry.glass.tint.popup"] / 100)),
                  Highlight(Paint(hex_colour(inset.colour), inset.alpha), inset.y, border_width),
                  Layer(literal(geometry["geometry.lines.glass.border_color"]), 0, border_width)]
    glass = frame("", radius, layers, shadow.Margins(*[margin] * 4), shadow.Margins(*[border_width] * 4), masked=True)
    return document(glass + list(shadow_frame(shadow.parse(tray["tray.popup.shadow"]), radius)))


def panel():
    bar = keys("bar")
    width = bar("border-bottom.width")
    margins = shadow.Margins(0, 0, width, 0)
    layers = [Layer(Paint("ColorScheme-ViewBackground", bar("tint") / 100)), Layer(literal(bar("border-bottom.colour")), 0, width, ("bottom",))]
    thick = [group("thick-center", 0, 0, 1, 1, [])] + [hint(f"thick-hint-{side}-margin", value) for side, value in zip(SIDES, margins)]
    return document(frame("", 0, layers, margins, masked=True) + thick)


def tabbar():
    bar = keys("bar")
    pill = [Layer(literal(bar("hot.background")))]
    return document([element for edge in ("north", "south", "east", "west")
                     for element in frame(f"{edge}-active-tab", bar("hot.radius"), pill, NO_MARGINS)])


def tooltip(solid):
    w = keys("widgets")
    border_width, ring = border(w("tooltip.border"))
    layers = [Layer(Paint("ColorScheme-TooltipBackground", channels(w("tooltip.background"))[1])), Layer(ring, 0, border_width)]
    elements = frame("", w("tooltip.radius"), layers, css_sides(w("tooltip.padding")), masked=True)
    if solid:
        elements += shadow_frame(shadow.parse(w("tooltip.shadow")), w("tooltip.radius"), framed=True)
    return document(elements)


def button():
    w = keys("widgets")
    radius = w("button.radius")
    seam_width, seam = border(w("button.border"))
    ash, smoke = w("button.background.ash"), w("button_secondary.hover.background.smoke")
    ivory = palette()["ivory"]
    lift = [(s - a) / (i - a) for s, a, i in zip(channels(smoke)[0], channels(ash)[0], channels(ivory)[0])]
    padding = css_sides(w("button.padding"))
    vertical = text_margin(w("button.height"), w("button.font_size"))
    content = shadow.Margins(vertical, padding.right, vertical, padding.left)
    gap, outer = w("button.focus.gap_ring_width"), w("button.focus.ring_outer_width")
    focus = [Layer(literal(w("button.focus.ring_outer.art")), 0, outer - gap), Layer(literal(w("button.focus.gap_ring.void")), outer - gap, outer)]
    focus_margins = shadow.Margins(*[outer] * 4)
    return document(
        frame("normal", radius, [Layer(literal(ash)), Layer(seam, 0, seam_width)], content, masked=True)
        + frame("hover", radius, [Layer(Paint(ivory, sum(lift) / len(lift)), seam_width)], NO_MARGINS)
        + frame("pressed", radius, [Layer(literal(smoke)), Layer(seam, 0, seam_width)], content)
        + frame("focus", radius + outer, focus, focus_margins)
        + frame("toolbutton-hover", radius, [Layer(literal(smoke))], content)
        + frame("toolbutton-pressed", radius, [Layer(literal(smoke))], content)
        + frame("toolbutton-focus", radius + outer, focus, focus_margins)
        + frame("shadow", radius, [], NO_MARGINS))


def lineedit():
    w = keys("widgets")
    radius = w("input.radius")
    seam_width, seam = border(w("input.border"))
    surface = [Layer(literal(w("input.background.ash"))), Layer(seam, 0, seam_width)]
    halo = w("input.focus.ring_width")
    focus = [Layer(literal("rgba" + w("input.focus.ring").split("rgba")[1]), 0, halo),
             Layer(literal(w("input.focus.border_color.art")), halo, halo + seam_width)]
    padding = css_sides(w("input.padding"))
    vertical = text_margin(w("input.height"), w("input.font_size"))
    return document(
        frame("base", radius, surface, shadow.Margins(vertical, padding.right, vertical, padding.left))
        + frame("hover", radius, surface, NO_MARGINS)
        + frame("focus", radius + halo, focus, shadow.Margins(*[halo] * 4))
        + frame("focusframe", radius + halo, focus, shadow.Margins(*[halo] * 4))
        + [hint("hint-focus-over-base", 1)])


def scrollbar():
    w = keys("widgets")
    lane, radius = w("scrollbar.width"), w("scrollbar.thumb.radius")
    thumbs = {"slider": "thumb", "mouseover-slider": "thumb_hover"}
    inset = {prefix: w(f"scrollbar.{thumb}.inset_x") for prefix, thumb in thumbs.items()}
    width = {prefix: lane - 2 * inset[prefix] for prefix in thumbs}
    elements = [hint("hint-scrollbar-size", width["slider"])]
    for prefix, thumb in thumbs.items():
        elements += frame(prefix, min(radius, width[prefix] / 2), [Layer(literal(w(f"scrollbar.{thumb}.background")))],
                          shadow.Margins(*[width[prefix] / 2] * 4), shadow.Margins(*[inset[prefix]] * 4))
    for prefix in ("background-vertical", "background-horizontal"):
        elements += frame(prefix, radius, [], insets=NO_MARGINS)
    return document(elements)


def slider():
    w = keys("widgets")
    track = w("slider.track.height") / 2
    size = w("slider.thumb.size")
    thumb = [circle(size / 2, size / 2, size / 2, literal(w("slider.thumb.background.ivory")))]
    drop = centred_shadow(w("slider.thumb.shadow"), size)
    elements = (frame("groove", w("slider.track.radius"), [Layer(literal(w("slider.track.background.smoke")))], shadow.Margins(*[track] * 4))
                + frame("groove-highlight", w("slider.fill.radius"), [Layer(literal(w("slider.fill.background.bone")))])
                + [hint("hint-handle-size", size)])
    for orientation in ("horizontal", "vertical"):
        elements += [group(f"{orientation}-slider-handle", 0, 0, size, size, thumb),
                     group(f"{orientation}-slider-hover", 0, 0, size, size, thumb),
                     image(f"{orientation}-slider-shadow", drop),
                     desktop_focus(f"{orientation}-slider-focus", size)]
    return document(elements)


def switch():
    w = keys("widgets")
    width, height, radius = w("toggle.width"), w("toggle.height"), w("toggle.radius")
    border_width, seam = border(w("toggle.off.border"))
    knob = w("toggle.knob.size")
    centre = (border_width + w("toggle.knob.off.left") + knob / 2, border_width + w("toggle.knob.offset_top") + knob / 2)

    def handle(id, colour):
        return group(id, 0, 0, height, height, [circle(*centre, knob / 2, literal(colour))])

    fog, ivory = w("toggle.knob.off.background.fog"), w("toggle.knob.on.background.ivory")
    return document(
        capsule("inactive", width, height, radius, [Layer(literal(w("toggle.off.background.smoke"))), Layer(seam, 0, border_width)])
        + capsule("active", width, height, radius, [Layer(literal(w("toggle.on.background.blood"))),
                                                    Layer(literal(w("toggle.on.border_color.blood")), 0, border_width)])
        + [handle("handle", fog), handle("handle-active", ivory), handle("handle-hover", fog), handle("handle-pressed", fog),
           group("handle-shadow", 0, 0, height, height, []), desktop_focus("handle-focus", knob, height),
           hint("hint-bar-size", width, height), hint("hint-stretch-borders", 1)])


def bar_meter():
    w, notify = keys("widgets"), keys("notify")
    height = notify("osd.level_bar.height")
    radius = min(w("meter.radius"), height / 2)
    return document(frame("bar-inactive", radius, [Layer(literal(notify("osd.level_bar.track_smoke")))])
                    + frame("bar-active", radius, [Layer(literal(notify("osd.level_bar.fill_ivory")))])
                    + [hint("hint-bar-size", height)])


def viewitem():
    w = keys("widgets")
    radius = w("menu_item.radius")
    selected = [Layer(literal(w("list.row.selected.background.clot")))]
    return document(frame("normal", radius, []) + frame("hover", radius, [Layer(literal(w("menu_item.hover.background")))])
                    + frame("selected", radius, selected) + frame("selected+hover", radius, selected))


def listitem():
    w = keys("widgets")
    radius, margins = w("menu_item.radius"), css_sides(w("menu_item.padding"))
    return document(frame("normal", radius, [], margins)
                    + frame("hover", radius, [Layer(literal(w("list.row.hover.background.smoke")))], margins)
                    + frame("pressed", radius, [Layer(literal(w("list.row.selected.background.clot")))], margins)
                    + frame("section", radius, [], margins))


def line():
    menus = keys("menus")
    width, paint = menus("separator.height"), literal(menus("separator.color"))
    return document([group("horizontal-line", 0, 0, LINE_SAMPLE, width, [rect(0, 0, LINE_SAMPLE, width, paint)]),
                     group("vertical-line", 0, 0, width, LINE_SAMPLE, [rect(0, 0, width, LINE_SAMPLE, paint)])])


def radio_dot():
    w = keys("widgets")
    size = w("radio.size")
    border_width, _ = border(w("radio.border"))
    return circle(size / 2, size / 2, size / 2 - border_width - w("radio.on.dot_inset"), literal(w("radio.on.dot_color.art")))


def radiobutton():
    w = keys("widgets")
    size = w("radio.size")
    border_width, fog = border(w("radio.border"))
    centre, radius = size / 2, size / 2

    def blank(id):
        return group(id, 0, 0, size, size, [])

    return document([
        group("normal", 0, 0, size, size, [annulus(centre, centre, radius, radius - border_width, fog)]),
        group("checked", 0, 0, size, size, [annulus(centre, centre, radius, radius - border_width, literal(w("radio.on.border_color.art"))),
                                            radio_dot()]),
        blank("hover"), desktop_focus("focus", size), blank("shadow"), blank("symbol"), hint("hint-size", size)])


def scaled_path(d, scale, offset):
    parts = []
    for command, values in re.findall(r"([A-Za-z])([^A-Za-z]*)", d):
        if command not in "MLml":
            raise ValueError(f"cannot scale path command {command} in {d}")
        shift = 0 if command.islower() else offset
        parts.append(command + " ".join(number(shift + float(value) * scale) for value in re.findall(r"-?[\d.]+", values)))
    return "".join(parts)


def checkmarks():
    w = keys("widgets")
    size, check = w("checkbox.size"), w("checkbox.check.size")
    scale = check / w("icon.viewbox")
    (d,) = re.findall(r'<path d="([^"]+)"/>', js_object("desktop.html", "I")[w("checkbox.check.icon")])
    square = (f'<rect x="0" y="0" width="{number(size)}" height="{number(size)}" rx="{number(w("checkbox.radius"))}" '
              f'{painted(literal(w("checkbox.on.background.blood")))}/>')
    mark = (f'<path d="{scaled_path(d, scale, (size - check) / 2)}" fill="none" stroke="{w("checkbox.check.color")}" '
            f'stroke-width="{number(w("checkbox.check.stroke") * scale)}" stroke-linecap="{w("icon.linecap")}" '
            f'stroke-linejoin="{w("icon.linejoin")}"/>')
    return document([group("checkbox", 0, 0, size, size, [square, mark]),
                     group("radiobutton", 0, 0, w("radio.size"), w("radio.size"), [radio_dot()])])


def plasmoidheading():
    radius = keys("geometry")("radius.osd")
    return document(frame("header", radius, [], NO_MARGINS) + frame("footer", radius, [], NO_MARGINS)
                    + [hint(f"hint-{side}-margin", 0) for side in SIDES] + [hint("hint-stretch-borders", 1)])


def files():
    return {
        "dialogs/background.svg": dialog(solid=False),
        "solid/dialogs/background.svg": dialog(solid=True),
        "widgets/panel-background.svg": panel(),
        "widgets/tabbar.svg": tabbar(),
        "widgets/tooltip.svg": tooltip(solid=False),
        "solid/widgets/tooltip.svg": tooltip(solid=True),
        "widgets/button.svg": button(),
        "widgets/lineedit.svg": lineedit(),
        "widgets/scrollbar.svg": scrollbar(),
        "widgets/slider.svg": slider(),
        "widgets/switch.svg": switch(),
        "widgets/bar_meter_horizontal.svg": bar_meter(),
        "widgets/viewitem.svg": viewitem(),
        "widgets/listitem.svg": listitem(),
        "widgets/line.svg": line(),
        "widgets/radiobutton.svg": radiobutton(),
        "widgets/checkmarks.svg": checkmarks(),
        "widgets/plasmoidheading.svg": plasmoidheading(),
    }


def build(target):
    target = Path(target)
    if target.exists():
        shutil.rmtree(target)
    contents = files() | {"metadata.json": json.dumps(METADATA, indent=2) + "\n", "plasmarc": PLASMARC}
    for name, text in contents.items():
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


def popup_position():
    toast = load_surface("notify")
    vertical = next(side for side in ("top", "bottom") if f"notify.toast.first_{side}" in toast)
    horizontal = next(side for side in ("left", "right") if f"notify.toast.{side}_margin" in toast)
    return vertical.capitalize() + horizontal.capitalize()


def settings():
    toast = keys("notify")
    return [
        Setting("plasmarc", "Theme", "name", THEME),
        Setting("plasmarc", "OSD", "Enabled", "true"),
        Setting("plasmarc", "OSD", "kbdLayoutChangedEnabled", "true"),
        Setting("plasmanotifyrc", "Notifications", "PopupPosition", popup_position()),
        Setting("plasmanotifyrc", "Notifications", "PopupTimeout", str(toast("toast.timeout") * 1000)),
        Setting("plasmanotifyrc", "Notifications", "ShowPopupTimeout", "false"),
    ]


def night_color():
    light = keys("tray")
    return [
        Setting("kwinrc", "NightColor", "Active", str(light("power.night_light.state_default") == "on").lower()),
        Setting("kwinrc", "NightColor", "Mode", NIGHT_COLOR_MODES[light("power.night_light.schedule")]),
        Setting("kwinrc", "NightColor", "NightTemperature", str(light("power.night_light.temperature"))),
    ]


def main():
    parser = argparse.ArgumentParser()
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--build", metavar="DIR")
    choice.add_argument("--settings", action="store_true")
    choice.add_argument("--night-color", action="store_true")
    args = parser.parse_args()
    if args.build:
        build(args.build)
        return
    rows = settings() if args.settings else night_color()
    sys.stdout.write("".join(f"{s.file}\t{s.group}\t{s.key}\t{s.value}\n" for s in rows))


if __name__ == "__main__":
    main()
