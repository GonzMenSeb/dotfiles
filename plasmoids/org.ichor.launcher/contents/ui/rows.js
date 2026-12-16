function stripped(id) {
    return String(id).replace(/^applications:/, "").split("/").pop();
}

function kind(favoriteId, url) {
    const text = String(url);
    if (favoriteId) {
        return "app";
    }
    if (text.indexOf("file:") === 0) {
        return "file";
    }
    return text.indexOf("applications:") === 0 ? "setting" : "other";
}

function appGlyph(chart, favoriteId, decoration) {
    if (typeof decoration === "string" && chart.glyphByIcon[decoration]) {
        return chart.glyphByIcon[decoration];
    }
    return chart.glyphByDesktopId[stripped(favoriteId)] || "";
}

function fileGlyph(iconName) {
    const name = String(iconName);
    if (name.indexOf("image") === 0) {
        return "image";
    }
    return name.indexOf("inode-directory") === 0 || name.indexOf("folder") === 0 ? "folder" : "doc";
}

function localPath(url) {
    return decodeURIComponent(String(url).replace(/^file:\/\//, ""));
}

function tilde(path, home) {
    const inside = home && path.indexOf(home) === 0 && (path.length === home.length || path.charAt(home.length) === "/");
    return inside ? "~" + path.substring(home.length) : path;
}

function split(url) {
    const text = String(url);
    const cut = text.lastIndexOf("/");
    return {
        directoryUrl: text.substring(0, cut),
        directory: localPath(text.substring(0, cut)),
        name: decodeURIComponent(text.substring(cut + 1)),
    };
}

function exactFilter(name) {
    return name.replace(/[*?[]/g, character => "[" + character + "]");
}
