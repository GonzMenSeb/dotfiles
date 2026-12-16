pragma Singleton
import QtQuick

QtObject {
    readonly property int actionRowHeight: 40
    readonly property int actionTile: 26
    readonly property string appHint: "Enter"
    readonly property int appRowHeight: 48
    readonly property color appSubtitleColor: "#d9cfcf"
    readonly property int appTile: 30
    readonly property color caretColor: "#d42a35"
    readonly property int caretHeight: 18
    readonly property real caretWidth: 1.5
    readonly property color dividerColor: Qt.rgba(242/255, 235/255, 233/255, 0.08)
    readonly property int dividerHeight: 1
    readonly property var dividerMargins: [6, 0, 8]
    readonly property int fileIconSize: 16
    readonly property int fileRowHeight: 36
    readonly property color footerColor: "#5c5459"
    readonly property int footerFontSize: 11
    readonly property int footerGap: 16
    readonly property var footerPadding: [10, 10, 4]
    readonly property real footerPointSize: 8.25
    readonly property var glyphByIcon: ({"com.mitchellh.ghostty": "term", "org.kde.dolphin": "folder", "system-file-manager": "folder", "firefox": "globe", "org.mozilla.firefox": "globe", "vscode": "code", "com.visualstudio.code": "code", "visual-studio-code": "code", "com.slack.Slack": "hash", "slack": "hash", "com.discordapp.Discord": "chat", "discord": "chat", "com.spotify.Client": "waves", "spotify-client": "waves", "spotify": "waves", "steam": "pad", "com.valvesoftware.Steam": "pad", "md.obsidian.Obsidian": "gem", "obsidian": "gem", "kate": "pen", "org.kde.kate": "pen", "utilities-system-monitor": "pulse", "ksysguard": "pulse", "ksysguardd": "pulse", "preferences-system": "sliders", "systemsettings": "sliders", "spectacle": "crop", "accessories-screenshot-tool": "crop", "gwenview": "image", "org.kde.gwenview": "image", "okular": "doc", "org.kde.okular": "doc", "graphics-viewer-document": "doc"})
    readonly property var groupFirstMargins: [4, 10, 4]
    readonly property var groupNextMargins: [10, 10, 4]
    readonly property var groups: [["Applications", "^exec://"], ["Files", "^file://"], ["Settings", "^krunner_systemsettings_"]]
    readonly property var hints: ["↑↓ move", "Enter open", "Tab next group", "KRunner"]
    readonly property color inputColor: "#f2ebe9"
    readonly property int inputFontSize: 16
    readonly property int inputGap: 8
    readonly property int inputHeight: 44
    readonly property int inputIconSize: 18
    readonly property int inputPadding: 10
    readonly property int inputPointSize: 12
    readonly property color itemColor: "#d9cfcf"
    readonly property real itemFontSize: 12.5
    readonly property int itemGap: 10
    readonly property color itemHover: Qt.rgba(163/255, 18/255, 31/255, 0.32)
    readonly property color itemHoverColor: "#f2ebe9"
    readonly property int itemPadding: 10
    readonly property real itemPointSize: 9.375
    readonly property int itemRadius: 6
    readonly property color kbdColor: "#5c5459"
    readonly property int kbdFontSize: 11
    readonly property color kbdHoverColor: "#8f8589"
    readonly property real kbdPointSize: 8.25
    readonly property int padding: 10
    readonly property int resultLimit: 15
    readonly property color sectionColor: "#8f8589"
    readonly property real sectionFontSize: 11.5
    readonly property real sectionPointSize: 8.625
    readonly property int sectionWeight: 500
    readonly property int settingRowHeight: 36
    readonly property string settingTrailing: "System Settings"
    readonly property color subtitleColor: "#8f8589"
    readonly property real subtitleFontSize: 11.5
    readonly property real subtitlePointSize: 8.625
    readonly property int tileMargin: 16
    readonly property int tileOriginX: 8
    readonly property int tileOriginY: 6
}
