import QtQuick
import "."

Rectangle {
    id: root

    property int stage

    color: Metrics.background

    Image {
        anchors.fill: parent
        source: "images/grain.png"
        fillMode: Image.Tile
        opacity: Metrics.grainOpacity
    }

    Image {
        id: mark

        x: (root.width - width) / 2
        y: Metrics.markTop
        width: Metrics.markSize
        height: Metrics.markSize
        source: "images/mark.svg"
        sourceSize: Qt.size(Metrics.markSize, Metrics.markSize)
    }

    Rectangle {
        x: (root.width - width) / 2
        y: mark.y + mark.height + Metrics.hairlineMarginTop
        width: Metrics.hairlineWidth
        height: Metrics.hairlineHeight
        radius: Metrics.hairlineRadius
        color: Metrics.track

        Item {
            width: Metrics.hairlineWidth * Math.min(stage, 5) / 5
            height: parent.height
            clip: true

            Behavior on width {
                NumberAnimation {
                    duration: Metrics.fadeMs
                }
            }

            Rectangle {
                width: Metrics.hairlineWidth
                height: parent.height
                radius: Metrics.hairlineRadius
                color: Metrics.fill
            }
        }
    }
}
