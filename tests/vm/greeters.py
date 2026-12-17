import base64
import shlex
import subprocess
import tempfile
from pathlib import Path

from generate.chart import load_surface
from generate.look import channels
from tests.vm import vm
from tests.vm.pictures import PPM_HEADER
from tests.vm.pixels import Picture, close_to

GUEST_WORK = "/tmp/ichor-backdrop"
LOCK = load_surface("lock")
LUMINANCE = (0.213, 0.715, 0.072)
FONT_PROBE = """
import sys
from PyQt6.QtGui import QFont, QFontMetricsF, QGuiApplication

app = QGuiApplication(["probe"])
font = QFont("Geist")
font.setPixelSize(int(sys.argv[2]))
font.setWeight(QFont.Weight(int(sys.argv[3])))
print(QFontMetricsF(font).horizontalAdvance(sys.argv[1]))
"""


def blend(rgba: str, under: str) -> str:
    (top, alpha), (bottom, _) = channels(rgba), channels(under)
    return "#" + "".join(f"{round(t * alpha + b * (1 - alpha)):02x}" for t, b in zip(top, bottom))


def reference_backdrop(width: int, height: int, overlay: str) -> Picture:
    vm.ssh(f"mkdir -p {GUEST_WORK} && cp ~/dotfiles/wallpapers/strata-pano.jpg {GUEST_WORK}/ && cd ~/dotfiles && "
           f"python3 -m generate.greeter --reference-backdrop {width} {height} {shlex.quote(overlay)} > {GUEST_WORK}/backdrop.svg && "
           f"rsvg-convert -o {GUEST_WORK}/backdrop.png {GUEST_WORK}/backdrop.svg")
    path = Path(tempfile.mkdtemp()) / "backdrop.png"
    path.write_bytes(base64.b64decode(vm.ssh(f"base64 -w0 {GUEST_WORK}/backdrop.png").stdout))
    return Picture(path)


def text_width(text: str, size: float, weight: int) -> float:
    command = f"QT_QPA_PLATFORM=offscreen python3 -c {shlex.quote(FONT_PROBE)} {shlex.quote(text)} {round(size * 2)} {int(weight)}"
    return float(vm.in_session(command, check=True)) / 2


def hex_colour(rgb) -> str:
    return "#" + "".join(f"{min(255, max(0, round(value))):02x}" for value in rgb)


def saturate(colour: str, amount: float) -> str:
    red, green, blue = channels(colour)[0]
    low, mid, high = LUMINANCE
    matrix = ((low + (1 - low) * amount, mid - mid * amount, high - high * amount),
              (low - low * amount, mid + (1 - mid) * amount, high - high * amount),
              (low - low * amount, mid - mid * amount, high + (1 - high) * amount))
    return hex_colour(row[0] * red + row[1] * green + row[2] * blue for row in matrix)


def mix(first: str, second: str, along: float) -> str:
    return hex_colour(a + (b - a) * along for a, b in zip(channels(first)[0], channels(second)[0]))


def blurred_glass(reference: Picture, box, fill: str) -> str:
    sigma = LOCK["lock.glass.blur"]
    margin = 3 * sigma
    left, top, right, bottom = box
    x0, y0 = max(0, left - margin), max(0, top - margin)
    x1, y1 = min(reference.width, right + margin), min(reference.height, bottom + margin)
    rows = [reference.pixels[3 * (y * reference.width + x0):3 * (y * reference.width + x1)] for y in range(y0, y1)]
    window = f"P6\n{x1 - x0} {y1 - y0}\n255\n".encode() + b"".join(rows)
    blurred = subprocess.run(["convert", "ppm:-", "-gaussian-blur", f"0x{sigma}", "ppm:-"], input=window, capture_output=True, check=True).stdout
    header = PPM_HEADER.match(blurred)
    width = int(header.group(1))
    x, y = (left + right) // 2 - x0, (top + bottom) // 2 - y0
    offset = header.end() + 3 * (y * width + x)
    return blend(fill, saturate("#" + blurred[offset:offset + 3].hex(), LOCK["lock.glass.saturate"] / 100))


def ink(picture: Picture, region, wanted, tolerance: int):
    left, top, right, bottom = region
    found = [(x, y) for y in range(top, bottom) for x in range(left, right) if close_to(picture.pixel(x, y), wanted, tolerance)]
    if not found:
        return None
    columns, rows = [x for x, _ in found], [y for _, y in found]
    return min(columns), min(rows), max(columns), max(rows), len(found)
