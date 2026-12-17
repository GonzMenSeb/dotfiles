import QtQuick
import QtQuick.Layouts

import org.kde.kirigami as Kirigami
import org.kde.krunner.private.view

import "rows.js" as Rows

Item {
    id: root

    property string kind: "app"
    property bool current: false
    property string title
    property string subtitle
    property var iconSource

    readonly property bool detailed: kind === "app" && current && subtitle !== ""
    readonly property int tileSize: detailed ? Chart.appTile : Chart.actionTile
    readonly property string tileGlyph: kind === "app" ? Rows.iconGlyph(Chart, iconSource) : ""
    readonly property bool plainIcon: kind === "setting" || kind === "other" || (kind === "app" && tileGlyph === "")
    readonly property string trailing: {
        if (kind === "app") {
            return current ? Chart.appHint : "";
        }
        return kind === "setting" ? Chart.settingTrailing : subtitle;
    }

    signal hovered
    signal activated

    implicitHeight: {
        if (kind === "app") {
            return detailed ? Chart.appRowHeight : Chart.actionRowHeight;
        }
        return kind === "file" ? Chart.fileRowHeight : Chart.settingRowHeight;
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

        Item {
            visible: root.tileGlyph !== ""
            Layout.preferredWidth: root.tileSize
            Layout.preferredHeight: root.tileSize

            Image {
                x: -Chart.tileOriginX
                y: -Chart.tileOriginY
                width: root.tileSize + Chart.tileMargin
                height: width
                sourceSize: Qt.size(width, height)
                source: root.tileGlyph === "" ? "" : Qt.resolvedUrl("images/tile-" + root.tileGlyph + "-" + root.tileSize + ".svg")
            }
        }

        Kirigami.Icon {
            visible: root.plainIcon
            Layout.preferredWidth: root.kind === "app" ? root.tileSize : Chart.fileIconSize
            Layout.preferredHeight: Layout.preferredWidth
            source: root.iconSource
        }

        Image {
            visible: root.kind === "file"
            Layout.preferredWidth: Chart.fileIconSize
            Layout.preferredHeight: Chart.fileIconSize
            sourceSize: Qt.size(Chart.fileIconSize, Chart.fileIconSize)
            source: Qt.resolvedUrl("images/glyph-" + Rows.fileGlyph(root.iconSource) + "-" + (root.current ? "ivory" : "fog") + ".svg")
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 0

            Text {
                Layout.fillWidth: true
                elide: Text.ElideRight
                text: root.title
                color: root.current ? Chart.itemHoverColor : Chart.itemColor
            }

            Text {
                visible: root.detailed
                Layout.fillWidth: true
                elide: Text.ElideRight
                text: root.subtitle
                color: Chart.appSubtitleColor
                font.pointSize: Chart.subtitlePointSize
            }
        }

        Text {
            visible: root.trailing !== ""
            elide: Text.ElideLeft
            text: root.trailing
            color: root.current ? Chart.kbdHoverColor : Chart.kbdColor
            font.pointSize: Chart.kbdPointSize
        }
    }

    MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        onEntered: root.hovered()
        onClicked: root.activated()
    }
}
