pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts

import "rows.js" as Rows

ListView {
    id: root

    property var source: null
    property int current: -1

    readonly property var matches: source && source.count ? source.modelForRow(0) : null

    signal triggered

    function move(delta) {
        const next = current + delta;
        if (next < 0 || next >= count) {
            return false;
        }
        current = next;
        positionViewAtIndex(next, ListView.Contain);
        return true;
    }

    function activate() {
        if (current >= 0 && matches && matches.trigger(current, "", null)) {
            root.triggered();
        }
    }

    onCountChanged: current = count > 0 ? 0 : -1

    clip: true
    boundsBehavior: Flickable.StopAtBounds
    model: matches
    section.property: "group"

    delegate: Column {
        id: entry

        required property int index
        required property string display
        required property var decoration
        required property var description
        required property var favoriteId
        required property var url
        required property string group

        readonly property bool starts: ListView.previousSection !== ListView.section
        readonly property var margins: ListView.previousSection === "" ? Chart.groupFirstMargins : Chart.groupNextMargins

        width: ListView.view.width

        Item {
            visible: entry.starts
            width: parent.width
            height: entry.starts ? label.implicitHeight + entry.margins[0] + entry.margins[2] : 0

            Text {
                id: label

                x: entry.margins[1]
                y: entry.margins[0]
                width: parent.width - 2 * entry.margins[1]
                elide: Text.ElideRight
                text: entry.group
                color: Chart.sectionColor
                font.pointSize: Chart.sectionPointSize
                font.weight: Chart.sectionWeight
            }
        }

        ResultRow {
            width: parent.width
            kind: Rows.kind(entry.favoriteId, entry.url)
            current: root.current === entry.index
            title: entry.display
            subtitle: String(entry.description || "")
            appId: String(entry.favoriteId || "")
            iconSource: entry.decoration
            onHovered: root.current = entry.index
            onActivated: {
                root.current = entry.index;
                root.activate();
            }
        }
    }
}
