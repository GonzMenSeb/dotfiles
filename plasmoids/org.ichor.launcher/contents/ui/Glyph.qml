import QtQuick
import QtQuick.Layouts

Image {
    id: root

    property string name
    property string token
    property int size

    width: size
    height: size
    sourceSize: Qt.size(size, size)
    source: Qt.resolvedUrl("../images/glyph-" + name + "-" + token + ".svg")

    Layout.preferredWidth: size
    Layout.preferredHeight: size
}
