import argparse
import math
import sys
from array import array
from functools import lru_cache
from pathlib import Path

import braille
import chartvalues as chart

HOURS = 24
HOUR_MAX = HOURS - 1
DAY_MAX = len(chart.WEEKDAYS) - 1
TILT_RATE = 0.22
SCALE = 0.37
ORIGIN = (0.5, 0.6)
DAY_SQUASH = 0.8
HEIGHT_SPAN, HEIGHT_DROP = 1.3, 0.42
BASE_LEVEL = -60
BASE_DEPTH = -50
RED_DEPTH_BIAS = 0.04
INSIDE_TOLERANCE = -0.02
EMPTY_DEPTH = -1e8
FRAME_SEGMENTS = ((0, 0, HOUR_MAX, 0, 120), (HOUR_MAX, 0, HOUR_MAX, DAY_MAX, 80), (HOUR_MAX, DAY_MAX, 0, DAY_MAX, 120),
                  (0, DAY_MAX, 0, 0, 80))
HOUR_LINE_SAMPLES = 260
DAY_LINE_SAMPLES = 620
STATUS_FORMAT = "{name}  {hours} × {days}   hidden lines   "
PEAK_FORMAT = "{day} {hour:02d}:00  {value} ms"


def read_p95(path):
    cells = {}
    for line in Path(path).read_text().splitlines():
        fields = line.split()
        if fields:
            cells[int(fields[0]), int(fields[1])] = float(fields[2])
    hours = max(hour for hour, _ in cells) + 1
    days = max(day for _, day in cells) + 1
    if (hours, days) != (HOURS, DAY_MAX + 1) or len(cells) != hours * days:
        raise ValueError(f"{path}: expected {HOURS} hours of {DAY_MAX + 1} days")
    return [[cells[hour, day] for day in range(days)] for hour in range(hours)]


def bell(centre, width, at):
    return math.exp(-(((at - centre) / width) ** 2))


@lru_cache(maxsize=None)
def analytic(h, d):
    weekday = 1 if d < chart.MESH_LAT_WEEKEND_FROM_DAY else chart.MESH_LAT_WEEKEND_FACTOR
    v = chart.MESH_LAT_BASE
    v += chart.MESH_LAT_AFTERNOON_AMPLITUDE * bell(chart.MESH_LAT_AFTERNOON_HOUR, chart.MESH_LAT_AFTERNOON_HOUR_WIDTH, h) * weekday
    v += chart.MESH_LAT_MORNING_AMPLITUDE * bell(chart.MESH_LAT_MORNING_HOUR, chart.MESH_LAT_MORNING_HOUR_WIDTH, h) * weekday
    v += chart.MESH_LAT_NIGHT_AMPLITUDE * bell(chart.MESH_LAT_NIGHT_HOUR, chart.MESH_LAT_NIGHT_HOUR_WIDTH, h)
    v += chart.MESH_LAT_INCIDENT_AMPLITUDE * (bell(chart.MESH_LAT_INCIDENT_HOUR, chart.MESH_LAT_INCIDENT_HOUR_WIDTH, h)
                                              * bell(chart.MESH_LAT_INCIDENT_DAY, chart.MESH_LAT_INCIDENT_DAY_WIDTH, d))
    v += chart.MESH_LAT_FRIDAY_AMPLITUDE * (bell(chart.MESH_LAT_FRIDAY_HOUR, chart.MESH_LAT_FRIDAY_HOUR_WIDTH, h)
                                            * bell(chart.MESH_LAT_FRIDAY_DAY, chart.MESH_LAT_FRIDAY_DAY_WIDTH, d))
    v += (chart.MESH_LAT_RIPPLE_AMPLITUDE * math.sin(h * chart.MESH_LAT_RIPPLE_HOUR_RATE + d * chart.MESH_LAT_RIPPLE_DAY_RATE)
          * math.cos(h * chart.MESH_LAT_RIPPLE_ENVELOPE_RATE))
    return v


