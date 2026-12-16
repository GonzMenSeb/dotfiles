pragma Singleton
import QtQuick

QtObject {
    objectName: "IchorMetrics"
    readonly property color cardBackground: "#0b0a0c"
    readonly property int cardRadius: 10
    readonly property color floor: "#060506"
    readonly property int heapGapBelowSearch: 26
    readonly property int heapGapBelowStrip: 40
    readonly property color labelColorHover: "#f2ebe9"
    readonly property color labelColorRest: "#8f8589"
    readonly property int labelFontSize: 12
    readonly property int labelGap: 6
    readonly property int labelIconSize: 18
    readonly property int labelMarginTop: 10
    readonly property real portraitStripScale: 0.8
    readonly property color ringColor: "#a3121f"
    readonly property int ringRadius: 13
    readonly property int ringWidth: 3
    readonly property color searchBackground: Qt.rgba(26/255, 23/255, 27/255, 0.85)
    readonly property color searchBorder: Qt.rgba(242/255, 235/255, 233/255, 0.08)
    readonly property int searchBorderWidth: 1
    readonly property real searchFontPoints: 9.375
    readonly property int searchGap: 8
    readonly property int searchGapBelowStrip: 14
    readonly property int searchHeight: 30
    readonly property color searchIconColor: "#8f8589"
    readonly property int searchIconSize: 14
    readonly property int searchPadding: 10
    readonly property color searchPlaceholderColor: "#5c5459"
    readonly property int searchRadius: 6
    readonly property color searchTextColor: "#f2ebe9"
    readonly property int searchWidth: 260
    readonly property color shade: Qt.rgba(6/255, 5/255, 6/255, 0.55)
    readonly property real shadowAlpha: 0.8
    readonly property int shadowBlur: 40
    readonly property color shadowColor: Qt.rgba(0/255, 0/255, 0/255, 0.8)
    readonly property int shadowOffsetY: 16
    readonly property int shadowOutline: 1
    readonly property real shadowOutlineAlpha: 0.6
    readonly property color shadowOutlineColor: Qt.rgba(0/255, 0/255, 0/255, 0.6)
    readonly property int shadowRadius: 66
    readonly property int shadowSamples: 133
    readonly property int shadowSpread: -10
    readonly property color stripActiveRingColor: "#d42a35"
    readonly property int stripActiveRingWidth: 2
    readonly property color stripAddBorderColor: Qt.rgba(242/255, 235/255, 233/255, 0.2)
    readonly property int stripAddBorderWidth: 1
    readonly property int stripAddDash: 3
    readonly property color stripAddIconColor: "#8f8589"
    readonly property int stripAddIconSize: 14
    readonly property int stripAddRadius: 6
    readonly property int stripAddSize: 38
    readonly property int stripGap: 8
    readonly property color stripInactiveRingColor: Qt.rgba(242/255, 235/255, 233/255, 0.12)
    readonly property int stripInactiveRingWidth: 1
    readonly property int stripThumbHeight: 38
    readonly property real stripThumbOpacity: 0.8
    readonly property int stripThumbRadius: 6
    readonly property int stripThumbWidth: 64
    readonly property int stripTop: 14
    readonly property real wallpaperOpacity: 0.8
}
