import math
import re

from generate.chart import load_surface
from generate.png import encode

NUMBER = r"[-+]?(?:\d+\.?\d*|\.\d+)"
TOKEN = re.compile(rf"[A-Za-z]|{NUMBER}")
SKIPPED = re.compile(rf"[A-Za-z]|{NUMBER}|[\s,]+")


def rgb(colour):
    return tuple(int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5))


def parse(data):
    if SKIPPED.sub("", data):
        raise ValueError(f"unsupported path data: {data!r}")
    shapes, points, command, numbers = [], [], None, []

    def finish():
        nonlocal points
        if points:
            shapes.append(points)
        points = []

    for token in TOKEN.findall(data):
        if token.isalpha():
            if token not in "MLZ":
                raise ValueError(f"unsupported path command {token!r}")
            if token == "Z" and points:
                points.append(points[0])
            if token == "M":
                finish()
            command, numbers = token, []
            continue
        numbers.append(float(token))
        if len(numbers) == 2:
            if command not in ("M", "L"):
                raise ValueError(f"coordinates after {command!r}")
            points.append(tuple(numbers))
            numbers = []
    finish()
    return shapes


def segment_distance(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    length = dx * dx + dy * dy
    t = 0.0 if length == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def stroke_coverage(shapes, half, width, height):
    coverage = {}
    for points in shapes:
        for (ax, ay), (bx, by) in zip(points, points[1:] or points):
            for y in range(max(0, math.floor(min(ay, by) - half - 1)), min(height, math.ceil(max(ay, by) + half + 1))):
                for x in range(max(0, math.floor(min(ax, bx) - half - 1)), min(width, math.ceil(max(ax, bx) + half + 1))):
                    amount = half - segment_distance(x + 0.5, y + 0.5, ax, ay, bx, by) + 0.5
                    if amount > 0:
                        index = y * width + x
                        coverage[index] = max(coverage.get(index, 0.0), min(1.0, amount))
    return coverage


def composite(canvas, coverage, colour, opacity):
    for index, amount in coverage.items():
        alpha = amount * opacity
        keep = 1 - alpha
        base = 4 * index
        for channel in range(3):
            canvas[base + channel] = colour[channel] * alpha + canvas[base + channel] * keep
        canvas[base + 3] = alpha + canvas[base + 3] * keep


def disc_coverage(cx, cy, radius, width, height):
    coverage = {}
    for y in range(max(0, math.floor(cy - radius - 1)), min(height, math.ceil(cy + radius + 1))):
        for x in range(max(0, math.floor(cx - radius - 1)), min(width, math.ceil(cx + radius + 1))):
            amount = radius - math.hypot(x + 0.5 - cx, y + 0.5 - cy) + 0.5
            if amount > 0:
                coverage[y * width + x] = min(1.0, amount)
    return coverage


def render(mark, scale):
    width, height = round(mark["w"] * scale), round(mark["h"] * scale)
    canvas = [0.0] * (4 * width * height)
    for path in mark["paths"]:
        shapes = [[(x * scale, y * scale) for x, y in points] for points in parse(path["d"])]
        coverage = stroke_coverage(shapes, path["width"] * scale / 2, width, height)
        composite(canvas, coverage, rgb(path["stroke"]), path["opacity"])
    core = mark["core"]
    fill = core.get("fill") or load_surface("fffetch")["fffetch.mark.core.fill"]
    composite(canvas, disc_coverage(core["cx"] * scale, core["cy"] * scale, core["r"] * scale, width, height), rgb(fill), 1.0)
    rgba = bytearray(4 * width * height)
    for pixel in range(width * height):
        alpha = canvas[4 * pixel + 3]
        if alpha > 0:
            for channel in range(3):
                rgba[4 * pixel + channel] = min(255, round(canvas[4 * pixel + channel] / alpha * 255))
            rgba[4 * pixel + 3] = round(alpha * 255)
    return width, height, bytes(rgba)


def png(mark, scale):
    return encode(*render(mark, scale))
