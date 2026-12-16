import json
import sys
from pathlib import Path

from PyQt6.QtCore import QPoint, QRect, Qt, QTimer
from PyQt6.QtGui import QAction, QColor, QIcon, QKeySequence, QPainter
from PyQt6.QtWidgets import (QApplication, QCheckBox, QHBoxLayout, QLineEdit, QListWidget, QMainWindow, QMenu,
                             QProgressBar, QPushButton, QRadioButton, QSizePolicy, QSlider, QStyle,
                             QStyleOptionButton, QStyleOptionProgressBar, QStyleOptionSlider, QToolTip, QVBoxLayout,
                             QWidget)

COMMANDS = Path("/tmp/ichor-gallery.cmd")
REPORT = Path("/tmp/ichor-gallery.json")
SWATCH = QColor(180, 180, 180)
MENU_AT = QPoint(40, 40)


class Swatch(QWidget):
    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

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


def scroll_bar_option(bar):
    option = QStyleOptionSlider()
    option.initFrom(bar)
    option.subControls = QStyle.SubControl.SC_All
    option.orientation = bar.orientation()
    option.minimum, option.maximum = bar.minimum(), bar.maximum()
    option.sliderPosition, option.sliderValue = bar.sliderPosition(), bar.value()
    option.singleStep, option.pageStep = bar.singleStep(), bar.pageStep()
    option.upsideDown = bar.invertedAppearance()
    if bar.orientation() == Qt.Orientation.Horizontal:
        option.state |= QStyle.StateFlag.State_Horizontal
    return option


class Gallery(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ichor-gallery")
        self.resize(800, 600)
        self.menuBar().addMenu(menu(self)).setText("File")
        body = QWidget()
        column = QVBoxLayout(body)
        margins = column.contentsMargins()
        column.setContentsMargins(margins.left(), margins.top(), 0, 0)
        buttons = QHBoxLayout()
        self.cancel, self.apply = QPushButton("Cancel"), QPushButton("Apply")
        self.apply.setDefault(True)
        buttons.addWidget(self.cancel)
        buttons.addWidget(self.apply)
        column.addLayout(buttons)
        self.search = QLineEdit(placeholderText="Search")
        column.addWidget(self.search)
        checks = QHBoxLayout()
        self.checked, self.unchecked = QCheckBox("Checked"), QCheckBox("Unchecked")
        self.checked.setChecked(True)
        self.radio_on, self.radio_off = QRadioButton("On"), QRadioButton("Off")
        self.radio_on.setChecked(True)
        for widget in (self.checked, self.unchecked, self.radio_on, self.radio_off):
            checks.addWidget(widget)
        column.addLayout(checks)
        self.progress = QProgressBar()
        self.progress.setValue(60)
        column.addWidget(self.progress)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setValue(40)
        column.addWidget(self.slider)
        lower = QHBoxLayout()
        self.list = QListWidget()
        self.list.addItems([f"Row {n}" for n in range(60)])
        self.list.setFixedWidth(220)
        lower.addWidget(self.list)
        self.swatch = Swatch()
        lower.addWidget(self.swatch)
        column.addLayout(lower)
        self.setCentralWidget(body)
        self.popup = menu(self)
        self.seq = None
        self.poll = QTimer(self, interval=100, timeout=self.read_command)
        self.poll.start()

    def read_command(self):
        if not COMMANDS.exists():
            return
        seq, _, name = COMMANDS.read_text().strip().partition(" ")
        if seq == self.seq:
            return
        self.seq = seq
        if name != "menu":
            self.popup.close()
            QToolTip.hideText()
        if name == "menu":
            self.popup.popup(self.swatch.mapToGlobal(MENU_AT))
        elif name == "focus-button":
            self.cancel.setFocus(Qt.FocusReason.TabFocusReason)
        elif name == "focus-input":
            self.search.setFocus(Qt.FocusReason.TabFocusReason)
        elif name == "tooltip":
            QToolTip.showText(self.apply.mapToGlobal(QPoint(20, 40)), "Tooltip", self.apply)
        else:
            self.swatch.setFocus(Qt.FocusReason.OtherFocusReason)
        QTimer.singleShot(600, lambda: self.report(seq))

    def place(self, widget, rect=None):
        rect = rect if rect is not None else widget.rect()
        at = widget.mapTo(self, rect.topLeft())
        return [at.x(), at.y(), rect.width(), rect.height()]

    def indicator(self, widget, element):
        option = QStyleOptionButton()
        widget.initStyleOption(option)
        return self.place(widget, self.style().subElementRect(element, option, widget))

    def report(self, seq):
        rows = [{"text": action.text(), "separator": action.isSeparator(), "height": self.popup.actionGeometry(action).height()}
                for action in self.popup.actions()]
        bar = self.list.verticalScrollBar()
        bar_option = scroll_bar_option(bar)
        slider_option = QStyleOptionSlider()
        self.slider.initStyleOption(slider_option)
        progress_option = QStyleOptionProgressBar()
        self.progress.initStyleOption(progress_option)
        complex_rect = lambda control, option, sub, widget: self.place(widget, self.style().subControlRect(control, option, sub, widget))
        REPORT.write_text(json.dumps({
            "seq": seq,
            "rows": rows,
            "menu_height": self.popup.height(),
            "frame": (self.popup.height() - sum(row["height"] for row in rows)) / 2,
            "menu_at": self.place(self.swatch, QRect(MENU_AT, MENU_AT))[:2],
            "swatch": SWATCH.name(),
            "cancel": self.place(self.cancel),
            "apply": self.place(self.apply),
            "search": self.place(self.search),
            "checked": self.indicator(self.checked, QStyle.SubElement.SE_CheckBoxIndicator),
            "unchecked": self.indicator(self.unchecked, QStyle.SubElement.SE_CheckBoxIndicator),
            "radio_on": self.indicator(self.radio_on, QStyle.SubElement.SE_RadioButtonIndicator),
            "radio_off": self.indicator(self.radio_off, QStyle.SubElement.SE_RadioButtonIndicator),
            "progress": self.place(self.progress, self.style().subElementRect(QStyle.SubElement.SE_ProgressBarGroove, progress_option, self.progress)),
            "slider_groove": complex_rect(QStyle.ComplexControl.CC_Slider, slider_option, QStyle.SubControl.SC_SliderGroove, self.slider),
            "slider_handle": complex_rect(QStyle.ComplexControl.CC_Slider, slider_option, QStyle.SubControl.SC_SliderHandle, self.slider),
            "scrollbar": self.place(bar),
            "scrollbar_thumb": complex_rect(QStyle.ComplexControl.CC_ScrollBar, bar_option, QStyle.SubControl.SC_ScrollBarSlider, bar),
            "list": self.place(self.list),
        }))


def main():
    COMMANDS.unlink(missing_ok=True)
    REPORT.unlink(missing_ok=True)
    app = QApplication(sys.argv)
    gallery = Gallery()
    gallery.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
