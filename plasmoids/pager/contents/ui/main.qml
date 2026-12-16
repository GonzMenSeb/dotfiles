pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasma5support as P5Support
import org.kde.plasma.plasmoid
import org.kde.taskmanager as TaskManager

import "../code/ichor.js" as Ichor

PlasmoidItem {
    id: root

    readonly property int leadingGap: Plasmoid.configuration.leadingGap
    readonly property int contentWidth: leadingGap + dots.implicitWidth
    property var occupiedDesktops: []

    Plasmoid.constraintHints: Plasmoid.CanFillArea
    Plasmoid.status: PlasmaCore.Types.ActiveStatus
    toolTipMainText: ""
    toolTipSubText: ""

    Layout.minimumWidth: contentWidth
    Layout.preferredWidth: contentWidth
    Layout.maximumWidth: contentWidth
    Layout.fillHeight: true

    function refreshOccupied() {
        const found = [];
        for (let row = 0; row < windows.count; ++row) {
            const index = windows.makeModelIndex(row);
            if (!windows.data(index, TaskManager.AbstractTasksModel.IsWindow)
                    || windows.data(index, TaskManager.AbstractTasksModel.IsOnAllVirtualDesktops)) {
                continue;
            }
            for (const desktop of windows.data(index, TaskManager.AbstractTasksModel.VirtualDesktops)) {
                found.push(desktop);
            }
        }
        occupiedDesktops = found;
    }

    Component.onCompleted: refreshOccupied()

    TaskManager.VirtualDesktopInfo {
        id: desktopInfo
    }

    TaskManager.TasksModel {
        id: windows

        groupMode: TaskManager.TasksModel.GroupDisabled
    }

    Connections {
        target: windows

        function onCountChanged() {
            root.refreshOccupied();
        }

        function onDataChanged() {
            root.refreshOccupied();
        }
    }

    P5Support.DataSource {
        id: switcher

        engine: "executable"
        connectedSources: []

        function activate(desktop) {
            connectSource(`busctl --user set-property org.kde.KWin /VirtualDesktopManager org.kde.KWin.VirtualDesktopManager current s '${desktop}'`);
        }

        onNewData: sourceName => disconnectSource(sourceName)
    }

    Row {
        id: dots

        x: root.leadingGap
        height: parent.height
        spacing: Ichor.pager.gap

        Repeater {
            model: desktopInfo.numberOfDesktops

            delegate: Item {
                id: slot

                required property int index

                readonly property var desktop: desktopInfo.desktopIds[index]
                readonly property bool current: desktop === desktopInfo.currentDesktop
                readonly property bool occupied: root.occupiedDesktops.indexOf(desktop) !== -1

                width: current ? Ichor.pager.activeWidth : Ichor.pager.dotSize
                height: dots.height

                Rectangle {
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width
                    height: Ichor.pager.dotSize
                    radius: Ichor.pager.dotRadius
                    color: slot.current ? Ichor.pager.activeColour : slot.occupied ? Ichor.pager.occupiedColour : "transparent"
                    border.width: Ichor.pager.dotBorderWidth
                    border.color: slot.current ? Ichor.pager.activeColour : Ichor.pager.dotBorderColour
                    opacity: !slot.current && slot.occupied ? Ichor.pager.occupiedOpacity : 1
                }

                MouseArea {
                    anchors.fill: parent
                    anchors.leftMargin: -Ichor.pager.gap / 2
                    anchors.rightMargin: -Ichor.pager.gap / 2
                    onClicked: switcher.activate(slot.desktop)
                }
            }
        }
    }
}
