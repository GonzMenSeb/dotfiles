pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kitemmodels as KItemModels
import org.kde.ksysguard.process as Process
import org.kde.ksysguard.sensors as Sensors
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasma5support as P5Support
import org.kde.plasma.plasmoid

import "../code/ichor.js" as Ichor
import "../code/readout.js" as Readout

PlasmoidItem {
    id: root

    readonly property int refreshInterval: 1000
    readonly property int leadingGap: Plasmoid.configuration.leadingGap
    readonly property int contentWidth: leadingGap + Ichor.glyphSize + Ichor.rightGap + Ichor.separator.width

    readonly property real cpuLoad: number(cpu)
    readonly property bool anyMeterHot: [number(memory), number(gpu), number(temperature), number(disk)]
        .some(value => value > Ichor.vitals.meterHotFrom)
    readonly property color tint: anyMeterHot ? Ichor.vitals.colourHot
        : Readout.shade(cpuLoad, Ichor.vitals.warmFrom, Ichor.vitals.hotFrom, Ichor.vitals.colourLow, Ichor.vitals.colourWarm, Ichor.vitals.colourHot)

    property var history: []
    property var topProcesses: []

    Plasmoid.constraintHints: Plasmoid.CanFillArea
    Plasmoid.status: PlasmaCore.Types.ActiveStatus
    toolTipMainText: ""
    toolTipSubText: ""

    Layout.minimumWidth: contentWidth
    Layout.preferredWidth: contentWidth
    Layout.maximumWidth: contentWidth
    Layout.fillHeight: true

    function number(sensor) {
        return Number(sensor.value) || 0;
    }

    function known(sensor) {
        return typeof sensor.value === "number";
    }

    function glyphSource(name) {
        return Qt.resolvedUrl("../icons/" + name + ".svg");
    }

    function sample() {
        history = history.concat([cpuLoad]).slice(-Ichor.vitals.graphWindow);
    }

    function refreshTop() {
        const found = [];
        const count = Math.min(Ichor.vitals.processes.count, byUsage.count);
        for (let row = 0; row < count; ++row) {
            const value = column => byUsage.data(byUsage.index(row, column), Process.ProcessDataModel.Value);
            found.push({name: String(value(0)), usage: Number(value(1)), memory: Number(value(2)) * 1024});
        }
        topProcesses = found;
    }

    function open() {
        fade.stop();
        card.contentItem.opacity = 1;
        card.visible = true;
    }

    Sensors.Sensor {
        id: cpu

        sensorId: "cpu/all/usage"
        updateRateLimit: root.refreshInterval
    }

    Sensors.Sensor {
        id: memory

        sensorId: "memory/physical/usedPercent"
        updateRateLimit: root.refreshInterval
    }

    Sensors.Sensor {
        id: gpu

        sensorId: "gpu/all/usage"
        updateRateLimit: root.refreshInterval
    }

    Sensors.Sensor {
        id: temperature

        sensorId: "cpu/all/averageTemperature"
        updateRateLimit: root.refreshInterval
    }

    Sensors.Sensor {
        id: disk

        sensorId: "disk/all/usedPercent"
        updateRateLimit: root.refreshInterval
    }

    Sensors.Sensor {
        id: cores

        sensorId: "cpu/all/coreCount"
    }

    Sensors.Sensor {
        id: memoryUsed

        sensorId: "memory/physical/used"
        enabled: card.visible
    }

    Sensors.Sensor {
        id: memoryTotal

        sensorId: "memory/physical/total"
        enabled: card.visible
    }

    Sensors.Sensor {
        id: gpuName

        sensorId: "gpu/gpu0/name"
        enabled: card.visible
    }

    Sensors.Sensor {
        id: gpuUsed

        sensorId: "gpu/all/usedVram"
        enabled: card.visible
    }

    Sensors.Sensor {
        id: gpuTotal

        sensorId: "gpu/all/totalVram"
        enabled: card.visible
    }

    Sensors.Sensor {
        id: diskUsed

        sensorId: "disk/all/used"
        enabled: card.visible
    }

    Sensors.Sensor {
        id: diskTotal

        sensorId: "disk/all/total"
        enabled: card.visible
    }

    Sensors.Sensor {
        id: download

        sensorId: "network/all/download"
        enabled: card.visible
    }

    Sensors.Sensor {
        id: upload

        sensorId: "network/all/upload"
        enabled: card.visible
    }

    Sensors.Sensor {
        id: uptime

        sensorId: "os/system/uptime"
        enabled: card.visible
    }

    Process.ProcessDataModel {
        id: processes

        enabled: card.visible
        enabledAttributes: ["name", "usage", "memory"]
    }

    KItemModels.KSortFilterProxyModel {
        id: byUsage

        sourceModel: processes
        sortRoleName: "Value"
        sortColumn: 1
        sortOrder: Qt.DescendingOrder
    }

    Timer {
        interval: root.refreshInterval
        running: true
        repeat: true
        onTriggered: root.sample()
    }

    Timer {
        interval: root.refreshInterval
        running: card.visible
        repeat: true
        triggeredOnStart: true
        onTriggered: root.refreshTop()
    }

    Timer {
        id: showTimer

        interval: Ichor.vitals.hoverDelay
        onTriggered: root.open()
    }

    NumberAnimation {
        id: fade

        target: card.contentItem
        property: "opacity"
        to: 0
        duration: Ichor.vitals.leaveFade
        onFinished: card.visible = false
    }

    P5Support.DataSource {
        id: launcher

        engine: "executable"
        connectedSources: []

        onNewData: sourceName => disconnectSource(sourceName)
    }

    readonly property bool pointerInside: iconArea.containsMouse || cardHover.hovered

    onPointerInsideChanged: {
        if (pointerInside) {
            if (card.visible) {
                root.open();
            } else {
                showTimer.restart();
            }
        } else {
            showTimer.stop();
            if (card.visible) {
                fade.restart();
            }
        }
    }

    IchorGlyph {
        id: glyph

        width: implicitWidth
        height: parent.height
        iconSource: root.glyphSource(Ichor.vitals.iconName)
        tint: root.tint
        hot: card.visible
    }

    Rectangle {
        x: glyph.width + Ichor.rightGap
        anchors.verticalCenter: parent.verticalCenter
        width: Ichor.separator.width
        height: Ichor.separator.height
        color: Ichor.separator.colour
    }

    MouseArea {
        id: iconArea

        x: root.leadingGap
        width: Ichor.glyphSize
        height: parent.height
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton
        onClicked: mouse => launcher.connectSource(mouse.button === Qt.MiddleButton ? "ghostty -e btop" : "plasma-systemmonitor")
    }

    component Caption: PlasmaComponents.Label {
        color: Ichor.vitals.label.colour
        font.pointSize: Ichor.vitals.label.size
        textFormat: Text.PlainText
    }

    component Glyph: Kirigami.Icon {
        required property string name

        source: Qt.resolvedUrl("../icons/" + name + ".svg")
        isMask: true
    }

    component Meter: Rectangle {
        required property real percent

        implicitHeight: Ichor.vitals.rows.meterHeight
        radius: Ichor.vitals.rows.meterRadius
        color: Ichor.vitals.rows.meterTrack

        Rectangle {
            width: parent.width * Math.max(0, Math.min(100, parent.percent)) / 100
            height: parent.height
            radius: parent.radius
            color: Readout.shade(parent.percent, Ichor.vitals.meterWarmFrom, Ichor.vitals.meterHotFrom,
                                 Ichor.vitals.rows.meterFill, Ichor.vitals.rows.meterFillWarm, Ichor.vitals.rows.meterFillHot)
        }
    }

    component Reading: ColumnLayout {
        id: row

        required property string icon
        required property string label
        required property string value
        required property real percent

        Layout.fillWidth: true
        Layout.bottomMargin: Ichor.vitals.rows.gap
        spacing: Ichor.vitals.rows.labelGap

        RowLayout {
            Layout.fillWidth: true
            spacing: Ichor.vitals.rows.itemGap

            Glyph {
                name: row.icon
                color: Ichor.vitals.rows.iconColour
                Layout.preferredWidth: Ichor.vitals.rows.iconSize
                Layout.preferredHeight: Ichor.vitals.rows.iconSize
            }

            PlasmaComponents.Label {
                Layout.fillWidth: true
                text: row.label
                elide: Text.ElideRight
                font.pointSize: Ichor.vitals.rows.labelSize
                textFormat: Text.PlainText
            }

            Caption {
                text: row.value
                color: Ichor.vitals.rows.valueColour
            }
        }

        Meter {
            Layout.fillWidth: true
            percent: row.percent
        }
    }

    PlasmaCore.PopupPlasmaWindow {
        id: card

        visualParent: iconArea
        popupDirection: Qt.BottomEdge
        margin: Ichor.vitals.cardMargin
        width: Ichor.vitals.cardWidth
        height: mainItem.implicitHeight + topPadding + bottomPadding

        mainItem: Item {
            implicitWidth: Ichor.vitals.cardWidth - card.leftPadding - card.rightPadding
            implicitHeight: content.implicitHeight + 2 * Ichor.vitals.cardPadding

            HoverHandler {
                id: cardHover
            }

            ColumnLayout {
                id: content

                x: Ichor.vitals.cardPadding
                y: Ichor.vitals.cardPadding
                width: parent.width - 2 * Ichor.vitals.cardPadding
                spacing: 0

                RowLayout {
                    Layout.fillWidth: true
                    Layout.bottomMargin: Ichor.vitals.header.gap

                    PlasmaComponents.Label {
                        Layout.fillWidth: true
                        text: Ichor.vitals.header.title
                        color: Ichor.vitals.header.colour
                        font.pointSize: Ichor.vitals.header.size
                        font.weight: Ichor.vitals.header.weight
                        textFormat: Text.PlainText
                    }

                    Caption {
                        text: Readout.uptime(root.number(uptime), Ichor.vitals.header.uptimePrefix,
                                             Ichor.vitals.header.uptimeHours, Ichor.vitals.header.uptimeMinutes)
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: Ichor.vitals.cpu.gap

                    ColumnLayout {
                        Layout.alignment: Qt.AlignBottom
                        spacing: 0

                        Caption {
                            text: Ichor.vitals.cpu.label
                        }

                        RowLayout {
                            spacing: 0

                            PlasmaComponents.Label {
                                text: Math.round(root.cpuLoad)
                                color: Ichor.vitals.cpu.valueColour
                                font.pointSize: Ichor.vitals.cpu.valueSize
                                font.weight: Ichor.vitals.cpu.valueWeight
                                textFormat: Text.PlainText
                            }

                            PlasmaComponents.Label {
                                Layout.alignment: Qt.AlignBottom
                                text: "%"
                                color: Ichor.vitals.cpu.unitColour
                                font.pointSize: Ichor.vitals.cpu.unitSize
                                textFormat: Text.PlainText
                            }
                        }
                    }

                    Canvas {
                        id: graph

                        Layout.preferredWidth: Ichor.vitals.cpu.graphWidth
                        Layout.preferredHeight: Ichor.vitals.cpu.graphHeight

                        onPaint: {
                            const context = getContext("2d");
                            context.reset();
                            const samples = root.history;
                            if (samples.length < 2) {
                                return;
                            }
                            const point = index => [index / (samples.length - 1) * width, height - Math.max(0, Math.min(100, samples[index])) / 100 * height];
                            context.beginPath();
                            context.moveTo(0, height);
                            for (let index = 0; index < samples.length; ++index) {
                                context.lineTo(...point(index));
                            }
                            context.lineTo(width, height);
                            context.closePath();
                            context.fillStyle = Qt.color(Ichor.vitals.cpu.graphFill);
                            context.fill();
                            context.beginPath();
                            for (let index = 0; index < samples.length; ++index) {
                                index === 0 ? context.moveTo(...point(index)) : context.lineTo(...point(index));
                            }
                            context.lineJoin = "round";
                            context.lineWidth = Ichor.vitals.cpu.graphStrokeWidth;
                            context.strokeStyle = Qt.color(Ichor.vitals.cpu.graphStroke);
                            context.stroke();
                        }

                        Connections {
                            target: root

                            function onHistoryChanged() {
                                if (card.visible) {
                                    graph.requestPaint();
                                }
                            }
                        }
                    }
                }

                Item {
                    id: threads

                    Layout.fillWidth: true
                    Layout.topMargin: Ichor.vitals.threads.marginTop
                    Layout.bottomMargin: Ichor.vitals.threads.marginBottom
                    Layout.preferredHeight: Ichor.vitals.threads.height

                    Repeater {
                        model: root.number(cores)

                        delegate: Item {
                            id: thread

                            required property int index

                            readonly property real usage: root.number(usageSensor)
                            readonly property real slotWidth: (threads.width - (root.number(cores) - 1) * Ichor.vitals.threads.gap) / root.number(cores)

                            x: index * (slotWidth + Ichor.vitals.threads.gap)
                            width: slotWidth
                            height: threads.height

                            Sensors.Sensor {
                                id: usageSensor

                                sensorId: "cpu/cpu" + thread.index + "/usage"
                                enabled: card.visible
                                updateRateLimit: root.refreshInterval
                            }

                            Rectangle {
                                anchors.bottom: parent.bottom
                                width: parent.width
                                height: Math.max(Ichor.vitals.threads.minHeight, Math.min(100, thread.usage)) / 100 * parent.height
                                radius: Ichor.vitals.threads.radius
                                color: Readout.shade(thread.usage, Ichor.vitals.threadWarmFrom, Ichor.vitals.threadHotFrom,
                                                     Ichor.vitals.threads.colour, Ichor.vitals.threads.colourWarm, Ichor.vitals.threads.colourHot)
                            }
                        }
                    }
                }

                Reading {
                    icon: Ichor.vitals.rows.memory.icon
                    label: Ichor.vitals.rows.memory.label
                    value: root.known(memoryUsed) ? Readout.fraction(root.number(memoryUsed), root.number(memoryTotal)) : Readout.none
                    percent: root.number(memory)
                }

                Reading {
                    icon: Ichor.vitals.rows.gpu.icon
                    label: root.known(gpuName) ? Ichor.vitals.rows.gpu.label + Ichor.vitals.rows.gpu.separator + gpuName.value : Ichor.vitals.rows.gpu.label
                    value: root.known(gpu)
                        ? Math.round(root.number(gpu)) + "%" + (root.known(gpuTotal) ? Ichor.vitals.rows.gpu.separator + Readout.fraction(root.number(gpuUsed), root.number(gpuTotal)) : "")
                        : Readout.none
                    percent: root.number(gpu)
                }

                Reading {
                    icon: Ichor.vitals.rows.temp.icon
                    label: Ichor.vitals.rows.temp.label
                    value: root.known(temperature) ? Math.round(root.number(temperature)) + " °C" : Readout.none
                    percent: root.number(temperature)
                }

                Reading {
                    icon: Ichor.vitals.rows.disk.icon
                    label: Ichor.vitals.rows.disk.label
                    value: root.known(diskUsed) ? Readout.fraction(root.number(diskUsed), root.number(diskTotal)) : Readout.none
                    percent: root.number(disk)
                }

                Item {
                    Layout.fillWidth: true
                    Layout.topMargin: Ichor.vitals.net.marginTop
                    Layout.bottomMargin: Ichor.vitals.net.marginBottom
                    Layout.preferredHeight: netRow.implicitHeight + 2 * Ichor.vitals.net.paddingY + 2 * Ichor.vitals.net.borderWidth

                    Rectangle {
                        width: parent.width
                        height: Ichor.vitals.net.borderWidth
                        color: Ichor.vitals.net.borderColour
                    }

                    Rectangle {
                        anchors.bottom: parent.bottom
                        width: parent.width
                        height: Ichor.vitals.net.borderWidth
                        color: Ichor.vitals.net.borderColour
                    }

                    RowLayout {
                        id: netRow

                        anchors.verticalCenter: parent.verticalCenter
                        spacing: Ichor.vitals.net.gap

                        RowLayout {
                            spacing: Ichor.vitals.net.iconGap

                            Glyph {
                                name: Ichor.vitals.net.downIcon
                                color: Ichor.vitals.net.downColour
                                Layout.preferredWidth: Ichor.vitals.net.downIconSize
                                Layout.preferredHeight: Ichor.vitals.net.downIconSize
                            }

                            PlasmaComponents.Label {
                                text: Readout.rate(root.number(download))
                                font.pointSize: Ichor.vitals.net.size
                                textFormat: Text.PlainText
                            }
                        }

                        RowLayout {
                            spacing: Ichor.vitals.net.iconGap

                            Glyph {
                                name: Ichor.vitals.net.upIcon
                                color: Ichor.vitals.net.upColour
                                Layout.preferredWidth: Ichor.vitals.net.upIconSize
                                Layout.preferredHeight: Ichor.vitals.net.upIconSize
                            }

                            PlasmaComponents.Label {
                                text: Readout.rate(root.number(upload))
                                font.pointSize: Ichor.vitals.net.size
                                textFormat: Text.PlainText
                            }
                        }
                    }
                }

                Repeater {
                    model: Ichor.vitals.processes.count

                    delegate: RowLayout {
                        id: process

                        required property int index

                        readonly property var entry: root.topProcesses[index]

                        Layout.fillWidth: true
                        Layout.preferredHeight: Ichor.vitals.processes.rowHeight
                        spacing: 0

                        PlasmaComponents.Label {
                            Layout.fillWidth: true
                            text: process.entry ? process.entry.name : ""
                            elide: Text.ElideRight
                            font.pointSize: Ichor.vitals.processes.size
                            textFormat: Text.PlainText
                        }

                        Caption {
                            Layout.preferredWidth: Ichor.vitals.processes.cpuWidth
                            horizontalAlignment: Text.AlignRight
                            text: process.entry ? Math.round(process.entry.usage) + "%" : ""
                        }

                        Caption {
                            Layout.preferredWidth: Ichor.vitals.processes.memoryWidth
                            horizontalAlignment: Text.AlignRight
                            text: process.entry ? Readout.bytes(process.entry.memory) : ""
                        }
                    }
                }

                RowLayout {
                    Layout.topMargin: Ichor.vitals.footer.marginTop
                    spacing: Ichor.vitals.footer.gap

                    Caption {
                        text: Ichor.vitals.footer.text
                    }

                    Glyph {
                        name: Ichor.vitals.footer.icon
                        color: Ichor.vitals.label.colour
                        Layout.preferredWidth: Ichor.vitals.footer.iconSize
                        Layout.preferredHeight: Ichor.vitals.footer.iconSize
                    }
                }
            }
        }
    }
}
