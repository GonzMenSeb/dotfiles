pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import QtCore
import org.kde.kitemmodels as KItemModels
import org.kde.plasma.private.kicker as Kicker

import "rows.js" as Rows

ColumnLayout {
    id: root

    property double now: Date.now()
    property int current: -1

    readonly property int shown: shownRows.count
    readonly property string home: Rows.localPath(StandardPaths.writableLocation(StandardPaths.HomeLocation))

    signal hovered(int index)
    signal triggered

    function enter(first) {
        if (shown === 0) {
            return false;
        }
        current = first ? 0 : shown - 1;
        return true;
    }

    function leave() {
        current = -1;
    }

    function move(delta) {
        const next = current + delta;
        if (next < 0 || next >= shown) {
            return false;
        }
        current = next;
        return true;
    }

    function activate() {
        if (current >= 0 && docs.trigger(current, "", null)) {
            root.triggered();
        }
    }

    spacing: 0

    Kicker.RecentUsageModel {
        id: docs

        shownItems: Kicker.RecentUsageModel.OnlyDocs
    }

    KItemModels.KSortFilterProxyModel {
        id: shownRows

        sourceModel: docs
        filterRowCallback: (sourceRow, sourceParent) => sourceRow < Chart.recentCount
    }

    SectionHeader {
        visible: root.shown > 0
        Layout.fillWidth: true
        Layout.topMargin: Chart.recentTitleMargins[0]
        Layout.leftMargin: Chart.recentTitleMargins[1]
        Layout.rightMargin: Chart.recentTitleMargins[1]
        Layout.bottomMargin: Chart.recentTitleMargins[2]
        title: Chart.recentTitle
    }

    Repeater {
        model: shownRows

        delegate: RecentRow {
            required property int index

            current: root.current === index
            home: root.home
            now: root.now
            onHovered: root.hovered(index)
            onActivated: {
                root.current = index;
                root.activate();
            }
        }
    }
}
