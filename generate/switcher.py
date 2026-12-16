import argparse
import hashlib
import json
import sys
from functools import cache
from pathlib import Path

from generate.chart import load_surface
from generate.look import Setting, css_shadow, palette
from generate.qmlmetrics import singleton

MAX_WIDTH_SHARE = 0.9
MAX_HEIGHT_SHARE = 0.7
PACKAGE_STRUCTURE = "KWin/WindowSwitcher"

DIRECT = {
    "glassPadding": "switcher.glass.padding",
    "glassGap": "switcher.glass.gap",
    "glassBorder": "switcher.glass.border_width",
    "glassRadius": "switcher.glass.radius",
    "cardWidth": "switcher.card.width",
    "cardPadding": "switcher.card.padding",
    "cardRadius": "switcher.card.radius",
    "selectedBackground": "switcher.card.selected.background",
    "selectedRingWidth": "switcher.card.selected.ring_width",
    "selectedRingColor": "switcher.card.selected.ring_color",
    "thumbHeight": "switcher.thumb.height",
    "thumbRadius": "switcher.thumb.radius",
    "thumbBackground": "switcher.thumb.background",
    "labelMarginTop": "switcher.label.margin_top",
    "labelGap": "switcher.label.gap",
    "labelFontSize": "switcher.label.font_size",
    "labelIconSize": "switcher.label.icon.size",
    "labelColorSelected": "switcher.label.color.selected",
    "labelColorRest": "switcher.label.color.rest",
}
COMPUTED = (
    "switcher.thumb.outline",
    "switcher.wallpaper.dim",
)
SPEC_KEYS = (*DIRECT.values(), *COMPUTED)

