import argparse
import json
import math
import sys
from collections import Counter

from PyQt6.QtCore import QRect, QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QGuiApplication, QIcon, QImage, QPainter, QPalette, QPen

from generate.chart import load_surface
from generate.plasmastyle import border, css_sides

SIZE = 48
OPAQUE = 200


def rendered(name):
    pixmap = QIcon.fromTheme(name).pixmap(QSize(SIZE, SIZE), 1.0)
    return pixmap.toImage().convertToFormat(QImage.Format.Format_ARGB32)


def colours(image):
    counts = Counter()
    for y in range(image.height()):
        for x in range(image.width()):
            pixel = image.pixelColor(x, y)
            if pixel.alpha() >= OPAQUE:
                counts[(pixel.red(), pixel.green(), pixel.blue())] += 1
    return [[*rgb, count] for rgb, count in counts.most_common()]


def sheet(images, window, path):
    spec = load_surface("icons")
    cell = lambda key: spec[f"icons.symbolic.sheet.{key}"]
    padding = css_sides(cell("cell_padding"))
    line_width, line = border(cell("cell_border"))
    font = QFont(QGuiApplication.font())
    font.setPixelSize(cell("label_size"))
    metrics = QFontMetrics(font)
    width = max(cell("cell_min_width"), *(metrics.horizontalAdvance(name) + padding.left + padding.right for name in images))
    height = padding.top + SIZE + cell("label_gap") + metrics.height() + padding.bottom
    columns = math.ceil(math.sqrt(len(images)))
    rows = math.ceil(len(images) / columns)
    gap = cell("gap")
    canvas = QImage(gap + columns * (width + gap), gap + rows * (height + gap), QImage.Format.Format_ARGB32)
    canvas.fill(window)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setFont(font)
    for index, (name, image) in enumerate(images.items()):
        x = gap + index % columns * (width + gap)
        y = gap + index // columns * (height + gap)
        painter.setPen(QPen(QColor(line.colour), line_width))
        painter.setBrush(QColor(cell("cell_background")))
        inset = line_width / 2
        painter.drawRoundedRect(QRectF(x + inset, y + inset, width - line_width, height - line_width),
                                cell("cell_radius"), cell("cell_radius"))
        painter.drawImage(x + (width - SIZE) // 2, y + padding.top, image)
        painter.setPen(QColor(cell("label_color")))
        painter.drawText(QRect(x, y + padding.top + SIZE + cell("label_gap"), width, metrics.height()),
                         Qt.AlignmentFlag.AlignHCenter, name)
    painter.end()
    canvas.save(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--text")
    parser.add_argument("--report")
    parser.add_argument("--sheet")
    parser.add_argument("names", nargs="+")
    args = parser.parse_args()
    app = QGuiApplication(sys.argv[:1])
    if args.text:
        palette = app.palette()
        palette.setColor(QPalette.ColorRole.WindowText, QColor(args.text))
        app.setPalette(palette)
    images = {name: rendered(name) for name in args.names}
    if args.report:
        with open(args.report, "w") as report:
            json.dump({name: colours(image) for name, image in images.items()}, report)
    if args.sheet:
        sheet(images, app.palette().color(QPalette.ColorRole.Window), args.sheet)


if __name__ == "__main__":
    main()
