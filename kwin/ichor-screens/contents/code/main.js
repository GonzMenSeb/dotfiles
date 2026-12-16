function restartScreensUnit() {
    callDBus("org.freedesktop.systemd1", "/org/freedesktop/systemd1", "org.freedesktop.systemd1.Manager",
             "RestartUnit", "ichor-screens.service", "replace");
}

let watched = [];

function watchGeometries() {
    const current = Array.from(workspace.screens);
    for (const screen of current) {
        if (!watched.includes(screen)) {
            screen.geometryChanged.connect(restartScreensUnit);
        }
    }
    watched = current;
}

workspace.screensChanged.connect(() => {
    watchGeometries();
    restartScreensUnit();
});
workspace.screenOrderChanged.connect(restartScreensUnit);
watchGeometries();
