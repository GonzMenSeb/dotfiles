import QtQuick
import QtQuick.Layouts

FocusScope {
    id: root

    property alias text: input.text

    signal keyPressed(var event)

    function clear() {
        input.text = "";
    }

    function focusInput() {
        input.forceActiveFocus();
    }

    implicitHeight: Chart.searchHeight

    Rectangle {
        anchors.fill: parent
        anchors.margins: -Chart.focusRingWidth
        visible: input.activeFocus
        radius: Chart.inputRadius + Chart.focusRingWidth
        color: Chart.focusRingColor
    }

    Rectangle {
        anchors.fill: parent
        radius: Chart.inputRadius
        color: Chart.inputColor
        border.width: 1
        border.color: input.activeFocus ? Chart.focusBorder : Chart.inputBorder
    }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: Chart.inputPadding
        anchors.rightMargin: Chart.inputPadding
        spacing: Chart.inputGap

        Glyph {
            name: "search"
            token: "ivory"
            size: Chart.searchIconSize
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            TextInput {
                id: input

                anchors.verticalCenter: parent.verticalCenter
                width: parent.width
                focus: true
                clip: true
                selectByMouse: true
                color: Chart.focusText
                font.pointSize: Chart.searchPointSize
                Keys.onPressed: event => root.keyPressed(event)
            }

            Text {
                anchors.verticalCenter: parent.verticalCenter
                visible: input.text.length === 0
                text: Chart.placeholder
                color: Chart.placeholderColor
                font.pointSize: Chart.searchPointSize
            }
        }
    }
}
