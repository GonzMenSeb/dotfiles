import QtQuick

import org.kde.krunner.private.view

Item {
    id: root

    property string text
    property bool first: false

    readonly property var margins: first ? Chart.groupFirstMargins : Chart.groupNextMargins

    implicitHeight: label.implicitHeight + margins[0] + margins[2]

    Text {
        id: label

        x: root.margins[1]
        y: root.margins[0]
        width: parent.width - 2 * root.margins[1]
        elide: Text.ElideRight
        text: root.text
        color: Chart.sectionColor
        font.pointSize: Chart.sectionPointSize
        font.weight: Chart.sectionWeight
    }
}
