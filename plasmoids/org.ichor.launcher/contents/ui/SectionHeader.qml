import QtQuick
import QtQuick.Layouts

RowLayout {
    id: root

    property string title
    property string link
    property bool backLink: false

    signal linkClicked

    spacing: Chart.itemGap

    Text {
        Layout.fillWidth: true
        text: root.title
        color: Chart.sectionColor
        font.pointSize: Chart.sectionPointSize
        font.weight: Chart.sectionWeight
    }

    Item {
        visible: root.link !== ""
        implicitWidth: linkRow.implicitWidth
        implicitHeight: linkRow.implicitHeight

        RowLayout {
            id: linkRow

            anchors.fill: parent
            spacing: 0

            Text {
                text: root.link
                color: hover.hovered ? Chart.itemHoverColor : Chart.subtitleColor
                font.pointSize: Chart.subtitlePointSize
            }

            Glyph {
                name: "chev"
                token: "fog"
                size: Chart.linkIconSize
                mirror: root.backLink
            }
        }

        HoverHandler {
            id: hover
        }

        TapHandler {
            onTapped: root.linkClicked()
        }
    }
}
