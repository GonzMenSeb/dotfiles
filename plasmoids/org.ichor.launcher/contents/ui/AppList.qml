pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: root

    property var source: null
    property int current: -1

    signal back
    signal triggered

    function move(delta) {
        const next = current + delta;
        if (next < 0 || next >= list.count) {
            return false;
        }
        current = next;
        list.positionViewAtIndex(next, ListView.Contain);
        return true;
    }

    function activate() {
        if (current >= 0 && source && source.trigger(current, "", null)) {
            root.triggered();
        }
    }

    function reset() {
        current = -1;
        list.positionViewAtBeginning();
    }

    spacing: 0

    SectionHeader {
        Layout.fillWidth: true
        Layout.topMargin: Chart.pinnedHeaderMargins[0]
        Layout.leftMargin: Chart.pinnedHeaderMargins[1]
        Layout.rightMargin: Chart.pinnedHeaderMargins[1]
        Layout.bottomMargin: Chart.pinnedHeaderMargins[2]
        title: Chart.pinnedLink
        link: Chart.pinnedTitle
        backLink: true
        onLinkClicked: root.back()
    }

    ListView {
        id: list

        Layout.fillWidth: true
        Layout.fillHeight: true
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        model: root.source

        delegate: ResultRow {
            required property int index
            required property string display
            required property var decoration
            required property var favoriteId

            width: ListView.view.width
            kind: "app"
            grows: false
            current: root.current === index
            title: display
            appId: String(favoriteId || "")
            iconSource: decoration
            onHovered: root.current = index
            onActivated: {
                root.current = index;
                root.activate();
            }
        }
    }
}
