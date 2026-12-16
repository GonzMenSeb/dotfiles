import sys

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPixmap
from PyQt6.QtWidgets import QApplication, QWidget

CAPTION = "ichor-backdrop"
STRIPES = "stripes"
GREY_MODE = "grey"
GREY = QColor(110, 110, 110)
BLACK = QColor("#000000")
WHITE = QColor("#ffffff")


def stripe_tile():
    tile = QImage(2, 1, QImage.Format.Format_RGB32)
    tile.setPixelColor(0, 0, BLACK)
    tile.setPixelColor(1, 0, WHITE)
    return QPixmap.fromImage(tile)


class Backdrop(QWidget):
    def __init__(self, mode):
        super().__init__()
        self.mode = mode
        self.tile = stripe_tile()
        self.setWindowTitle(CAPTION)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnBottomHint)

    def paintEvent(self, event):
        painter = QPainter(self)
        if self.mode == STRIPES:
            painter.drawTiledPixmap(self.rect(), self.tile)
        elif self.mode == GREY_MODE:
            painter.fillRect(self.rect(), GREY)
        else:
            split = int(self.mode)
            painter.fillRect(0, 0, split, self.height(), BLACK)
            painter.fillRect(split, 0, self.width() - split, self.height(), WHITE)


def main():
    app = QApplication(sys.argv)
    window = Backdrop(sys.argv[1])
    window.showMaximized()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
