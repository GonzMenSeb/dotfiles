import QtQuick
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid

PlasmoidItem {
    id: root

    Plasmoid.constraintHints: Plasmoid.CanFillArea
    Plasmoid.status: PlasmaCore.Types.ActiveStatus
    toolTipMainText: ""
    toolTipSubText: ""

    preferredRepresentation: compactRepresentation
    hideOnWindowDeactivate: true
    compactRepresentation: MarkButton {
        open: root.expanded
        onToggle: expand => root.expanded = expand
    }
    fullRepresentation: LauncherPanel {
        applet: root
    }

    Component.onCompleted: Plasmoid.activationTogglesExpanded = true
}
