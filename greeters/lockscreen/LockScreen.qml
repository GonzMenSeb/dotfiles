import QtQuick
import org.kde.coreaddons as KCoreAddons
import org.kde.kscreenlocker as ScreenLocker
import "."

Item {
    id: root

    property bool debug: false
    property string notification
    property bool viewVisible: false
    property bool locked: false

    readonly property bool fingerprint: (authenticator.authenticatorTypes & ScreenLocker.Authenticator.Fingerprint) !== 0

    signal clearPassword
    signal notificationRepeated

    implicitWidth: 800
    implicitHeight: 600

    function submit() {
        authenticator.respond(input.text)
    }

    function notify(message) {
        if (message === "")
            return
        if (message === root.notification)
            root.notificationRepeated()
        root.notification = message
    }

    Component.onCompleted: authenticator.startAuthenticating()

    KCoreAddons.KUser {
        id: user
    }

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
            const shown = root.notification
            root.clearPassword()
            root.notification = shown || Metrics.unlockFailed
            shake.start()
            authenticator.startAuthenticating()
        }

        function onSucceeded() {
            authenticator.stopAuthenticating()
            Qt.quit()
        }

        function onInfoMessageChanged() {
            root.notify(authenticator.infoMessage)
        }

        function onErrorMessageChanged() {
            root.notify(authenticator.errorMessage)
        }
    }

    Connections {
        target: root

        function onClearPassword() {
            input.text = ""
        }

        function onNotificationRepeated() {
            shake.start()
        }
    }

    Shake {
        id: shake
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

    LockClock {
        y: Metrics.clockTop
        width: root.width
    }

    GlassPill {
        opacity: activeScreen.active ? 1 : 0
        x: (root.width - width) / 2
        y: Metrics.pillTop
        width: Metrics.pillWidth
        height: Metrics.pillHeight
        radius: Metrics.pillRadius
        backdrop: backdrop
        fill: Metrics.pillFill
        shadowSource: "images/pill-shadow.png"
        shadowMargins: ({"left": Metrics.pillShadowLeft, "top": Metrics.pillShadowTop})
        transform: Translate {
            x: shake.offset
        }

        TextInput {
            id: input

            x: Metrics.pillPaddingLeft
            width: parent.width - Metrics.pillPaddingLeft - Metrics.pillGap - Metrics.submitSize - Metrics.pillPaddingRight
            anchors.verticalCenter: parent.verticalCenter
            clip: true
            focus: true
            echoMode: TextInput.Password
            passwordCharacter: Metrics.maskGlyph
            color: Metrics.maskColour
            font.family: Metrics.fontFamily
            font.pixelSize: Metrics.maskSize
            font.letterSpacing: Metrics.maskTracking

            Component.onCompleted: forceActiveFocus()
            onTextChanged: root.notification = ""

            Keys.onReturnPressed: root.submit()
            Keys.onEnterPressed: root.submit()
        }

        Rectangle {
            x: parent.width - Metrics.pillPaddingRight - width
            anchors.verticalCenter: parent.verticalCenter
            width: Metrics.submitSize
            height: Metrics.submitSize
            radius: width / 2
            color: Metrics.submitColour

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

    CssText {
        opacity: activeScreen.active ? 1 : 0
        x: (root.width - width) / 2
        y: Metrics.pillTop + Metrics.pillHeight + Metrics.hintMarginTop
        text: root.notification !== "" ? root.notification
            : user.loginName + Metrics.hintSeparator + (root.fingerprint ? Metrics.hintMethods : Metrics.hintPasswordOnly)
        color: root.notification !== "" ? Metrics.alarm : Metrics.hintColour
        cssSize: Metrics.hintSize
    }

    LockCorners {
        anchors.fill: parent
        backdrop: backdrop
        shown: activeScreen.active
        onMenuClosed: input.forceActiveFocus()
    }
}
