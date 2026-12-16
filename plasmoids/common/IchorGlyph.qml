pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.kirigami as Kirigami

import "../code/ichor.js" as Ichor

Item {
    id: root

    property string iconName
    property url iconSource
    property color tint: "transparent"
    property bool hot: false
    property bool badge: false

    readonly property int leadingGap: Plasmoid.configuration.leadingGap
    readonly property bool masked: iconSource.toString().length > 0

    implicitWidth: leadingGap + Ichor.glyphSize
    implicitHeight: Ichor.glyphSize

    Layout.minimumWidth: implicitWidth
    Layout.preferredWidth: implicitWidth
    Layout.maximumWidth: implicitWidth
    Layout.fillHeight: true

    Item {
        id: pill

        x: glyph.x + Ichor.hot.insetX
        y: glyph.y + Ichor.hot.insetY
        width: glyph.width - 2 * Ichor.hot.insetX
        height: glyph.height - 2 * Ichor.hot.insetY

        HoverHandler {
            id: hover
        }

        Rectangle {
            anchors.fill: parent
            visible: root.hot || hover.hovered
            radius: Ichor.hot.radius
            color: Ichor.hot.colour
        }
    }

    Kirigami.Icon {
        id: glyph

        x: root.leadingGap
        anchors.verticalCenter: parent.verticalCenter
        width: Ichor.glyphSize
        height: Ichor.glyphSize
        source: root.masked ? root.iconSource : root.iconName
        isMask: root.masked
        color: root.tint
    }

    Rectangle {
        visible: root.badge
        x: dot.x - Ichor.badge.ringWidth
        y: dot.y - Ichor.badge.ringWidth
        width: dot.width + 2 * Ichor.badge.ringWidth
        height: dot.height + 2 * Ichor.badge.ringWidth
        radius: width / 2
        color: Ichor.badge.ringColour
    }

    Rectangle {
        id: dot

        visible: root.badge
        x: glyph.x + glyph.width - Ichor.badge.offset - Ichor.badge.size
        y: glyph.y + Ichor.badge.offset
        width: Ichor.badge.size
        height: Ichor.badge.size
        radius: width / 2
        color: Ichor.badge.colour
    }
}
