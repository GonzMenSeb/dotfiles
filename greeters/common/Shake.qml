import QtQuick

Item {
    id: root

    property real amplitude: 8
    property int cycles: 3
    property int duration: 300
    property real progress: 0

    readonly property real offset: Math.sin(progress * cycles * 2 * Math.PI) * amplitude

    function start() {
        animation.restart()
    }

    NumberAnimation {
        id: animation

        target: root
        property: "progress"
        from: 0
        to: 1
        duration: root.duration
    }
}