def frame(t, cols, rows, sample):
    canvas = braille.Canvas(cols, rows)
    width, height = canvas.width, canvas.height
    rotation_z = (chart.MESH_ROTATION_Z_BASE + chart.MESH_ROTATION_Z_SWING * math.sin(t * TILT_RATE)) * math.pi / 180
    rotation_x = chart.MESH_ROTATION_X * math.pi / 180
    cos_z, sin_z, cos_x, sin_x = math.cos(rotation_z), math.sin(rotation_z), math.cos(rotation_x), math.sin(rotation_x)
    scale, origin_x, origin_y = width * SCALE, width * ORIGIN[0], height * ORIGIN[1]
    z_max, red_at = chart.LATENCY_Z_MAX, chart.MESH_RED_THRESHOLD

    def project(h, d, v):
        x = h / HOUR_MAX * 2 - 1
        y = (d / DAY_MAX * 2 - 1) * DAY_SQUASH
        z = v / z_max * HEIGHT_SPAN - HEIGHT_DROP
        x1, y1 = x * cos_z - y * sin_z, x * sin_z + y * cos_z
        return origin_x + x1 * scale, origin_y - (y1 * cos_x + z * sin_x) * scale, z * cos_x - y1 * sin_x

    zbuffer = array("f", [braille.DEPTH_FLOOR]) * (width * height)
    steps_h, steps_d = chart.MESH_SURFACE_RESOLUTION_HOURS, chart.MESH_SURFACE_RESOLUTION_DAYS
    grid = []
    for i in range(steps_h + 1):
        h = i / steps_h * HOUR_MAX
        grid.append([project(h, j / steps_d * DAY_MAX, sample(h, j / steps_d * DAY_MAX)) for j in range(steps_d + 1)])

    def triangle(a, b, c):
        x0 = max(0, math.floor(min(a[0], b[0], c[0])))
        x1 = min(width - 1, math.ceil(max(a[0], b[0], c[0])))
        y0 = max(0, math.floor(min(a[1], b[1], c[1])))
        y1 = min(height - 1, math.ceil(max(a[1], b[1], c[1])))
        denominator = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(denominator) < 1e-9:
            return
        for y in range(y0, y1 + 1):
            py = y + 0.5
            for x in range(x0, x1 + 1):
                px = x + 0.5
                l1 = ((b[1] - c[1]) * (px - c[0]) + (c[0] - b[0]) * (py - c[1])) / denominator
                l2 = ((c[1] - a[1]) * (px - c[0]) + (a[0] - c[0]) * (py - c[1])) / denominator
                l3 = 1 - l1 - l2
                if l1 < INSIDE_TOLERANCE or l2 < INSIDE_TOLERANCE or l3 < INSIDE_TOLERANCE:
                    continue
                z = l1 * a[2] + l2 * b[2] + l3 * c[2]
                at = y * width + x
                if z > zbuffer[at]:
                    zbuffer[at] = z

    for i in range(steps_h):
        for j in range(steps_d):
            triangle(grid[i][j], grid[i + 1][j], grid[i + 1][j + 1])
            triangle(grid[i][j], grid[i + 1][j + 1], grid[i][j + 1])

    stops, range_min, range_span = chart.MESH_DEPTH_RAMP_STOPS, chart.MESH_RAMP_RANGE_MIN, chart.MESH_RAMP_RANGE_SPAN
    tolerance = chart.MESH_HIDDEN_LINE_TOLERANCE

    def segment(h0, d0, h1, d1, n, base):
        for s in range(n + 1):
            h, d = h0 + (h1 - h0) * s / n, d0 + (d1 - d0) * s / n
            v = BASE_LEVEL if base else sample(h, d)
            px, py, pz = project(h, d, v)
            x, y = int(px), int(py)
            if x < 0 or y < 0 or x >= width or y >= height:
                continue
            if base:
                if zbuffer[y * width + x] > EMPTY_DEPTH:
                    continue
                canvas.put(x, y, BASE_DEPTH, chart.MESH_FLOOR_COLOR_RGB)
                continue
            if pz < zbuffer[y * width + x] - tolerance:
                continue
            hot = v >= red_at
            canvas.put(x, y, pz + (RED_DEPTH_BIAS if hot else 0),
                       chart.CANVAS_RED_RGB if hot else braille.ramp(stops, (v - range_min) / range_span))

    for corner in FRAME_SEGMENTS:
        segment(*corner, True)
    for h in range(HOURS):
        segment(h, 0, h, DAY_MAX, HOUR_LINE_SAMPLES, False)
    day, step = 0.0, chart.MESH_GRID_DAY_STEP
    while day <= DAY_MAX:
        segment(0, day, HOUR_MAX, day, DAY_LINE_SAMPLES, False)
        day += step
    return canvas.cells()


def status(name, grid):
    value, hour, day = max((value, hour, day) for hour, row in enumerate(grid) for day, value in enumerate(row))
    return [(braille.GREY, STATUS_FORMAT.format(name=name, hours=len(grid), days=len(grid[0]))),
            (braille.truecolour(chart.BRAILLE_MESH_PEAK_MARKER_COLOR), chart.BRAILLE_MESH_PEAK_MARKER_GLYPH),
            ("", " "),
            (braille.LIGHT, PEAK_FORMAT.format(day=chart.WEEKDAYS[day], hour=hour, value=round(value)))]


def size_argument(text):
    cols, _, rows = text.partition("x")
    if not (cols.isdigit() and rows.isdigit() and int(cols) > 0 and int(rows) > 0):
        raise argparse.ArgumentTypeError("expected COLSxROWS")
    return int(cols), int(rows)


def main():
    parser = argparse.ArgumentParser(description="The chart's braille latency mesh")
    parser.add_argument("path", help="p95.dat: hour, weekday and p95 latency per line, for the status line")
    parser.add_argument("--hidden", action="store_true", help="hidden lines (the only mode)")
    parser.add_argument("--fps", type=int, default=chart.BRAILLE_TORUS_FPS)
    parser.add_argument("--still", action="store_true", help="draw one frame and exit")
    parser.add_argument("--size", type=size_argument, metavar="COLSxROWS")
    arguments = parser.parse_args()
    try:
        grid = read_p95(arguments.path)
    except (OSError, ValueError, IndexError) as error:
        sys.exit(f"mesh.py: {error}")
    cols, rows = arguments.size or braille.pane_size((chart.BRAILLE_MESH_COLS, chart.BRAILLE_MESH_ROWS))
    braille.run(lambda t: frame(t, cols, rows, analytic), status(Path(arguments.path).name, grid), arguments.fps,
                arguments.still, chart.MESH_REDUCED_MOTION_T, chart.MESH_ANIM_OFFSET)


if __name__ == "__main__":
    main()
