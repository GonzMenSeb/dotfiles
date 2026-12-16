const KINDS = ["app", "file", "setting"];

function groupOf(groups, matchId) {
    const id = String(matchId);
    for (let index = 0; index < groups.length; ++index) {
        if (new RegExp(groups[index][1]).test(id)) {
            return index;
        }
    }
    return groups.length;
}

function kindOf(group) {
    return KINDS[group] || "other";
}

function fileGlyph(iconName) {
    const name = String(iconName);
    if (name.indexOf("image") === 0) {
        return "image";
    }
    return name.indexOf("inode-directory") === 0 || name.indexOf("folder") === 0 ? "folder" : "doc";
}

function iconGlyph(chart, decoration) {
    return typeof decoration === "string" ? chart.glyphByIcon[decoration] || "" : "";
}

function empty(groups) {
    return new Array(groups.length + 1).fill(0);
}

function total(counts) {
    return counts.reduce((sum, count) => sum + count, 0);
}

function offsets(counts) {
    let sum = 0;
    return counts.map(count => {
        const start = sum;
        sum += count;
        return start;
    });
}

function locate(counts, flat) {
    let rest = flat;
    for (let group = 0; group < counts.length; ++group) {
        if (rest >= 0 && rest < counts[group]) {
            return {group: group, row: rest};
        }
        rest -= counts[group];
    }
    return null;
}

function groupStart(counts, flat, direction) {
    const place = locate(counts, flat);
    if (!place) {
        return -1;
    }
    const starts = offsets(counts);
    if (direction < 0 && place.row > 0) {
        return starts[place.group];
    }
    for (let group = place.group + direction; group >= 0 && group < counts.length; group += direction) {
        if (counts[group] > 0) {
            return starts[group];
        }
    }
    return -1;
}
