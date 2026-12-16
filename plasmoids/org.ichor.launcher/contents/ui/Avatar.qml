import QtQuick

Item {
    implicitWidth: Chart.avatarSize
    implicitHeight: Chart.avatarSize

    Image {
        anchors.centerIn: parent
        width: Chart.avatarCanvas
        height: width
        sourceSize: Qt.size(width, height)
        source: Qt.resolvedUrl("../images/avatar.svg")
    }
}
