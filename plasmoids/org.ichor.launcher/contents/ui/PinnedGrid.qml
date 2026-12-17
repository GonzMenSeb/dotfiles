import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: root

    property int current: -1
    property int installedCount: 0

    signal showAll
    signal hovered(int index)
    signal triggered

    function installed() {
        const found = [];
        for (let slot = 0; slot < repeater.count; ++slot) {
            if (repeater.itemAt(slot).installed) {
                found.push(slot);
            }
        }
        return found;
    }

    function recount() {
        let count = 0;
        for (let slot = 0; slot < repeater.count; ++slot) {
            const cell = repeater.itemAt(slot);
            if (cell && cell.installed) {
                ++count;
            }
        }
        installedCount = count;
    }

    function enter(first) {
        const found = installed();
        if (found.length === 0) {
            return false;
        }
        current = first ? found[0] : found[found.length - 1];
        return true;
    }

    function leave() {
        current = -1;
    }

    function move(dx, dy) {
        const found = installed();
        const at = found.indexOf(current);
        const next = at + dx + dy * Chart.columns;
        if (at < 0 || next < 0 || next >= found.length) {
            return dx !== 0;
        }
        current = found[next];
        return true;
    }

    function activate() {
        if (current >= 0) {
            repeater.itemAt(current).activate();
        }
    }

    spacing: 0

    SectionHeader {
        Layout.fillWidth: true
        Layout.topMargin: Chart.pinnedHeaderMargins[0]
        Layout.leftMargin: Chart.pinnedHeaderMargins[1]
        Layout.rightMargin: Chart.pinnedHeaderMargins[1]
        Layout.bottomMargin: Chart.pinnedHeaderMargins[2]
        title: Chart.pinnedTitle
        link: Chart.pinnedLink
        onLinkClicked: root.showAll()
    }

    GridLayout {
        Layout.fillWidth: true
        columns: Chart.columns
        rowSpacing: Chart.rowGap
        columnSpacing: Chart.columnGap
        uniformCellWidths: true
        uniformCellHeights: true

        Repeater {
            id: repeater

            model: Chart.pinned

            delegate: PinnedCell {
                current: root.current === index
                onHovered: root.hovered(index)
                onLaunched: root.triggered()
                onInstalledChanged: root.recount()
                Component.onCompleted: root.recount()
            }
        }

        Repeater {
            model: Chart.columns - 1

            delegate: Item {
                required property int index

                visible: index < (Chart.columns - root.installedCount % Chart.columns) % Chart.columns
                Layout.fillWidth: true
                Layout.preferredHeight: 0
            }
        }
    }
}
