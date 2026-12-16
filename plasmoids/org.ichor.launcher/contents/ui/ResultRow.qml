import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

import "rows.js" as Rows

Item {
    id: root

    property string kind: "app"
    property bool current: false
    property bool grows: true
    property string title
    property string subtitle
    property string appId
    property var iconSource

    readonly property bool detailed: kind === "app" && current && grows && subtitle !== ""
    readonly property int tileSize: detailed ? Chart.appTile : Chart.actionTile
    readonly property string tileGlyph: kind === "app" ? Rows.appGlyph(Chart, appId, iconSource) : ""
    readonly property string trailing: {
        if (kind === "app") {
            return current && grows ? Chart.appHint : "";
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
    Layout.fillWidth: true
    Layout.preferredHeight: implicitHeight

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

        Tile {
            visible: root.kind === "app" && root.tileGlyph !== ""
            glyph: root.tileGlyph
            size: root.tileSize
        }

        Kirigami.Icon {
            visible: (root.kind === "app" && root.tileGlyph === "") || root.kind === "setting" || root.kind === "other"
            Layout.preferredWidth: root.kind === "app" ? root.tileSize : Chart.fileIconSize
            Layout.preferredHeight: Layout.preferredWidth
            source: root.iconSource
        }

        Glyph {
            visible: root.kind === "file"
            name: Rows.fileGlyph(root.iconSource)
            token: root.current ? "ivory" : "fog"
            size: Chart.fileIconSize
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
