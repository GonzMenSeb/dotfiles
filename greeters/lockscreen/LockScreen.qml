import QtQuick
import org.kde.kscreenlocker as ScreenLocker
import "."

Item {
    id: root

    property bool debug: false
    property string notification
    property bool viewVisible: false
    property bool locked: false

    signal clearPassword
    signal notificationRepeated

    implicitWidth: 800
    implicitHeight: 600

    function submit() {
        authenticator.respond(input.text)
    }

    Component.onCompleted: authenticator.startAuthenticating()

    Timer {
        interval: 1000
        running: !authenticator.unlocked
        repeat: true
        onTriggered: authenticator.startAuthenticating()
    }

    Connections {
        target: authenticator

        function onFailed(kind) {
            if (kind !== 0)
                return
            root.clearPassword()
            authenticator.startAuthenticating()
        }

        function onSucceeded() {
            authenticator.stopAuthenticating()
            Qt.quit()
        }
    }

    Connections {
        target: root

        function onClearPassword() {
            input.text = ""
        }
    }

    ScreenLocker.ActiveScreenMonitor {
        id: activeScreen

        lockscreenState: ScreenLocker.LockscreenState
        window: root.Window.window
        onActiveChanged: {
            if (active)
                root.Window.window.requestActivate()
        }
    }

    Backdrop {
        id: backdrop

        anchors.fill: parent
        source: "strata-pano.jpg"
        dim: Metrics.wallpaperOpacity
        overlay: Metrics.overlay
    }

    GlassPill {
        visible: activeScreen.active
        x: (root.width - width) / 2
        y: Metrics.passwordTop
        width: Metrics.passwordWidth
        height: Metrics.fieldHeight
        radius: Metrics.fieldRadius
        backdrop: backdrop
        fill: Metrics.fieldFill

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

            Component.onCompleted: forceActiveFocus()
            onVisibleChanged: {
                if (visible)
                    forceActiveFocus()
            }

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
