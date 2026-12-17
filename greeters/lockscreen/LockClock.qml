import QtQuick
import Qt5Compat.GraphicalEffects
import "."

Item {
    id: root

    property date now: new Date()

    height: hairline.y + hairline.height

    component Digits: Item {
        id: digits

        property alias text: label.text
        property color flat
        property Gradient paint

        width: label.width
        height: label.height

        CssText {
            id: label

            visible: GraphicsInfo.api === GraphicsInfo.Software
            color: digits.flat
            cssSize: Metrics.digitSize
            cssWeight: Metrics.digitWeight
            cssLineHeight: Metrics.digitLineHeight
            cssLetterSpacing: Metrics.digitTracking
            font.features: ({"tnum": 1})
        }

        LinearGradient {
            anchors.fill: label
            visible: GraphicsInfo.api !== GraphicsInfo.Software
            source: label
            start: Qt.point(0, 0)
            end: Qt.point(0, height)
            gradient: digits.paint
        }
    }

    Timer {
        interval: 60000 - root.now.getSeconds() * 1000 - root.now.getMilliseconds()
        running: true
        repeat: true
        onTriggered: root.now = new Date()
    }

    Item {
        id: date

        x: (root.width - width) / 2
        width: dateText.width + Metrics.dateTracking
        height: dateText.height

        CssText {
            id: dateText

            x: Metrics.dateTracking
            text: Qt.formatDateTime(root.now, Metrics.dateFormat)
            color: Metrics.dateColour
            cssSize: Metrics.dateSize
            cssWeight: Metrics.dateWeight
            cssLetterSpacing: Metrics.dateTracking
            font.capitalization: Font.AllUppercase
        }
    }

    Row {
        id: row

        x: (root.width - width) / 2
        y: date.height + Metrics.digitsMarginTop
        spacing: Metrics.digitsGap

        Digits {
            text: Qt.formatDateTime(root.now, Metrics.hoursFormat)
            flat: Metrics.hoursFlat
            paint: Gradient {
                GradientStop {
                    position: Metrics.hoursStops[0][0]
                    color: Metrics.hoursStops[0][1]
                }

                GradientStop {
                    position: Metrics.hoursStops[1][0]
                    color: Metrics.hoursStops[1][1]
                }

                GradientStop {
                    position: Metrics.hoursStops[2][0]
                    color: Metrics.hoursStops[2][1]
                }
            }
        }

        Item {
            width: Metrics.colonDot
            height: Metrics.digitSize * Metrics.digitLineHeight

            Column {
                anchors.verticalCenter: parent.verticalCenter
                spacing: Metrics.colonGap

                Repeater {
                    model: 2

                    Item {
                        width: Metrics.colonDot
                        height: Metrics.colonDot

                        Image {
                            x: -Metrics.colonGlow
                            y: -Metrics.colonGlow
                            source: "images/colon-dot.png"
                        }
                    }
                }

                SequentialAnimation on opacity {
                    loops: Animation.Infinite

                    NumberAnimation {
                        to: Metrics.colonTo
                        duration: Metrics.colonPeriod / 2
                        easing.type: Easing.InOutSine
                    }

                    NumberAnimation {
                        to: Metrics.colonFrom
                        duration: Metrics.colonPeriod / 2
                        easing.type: Easing.InOutSine
                    }
                }
            }
        }

        Digits {
            text: Qt.formatDateTime(root.now, Metrics.minutesFormat)
            flat: Metrics.minutesFlat
            paint: Gradient {
                GradientStop {
                    position: Metrics.minutesStops[0][0]
                    color: Metrics.minutesStops[0][1]
                }

                GradientStop {
                    position: Metrics.minutesStops[1][0]
                    color: Metrics.minutesStops[1][1]
                }
            }
        }
    }

    Rectangle {
        id: hairline

        x: (root.width - width) / 2
        y: row.y + row.height + Metrics.hairlineMarginTop
        width: Metrics.hairlineWidth
        height: Metrics.hairlineHeight
        gradient: Gradient {
            orientation: Gradient.Horizontal

            GradientStop {
                position: 0
                color: Metrics.hairlineEdge
            }

            GradientStop {
                position: 0.5
                color: Metrics.hairlinePeak
            }

            GradientStop {
                position: 1
                color: Metrics.hairlineEdge
            }
        }
    }
}
