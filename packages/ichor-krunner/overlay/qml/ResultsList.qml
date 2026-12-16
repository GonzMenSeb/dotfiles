pragma ComponentBehavior: Bound

import QtQuick

import org.kde.kitemmodels as KItemModels
import org.kde.milou as Milou
import org.kde.plasma.components as PlasmaComponents3
import org.kde.krunner.private.view

import "rows.js" as Rows

Item {
    id: root

    property alias queryString: matches.queryString
    property alias singleRunner: matches.singleRunner
    property alias runnerManager: matches.runnerManager
    property alias singleRunnerMetaData: matches.singleRunnerMetaData
    property alias querying: matches.querying
    property var queryField

    property int currentIndex: -1
    property var counts: Rows.empty(Chart.groups)
    property bool pendingFirstResults: false
    property bool runAutomatically: false

    readonly property int count: Rows.total(counts)
    readonly property var offsets: Rows.offsets(counts)

    signal activated
    signal updateQueryString(string text, int cursorPosition)

    function setCount(group, value) {
        const next = counts.slice();
        next[group] = value;
        counts = next;
    }

    function step(delta) {
        const next = currentIndex + delta;
        if (next < 0 || next >= count) {
            return false;
        }
        currentIndex = next;
        return true;
    }

    function incrementCurrentIndex() {
        step(1);
    }

    function decrementCurrentIndex() {
        step(-1);
    }

    function moveGroup(direction) {
        const target = Rows.groupStart(counts, currentIndex, direction);
        if (target < 0) {
            return false;
        }
        currentIndex = target;
        return true;
    }

    function takeFocus() {
        if (queryField?.focus) {
            forceActiveFocus();
        }
    }

    function leave(reason) {
        queryField?.forceActiveFocus(reason);
    }

    function sourceIndex(list, row) {
        return list.model.mapToSource(list.model.index(row, 0));
    }

    function runIfQueued() {
        if (runAutomatically && count > 0 && !pendingFirstResults) {
            runAutomatically = false;
            Qt.callLater(() => {
                root.currentIndex = 0;
                root.runCurrentIndex();
            });
        }
    }

    function runCurrentIndex(event) {
        const place = Rows.locate(counts, currentIndex);
        if (!place || pendingFirstResults) {
            runAutomatically = true;
            return;
        }
        const list = groups.itemAt(place.group) as ListView;
        const actions = list.model.data(list.model.index(place.row, 0), Milou.ResultsModel.ActionsRole);
        if (event && event.modifiers === Qt.ShiftModifier && actions && actions.length > 0) {
            runAction(0);
            return;
        }
        if (matches.run(sourceIndex(list, place.row))) {
            activated();
        }
        runAutomatically = false;
    }

    function runAction(actionIndex) {
        const place = Rows.locate(counts, currentIndex);
        if (place && matches.runAction(sourceIndex(groups.itemAt(place.group), place.row), actionIndex)) {
            activated();
        }
    }

    function reveal() {
        const place = Rows.locate(counts, currentIndex);
        const entry = place ? (groups.itemAt(place.group) as ListView).itemAtIndex(place.row) : null;
        if (!entry) {
            return;
        }
        const top = entry.mapToItem(flick.contentItem, 0, 0).y;
        const bottom = top + entry.height;
        if (top < flick.contentY) {
            flick.contentY = top;
        } else if (bottom > flick.contentY + flick.height) {
            flick.contentY = bottom - flick.height;
        }
    }

    function navigationKeyHandler(event) {
        const ctrl = event.modifiers & Qt.ControlModifier;
        const handleHome = queryField ? (queryField.cursorPosition === 0 && queryField.selectedText === "") || !queryField.focus : true;
        const handleEnd = queryField ? (queryField.cursorPosition === queryString.length && queryField.selectedText === "") || !queryField.focus : true;

        if (ctrl && event.key === Qt.Key_Up || event.key === Qt.Key_PageUp) {
            takeFocus();
            moveGroup(-1);
            event.accepted = true;
        } else if (ctrl && event.key === Qt.Key_Down || event.key === Qt.Key_PageDown) {
            takeFocus();
            moveGroup(1);
            event.accepted = true;
        } else if (event.key === Qt.Key_Up || ctrl && event.key === Qt.Key_K) {
            takeFocus();
            event.accepted = step(-1);
            if (!event.accepted && ctrl) {
                leave(Qt.BacktabFocusReason);
                event.accepted = true;
            }
        } else if (event.key === Qt.Key_Down || ctrl && event.key === Qt.Key_J) {
            takeFocus();
            event.accepted = step(1);
            if (!event.accepted && ctrl) {
                leave(Qt.TabFocusReason);
                event.accepted = true;
            }
        } else if (event.key === Qt.Key_Home && handleHome) {
            takeFocus();
            currentIndex = 0;
            event.accepted = true;
        } else if (event.key === Qt.Key_End && handleEnd) {
            takeFocus();
            currentIndex = count - 1;
            event.accepted = true;
        } else if (event.text !== "" && queryField?.focus === false) {
            if (!/[\x00-\x1F\x7F]/.test(event.text)) {
                queryField.text += event.text;
            }
            queryField.cursorPosition = queryField.text.length;
            queryField.focus = true;
        }
    }

    implicitHeight: column.implicitHeight
    activeFocusOnTab: true

    onCountChanged: {
        pendingFirstResults = false;
        if (currentIndex >= count) {
            currentIndex = Math.max(count - 1, 0);
        }
        runIfQueued();
    }
    onCurrentIndexChanged: Qt.callLater(reveal)

    Keys.onPressed: event => navigationKeyHandler(event)
    Keys.onReturnPressed: event => runCurrentIndex(event)
    Keys.onEnterPressed: event => runCurrentIndex(event)
    Keys.onTabPressed: {
        if (!moveGroup(1)) {
            leave(Qt.TabFocusReason);
        }
    }
    Keys.onBacktabPressed: {
        if (!moveGroup(-1)) {
            leave(Qt.BacktabFocusReason);
        }
    }

    Milou.ResultsModel {
        id: matches

        limit: Chart.resultLimit

        onQueryStringChangeRequested: (queryString, position) => root.updateQueryString(queryString, position)
        onQueryStringChanged: {
            root.currentIndex = 0;
            root.runAutomatically = false;
            root.pendingFirstResults = true;
        }
        onModelReset: root.currentIndex = 0
        onQueryingChanged: {
            if (!querying) {
                root.pendingFirstResults = false;
                root.runIfQueued();
            }
        }
    }

    PlasmaComponents3.ScrollView {
        anchors.fill: parent

        Flickable {
            id: flick

            clip: true
            boundsBehavior: Flickable.StopAtBounds
            contentWidth: width
            contentHeight: column.implicitHeight

            Column {
                id: column

                width: flick.width

                Repeater {
                    id: groups

                    model: Chart.groups.length + 1

                    delegate: ListView {
                        id: group

                        required property int index

                        readonly property bool known: index < Chart.groups.length

                        width: column.width
                        height: contentHeight
                        interactive: false
                        section.property: known ? "" : "category"

                        model: KItemModels.KSortFilterProxyModel {
                            sourceModel: matches
                            filterRowCallback: (row, source) => Rows.groupOf(Chart.groups, matches.data(matches.index(row, 0, source), Milou.ResultsModel.IdRole)) === group.index
                        }

                        onCountChanged: root.setCount(index, count)

                        delegate: Column {
                            id: entry

                            required property int index
                            required property string display
                            required property var decoration
                            required property string subtext
                            required property string category

                            readonly property int flat: root.offsets[group.index] + index
                            readonly property bool starts: group.known ? index === 0 : ListView.previousSection !== ListView.section
                            readonly property bool first: root.offsets[group.index] === 0 && (group.known || ListView.previousSection === "")

                            width: ListView.view.width

                            GroupHeader {
                                visible: entry.starts
                                width: parent.width
                                first: entry.first
                                text: group.known ? Chart.groups[group.index][0] : entry.category
                            }

                            ResultRow {
                                width: parent.width
                                kind: Rows.kindOf(group.index)
                                current: root.currentIndex === entry.flat
                                title: entry.display
                                subtitle: entry.subtext
                                iconSource: entry.decoration
                                onHovered: root.currentIndex = entry.flat
                                onActivated: {
                                    root.currentIndex = entry.flat;
                                    root.runCurrentIndex();
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
