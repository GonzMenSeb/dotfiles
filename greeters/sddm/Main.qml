import QtQuick
import "."

Item {
    id: root

    property string userName: ""
    readonly property int sessionIndex: sessionModel.lastIndex

    function submit() {
        sddm.login(root.userName, input.text, root.sessionIndex)
    }

    Component.onCompleted: input.forceActiveFocus()

    Repeater {
        model: userModel

        Item {
            required property int index
            required property string name

            Component.onCompleted: {
                if (index === 0 && root.userName === "")
                    root.userName = name
                if (index === userModel.lastIndex)
                    root.userName = name
            }
        }
    }

    Connections {
        target: sddm

        function onLoginFailed() {
            input.text = ""
            shake.start()
        }
    }

    Shake {
        id: shake
    }

    Backdrop {
        id: backdrop

        anchors.fill: parent
        source: config.background
        dim: Metrics.wallpaperOpacity
        overlay: Metrics.overlay
    }

    GlassPill {
        x: (root.width - width) / 2
        y: Metrics.columnTop
        width: Metrics.columnWidth
        height: Metrics.fieldHeight
        radius: Metrics.fieldRadius
        backdrop: backdrop
        fill: Metrics.fieldFill
        borderColor: Metrics.fieldBorder
        highlight: "transparent"
        ringWidth: Metrics.focusRingWidth
        ringColor: Metrics.focusRing
        transform: Translate {
            x: shake.offset
        }

        CssText {
            visible: input.text.length === 0
            x: Metrics.fieldPaddingLeft
            anchors.verticalCenter: parent.verticalCenter
            text: Metrics.placeholderText
            color: Metrics.placeholderColour
            cssSize: Metrics.placeholderSize
        }

        TextInput {
            id: input

            x: Metrics.fieldPaddingLeft
            width: parent.width - Metrics.fieldPaddingLeft - Metrics.fieldGap - Metrics.submitSize - Metrics.fieldPaddingRight
            anchors.verticalCenter: parent.verticalCenter
            clip: true
            focus: true
            echoMode: TextInput.Password
            passwordCharacter: Metrics.maskGlyph
            color: Metrics.passwordColour
            font.family: Metrics.fontFamily
            font.pixelSize: Metrics.maskSize
            font.letterSpacing: Metrics.maskSpacing

            Keys.onReturnPressed: root.submit()
            Keys.onEnterPressed: root.submit()
        }

        Rectangle {
            x: parent.width - Metrics.fieldPaddingRight - width
            anchors.verticalCenter: parent.verticalCenter
            width: Metrics.submitSize
            height: Metrics.submitSize
            radius: width / 2
            color: Metrics.submitFill

            Glyph {
                anchors.centerIn: parent
                source: "glyphs/chev.svg"
                size: Metrics.submitIconSize
            }

            MouseArea {
                anchors.fill: parent
                onClicked: root.submit()
            }
        }
    }
}
