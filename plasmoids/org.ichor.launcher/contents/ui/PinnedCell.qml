import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.private.kicker as Kicker

import "rows.js" as Rows

Item {
    id: root

    required property var modelData
    required property int index
    property bool current: false

    readonly property bool installed: favorite.count === 1

    signal hovered
    signal launched

    function activate() {
        favorite.trigger(0, "", null);
        root.launched();
    }

    visible: installed
    implicitHeight: Chart.cellPadding * 2 + Chart.tileSize + Chart.cellGap + metrics.height
    Layout.fillWidth: true
    Layout.preferredHeight: implicitHeight

    Kicker.SimpleFavoritesModel {
        id: favorite

        favorites: root.modelData.candidates
        maxFavorites: 1
    }

    TextMetrics {
        id: metrics

        font.pointSize: Chart.labelPointSize
        text: "M"
    }

    Rectangle {
        anchors.fill: parent
        radius: Chart.cellRadius
        color: root.current ? Chart.cellSelected : "transparent"
    }

    Repeater {
        model: favorite

        delegate: ColumnLayout {
            id: face

            required property var model

            readonly property string glyph: Rows.appGlyph(Chart, face.model.favoriteId, face.model.decoration)

            anchors.fill: parent
            anchors.topMargin: Chart.cellPadding
            anchors.bottomMargin: Chart.cellPadding
            spacing: Chart.cellGap

            Tile {
                visible: face.glyph !== ""
                Layout.alignment: Qt.AlignHCenter
                glyph: face.glyph
                size: Chart.tileSize
                bead: root.current
            }

            Kirigami.Icon {
                visible: face.glyph === ""
                Layout.alignment: Qt.AlignHCenter
                Layout.preferredWidth: Chart.tileSize
                Layout.preferredHeight: Chart.tileSize
                source: face.model.decoration
            }

            Text {
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                text: face.model.display
                color: root.current ? Chart.labelSelectedColor : Chart.labelColor
                font.pointSize: Chart.labelPointSize
            }
        }
    }

    MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        onEntered: root.hovered()
        onClicked: root.activate()
    }
}
