import copy
import math
import re
import subprocess
import tempfile
from pathlib import Path

from tests.vm import vm


PPM_HEADER = re.compile(rb"P6\s+(\d+)\s+(\d+)\s+255\s")


class Picture:
    def __init__(self, path):
        data = subprocess.run(["convert", str(path), "-depth", "8", "ppm:-"], capture_output=True, check=True).stdout
        header = PPM_HEADER.match(data)
        self.width, self.height = int(header.group(1)), int(header.group(2))
        self.pixels = data[header.end():]

    def crop_rows(self, top, bottom):
        part = copy.copy(self)
        part.height = bottom - top
        part.pixels = self.pixels[3 * top * self.width:3 * bottom * self.width]
        return part

    def pixel(self, x, y):
        offset = 3 * (y * self.width + x)
        return "#" + self.pixels[offset:offset + 3].hex()

    def drift(self, other, step=24):
        points = [(x, y) for y in range(0, self.height, step) for x in range(0, self.width, step)]
        return sum(abs(luminance(self.pixel(*point)) - luminance(other.pixel(*point))) for point in points) / len(points)

    def mean(self, x, y, width, height):
        pixels = [channels(self.pixel(x + dx, y + dy)) for dx in range(width) for dy in range(height)]
        return [sum(p[i] for p in pixels) / len(pixels) for i in range(3)]


def channels(colour):
    if not isinstance(colour, str):
        return list(colour)
    return [int(colour[i:i + 2], 16) for i in (1, 3, 5)]


def luminance(colour):
    return sum(channels(colour)) / 3


def close_to(a, b, tolerance):
    return all(abs(x - y) <= tolerance for x, y in zip(channels(a), channels(b)))


def css_shadow(text):
    numbers = [int(n.removesuffix("px")) for n in text.split("rgba")[0].split()]
    alpha = float(text.split("rgba(")[1].rstrip(")").split(",")[3])
    return {"y": numbers[1], "blur": numbers[2], "spread": numbers[3], "alpha": alpha}


def css_alpha(shadow, size, point):
    sigma = shadow["blur"] / 2
    cdf = lambda value: 0.5 * (1 + math.erf(value / (sigma * math.sqrt(2))))
    spread, (width, height), (x, y) = shadow["spread"], size, point
    across = cdf(width + spread - x) - cdf(-spread - x)
    down = cdf(height + shadow["y"] + spread - y) - cdf(shadow["y"] - spread - y)
    return shadow["alpha"] * across * down


def shot(name):
    path = Path(tempfile.mkdtemp()) / f"{name}.png"
    vm.shot(path)
    return Picture(path)


def settle(predicate, what):
    if not vm.wait_until(predicate, 30):
        raise RuntimeError(f"{what} did not happen within 30 s")


def runs(picture, points, predicate):
    found, start = [], None
    for index, point in enumerate(points):
        if predicate(picture.pixel(*point)):
            start = index if start is None else start
        elif start is not None:
            found.append((start, index - start))
            start = None
    if start is not None:
        found.append((start, len(points) - start))
    return found


def box_of(picture, region, colour, tolerance, reach=2):
    left, top, right, bottom = region
    hits = {(x, y) for y in range(top, bottom, 2) for x in range(left, right, 2) if close_to(picture.pixel(x, y), colour, tolerance)}
    largest = []
    while hits:
        pending, cluster = [hits.pop()], []
        while pending:
            x, y = pending.pop()
            cluster.append((x, y))
            for near in [(x + dx, y + dy) for dx in range(-reach, reach + 1, 2) for dy in range(-reach, reach + 1, 2)]:
                if near in hits:
                    hits.remove(near)
                    pending.append(near)
        largest = max(largest, cluster, key=len)
    if not largest:
        return None
    xs, ys = [x for x, _ in largest], [y for _, y in largest]
    fine = [(x, y) for y in range(max(top, min(ys) - 2), min(bottom, max(ys) + 3))
            for x in range(max(left, min(xs) - 2), min(right, max(xs) + 3)) if close_to(picture.pixel(x, y), colour, tolerance)]
    return min(x for x, _ in fine), min(y for _, y in fine), max(x for x, _ in fine) + 1, max(y for _, y in fine) + 1
