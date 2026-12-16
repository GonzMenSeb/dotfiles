import json
import sys
from pathlib import Path

from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QGuiApplication, QIcon, QPalette

REPORT = Path("/tmp/ichor-probe.json")


def main():
    app = QGuiApplication(sys.argv)

    def report():
        highlight = app.palette().color(QPalette.ColorGroup.Active, QPalette.ColorRole.Highlight).name()
        REPORT.write_text(json.dumps({"icons": QIcon.themeName(), "highlight": highlight}))

    timer = QTimer(interval=500, timeout=report)
    timer.start()
    report()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
