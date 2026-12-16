import base64
import shlex
import subprocess
import tempfile
from pathlib import Path

from generate.look import channels
from tests.vm import vm
from tests.vm.pixels import Picture

GUEST_WORK = "/tmp/ichor-backdrop"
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
    command = f"QT_QPA_PLATFORM=offscreen python3 -c {shlex.quote(FONT_PROBE)} {shlex.quote(text)} {int(size)} {int(weight)}"
    return float(vm.in_session(command, check=True))
