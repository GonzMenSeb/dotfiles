import argparse
import math
from pathlib import Path

from generate.chart import js_object

ICONS = Path(__file__).resolve().parents[1] / "icons" / "ichor"
TILE = 48
CANVAS_ORIGIN = (-8, -6)
CANVAS_MARGIN = 16
ART = js_object("desktop.html", "P")["art"]
BONE = js_object("desktop.html", "P")["bone"]


def number(value):
    return f"{value:.3f}".rstrip("0").rstrip(".")


def css_gradient_line(degrees):
    dx, dy = math.sin(math.radians(degrees)), -math.cos(math.radians(degrees))
    half = (abs(dx) + abs(dy)) / 2
    return {"x1": 0.5 - dx * half, "y1": 0.5 - dy * half, "x2": 0.5 + dx * half, "y2": 0.5 + dy * half}


def symbolic(paths):
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" '
            'stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">'
            f"{paths}</svg>\n")


def placed(paths, offset, size, attributes):
    scale = f"{size / 24:.5f}".rstrip("0").rstrip(".")
    return f'<g transform="translate({offset} {offset}) scale({scale})" fill="none" {attributes}>{paths}</g>'


def tile_stroke(size):
    return "1.6" if 1.5 * 24 / (size * 0.5) > 1.9 else "1.5"


def tile(paths, top, bottom, colour, stroke, bead, size=TILE):
    line = " ".join(f'{k}="{number(v)}"' for k, v in css_gradient_line(160).items())
    radius = size * 0.24
    bead_size = max(4, size * 0.09)
    bead_inset = size * 0.16
    glyph_size = round(size * 0.5)
    offset = number((size - glyph_size) / 2)
    canvas = size + CANVAS_MARGIN
    bead_mark = (f'<circle cx="{number(size - bead_inset - bead_size / 2)}" cy="{number(bead_inset + bead_size / 2)}" '
                 f'r="{number(bead_size / 2)}" fill="{ART}"/>') if bead else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{canvas}" height="{canvas}" viewBox="{CANVAS_ORIGIN[0]} {CANVAS_ORIGIN[1]} {canvas} {canvas}">'
        "<defs>"
        f'<linearGradient id="face" {line}><stop offset="0" stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/></linearGradient>'
        '<filter id="drop" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="5"/></filter>'
        f'<clipPath id="shape"><rect width="{size}" height="{size}" rx="{number(radius)}"/></clipPath>'
        f'<mask id="highlight"><rect x="-1" y="-1" width="{size + 2}" height="{size + 2}" fill="#fff"/>'
        f'<rect y="1" width="{size}" height="{size}" rx="{number(radius)}" fill="#000"/></mask>'
        "</defs>"
        f'<rect y="4" width="{size}" height="{size}" rx="{number(radius)}" fill="#000" fill-opacity=".5" filter="url(#drop)"/>'
        f'<rect x="-1" y="-1" width="{size + 2}" height="{size + 2}" rx="{number(radius + 1)}" fill="#000" fill-opacity=".6"/>'
        f'<rect width="{size}" height="{size}" rx="{number(radius)}" fill="url(#face)"/>'
        f'<rect width="{size}" height="{size}" fill="#fff" fill-opacity=".06" clip-path="url(#shape)" mask="url(#highlight)"/>'
        + placed(paths, offset, glyph_size, f'color="{colour}" stroke="{colour}" stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round"')
        + f"{bead_mark}</svg>\n"
    )


def build():
    glyphs = js_object("desktop.html", "I")
    files = {f"symbolic/{name}.svg": symbolic(paths) for name, paths in glyphs.items()}
    folder = tile(glyphs["folder"], "#7a1520", "#4a0b12", "#f2ebe9", "1.6", bead=False)
    for glyph, _ in js_object("desktop.html", "AP"):
        files[f"apps/{glyph}.svg"] = folder if glyph == "folder" else tile(glyphs[glyph], "#211d22", "#121014", BONE, "1.5", bead=True)
    files["places/folder.svg"] = folder
    return files


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ICONS)
    out = parser.parse_args().out
    for relative, text in build().items():
        path = out / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


if __name__ == "__main__":
    main()
