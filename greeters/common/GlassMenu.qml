import QtQuick
import QtQuick.Layouts
import "."

Item {
    id: root

    property Item backdrop
    property var model: []
    property var glyphs: []
    property var hotGlyphs: []

    signal activated(int index)
    signal dismissed

    implicitWidth: rows.implicitWidth + 2 * Metrics.menuPadding
    implicitHeight: rows.implicitHeight + 2 * Metrics.menuPadding

    Keys.onEscapePressed: root.dismissed()

    GlassPill {
        anchors.fill: parent
        backdrop: root.backdrop
        radius: Metrics.menuRadius
        fill: Metrics.menuFill
    }

    ColumnLayout {
        id: rows

        x: Metrics.menuPadding
        y: Metrics.menuPadding
        width: root.width - 2 * Metrics.menuPadding
        spacing: 0

        Repeater {
            model: root.model

            Item {
                id: row

                required property int index
                required property string modelData

                Layout.fillWidth: true
                readonly property url glyph: (pointer.containsMouse ? root.hotGlyphs : root.glyphs)[index] ?? ""
                readonly property real labelX: Metrics.menuRowPadding + (glyph.toString() !== "" ? Metrics.menuIconSize + Metrics.menuRowGap : 0)

                implicitWidth: labelX + label.implicitWidth + Metrics.menuRowPadding
                implicitHeight: Metrics.menuRowHeight

                Rectangle {
                    anchors.fill: parent
                    radius: Metrics.menuRowRadius
                    color: pointer.containsMouse ? Metrics.menuHoverFill : "transparent"
                }

                Glyph {
                    visible: row.glyph.toString() !== ""
                    x: Metrics.menuRowPadding
                    anchors.verticalCenter: parent.verticalCenter
                    source: row.glyph
                    size: Metrics.menuIconSize
                }

                CssText {
                    id: label

                    x: row.labelX
                    anchors.verticalCenter: parent.verticalCenter
                    text: row.modelData
                    color: pointer.containsMouse ? Metrics.menuHoverColour : Metrics.menuRowColour
                    cssSize: Metrics.menuRowSize
                    cssWeight: Font.Medium
                }

                MouseArea {
                    id: pointer

                    anchors.fill: parent
                    hoverEnabled: true
                    onClicked: root.activated(row.index)
                }
            }
        }
    }
}
