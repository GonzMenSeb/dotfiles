pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.coreaddons as KCoreAddons
import org.kde.plasma.private.kicker as Kicker

ColumnLayout {
    id: root

    property int current: -1

    readonly property int count: power.count

    signal hovered(int index)
    signal triggered

    function enter(first) {
        if (count === 0) {
            return false;
        }
        current = first ? 0 : count - 1;
        return true;
    }

    function leave() {
        current = -1;
    }

    function move(delta) {
        current = Math.max(0, Math.min(count - 1, current + delta));
        return true;
    }

    function activate() {
        if (current >= 0 && power.trigger(current, "", null)) {
            root.triggered();
        }
    }

    spacing: 0

    KCoreAddons.KUser {
        id: user
    }

    Kicker.SimpleFavoritesModel {
        id: power

        favorites: Chart.powerActions
    }

    Rectangle {
        Layout.fillWidth: true
        Layout.topMargin: Chart.footerMarginTop
        Layout.preferredHeight: Chart.footerBorderWidth
        color: Chart.footerBorderColor
    }

    RowLayout {
        Layout.fillWidth: true
        Layout.topMargin: Chart.footerPaddingTop
        spacing: Chart.footerGap

        Avatar {
            Layout.alignment: Qt.AlignVCenter
        }

        Text {
            text: user.fullName || user.loginName
            color: Chart.itemColor
        }

        Item {
            Layout.fillWidth: true
        }

        RowLayout {
            spacing: Chart.powerGap

            Repeater {
                model: power

                delegate: PowerButton {
                    required property int index
                    required property string display
                    required property string favoriteId

                    glyph: Chart.powerGlyphById[favoriteId]
                    label: display
                    current: root.current === index
                    onHovered: root.hovered(index)
                    onActivated: {
                        root.current = index;
                        root.activate();
                    }
                }
            }
        }
    }
}
