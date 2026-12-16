pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import Qt.labs.folderlistmodel

import "age.js" as Age
import "rows.js" as Rows

Item {
    id: root

    required property var url
    required property var decoration
    required property string display
    property bool current: false
    property string home
    property double now: Date.now()

    readonly property var parts: Rows.split(root.url)
    readonly property var modified: stat.count > 0 ? stat.get(0, "fileModified") : null
    readonly property string age: modified ? Age.relativeAge(modified, root.now) : ""

    signal hovered
    signal activated

    implicitHeight: Chart.recentRowHeight
    Layout.fillWidth: true
    Layout.preferredHeight: implicitHeight

    FolderListModel {
        id: stat

        folder: root.parts.directoryUrl
        nameFilters: [Rows.exactFilter(root.parts.name)]
        showHidden: true
        showDotAndDotDot: false
    }

    Rectangle {
        anchors.fill: parent
        radius: Chart.itemRadius
        color: root.current ? Chart.itemHover : "transparent"
    }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: Chart.itemPadding
        anchors.rightMargin: Chart.itemPadding
        spacing: Chart.itemGap

        Glyph {
            name: Rows.fileGlyph(root.decoration)
            token: root.current ? "ivory" : "fog"
            size: Chart.recentIconSize
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 0

            Text {
                Layout.fillWidth: true
                elide: Text.ElideRight
                text: root.display
                color: root.current ? Chart.itemHoverColor : Chart.itemColor
            }

            Text {
                Layout.fillWidth: true
                elide: Text.ElideMiddle
                text: Rows.tilde(root.parts.directory, root.home) + (root.age !== "" ? Chart.recentSeparator + root.age : "")
                color: Chart.subtitleColor
                font.pointSize: Chart.subtitlePointSize
            }
        }
    }

    MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        onEntered: root.hovered()
        onClicked: root.activated()
    }
}
