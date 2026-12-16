import QtQuick

Item {
    id: root

    property string glyph
    property string label
    property bool current: false

    signal hovered
    signal activated

    implicitWidth: Chart.powerButtonWidth
    implicitHeight: Chart.powerButtonHeight

    Accessible.role: Accessible.Button
    Accessible.name: root.label

    Rectangle {
        anchors.fill: parent
        radius: Chart.powerButtonRadius
        color: root.current ? Chart.itemHover : "transparent"
    }

    Glyph {
        anchors.centerIn: parent
        name: root.glyph
        token: "bone"
        size: Chart.powerIconSize
    }

    MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        onEntered: root.hovered()
        onClicked: root.activated()
    }
}
