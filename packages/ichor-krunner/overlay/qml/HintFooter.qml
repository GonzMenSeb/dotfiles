import QtQuick
import QtQuick.Layouts

import org.kde.krunner.private.view

Item {
    id: root

    implicitHeight: row.implicitHeight + Chart.footerPadding[0] + Chart.footerPadding[2]

    RowLayout {
        id: row

        anchors.fill: parent
        anchors.topMargin: Chart.footerPadding[0]
        anchors.leftMargin: Chart.footerPadding[1]
        anchors.rightMargin: Chart.footerPadding[1]
        anchors.bottomMargin: Chart.footerPadding[2]
        spacing: Chart.footerGap

        Repeater {
            model: Chart.hints.slice(0, Chart.hints.length - 1)

            Text {
                required property string modelData

                text: modelData
                color: Chart.footerColor
                font.pointSize: Chart.footerPointSize
            }
        }

        Item {
            Layout.fillWidth: true
        }

        Text {
            text: Chart.hints[Chart.hints.length - 1]
            color: Chart.footerColor
            font.pointSize: Chart.footerPointSize
        }
    }
}
