import configparser
import os
import select
import signal
import sys
import termios
import time
import tty
from array import array
from pathlib import Path

import chartvalues as chart

BITS = ((0x01, 0x08), (0x02, 0x10), (0x04, 0x20), (0x40, 0x80))
BRAILLE_BASE = 0x2800
DEPTH_FLOOR = -1e9
CSI = "\x1b["
RESET = CSI + "0m"
HIDE_CURSOR = CSI + "?25l"
SHOW_CURSOR = CSI + "?25h"
GREY = CSI + "90m"
LIGHT = CSI + "37m"
QUIT_KEYS = b"qQ"
KDE_SECTION, KDE_ANIMATION_KEY = "KDE", "AnimationDurationFactor"


class Canvas:
    def __init__(self, cols, rows):
        self.cols, self.rows = cols, rows
        self.width, self.height = cols * chart.CANVAS_DOT_GRID_X, rows * chart.CANVAS_DOT_GRID_Y
        self.bits = [0] * (cols * rows)
        self.depth = array("f", [DEPTH_FLOOR]) * (cols * rows)
        self.colour = [None] * (cols * rows)

    def put(self, x, y, z, rgb):
        x, y = int(x), int(y)
        if x < 0 or y < 0 or x >= self.width or y >= self.height:
            return
        cell = y // chart.CANVAS_DOT_GRID_Y * self.cols + x // chart.CANVAS_DOT_GRID_X
        self.bits[cell] |= BITS[y % chart.CANVAS_DOT_GRID_Y][x % chart.CANVAS_DOT_GRID_X]
        if z > self.depth[cell]:
            self.depth[cell] = z
            self.colour[cell] = rgb

    def cells(self):
        return [[(self.bits[at], hex_of(self.colour[at]) if self.bits[at] else None)
                 for at in range(row * self.cols, (row + 1) * self.cols)] for row in range(self.rows)]


def hex_of(rgb):
    return "#%02x%02x%02x" % tuple(int(channel) for channel in rgb)


def ramp(stops, t):
    t = max(0, min(1, t))
    last = len(stops) - 1
    position = t * last
    index = min(last - 1, int(position))
    fraction = position - index
    low, high = stops[index], stops[index + 1]
    return tuple(low[channel] + (high[channel] - low[channel]) * fraction for channel in range(3))


def truecolour(rgb):
    return f"{CSI}38;2;{';'.join(str(int(channel)) for channel in rgb)}m"


def encode(cells, previous=None):
    lines = []
    for row in cells:
        parts, current = [], None
        for bits, colour in row:
            if not bits:
                parts.append(" ")
                continue
            if colour and colour != current:
                parts.append(truecolour(int(colour[at:at + 2], 16) for at in (1, 3, 5)))
                current = colour
            parts.append(chr(BRAILLE_BASE + bits))
        lines.append("".join(parts) + RESET)
    text = "\n".join(lines)
    return f"\r{CSI}{len(previous)}A{text}" if previous is not None else text


def status_line(parts, limit=None):
    out, used = [], 0
    for sgr, text in parts:
        if limit is not None:
            text = text[:max(0, limit - used)]
        used += len(text)
        if text:
            out.append(f"{sgr}{text}{RESET}" if sgr else text)
    return "".join(out)


def terminal_size():
    if sys.stdout.isatty():
        try:
            size = os.get_terminal_size(sys.stdout.fileno())
        except OSError:
            return None
        if size.columns > 0 and size.lines > 1:
            return size.columns, size.lines
    return None


def pane_size(default):
    size = terminal_size()
    return (size[0], size[1] - 1) if size else default


def reduced_motion():
    base = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    parser = configparser.ConfigParser(strict=False, interpolation=None, delimiters=("=",), allow_no_value=True)
    try:
        parser.read(Path(base) / "kdeglobals", encoding="utf-8")
        return float(parser.get(KDE_SECTION, KDE_ANIMATION_KEY)) == 0
    except (configparser.Error, ValueError, TypeError, OSError):
        return False


def stop(*_):
    raise KeyboardInterrupt


def quit_pressed(fd, timeout):
    if fd is None:
        time.sleep(timeout)
        return False
    ready, _, _ = select.select([fd], [], [], timeout)
    return bool(ready) and any(key in os.read(fd, 64) for key in QUIT_KEYS)


def run(frame, status, fps, still, first, offset):
    size = terminal_size()
    text = status_line(status, size[0] if size else None)
    still = still or reduced_motion() or size is None
    cells = frame(first)
    out = sys.stdout
    if still:
        ending = "" if size is not None and size[1] <= len(cells) + 1 else "\n"
        out.write(f"{encode(cells)}\n{text}{ending}")
        out.flush()
        return
    fd = sys.stdin.fileno() if sys.stdin.isatty() else None
    saved = termios.tcgetattr(fd) if fd is not None else None
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGHUP, stop)
    out.write(HIDE_CURSOR)
    try:
        if fd is not None:
            tty.setcbreak(fd)
        out.write(f"{encode(cells)}\n{text}")
        out.flush()
        start = time.monotonic()
        while True:
            began = time.monotonic()
            drawn = frame(offset + began - start)
            out.write(f"{encode(drawn, cells)}\n{text}")
            out.flush()
            cells = drawn
            if quit_pressed(fd, max(0.0, 1 / fps - (time.monotonic() - began))):
                break
    except KeyboardInterrupt:
        pass
    finally:
        if saved is not None:
            termios.tcsetattr(fd, termios.TCSADRAIN, saved)
        out.write(f"{RESET}\n{SHOW_CURSOR}")
        out.flush()
