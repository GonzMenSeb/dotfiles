import QtQuick
import QtQuick.Effects
import "."

Item {
    id: root

    default property alias content: slot.data
    property Item backdrop
    property real radius: Metrics.glassRadius
    property color fill: Metrics.glassFill
    property color borderColor: Metrics.glassBorder
    property color highlight: Metrics.glassHighlight
    property real ringWidth: 0
    property color ringColor: "transparent"
    property url shadowSource
    property var shadowMargins: ({"top": 0, "right": 0, "bottom": 0, "left": 0})

    readonly property bool frosted: backdrop !== null && GraphicsInfo.api !== GraphicsInfo.Software

    Image {
        visible: root.shadowSource.toString() !== ""
        x: -root.shadowMargins.left
        y: -root.shadowMargins.top
        source: root.shadowSource
    }

    Rectangle {
        visible: root.ringWidth > 0
        x: -root.ringWidth
        y: -root.ringWidth
        width: root.width + 2 * root.ringWidth
        height: root.height + 2 * root.ringWidth
        radius: root.radius + root.ringWidth
        color: "transparent"
        border.width: root.ringWidth
        border.color: root.ringColor
    }

    ShaderEffectSource {
        id: capture

        visible: false
        width: root.width
        height: root.height
        sourceItem: root.frosted ? root.backdrop : null
        sourceRect: {
            root.x
            root.y
            if (root.parent) {
                root.parent.x
                root.parent.y
            }
            return root.backdrop ? root.mapToItem(root.backdrop, 0, 0, root.width, root.height) : Qt.rect(0, 0, 0, 0)
        }
    }

    Item {
        id: mask

        visible: false
        width: root.width
        height: root.height
        layer.enabled: true

        Rectangle {
            anchors.fill: parent
            radius: root.radius
            color: "white"
        }
    }

    MultiEffect {
        anchors.fill: parent
        visible: root.frosted
        source: capture
        blurEnabled: true
        blurMax: 64
        blur: Math.min(1, Metrics.glassBlur / 64)
        saturation: Metrics.glassSaturate / 100 - 1
        maskEnabled: true
        maskSource: mask
    }

    Rectangle {
        anchors.fill: parent
        radius: root.radius
        color: root.fill
    }

    Rectangle {
        anchors.fill: parent
        radius: root.radius
        color: "transparent"
        border.width: Metrics.glassBorderWidth
        border.color: root.borderColor
    }

    Rectangle {
        x: root.radius
        y: Metrics.glassBorderWidth
        width: root.width - 2 * root.radius
        height: Metrics.glassHighlightWidth
        color: root.highlight
    }

    Item {
        id: slot

        anchors.fill: parent
    }
}
