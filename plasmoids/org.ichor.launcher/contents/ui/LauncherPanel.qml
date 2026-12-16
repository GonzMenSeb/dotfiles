pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.ksvg as KSvg
import org.kde.plasma.private.kicker as Kicker

FocusScope {
    id: root

    required property Item applet

    readonly property var zones: ["field", "grid", "recent", "footer"]
    readonly property bool searching: field.text.length > 0
    readonly property real contentWidth: Chart.width - metrics.leftPadding - metrics.rightPadding
    readonly property real marginLeft: Math.max(0, Chart.padding - metrics.leftPadding)
    readonly property real marginRight: Math.max(0, Chart.padding - metrics.rightPadding)
    readonly property real marginTop: Math.max(0, Chart.padding - metrics.topPadding)
    readonly property real marginBottom: Math.max(0, Chart.padding - metrics.bottomPadding)

    property string zone: "field"
    property bool allApps: false
    property double now: Date.now()
    property int allAppsRow: 0
    readonly property var allAppsModel: rootModel.modelForRow(allAppsRow)

    function close() {
        applet.expanded = false;
    }

    function clearCurrent() {
        pinned.leave();
        recent.leave();
        footer.leave();
    }

    function reset() {
        field.clear();
        allApps = false;
        apps.reset();
        clearCurrent();
        zone = "field";
        now = Date.now();
        field.focusInput();
    }

    function available(name) {
        if (name === "grid") {
            return pinned.installed().length > 0;
        }
        if (name === "recent") {
            return recent.shown > 0;
        }
        if (name === "footer") {
            return footer.count > 0;
        }
        return true;
    }

    function enterZone(name, first) {
        clearCurrent();
        zone = name;
        if (name === "grid") {
            pinned.enter(first);
        } else if (name === "recent") {
            recent.enter(first);
        } else if (name === "footer") {
            footer.enter(first);
        }
    }

    function pointAt(name, index) {
        enterZone(name, true);
        const target = name === "grid" ? pinned : name === "recent" ? recent : footer;
        target.current = index;
    }

    function go(delta, first, wrap) {
        let at = zones.indexOf(zone);
        for (let tries = 0; tries < zones.length; ++tries) {
            at += delta;
            if (at < 0 || at >= zones.length) {
                if (!wrap) {
                    return false;
                }
                at = (at + zones.length) % zones.length;
            }
            if (available(zones[at])) {
                enterZone(zones[at], first);
                return true;
            }
        }
        return false;
    }

    function vertical(delta) {
        if (searching) {
            return results.move(delta);
        }
        if (allApps) {
            return apps.move(delta);
        }
        if (zone === "grid" && pinned.move(0, delta)) {
            return true;
        }
        if (zone === "recent" && recent.move(delta)) {
            return true;
        }
        return go(delta, delta > 0, false);
    }

    function horizontal(delta) {
        if (searching || allApps) {
            return false;
        }
        if (zone === "grid") {
            return pinned.move(delta, 0);
        }
        return zone === "footer" && footer.move(delta);
    }

    function activate() {
        if (searching) {
            results.activate();
        } else if (allApps) {
            apps.activate();
        } else if (zone === "grid") {
            pinned.activate();
        } else if (zone === "recent") {
            recent.activate();
        } else if (zone === "footer") {
            footer.activate();
        }
    }

    function handleEscape() {
        if (searching) {
            field.clear();
        } else if (allApps) {
            allApps = false;
        } else {
            close();
        }
    }

    function handleKey(event) {
        event.accepted = true;
        switch (event.key) {
        case Qt.Key_Escape:
            handleEscape();
            break;
        case Qt.Key_Tab:
        case Qt.Key_Backtab:
            if (!searching && !allApps) {
                go(event.key === Qt.Key_Tab ? 1 : -1, event.key === Qt.Key_Tab, true);
            }
            break;
        case Qt.Key_Down:
            vertical(1);
            break;
        case Qt.Key_Up:
            vertical(-1);
            break;
        case Qt.Key_Left:
            event.accepted = horizontal(-1);
            break;
        case Qt.Key_Right:
            event.accepted = horizontal(1);
            break;
        case Qt.Key_Return:
        case Qt.Key_Enter:
            activate();
            break;
        default:
            event.accepted = false;
        }
    }

    Layout.minimumWidth: contentWidth
    Layout.preferredWidth: contentWidth
    Layout.maximumWidth: contentWidth
    Layout.minimumHeight: implicitHeight
    Layout.preferredHeight: implicitHeight
    Layout.maximumHeight: implicitHeight
    implicitWidth: contentWidth
    implicitHeight: marginTop + column.implicitHeight + marginBottom
    focus: true

    onSearchingChanged: {
        clearCurrent();
        zone = "field";
    }
    onAllAppsChanged: {
        clearCurrent();
        zone = "field";
        apps.reset();
    }
    Component.onCompleted: reset()

    Connections {
        target: root.applet

        function onExpandedChanged() {
            if (root.applet.expanded) {
                root.reset();
            }
        }
    }

    Connections {
        target: rootModel

        function onRefreshed() {
            root.allAppsRowChanged();
        }
    }

    KSvg.FrameSvgItem {
        id: metrics

        readonly property real leftPadding: Math.round(margins.left - Math.max(inset.left, 0))
        readonly property real rightPadding: Math.round(margins.right - Math.max(inset.right, 0))
        readonly property real topPadding: Math.round(margins.top - Math.max(inset.top, 0))
        readonly property real bottomPadding: Math.round(margins.bottom - Math.max(inset.bottom, 0))

        visible: false
        imagePath: "dialogs/background"
    }

    Kicker.RootModel {
        id: rootModel

        appletInterface: root.applet
        flat: true
        sorted: true
        showAllApps: true
        showAllAppsCategorized: false
        showRecentApps: false
        showRecentDocs: false
        showPowerSession: false
        showRootSeparator: false
    }

    Kicker.RunnerModel {
        id: runnerModel

        appletInterface: root.applet
        mergeResults: true
        query: field.text
        onRequestUpdateQuery: query => field.text = query
    }

    ColumnLayout {
        id: column

        x: root.marginLeft
        y: root.marginTop
        width: root.contentWidth - root.marginLeft - root.marginRight
        spacing: 0

        SearchField {
            id: field

            Layout.fillWidth: true
            focus: true
            onKeyPressed: event => root.handleKey(event)
        }

        Item {
            id: body

            Layout.fillWidth: true
            Layout.preferredHeight: home.implicitHeight

            ColumnLayout {
                id: home

                anchors.left: parent.left
                anchors.right: parent.right
                opacity: root.searching || root.allApps ? 0 : 1
                enabled: !root.searching && !root.allApps
                spacing: 0

                PinnedGrid {
                    id: pinned

                    Layout.fillWidth: true
                    onShowAll: root.allApps = true
                    onHovered: index => root.pointAt("grid", index)
                    onTriggered: root.close()
                }

                RecentList {
                    id: recent

                    Layout.fillWidth: true
                    now: root.now
                    onHovered: index => root.pointAt("recent", index)
                    onTriggered: root.close()
                }
            }

            AppList {
                id: apps

                anchors.fill: parent
                visible: root.allApps && !root.searching
                source: root.allAppsModel
                onBack: root.allApps = false
                onTriggered: root.close()
            }

            ResultView {
                id: results

                anchors.fill: parent
                visible: root.searching
                source: runnerModel
                onTriggered: root.close()
            }
        }

        SessionFooter {
            id: footer

            Layout.fillWidth: true
            onHovered: index => root.pointAt("footer", index)
            onTriggered: root.close()
        }
    }
}
