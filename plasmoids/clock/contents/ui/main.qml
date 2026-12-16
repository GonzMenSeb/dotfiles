pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.clock
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.plasmoid
import org.kde.plasma.workspace.calendar as PlasmaCalendar

import "../code/ichor.js" as Ichor

PlasmoidItem {
    id: root

    Plasmoid.constraintHints: Plasmoid.CanFillArea
    preferredRepresentation: compactRepresentation
    hideOnWindowDeactivate: true
    toolTipMainText: ""
    toolTipSubText: ""

    Clock {
        id: clock
    }

    compactRepresentation: MouseArea {
        id: face

        readonly property int leadingGap: Plasmoid.configuration.leadingGap
        readonly property int contentWidth: leadingGap + readout.implicitWidth

        Layout.minimumWidth: contentWidth
        Layout.preferredWidth: contentWidth
        Layout.maximumWidth: contentWidth
        Layout.fillHeight: true

        onClicked: root.expanded = !root.expanded

        Row {
            id: readout

            x: face.leadingGap
            anchors.verticalCenter: parent.verticalCenter
            spacing: Ichor.clock.dateGap

            PlasmaComponents.Label {
                text: Qt.formatDate(clock.dateTime, "ddd d MMM")
                color: Ichor.clock.dateColour
                font.pointSize: Ichor.clock.pointSize
                font.weight: Ichor.clock.dateWeight
                textFormat: Text.PlainText
            }

            PlasmaComponents.Label {
                text: Qt.formatTime(clock.dateTime, "HH:mm")
                color: Ichor.clock.timeColour
                font.pointSize: Ichor.clock.pointSize
                font.weight: Ichor.clock.timeWeight
                textFormat: Text.PlainText
            }
        }
    }

    fullRepresentation: Item {
        readonly property int minimumHeight: Kirigami.Units.gridUnit * 14

        Layout.minimumHeight: minimumHeight
        Layout.minimumWidth: Math.round(minimumHeight * 1.5)
        Layout.maximumHeight: Kirigami.Units.gridUnit * 40
        Layout.maximumWidth: Kirigami.Units.gridUnit * 80

        PlasmaCalendar.MonthView {
            anchors.fill: parent
            today: clock.dateTime
        }
    }
}
