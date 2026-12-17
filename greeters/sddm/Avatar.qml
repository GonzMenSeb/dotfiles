import QtQuick
import QtQuick.Effects
import QtQuick.Shapes
import "."

Item {
    id: root

    property url source
    readonly property bool photo: source.toString() !== "" && !source.toString().endsWith("/faces/.face.icon")

    width: Metrics.avatarSize
    height: Metrics.avatarSize

    Image {
        x: -Metrics.avatarShadowLeft
        y: -Metrics.avatarShadowTop
        source: "images/avatar-shadow.png"
    }

    Rectangle {
        x: -Metrics.avatarRingOuterWidth
        y: -Metrics.avatarRingOuterWidth
        width: root.width + 2 * Metrics.avatarRingOuterWidth
        height: width
        radius: width / 2
        color: Metrics.avatarRingOuter
    }

    Rectangle {
        x: -Metrics.avatarRingInnerWidth
        y: -Metrics.avatarRingInnerWidth
        width: root.width + 2 * Metrics.avatarRingInnerWidth
        height: width
        radius: width / 2
        color: Metrics.avatarRingInner
    }

    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer

        ShapePath {
            strokeWidth: -1
            fillGradient: RadialGradient {
                centerX: Metrics.avatarCentreX
                centerY: Metrics.avatarCentreY
                centerRadius: Metrics.avatarGradientRadius
                focalX: centerX
                focalY: centerY

                GradientStop {
                    position: 0
                    color: Metrics.avatarHighlight
                }

                GradientStop {
                    position: 1
                    color: Metrics.avatarBase
                }
            }

            PathAngleArc {
                centerX: root.width / 2
                centerY: root.height / 2
                radiusX: root.width / 2
                radiusY: root.height / 2
                startAngle: 0
                sweepAngle: 360
            }
        }
    }

    Glyph {
        visible: !root.photo
        anchors.centerIn: parent
        source: "glyphs/avatar.svg"
        size: Metrics.avatarIconSize
    }

    Image {
        id: portrait

        visible: false
        anchors.fill: parent
        source: root.photo ? root.source : ""
        fillMode: Image.PreserveAspectCrop
        sourceSize: Qt.size(width, height)
    }

    Item {
        id: disc

        visible: false
        anchors.fill: parent
        layer.enabled: true

        Rectangle {
            anchors.fill: parent
            radius: width / 2
            color: "white"
        }
    }

    MultiEffect {
        anchors.fill: parent
        visible: root.photo
        source: portrait
        maskEnabled: true
        maskSource: disc
    }
}
