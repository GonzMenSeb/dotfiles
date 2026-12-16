import argparse
import math
from pathlib import Path

from generate.chart import js_object

ICONS = Path(__file__).resolve().parents[1] / "icons" / "ichor"
TILE = 48
CANVAS = f'width="64" height="64" viewBox="-8 -6 64 64"'
RADIUS = TILE * 0.24
BEAD = max(4, TILE * 0.09)
BEAD_INSET = TILE * 0.16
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


def tile(paths, top, bottom, colour, stroke, bead):
    line = " ".join(f'{k}="{number(v)}"' for k, v in css_gradient_line(160).items())
    glyph_size = round(TILE * 0.5)
    offset = number((TILE - glyph_size) / 2)
    bead_mark = (f'<circle cx="{number(TILE - BEAD_INSET - BEAD / 2)}" cy="{number(BEAD_INSET + BEAD / 2)}" '
                 f'r="{number(BEAD / 2)}" fill="{ART}"/>') if bead else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" {CANVAS}>'
        "<defs>"
        f'<linearGradient id="face" {line}><stop offset="0" stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/></linearGradient>'
        '<filter id="drop" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="5"/></filter>'
        f'<clipPath id="shape"><rect width="{TILE}" height="{TILE}" rx="{number(RADIUS)}"/></clipPath>'
        f'<mask id="highlight"><rect x="-1" y="-1" width="{TILE + 2}" height="{TILE + 2}" fill="#fff"/>'
        f'<rect y="1" width="{TILE}" height="{TILE}" rx="{number(RADIUS)}" fill="#000"/></mask>'
        "</defs>"
        f'<rect y="4" width="{TILE}" height="{TILE}" rx="{number(RADIUS)}" fill="#000" fill-opacity=".5" filter="url(#drop)"/>'
        f'<rect x="-1" y="-1" width="{TILE + 2}" height="{TILE + 2}" rx="{number(RADIUS + 1)}" fill="#000" fill-opacity=".6"/>'
        f'<rect width="{TILE}" height="{TILE}" rx="{number(RADIUS)}" fill="url(#face)"/>'
        f'<rect width="{TILE}" height="{TILE}" fill="#fff" fill-opacity=".06" clip-path="url(#shape)" mask="url(#highlight)"/>'
        f'<svg x="{offset}" y="{offset}" width="{glyph_size}" height="{glyph_size}" viewBox="0 0 24 24" fill="none" '
        f'color="{colour}" stroke="{colour}" stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round">{paths}</svg>'
        f"{bead_mark}</svg>\n"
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
