import QtQuick

Item {
    id: root

    property string glyph
    property int size
    property bool bead: false

    implicitWidth: size
    implicitHeight: size
    width: size
    height: size

    Image {
        x: -Chart.tileOriginX
        y: -Chart.tileOriginY
        width: root.size + Chart.tileMargin
        height: width
        sourceSize: Qt.size(width, height)
        source: Qt.resolvedUrl("../images/tile-" + root.glyph + "-" + root.size + (root.bead ? "-bead" : "") + ".svg")
    }
}
