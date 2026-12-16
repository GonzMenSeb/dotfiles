.pragma library

var none = "\u2014";

const SCALE = 1024;
const UNITS = ["B", "KB", "MB", "GB", "TB"];

function tidy(value) {
    return value.toFixed(1).replace(/\.0$/, "");
}

function unitFor(bytes) {
    let unit = 0;
    for (let size = bytes; size >= SCALE && unit < UNITS.length - 1; size /= SCALE) {
        ++unit;
    }
    return unit;
}

function bytes(value) {
    const unit = unitFor(value);
    return tidy(value / Math.pow(SCALE, unit)) + " " + UNITS[unit];
}

function fraction(used, total) {
    const unit = unitFor(total);
    const divisor = Math.pow(SCALE, unit);
    return tidy(used / divisor) + " / " + tidy(total / divisor) + " " + UNITS[unit];
}

function rate(value) {
    return bytes(value) + "/s";
}

function uptime(seconds, prefix, hoursUnit, minutesUnit) {
    const minutes = Math.floor(seconds / 60);
    return prefix + " " + Math.floor(minutes / 60) + " " + hoursUnit + " " + (minutes % 60) + " " + minutesUnit;
}

function shade(value, warmFrom, hotFrom, low, warm, hot) {
    return value > hotFrom ? hot : value > warmFrom ? warm : low;
}
