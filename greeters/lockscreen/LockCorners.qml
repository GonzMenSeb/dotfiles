import QtQuick
import org.kde.plasma.private.sessions
import org.kde.plasma.workspace.components as PW
import "."

Item {
    id: root

    property Item backdrop
    property bool shown: true
    property bool opened: false

    readonly property var rows: [
        {"label": Metrics.restartLabel, "glyph": "glyphs/menu-restart.svg", "hot": "glyphs/menu-restart-hot.svg",
         "available": session.canReboot, "action": "reboot"},
        {"label": Metrics.shutdownLabel, "glyph": "glyphs/menu-power.svg", "hot": "glyphs/menu-power-hot.svg",
         "available": session.canShutdown, "action": "shutdown"}
    ].filter(row => row.available)

    signal menuClosed

    opacity: shown ? 1 : 0

    function setOpened(value) {
        root.opened = value
        if (!value)
            root.menuClosed()
    }

    function run(action) {
        if (action === "reboot")
            session.requestReboot(SessionManagement.ConfirmationMode.Skip)
        else
            session.requestShutdown(SessionManagement.ConfirmationMode.Skip)
    }

    SessionManagement {
        id: session
    }

    MouseArea {
        anchors.fill: parent
        visible: root.opened
        onClicked: root.setOpened(false)
    }

    Row {
        x: Metrics.cornerLeft
        y: root.height - Metrics.cornerLeftBottom - height
        spacing: Metrics.cornerGap

        PW.KeyboardLayoutSwitcher {
            id: layouts

            width: layoutRow.width
            height: layoutRow.height

            Row {
                id: layoutRow

                spacing: Metrics.cornerGap

                Glyph {
                    anchors.verticalCenter: parent.verticalCenter
                    source: "glyphs/kbd.svg"
                    size: Metrics.cornerIconSize
                }

                CssText {
                    anchors.verticalCenter: parent.verticalCenter
                    text: layouts.layoutNames.shortName.toUpperCase()
                    color: Metrics.cornerColour
                    cssSize: Metrics.cornerSize
                }
            }
        }

        Loader {
            anchors.verticalCenter: parent.verticalCenter
            width: Metrics.cornerIconSize
            height: Metrics.cornerIconSize
            visible: status === Loader.Ready
            source: "LockNetwork.qml"
        }
    }

    Row {
        id: buttons

        x: root.width - Metrics.cornerRight - width
        y: root.height - Metrics.cornerRightBottom - height
        spacing: Metrics.cornerRightGap

        GhostButton {
            visible: session.canSwitchUser
            glyph: "glyphs/user.svg"
            iconSize: Metrics.cornerButtonIconSize
            onClicked: session.switchUser()
        }

        GhostButton {
            visible: session.canSuspend
            glyph: "glyphs/moon.svg"
            iconSize: Metrics.cornerButtonIconSize
            onClicked: session.suspend()
        }

        GhostButton {
            id: power

            visible: session.canShutdown || session.canReboot
            glyph: "glyphs/power.svg"
            iconSize: Metrics.cornerButtonIconSize
            onClicked: root.setOpened(!root.opened)
        }
    }

    GlassMenu {
        visible: root.opened
        x: buttons.x + power.x + power.width - width
        y: buttons.y + power.y - Metrics.cornerRightGap - height
        backdrop: root.backdrop
        model: root.rows.map(row => row.label)
        glyphs: root.rows.map(row => row.glyph)
        hotGlyphs: root.rows.map(row => row.hot)
        onVisibleChanged: if (visible) forceActiveFocus()
        onActivated: index => {
            root.setOpened(false)
            root.run(root.rows[index].action)
        }
        onDismissed: root.setOpened(false)
    }
}