MAIN_QML = """import QtQuick
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PlasmaComponents3
import org.kde.kwin as KWin
import org.kde.kirigami as Kirigami

KWin.TabBoxSwitcher {
    id: tabBox

    Instantiator {
        active: tabBox.visible && backdrop.count > 0
        delegate: PlasmaCore.Dialog {
            id: dialog

            location: PlasmaCore.Types.Floating
            visible: true
            flags: Qt.ToolTip | Qt.X11BypassWindowManagerHint
            x: tabBox.screenGeometry.x + (tabBox.screenGeometry.width - dialogMainItem.width - dialog.margins.left - dialog.margins.right) * 0.5
            y: tabBox.screenGeometry.y + (tabBox.screenGeometry.height - dialogMainItem.height - dialog.margins.top - dialog.margins.bottom) * 0.5

            mainItem: FocusScope {
                id: dialogMainItem

                focus: true

                readonly property real chrome: Metrics.glassPadding + Metrics.glassBorder
                readonly property real insetLeft: chrome - dialog.margins.left
                readonly property real insetTop: chrome - dialog.margins.top
                readonly property real insetRight: chrome - dialog.margins.right
                readonly property real insetBottom: chrome - dialog.margins.bottom
                readonly property real cellWidth: Metrics.cardWidth + Metrics.glassGap
                readonly property real labelHeight: Math.max(Metrics.labelIconSize, labelMetrics.height)
                readonly property real cardHeight: Metrics.cardPadding * 2 + Metrics.thumbHeight + Metrics.labelMarginTop + labelHeight
                readonly property real cellHeight: cardHeight + Metrics.glassGap
                readonly property int columns: Math.max(1, Math.min(thumbnailGridView.count,
                    Math.floor((tabBox.screenGeometry.width * Metrics.maxWidthShare - chrome * 2 + Metrics.glassGap) / cellWidth)))
                readonly property int rows: Math.max(1, Math.ceil(thumbnailGridView.count / columns))
                readonly property real gridHeight: Math.min(rows * cellHeight - Metrics.glassGap,
                    tabBox.screenGeometry.height * Metrics.maxHeightShare - chrome * 2)

                width: columns * cellWidth - Metrics.glassGap + insetLeft + insetRight
                height: gridHeight + insetTop + insetBottom

                FontMetrics {
                    id: labelMetrics
                    font.pixelSize: Metrics.labelFontSize
                }

                Item {
                    x: dialogMainItem.insetLeft
                    y: dialogMainItem.insetTop
                    width: dialogMainItem.columns * dialogMainItem.cellWidth
                    height: dialogMainItem.gridHeight
                    clip: true

                GridView {
                    id: thumbnailGridView

                    width: parent.width
                    height: parent.height + Metrics.glassGap
                    focus: true
                    model: tabBox.model
                    currentIndex: tabBox.currentIndex
                    cellWidth: dialogMainItem.cellWidth
                    cellHeight: dialogMainItem.cellHeight
                    keyNavigationWraps: true
                    highlightMoveDuration: 0

                    delegate: MouseArea {
                        id: thumbnailGridItem

                        readonly property bool selected: GridView.isCurrentItem

                        width: thumbnailGridView.cellWidth
                        height: thumbnailGridView.cellHeight
                        focus: GridView.isCurrentItem

                        Accessible.name: model.caption
                        Accessible.role: Accessible.ListItem

                        onClicked: {
                            tabBox.model.activate(index);
                        }

                        Rectangle {
                            id: card

                            width: Metrics.cardWidth
                            height: dialogMainItem.cardHeight
                            radius: Metrics.cardRadius
                            color: thumbnailGridItem.selected ? Metrics.selectedBackground : "transparent"

                            Rectangle {
                                anchors.fill: parent
                                radius: parent.radius
                                color: "transparent"
                                border.width: Metrics.selectedRingWidth
                                border.color: Metrics.selectedRingColor
                                visible: thumbnailGridItem.selected
                            }

                            Item {
                                x: Metrics.cardPadding
                                y: Metrics.cardPadding
                                width: card.width - Metrics.cardPadding * 2
                                height: Metrics.thumbHeight

                                Rectangle {
                                    anchors.fill: parent
                                    anchors.margins: -Metrics.thumbOutline
                                    radius: Metrics.thumbRadius + Metrics.thumbOutline
                                    color: Qt.rgba(0, 0, 0, Metrics.thumbOutlineAlpha)
                                }

                                Rectangle {
                                    anchors.fill: parent
                                    radius: Metrics.thumbRadius
                                    color: Metrics.thumbBackground
                                }

                                KWin.WindowThumbnail {
                                    anchors.fill: parent
                                    wId: windowId
                                }
                            }

                            Item {
                                x: Metrics.cardPadding
                                y: Metrics.cardPadding + Metrics.thumbHeight + Metrics.labelMarginTop
                                width: card.width - Metrics.cardPadding * 2
                                height: dialogMainItem.labelHeight

                                Kirigami.Icon {
                                    y: (parent.height - height) * 0.5
                                    width: Metrics.labelIconSize
                                    height: Metrics.labelIconSize
                                    source: model.icon
                                }

                                PlasmaComponents3.Label {
                                    x: Metrics.labelIconSize + Metrics.labelGap
                                    width: parent.width - x
                                    height: parent.height
                                    text: model.caption
                                    textFormat: Text.PlainText
                                    elide: Text.ElideRight
                                    verticalAlignment: Text.AlignVCenter
                                    font.pixelSize: Metrics.labelFontSize
                                    color: thumbnailGridItem.selected ? Metrics.labelColorSelected : Metrics.labelColorRest
                                }
                            }
                        }
                    }

                    onCurrentIndexChanged: tabBox.currentIndex = thumbnailGridView.currentIndex
                }
                }

                Kirigami.PlaceholderMessage {
                    anchors.centerIn: parent
                    width: parent.width - Kirigami.Units.largeSpacing * 2
                    icon.source: "edit-none"
                    text: i18ndc("kwin", "@info:placeholder no entries in the task switcher", "No open windows")
                    visible: thumbnailGridView.count === 0
                }

                Keys.onPressed: event => {
                    if (event.key == Qt.Key_Left) {
                        thumbnailGridView.moveCurrentIndexLeft();
                    } else if (event.key == Qt.Key_Right) {
                        thumbnailGridView.moveCurrentIndexRight();
                    } else if (event.key == Qt.Key_Up) {
                        thumbnailGridView.moveCurrentIndexUp();
                    } else if (event.key == Qt.Key_Down) {
                        thumbnailGridView.moveCurrentIndexDown();
                    } else {
                        return;
                    }

                    thumbnailGridView.currentIndexChanged(thumbnailGridView.currentIndex);
                }
            }

            onSceneGraphError: () => {}
        }
    }

    Instantiator {
        id: backdrop

        active: tabBox.visible
        delegate: PlasmaCore.Dialog {
            location: PlasmaCore.Types.Floating
            visible: true
            flags: Qt.ToolTip | Qt.X11BypassWindowManagerHint
            backgroundHints: PlasmaCore.Dialog.NoBackground
            x: tabBox.screenGeometry.x
            y: tabBox.screenGeometry.y

            mainItem: Rectangle {
                width: tabBox.screenGeometry.width
                height: tabBox.screenGeometry.height
                color: Qt.alpha(Metrics.backdropColor, Metrics.backdropAlpha)
            }

            onSceneGraphError: () => {}
        }
    }
}
"""
QMLDIR = "singleton Metrics 1.0 Metrics.qml\n"


