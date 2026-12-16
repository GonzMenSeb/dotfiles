import QtQuick
import "."

Item {
    id: root

    property string userName: ""
    property string realName: ""
    property url userIcon
    property int sessionIndex: sessionModel.lastIndex
    property string message: ""
    property date now: new Date()

    readonly property bool primary: typeof primaryScreen === "undefined" || primaryScreen
    readonly property string loginName: sessions.otherUser ? username.text : root.userName
    readonly property string facts: [config.os, config.kernel].filter(function (value) { return value }).join(Metrics.separator)

    function submit() {
        sddm.login(root.loginName, input.text, root.sessionIndex)
    }

    function placeMenu() {
        const anchor = sessions.chooserBottom()
        const spot = sessions.mapToItem(ui, anchor.x, anchor.y)
        menu.x = spot.x - menu.width / 2
        menu.y = spot.y + Metrics.sessionItemGap
    }

    Keys.onEscapePressed: sessions.open = false

    Component.onCompleted: if (root.primary) input.forceActiveFocus()

    Timer {
        interval: 60000 - root.now.getSeconds() * 1000 - root.now.getMilliseconds()
        running: true
        repeat: true
        onTriggered: root.now = new Date()
    }

    Repeater {
        model: userModel

        Item {
            required property int index
            required property string name
            required property string realName
            required property var icon

            Component.onCompleted: {
                if (index === userModel.lastIndex || (index === 0 && root.userName === "")) {
                    root.userName = name
                    root.realName = realName
                    root.userIcon = icon
                }
            }
        }
    }

    Connections {
        target: sddm

        function onLoginFailed() {
            const shown = root.message
            input.text = ""
            root.message = shown || Metrics.loginFailed
            shake.start()
        }

        function onInformationMessage(message) {
            root.message = message
        }
    }

    Connections {
        target: sessions

        function onOtherUserChanged() {
            (sessions.otherUser ? username : input).forceActiveFocus()
        }

        function onOpenChanged() {
            if (sessions.open)
                root.placeMenu()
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

    Item {
        id: ui

        anchors.fill: parent
        visible: root.primary

        CssText {
            x: (ui.width - width) / 2
            y: Metrics.dateTop
            text: Qt.formatDateTime(root.now, Metrics.dateFormat)
            color: Metrics.dateColour
            cssSize: Metrics.dateSize
            cssWeight: Metrics.dateWeight
        }

        Item {
            id: column

            x: (ui.width - width) / 2
            y: Metrics.columnTop
            width: Metrics.columnWidth

            Avatar {
                id: avatar

                x: (column.width - width) / 2
                source: sessions.otherUser ? "" : root.userIcon
            }

            CssText {
                id: title

                visible: !sessions.otherUser
                x: (column.width - width) / 2
                y: avatar.height + Metrics.nameMarginTop
                text: root.realName !== "" ? root.realName : root.userName
                color: Metrics.nameColour
                cssSize: Metrics.nameSize
                cssWeight: Metrics.nameWeight
            }

            GlassPill {
                id: usernamePill

                visible: sessions.otherUser
                y: title.y + (title.height - height) / 2
                width: column.width
                height: Metrics.fieldHeight
                radius: Metrics.fieldRadius
                backdrop: backdrop
                fill: Metrics.fieldFill
                highlight: "transparent"
                borderColor: username.focus ? Metrics.fieldBorder : Metrics.glassBorder
                ringWidth: username.focus ? Metrics.fieldRingWidth : 0
                ringColor: Metrics.fieldRing

                CssText {
                    visible: username.text.length === 0
                    x: Metrics.fieldPaddingLeft
                    anchors.verticalCenter: parent.verticalCenter
                    text: Metrics.usernamePlaceholder
                    color: Metrics.placeholderColour
                    cssSize: Metrics.placeholderSize
                }

                TextInput {
                    id: username

                    x: Metrics.fieldPaddingLeft
                    width: parent.width - Metrics.fieldPaddingLeft - Metrics.fieldPaddingRight
                    anchors.verticalCenter: parent.verticalCenter
                    clip: true
                    color: Metrics.passwordColour
                    font.family: Metrics.fontFamily
                    font.pixelSize: Metrics.placeholderSize
                    onTextChanged: root.message = ""

                    KeyNavigation.tab: input
                    Keys.onReturnPressed: input.forceActiveFocus()
                    Keys.onEnterPressed: input.forceActiveFocus()
                }
            }

            GlassPill {
                id: passwordPill

                y: title.y + title.lineBox + Metrics.fieldMarginTop
                width: column.width
                height: Metrics.fieldHeight
                radius: Metrics.fieldRadius
                backdrop: backdrop
                fill: Metrics.fieldFill
                highlight: "transparent"
                borderColor: input.focus ? Metrics.fieldBorder : Metrics.glassBorder
                ringWidth: input.focus ? Metrics.fieldRingWidth : 0
                ringColor: Metrics.fieldRing
                transform: Translate {
                    x: shake.offset
                }

                CssText {
                    visible: input.text.length === 0
                    x: Metrics.fieldPaddingLeft
                    anchors.verticalCenter: parent.verticalCenter
                    text: Metrics.placeholder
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
                    onTextChanged: root.message = ""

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

            SessionRow {
                id: sessions

                y: passwordPill.y + passwordPill.height + Metrics.sessionRowMarginTop
                width: column.width
                currentIndex: root.sessionIndex
            }

            CssText {
                x: (column.width - width) / 2
                y: sessions.y + sessions.height + Metrics.hintMarginTop
                text: root.message
                color: Metrics.alarm
                cssSize: Metrics.hintSize
            }
        }

        Row {
            x: Metrics.cornerLeft
            y: ui.height - Metrics.cornerLeftBottom - height
            spacing: Metrics.cornerGap

            Glyph {
                anchors.verticalCenter: parent.verticalCenter
                source: "glyphs/mark.svg"
                size: Metrics.cornerIconSize
            }

            CssText {
                anchors.verticalCenter: parent.verticalCenter
                text: root.facts
                color: Metrics.cornerColour
                cssSize: Metrics.cornerSize
            }
        }

        Row {
            x: ui.width - Metrics.cornerRight - width
            y: ui.height - Metrics.cornerRightBottom - height
            spacing: Metrics.cornerRightGap

            GhostButton {
                glyph: "glyphs/moon.svg"
                iconSize: Metrics.cornerButtonIconSize
                onClicked: sddm.suspend()
            }

            GhostButton {
                glyph: "glyphs/restart.svg"
                iconSize: Metrics.cornerButtonIconSize
                onClicked: sddm.reboot()
            }

            GhostButton {
                glyph: "glyphs/power.svg"
                iconSize: Metrics.cornerButtonIconSize
                onClicked: sddm.powerOff()
            }
        }

        MouseArea {
            anchors.fill: parent
            z: 10
            visible: sessions.open
            onClicked: sessions.open = false
        }

        GlassMenu {
            id: menu

            z: 20
            visible: sessions.open
            backdrop: backdrop
            model: sessions.labels
            onActivated: index => {
                root.sessionIndex = index
                sessions.open = false
            }
            onDismissed: sessions.open = false
        }
    }
}
