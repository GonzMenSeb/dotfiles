import argparse
import hashlib
import json
import shutil
import sys
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from generate.chart import load_surface

PANORAMA = Path(__file__).resolve().parents[1] / "wallpapers/strata-pano.jpg"
PRIMARY_INDEX = 0
NOISE_STITCH = "stitch"
SVG_NAMESPACE = "http://www.w3.org/2000/svg"


@dataclass(frozen=True)
class Screen:
    index: int
    x: int
    y: int
    width: int
    height: int
    scale: float


@cache
def spec():
    return load_surface("monitors")


@cache
def panorama_sha():
    return hashlib.sha256(PANORAMA.read_bytes()).hexdigest()


def number(value):
    return f"{round(value, 4):.8g}"


def centre():
    low, high = (int(edge) for edge in spec()["monitors.wallpaper.center_monitor_x_range"].split(".."))
    return (low + high) / 2


def canvas_rect(screen, primary):
    factor = spec()["monitors.primary.wallpaper.height"] / primary.height
    left = centre() - primary.width * factor / 2 + (screen.x - primary.x) * factor
    return left, (screen.y - primary.y) * factor, screen.width * factor, screen.height * factor


def pixels(screen):
    return round(screen.width * screen.scale), round(screen.height * screen.scale)


def grain_defs(index):
    g = spec()
    tile = g["monitors.grain.tile_size"]
    return (f'<filter id="noise{index}"><feTurbulence type="fractalNoise" baseFrequency="{g["monitors.grain.base_frequency"]}" '
            f'numOctaves="{g["monitors.grain.octaves"]}" stitchTiles="{NOISE_STITCH}"/>'
            f'<feColorMatrix values="{g["monitors.grain.color_matrix"]}"/></filter>'
            f'<pattern id="grain{index}" patternUnits="userSpaceOnUse" width="{tile}" height="{tile}">'
            f'<rect width="{tile}" height="{tile}" filter="url(#noise{index})"/></pattern>')


def screen_body(screen, primary, image, dim=1.0):
    s = spec()
    left, top, width, height = canvas_rect(screen, primary)
    factor = width / screen.width
    return (f'<defs>{grain_defs(screen.index)}</defs>'
            f'<rect x="{number(left)}" y="{number(top)}" width="{number(width)}" height="{number(height)}" fill="{s["monitors.wallpaper.floor_fill"]}"/>'
            f'<image href="{image.name}" x="0" y="0" width="{s["monitors.wallpaper.image.width"]}" height="{s["monitors.wallpaper.image.height"]}" '
            f'preserveAspectRatio="none" opacity="{s["monitors.wallpaper.opacity"] if dim == 1 else dim}"/>'
            f'<g transform="translate({number(left)} {number(top)}) scale({number(factor)})">'
            f'<rect width="{screen.width}" height="{screen.height}" fill="url(#grain{screen.index})" opacity="{s["monitors.grain.opacity"]}"/></g>')


def slice_svg(screen, primary, image, dim=1.0):
    width, height = pixels(screen)
    left, top, canvas_width, canvas_height = canvas_rect(screen, primary)
    return (f'<svg xmlns="{SVG_NAMESPACE}" width="{width}" height="{height}" '
            f'viewBox="{number(left)} {number(top)} {number(canvas_width)} {number(canvas_height)}" '
            f'preserveAspectRatio="{spec()["monitors.wallpaper.slice_mode"]}">'
            f'{screen_body(screen, primary, image, dim)}</svg>\n')


def union_svg(screens, image):
    primary = next(screen for screen in screens if screen.index == PRIMARY_INDEX)
    left, top = min(screen.x for screen in screens), min(screen.y for screen in screens)
    width = max(screen.x + screen.width for screen in screens) - left
    height = max(screen.y + screen.height for screen in screens) - top
    parts = []
    for screen in screens:
        x, y, w, h = canvas_rect(screen, primary)
        parts.append(f'<svg x="{screen.x - left}" y="{screen.y - top}" width="{screen.width}" height="{screen.height}" '
                     f'viewBox="{number(x)} {number(y)} {number(w)} {number(h)}" preserveAspectRatio="{spec()["monitors.wallpaper.slice_mode"]}">'
                     f'{screen_body(screen, primary, image)}</svg>')
    return (f'<svg xmlns="{SVG_NAMESPACE}" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
            f'{"".join(parts)}</svg>\n')


def slice_name(svg):
    return f"strata-{hashlib.sha256((svg + panorama_sha()).encode()).hexdigest()[:16]}.png"


def screens_of(state, kscreen):
    outputs = [output for output in kscreen["outputs"] if output.get("connected", True) and output["enabled"]]

    def scale_at(x, y):
        return next((output["scale"] for output in outputs if (output["pos"]["x"], output["pos"]["y"]) == (x, y)), 1.0)

    return [Screen(screen["index"], screen["x"], screen["y"], screen["width"], screen["height"], scale_at(screen["x"], screen["y"]))
            for screen in state["screens"]]


def ensure_image(directory):
    image = directory / PANORAMA.name
    if not image.is_file() or hashlib.sha256(image.read_bytes()).hexdigest() != panorama_sha():
        shutil.copyfile(PANORAMA, image)
    return image


def cut(screens, directory):
    directory.mkdir(parents=True, exist_ok=True)
    image = ensure_image(directory)
    primary = next(screen for screen in screens if screen.index == PRIMARY_INDEX)
    slices = {}
    for screen in screens:
        svg = slice_svg(screen, primary, image)
        target = directory / slice_name(svg)
        if not target.exists():
            target.with_suffix(".svg").write_text(svg)
        slices[str(screen.index)] = str(target)
    return slices


def prune(directory, slices):
    keep = {PANORAMA.name, *(Path(path).name for path in slices.values())}
    for file in directory.iterdir():
        if file.is_file() and file.name not in keep:
            file.unlink()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--state", type=Path)
    parser.add_argument("--kscreen", type=Path)
    parser.add_argument("--prune", type=Path, metavar="SLICES_JSON")
    args = parser.parse_args()
    if args.prune:
        prune(args.out, json.loads(args.prune.read_text()))
        return
    if not (args.state and args.kscreen):
        parser.error("--state and --kscreen are required without --prune")
    screens = screens_of(json.loads(args.state.read_text()), json.loads(args.kscreen.read_text()))
    json.dump(cut(screens, args.out), sys.stdout, indent=1)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
