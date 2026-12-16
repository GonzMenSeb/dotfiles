import QtQuick
import "."

Item {
    id: root

    property url source
    property real dim: 1
    property color overlay: "transparent"

    readonly property real visibleWidth: Metrics.cropSliceHeight * width / Math.max(height, 1)

    Rectangle {
        anchors.fill: parent
        color: Metrics.floor
    }

    Image {
        anchors.fill: parent
        source: root.source
        opacity: root.dim
        smooth: true
        sourceClipRect: Qt.rect((Metrics.cropCentre - root.visibleWidth / 2) * Metrics.imageScale, 0,
                                root.visibleWidth * Metrics.imageScale, Metrics.cropSliceHeight * Metrics.imageScale)
    }

    Image {
        anchors.fill: parent
        source: "images/grain.png"
        fillMode: Image.Tile
        opacity: Metrics.grainOpacity
    }

    Rectangle {
        anchors.fill: parent
        color: root.overlay
    }
}
