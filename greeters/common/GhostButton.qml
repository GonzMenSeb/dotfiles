import QtQuick
import "."

Item {
    id: root

    property url glyph
    property real iconSize: 16
    readonly property bool hot: pointer.containsMouse || activeFocus

    signal clicked

    implicitWidth: Metrics.ghostWidth
    implicitHeight: Metrics.ghostHeight
    activeFocusOnTab: true

    Keys.onReturnPressed: root.clicked()
    Keys.onEnterPressed: root.clicked()
    Keys.onSpacePressed: root.clicked()

    Rectangle {
        anchors.fill: parent
        radius: Metrics.ghostRadius
        color: root.hot ? Metrics.menuHoverFill : "transparent"
    }

    Glyph {
        anchors.centerIn: parent
        source: root.glyph
        size: root.iconSize
    }

    MouseArea {
        id: pointer

        anchors.fill: parent
        hoverEnabled: true
        onClicked: root.clicked()
    }
}
