import sys

from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QApplication, QWidget

CONTENT = (640, 400)


class Pane(QWidget):
    def __init__(self, title, colour):
        super().__init__()
        self.colour = QColor(colour)
        self.setWindowTitle(title)
        self.setFixedSize(*CONTENT)

    def paintEvent(self, event):
        QPainter(self).fillRect(self.rect(), self.colour)


def main():
    title, colour = sys.argv[1:]
    app = QApplication(sys.argv)
    pane = Pane(title, colour)
    pane.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
