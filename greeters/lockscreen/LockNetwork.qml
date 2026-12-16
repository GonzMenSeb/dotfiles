import QtQuick
import org.kde.plasma.networkmanagement as PlasmaNM
import "."

Glyph {
    readonly property string glyphName: {
        const icon = connection.connectionIcon
        for (const prefix in Metrics.networkGlyphs) {
            if (icon.startsWith(prefix))
                return Metrics.networkGlyphs[prefix]
        }
        return Metrics.networkOffline
    }

    source: "glyphs/" + glyphName + ".svg"
    size: Metrics.cornerIconSize

    PlasmaNM.NetworkStatus {
        id: status
    }

    PlasmaNM.ConnectionIcon {
        id: connection

        connectivity: status.connectivity
    }
}
