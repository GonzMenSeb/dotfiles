import json
import sys
from pathlib import Path

from PyQt6.QtCore import QPoint, QTimer
from PyQt6.QtGui import QAction, QColor, QIcon, QKeySequence, QPainter
from PyQt6.QtWidgets import (QApplication, QCheckBox, QHBoxLayout, QLineEdit, QMainWindow, QMenu, QProgressBar,
                             QPushButton, QSizePolicy, QVBoxLayout, QWidget)

REPORT = Path("/tmp/ichor-gallery.json")
SWATCH = QColor(180, 180, 180)
MENU_AT = QPoint(40, 40)
MENU_DELAY_MS = 4000


class Swatch(QWidget):
    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def paintEvent(self, event):
        QPainter(self).fillRect(self.rect(), SWATCH)


def menu(parent):
    items = QMenu(parent)
    for icon, text, shortcut in (("document-new", "New window", "Ctrl+N"), ("edit-copy", "Copy", "Ctrl+C"),
                                 ("edit-paste", "Paste", "Ctrl+V")):
        action = QAction(QIcon.fromTheme(icon), text, items)
        action.setShortcut(QKeySequence(shortcut))
        items.addAction(action)
    items.addSeparator()
    items.addAction(QAction(QIcon.fromTheme("configure"), "Configure", items))
    return items


def report(popup, window, swatch):
    rows = [{"text": action.text(), "separator": action.isSeparator(), "height": popup.actionGeometry(action).height()}
            for action in popup.actions()]
    used = sum(row["height"] for row in rows)
    at = swatch.mapTo(window, MENU_AT)
    REPORT.write_text(json.dumps({"rows": rows, "menu_height": popup.height(), "menu_width": popup.width(),
                                  "frame": (popup.height() - used) / 2, "menu_at": [at.x(), at.y()],
                                  "swatch": SWATCH.name()}))


def main():
    REPORT.unlink(missing_ok=True)
    app = QApplication(sys.argv)
    window = QMainWindow()
    window.setWindowTitle("ichor-gallery")
    window.resize(800, 600)
    window.menuBar().addMenu(menu(window)).setText("File")
    body = QWidget()
    column = QVBoxLayout(body)
    row = QHBoxLayout()
    row.addWidget(QPushButton("Cancel"))
    row.addWidget(QPushButton("Apply"))
    column.addLayout(row)
    column.addWidget(QLineEdit(placeholderText="Search"))
    checked = QCheckBox("Checked")
    checked.setChecked(True)
    column.addWidget(checked)
    column.addWidget(QCheckBox("Unchecked"))
    progress = QProgressBar()
    progress.setValue(60)
    column.addWidget(progress)
    swatch = Swatch()
    column.addWidget(swatch)
    window.setCentralWidget(body)
    window.show()
    popup = menu(window)
    popup.aboutToShow.connect(lambda: QTimer.singleShot(0, lambda: report(popup, window, swatch)))
    QTimer.singleShot(MENU_DELAY_MS, lambda: popup.popup(swatch.mapToGlobal(MENU_AT)))
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
