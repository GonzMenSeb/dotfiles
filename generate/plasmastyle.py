import configparser
import json
import math
import re
import shutil
import xml.etree.ElementTree as ET
from base64 import b64encode
from functools import cache
from pathlib import Path
from typing import NamedTuple

from generate import png, shadow
from generate.chart import load_surface
from generate.look import channels, colors

THEME = "ichor"
KIRIGAMI_ICON_SIZE_MEDIUM = 32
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
SVG = "http://www.w3.org/2000/svg"
XLINK = "http://www.w3.org/1999/xlink"


class Paint(NamedTuple):
    colour: str
    opacity: float


class Band(NamedTuple):
    width: int
    paint: Paint


def hex_colour(values):
    return "#" + "".join(f"{int(v):02x}" for v in values)


def literal(css):
    values, alpha = channels(css)
    return Paint(hex_colour(values), alpha)


def number(value):
    return f"{value:g}"


def painted(paint):
    if paint.colour.startswith("ColorScheme-"):
        return f'class="{paint.colour}" style="fill:currentColor;fill-opacity:{number(paint.opacity)}"'
    return f'style="fill:{paint.colour};fill-opacity:{number(paint.opacity)}"'


def rect(x, y, width, height, paint):
    return f'<rect x="{number(x)}" y="{number(y)}" width="{number(width)}" height="{number(height)}" {painted(paint)}/>'


def group(id, x, y, width, height, shapes):
    span = f'<rect x="{number(x)}" y="{number(y)}" width="{number(width)}" height="{number(height)}" fill="none"/>'
    return f'<g id="{id}">{span}{"".join(shapes)}</g>'


def hint(id, side):
    return f'<rect id="{id}" x="0" y="0" width="{number(side)}" height="{number(side)}" fill="none"/>'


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


def corner_fill(thickness, radius):
    return [("M", 0, thickness), ("L", 0, radius), ("A", radius, 1, radius, 0), ("L", thickness, 0), ("L", thickness, thickness)]


def corner_ring(thickness, radius, width):
    return corner_fill(thickness, radius)[:-1] + [("L", thickness, width), ("A", thickness - width, 0, width, thickness)]


def corner_highlight(thickness, inset, width):
    inner = thickness - inset
    return [("M", inset, thickness), ("A", inner, 1, thickness, inset), ("L", thickness, inset + width),
            ("A", inner, 0, thickness - math.sqrt(inner * inner - width * width), thickness)]


def band(side, x, y, width, height, depth, offset=0):
    return {"top": (x, y + offset, width, depth), "bottom": (x, y + height - offset - depth, width, depth),
            "left": (x + offset, y, depth, height), "right": (x + width - offset - depth, y, depth, height)}[side]


def corner_shapes(vertical, horizontal, x, y, size, radius, fill, ring, highlight):
    def outline(commands, paint):
        return corner_path(commands, x, y, size, horizontal == "right", vertical == "bottom", paint)

    inset = ring.width if ring else 0
    shapes = [outline(corner_fill(size, radius), fill)]
    if highlight and vertical == "top":
        shapes.append(outline(corner_highlight(size, inset, highlight.width), highlight.paint))
    if ring:
        shapes.append(outline(corner_ring(size, radius, ring.width), ring.paint))
    return shapes, outline(corner_fill(size, radius), Paint(fill.colour, 1))


def side_shapes(vertical, horizontal, x, y, width, height, fill, ring, highlight):
    inset = ring.width if ring else 0
    shapes = [rect(x, y, width, height, fill)]
    if highlight and vertical == "top":
        shapes.append(rect(*band("top", x, y, width, height, highlight.width, inset), highlight.paint))
    if ring and (vertical or horizontal):
        shapes.append(rect(*band(vertical or horizontal, x, y, width, height, ring.width), ring.paint))
    return shapes, rect(x, y, width, height, Paint(fill.colour, 1))


def frame(prefix, width, height, radius, fill, ring, highlight, margins, insets):
    thickness = max(radius, ring.width if ring else 0)
    columns = {"left": (0, thickness), "": (thickness, width - 2 * thickness), "right": (width - thickness, thickness)}
    rows = {"top": (0, thickness), "": (thickness, height - 2 * thickness), "bottom": (height - thickness, thickness)}
    named = lambda name: f"{prefix}-{name}" if prefix else name
    elements, masks = [], []
    for vertical, (y, h) in rows.items():
        for horizontal, (x, w) in columns.items():
            part = named(vertical + horizontal or "center")
            if vertical and horizontal:
                shapes, mask = corner_shapes(vertical, horizontal, x, y, thickness, radius, fill, ring, highlight)
            else:
                shapes, mask = side_shapes(vertical, horizontal, x, y, w, h, fill, ring, highlight)
            elements.append(group(part, x, y, w, h, shapes))
            masks.append(group("mask-" + part, x, y, w, h, [mask]))
    hints = [hint(named(f"hint-{side}-margin"), value) for side, value in zip(SIDES, margins or ())]
    hints += [hint(named(f"hint-{side}-inset"), value) for side, value in zip(SIDES, insets or ())]
    return elements + masks + hints


@cache
def shadow_frame(box_shadow, radius):
    elements = [hint(f"shadow-hint-{side}-margin", value) for side, value in zip(SIDES, shadow.padding(box_shadow))]
    for name, tile in shadow.tiles(box_shadow, radius).items():
        uri = "data:image/png;base64," + b64encode(png.encode(tile.width, tile.height, tile.rgba)).decode("ascii")
        image = f'<image x="0" y="0" width="{tile.width}" height="{tile.height}" xlink:href="{uri}"/>'
        elements.append(group(name, 0, 0, tile.width, tile.height, [image]))
    return tuple(elements)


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
    border = geometry["geometry.lines.glass.border_width"]
    margin = (notify["notify.osd.height"] - KIRIGAMI_ICON_SIZE_MEDIUM) // 2
    if solid:
        fill = Paint("ColorScheme-Background", 1)
        seam = geometry["geometry.lines.solid_surface.seam_color"]
        ring, highlight = Band(geometry["geometry.lines.solid_surface.seam_width"], literal(seam)), None
    else:
        fill = Paint("ColorScheme-Background", geometry["geometry.glass.tint.popup"] / 100)
        ring = Band(border, literal(geometry["geometry.lines.glass.border_color"]))
        inset = shadow.parse(geometry["geometry.lines.glass.top_highlight_css"])
        highlight = Band(inset.y, Paint(hex_colour(inset.colour), inset.alpha))
    side = 3 * max(radius, ring.width)
    glass = frame("", side, side, radius, fill, ring, highlight, shadow.Margins(*[margin] * 4), shadow.Margins(*[border] * 4))
    return document(glass + list(shadow_frame(shadow.parse(tray["tray.popup.shadow"]), radius)))


def files():
    return {"dialogs/background.svg": dialog(solid=False), "solid/dialogs/background.svg": dialog(solid=True)}


def build(target):
    target = Path(target)
    if target.exists():
        shutil.rmtree(target)
    contents = files() | {"metadata.json": json.dumps(METADATA, indent=2) + "\n", "plasmarc": PLASMARC}
    for name, text in contents.items():
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
