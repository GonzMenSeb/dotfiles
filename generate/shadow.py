import math
from dataclasses import dataclass
from functools import cache
from typing import NamedTuple

from generate.look import byte, channels, css_shadow

GRID = 0.25
REACH_IN_SIGMAS = 3
TILE_BOX_SCALE = 10
SEAM = 0.5 / 255


@dataclass(frozen=True)
class BoxShadow:
    y: int
    blur: int
    spread: int
    alpha: float
    colour: tuple[int, int, int]


class Margins(NamedTuple):
    top: int
    right: int
    bottom: int
    left: int


@dataclass(frozen=True)
class Tile:
    width: int
    height: int
    rgba: bytes


def parse(css):
    values = css_shadow(css)
    colour = tuple(channels("rgba" + css.split("rgba")[1])[0])
    return BoxShadow(values["y"], values["blur"], values["spread"], values["alpha"], colour)


def padding(s):
    reach = s.blur + s.spread
    return Margins(max(0, reach - s.y), reach, reach + s.y, reach)


def inside(box, radius, x, y):
    left, top, right, bottom = box
    if not (left <= x <= right and top <= y <= bottom):
        return False
    nearest_x = min(max(x, left + radius), right - radius)
    nearest_y = min(max(y, top + radius), bottom - radius)
    return math.hypot(x - nearest_x, y - nearest_y) <= radius


def through(start, end, t, sigma):
    scale = sigma * math.sqrt(2)
    return 0.5 * (math.erf((t - start) / scale) - math.erf((t - end) / scale))


@cache
def notch(radius):
    cells = round(radius / GRID)
    offsets = [radius - (i + 0.5) * GRID for i in range(cells)]
    return tuple((du, dv) for du in offsets for dv in offsets if du * du + dv * dv > radius * radius)


def distance_to_span(t, a, b):
    return max(min(a, b) - t, 0, t - max(a, b))


def blurred(shape, radius, sigma, x, y):
    left, top, right, bottom = shape
    covered = through(left, right, x, sigma) * through(top, bottom, y, sigma)
    two_variance = 2 * sigma * sigma
    weight = GRID * GRID / (math.pi * two_variance)
    for centre_x, out_x in ((left + radius, -1), (right - radius, 1)):
        for centre_y, out_y in ((top + radius, -1), (bottom - radius, 1)):
            gap = math.hypot(distance_to_span(x, centre_x, centre_x + out_x * radius),
                             distance_to_span(y, centre_y, centre_y + out_y * radius))
            if gap > REACH_IN_SIGMAS * sigma:
                continue
            dx, dy = x - centre_x, y - centre_y
            covered -= weight * sum(math.exp(-((dx - out_x * du) ** 2 + (dy - out_y * dv) ** 2) / two_variance)
                                    for du, dv in notch(radius))
    return max(0.0, covered)


def alpha(s, box, radius, x, y):
    if inside(box, radius, x, y):
        return 0.0
    left, top, right, bottom = box
    shape = (left - s.spread, top + s.y - s.spread, right + s.spread, bottom + s.y + s.spread)
    return s.alpha * blurred(shape, max(0, radius + s.spread), s.blur / 2, x, y)


def reach(radius, line, edge_profile):
    depth = radius
    while max(abs(a - b) for a, b in zip(line(depth), edge_profile)) >= SEAM:
        depth += 1
    return depth


@cache
def tiles(s, radius):
    pad = padding(s)
    span = TILE_BOX_SCALE * (s.blur + abs(s.y) + abs(s.spread) + radius)
    box = (0, 0, span, span)
    middle = span // 2

    def at(x, y):
        return alpha(s, box, radius, x + 0.5, y + 0.5)

    left_strip, top_strip, bottom_strip = range(-pad.left, radius), range(-pad.top, radius), range(span - radius, span + pad.bottom)
    left_edge = [at(x, middle) for x in left_strip]
    # Every corner shares one width and one height. KWin's atlas then sets each stretched edge tile beside its own corner
    # (scene/opengl/ninepatch.cpp), and on a short window its midpoint crop (scene/shadowitem.cpp) stays inside the window.
    along = max(reach(radius, lambda depth: [at(x, depth) for x in left_strip], left_edge),
                reach(radius, lambda depth: [at(x, span - 1 - depth) for x in left_strip], left_edge))
    inward = max(reach(radius, lambda depth: [at(depth, y) for y in top_strip], [at(middle, y) for y in top_strip]),
                 reach(radius, lambda depth: [at(depth, y) for y in bottom_strip], [at(middle, y) for y in bottom_strip]))
    regions = {
        "shadow-top": (middle, -pad.top, 1, pad.top + radius),
        "shadow-topright": (span - inward, -pad.top, inward + pad.right, pad.top + along),
        "shadow-right": (span - radius, middle, radius + pad.right, 1),
        "shadow-bottomright": (span - inward, span - along, inward + pad.right, along + pad.bottom),
        "shadow-bottom": (middle, span - radius, 1, radius + pad.bottom),
        "shadow-bottomleft": (-pad.left, span - along, pad.left + inward, along + pad.bottom),
        "shadow-left": (-pad.left, middle, pad.left + radius, 1),
        "shadow-topleft": (-pad.left, -pad.top, pad.left + inward, pad.top + along),
    }
    return {name: Tile(width, height, b"".join(bytes((*s.colour, byte(at(x0 + i, y0 + j))))
                                               for j in range(height) for i in range(width)))
            for name, (x0, y0, width, height) in regions.items()}
