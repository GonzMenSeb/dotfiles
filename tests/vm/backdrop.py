import sys

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPixmap
from PyQt6.QtWidgets import QApplication, QWidget

CAPTION = "ichor-backdrop"
STRIPES = "stripes"
BLACK = QColor("#000000")
WHITE = QColor("#ffffff")


def stripe_tile():
    tile = QImage(2, 1, QImage.Format.Format_RGB32)
    tile.setPixelColor(0, 0, BLACK)
    tile.setPixelColor(1, 0, WHITE)
    return QPixmap.fromImage(tile)


class Backdrop(QWidget):
    def __init__(self, split):
        super().__init__()
        self.split = split
        self.tile = stripe_tile()
        self.setWindowTitle(CAPTION)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnBottomHint)

    def paintEvent(self, event):
        painter = QPainter(self)
        if self.split is None:
            painter.drawTiledPixmap(self.rect(), self.tile)
            return
        painter.fillRect(0, 0, self.split, self.height(), BLACK)
        painter.fillRect(self.split, 0, self.width() - self.split, self.height(), WHITE)


def main():
    app = QApplication(sys.argv)
    window = Backdrop(None if sys.argv[1] == STRIPES else int(sys.argv[1]))
    window.showMaximized()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