@cache
def spec():
    return load_surface("switcher")


def metrics():
    s = spec()
    outline = css_shadow(s["switcher.thumb.outline"])
    return {
        **{name: s[key] for name, key in DIRECT.items()},
        "thumbOutline": outline["spread"],
        "thumbOutlineAlpha": outline["alpha"],
        "backdropColor": palette()["abyss"],
        "backdropAlpha": round(1 - s["switcher.wallpaper.dim"], 4),
        "maxWidthShare": MAX_WIDTH_SHARE,
        "maxHeightShare": MAX_HEIGHT_SHARE,
    }


def tree(package_id):
    metadata = {
        "KPackageStructure": PACKAGE_STRUCTURE,
        "KPlugin": {"Id": package_id, "Name": "Ichor", "Description": "The Ichor window switcher", "License": "GPL"},
        "X-Plasma-API": "declarativeappletscript",
    }
    return {
        "metadata.json": json.dumps(metadata, indent=2, sort_keys=True) + "\n",
        "contents/ui/main.qml": MAIN_QML,
        "contents/ui/Metrics.qml": singleton("Metrics", metrics()),
        "contents/ui/qmldir": QMLDIR,
    }


def package_id():
    digest = hashlib.sha256()
    for path, text in sorted(tree("").items()):
        digest.update(json.dumps([path, text]).encode())
    return "ichor-" + digest.hexdigest()[:8]


def build(target: Path) -> None:
    for path, text in tree(package_id()).items():
        file = Path(target) / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)


def settings():
    return [
        Setting("kwinrc", "TabBox", "LayoutName", package_id()),
        Setting("kwinrc", "TabBox", "DesktopMode", "1"),
        Setting("kwinrc", "TabBox", "MultiScreenMode", "0"),
        Setting("kwinrc", "TabBox", "ShowScreenMode", "0"),
        Setting("kwinrc", "TabBox", "HighlightWindows", "false"),
    ]


def main():
    parser = argparse.ArgumentParser()
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--build", type=Path, metavar="DIR")
    choice.add_argument("--settings", action="store_true")
    choice.add_argument("--id", action="store_true")
    args = parser.parse_args()
    if args.build:
        build(args.build)
    elif args.settings:
        sys.stdout.write("".join(f"{s.file}\t{s.group}\t{s.key}\t{s.value}\n" for s in settings()))
    else:
        print(package_id())


if __name__ == "__main__":
    main()
