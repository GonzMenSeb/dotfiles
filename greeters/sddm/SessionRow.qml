import QtQuick
import "."

Item {
    id: root

    property int currentIndex: 0
    property bool otherUser: false
    property bool open: false
    property var labels: []
    readonly property string currentLabel: labels[currentIndex] || ""

    implicitHeight: Math.max(Metrics.sessionItemIconSize, Metrics.sessionItemSize * Metrics.stageLineHeight)

    function chooserBottom() {
        return chooser.mapToItem(root, chooser.width / 2, root.height)
    }

    function label(name, type) {
        return type === 2 && name.indexOf("(") < 0 ? name + " (Wayland)" : name
    }

    function collect() {
        const found = []
        for (let index = 0; index < collector.count; ++index) {
            const item = collector.itemAt(index)
            found.push(item ? root.label(item.name, item.type) : "")
        }
        root.labels = found
    }

    Repeater {
        id: collector

        model: sessionModel
        onItemAdded: root.collect()

        Item {
            required property string name
            required property int type
        }
    }

    Row {
        id: row

        x: (root.width - row.width) / 2
        spacing: Metrics.sessionGap

        Item {
            width: otherRow.width
            height: root.implicitHeight

            Row {
                id: otherRow

                anchors.verticalCenter: parent.verticalCenter
                spacing: Metrics.sessionItemGap

                Glyph {
                    anchors.verticalCenter: parent.verticalCenter
                    source: "glyphs/user.svg"
                    size: Metrics.sessionItemIconSize
                }

                CssText {
                    anchors.verticalCenter: parent.verticalCenter
                    text: Metrics.otherUser
                    color: Metrics.sessionColour
                    cssSize: Metrics.sessionItemSize
                }
            }

            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: root.otherUser = !root.otherUser
            }
        }

        Item {
            id: chooser

            width: chooserRow.width
            height: root.implicitHeight

            Row {
                id: chooserRow

                anchors.verticalCenter: parent.verticalCenter
                spacing: Metrics.sessionItemGap

                Glyph {
                    anchors.verticalCenter: parent.verticalCenter
                    source: "glyphs/grid.svg"
                    size: Metrics.sessionItemIconSize
                }

                CssText {
                    anchors.verticalCenter: parent.verticalCenter
                    text: root.currentLabel
                    color: Metrics.sessionColour
                    cssSize: Metrics.sessionItemSize
                }

                Glyph {
                    anchors.verticalCenter: parent.verticalCenter
                    source: "glyphs/chevd.svg"
                    size: Metrics.sessionChevronSize
                }
            }

            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: root.open = !root.open
            }
        }
    }
}
