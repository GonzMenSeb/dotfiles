import argparse
import math
import sys

import braille
import chartvalues as chart

FULL_TURN = 6.2832
TILT = (1.02, 0.22, 0.31)
YAW = (0.38, 0.19)
MERIDIAN_PHASE = 0.35
CENTRE_DROP = 2
RED_DEPTH_BIAS = 0.6
STATUS_FORMAT = "torus  R {major:.2f}  r {minor:.2f}   {fps} fps   {dots_x} × {dots_y} dots   q quit"


def frame(t, cols, rows):
    canvas = braille.Canvas(cols, rows)
    major, minor = chart.TORUS_MAJOR_RADIUS, chart.TORUS_MINOR_RADIUS
    reach = major + minor
    spin = t * chart.TORUS_SPIN_RATE
    tilt = TILT[0] + TILT[1] * math.sin(t * TILT[2])
    yaw = YAW[0] * math.sin(t * YAW[1])
    cos_tilt, sin_tilt, cos_yaw, sin_yaw = math.cos(tilt), math.sin(tilt), math.cos(yaw), math.sin(yaw)
    scale = canvas.height * chart.TORUS_DRAW_SCALE
    origin_x, origin_y = canvas.width / 2, canvas.height / 2 + CENTRE_DROP
    distance, exponent = chart.TORUS_PERSPECTIVE_DISTANCE, chart.TORUS_DEPTH_EXPONENT
    stops, red = chart.TORUS_DEPTH_RAMP_STOPS, chart.CANVAS_RED_RGB
    near = chart.TORUS_RED_DEPTH_THRESHOLD
    put = canvas.put

    def point(u, v, is_red):
        u += spin
        radius = major + minor * math.cos(v)
        x, y, z = radius * math.cos(u), radius * math.sin(u), minor * math.sin(v)
        y1, z1 = y * cos_tilt - z * sin_tilt, y * sin_tilt + z * cos_tilt
        x2, z2 = x * cos_yaw + z1 * sin_yaw, -x * sin_yaw + z1 * cos_yaw
        perspective = distance / (distance - z2)
        depth = (z2 + reach) / (2 * reach)
        hot = is_red and depth > near
        colour = red if hot else braille.ramp(stops, max(depth, 0) ** exponent)
        put(origin_x + x2 * scale * perspective, origin_y + y1 * scale * perspective, z2 + (RED_DEPTH_BIAS if hot else 0), colour)

    rings, meridians = chart.TORUS_RINGS_COUNT, chart.TORUS_MERIDIANS_COUNT
    ring_samples, meridian_samples = chart.TORUS_RING_SAMPLES, chart.TORUS_MERIDIAN_SAMPLES
    for k in range(rings):
        u = k / rings * FULL_TURN
        for s in range(ring_samples):
            point(u, s / ring_samples * FULL_TURN, k == chart.TORUS_RED_RING_INDEX)
    for k in range(meridians):
        v = k / meridians * FULL_TURN + MERIDIAN_PHASE
        for s in range(meridian_samples):
            point(s / meridian_samples * FULL_TURN, v, False)
    return canvas.cells()


def status(fps, cols, rows):
    text = STATUS_FORMAT.format(major=chart.TORUS_MAJOR_RADIUS, minor=chart.TORUS_MINOR_RADIUS, fps=fps,
                                dots_x=cols * chart.CANVAS_DOT_GRID_X, dots_y=rows * chart.CANVAS_DOT_GRID_Y)
    return [(braille.GREY, text)]


def size_argument(text):
    cols, _, rows = text.partition("x")
    if not (cols.isdigit() and rows.isdigit() and int(cols) > 0 and int(rows) > 0):
        raise argparse.ArgumentTypeError("expected COLSxROWS")
    return int(cols), int(rows)


def main():
    parser = argparse.ArgumentParser(description="The chart's braille torus")
    parser.add_argument("--fps", type=int, default=chart.BRAILLE_TORUS_FPS)
    parser.add_argument("--still", action="store_true", help="draw one frame and exit")
    parser.add_argument("--size", type=size_argument, metavar="COLSxROWS")
    arguments = parser.parse_args()
    cols, rows = arguments.size or braille.pane_size((chart.BRAILLE_TORUS_COLS, chart.BRAILLE_TORUS_ROWS))
    braille.run(lambda t: frame(t, cols, rows), status(arguments.fps, cols, rows), arguments.fps, arguments.still,
                chart.TORUS_REDUCED_MOTION_T, chart.TORUS_ANIM_OFFSET)


if __name__ == "__main__":
    sys.exit(main())
