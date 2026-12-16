import QtQuick
import QtQuick.Layouts

Item {
    id: root

    property bool open: false

    signal toggle(bool expand)

    implicitWidth: Chart.markSize
    implicitHeight: Chart.markSize

    Layout.minimumWidth: implicitWidth
    Layout.preferredWidth: implicitWidth
    Layout.maximumWidth: implicitWidth
    Layout.fillHeight: true

    Item {
        x: mark.x + Chart.hotInsetX
        y: mark.y + Chart.hotInsetY
        width: mark.width - 2 * Chart.hotInsetX
        height: mark.height - 2 * Chart.hotInsetY

        HoverHandler {
            id: hover
        }

        Rectangle {
            anchors.fill: parent
            visible: root.open || hover.hovered
            radius: Chart.hotRadius
            color: Chart.hotColor
        }
    }

    Image {
        id: mark

        anchors.verticalCenter: parent.verticalCenter
        width: Chart.markSize
        height: Chart.markSize
        sourceSize: Qt.size(width, height)
        source: Qt.resolvedUrl("../images/mark.svg")
    }

    MouseArea {
        property bool wasOpen: false

        anchors.fill: parent
        onPressed: wasOpen = root.open
        onClicked: root.toggle(!wasOpen)
    }
}
