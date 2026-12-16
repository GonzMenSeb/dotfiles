import QtQuick
import "."

Item {
    id: root

    property alias text: label.text
    property alias color: label.color
    property alias font: label.font
    property real cssSize: 13
    property real cssLineHeight: Metrics.stageLineHeight
    property int cssWeight: Font.Normal
    property real cssLetterSpacing: 0

    readonly property real lineBox: cssSize * cssLineHeight
    readonly property real baseline: label.y + label.baselineOffset

    implicitWidth: label.implicitWidth
    implicitHeight: lineBox

    FontMetrics {
        id: metrics

        font: label.font
    }

    Text {
        id: label

        y: (root.lineBox - (metrics.ascent + metrics.descent)) / 2
        font.family: Metrics.fontFamily
        font.pixelSize: root.cssSize
        font.weight: root.cssWeight
        font.letterSpacing: root.cssLetterSpacing
        textFormat: Text.PlainText
    }
}
