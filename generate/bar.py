import argparse
import json
import re
import sys
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from generate import symbolic
from generate.chart import load_surface
from generate.look import Setting, byte, channels, px

PANEL_SPACING = 4  # plasma-desktop containments/panel/main.qml:413-414
PANEL_INSET = 4  # plasma-desktop containments/panel/main.qml:386-387
EMPTY_TRAY_WIDTH = 4  # plasma-workspace applets/systemtray/qml/main.qml:26
ANIMATION_STEPS = (4, 2, 1.5, 1, 0.75, 0.5, 0)  # kwin src/kcms/animations/ui/main.qml:44-52
ANIMATION_DEFAULT = 1  # kwin src/kcms/animations/animationskdeglobalssettings.kcfg:9
DESKTOP_ROWS = 1  # the chart draws the desktops in one row
POINTS_PER_PIXEL = 72 / 96  # CSS px at 96 dpi to points
MICROPHONE_ITEM = "microphone"  # plasma-pa src/qml/microphoneindicator.cpp:103
DISK_LABEL = "Disk"  # the chart's row names a sample device; the card reads the aggregate disk sensor

LAUNCHERS = ("org.ichor.launcher", "org.kde.plasma.kickoff")
SPACER = "org.kde.plasma.panelspacer"
TRAY = "org.kde.plasma.systemtray"
PAGER = "org.ichor.pager"
CLOCK = "org.ichor.clock"
VITALS = "org.ichor.vitals"
WRAPPERS = {"network": "org.ichor.network", "audio": "org.ichor.volume", "power": "org.ichor.power",
            "notifications": "org.ichor.notifications"}
WITH_LEADING_GAP = (PAGER, CLOCK, VITALS, *WRAPPERS.values())

TRAY_ICONS = {
    "network": {
        **{f"wireless-{level}": f"network-wireless-{level}-symbolic" for level in (100, 80, 60, 40, 20, 0)},
        "wired": "network-wired-activated-symbolic",
        "wired-disconnected": "network-wired-disconnected-symbolic",
        "wireless-disconnected": "network-wireless-disconnected-symbolic",
        "offline": "network-offline-symbolic",
    },
    "audio": {state: f"audio-volume-{state}-symbolic" for state in ("high", "medium", "low", "muted")},
    "power": {
        "ac": "battery-ac-adapter-symbolic",
        **{f"{level:03d}{charging}": f"battery-{level:03d}{charging}-symbolic"
           for level in symbolic.BATTERY_LEVELS for charging in ("", "-charging")},
    },
    "notifications": {
        "idle": "notification-inactive-symbolic",
        "unread": "notification-active-symbolic",
        "dnd": "notifications-disabled-symbolic",
    },
}


def tray_icons():
    power = TRAY_ICONS["power"]

    def levels(suffix):
        return {str(level): power[f"{level:03d}{suffix}"] for level in symbolic.BATTERY_LEVELS}

    return {**TRAY_ICONS, "power": {"ac": power["ac"], "discharging": levels(""), "charging": levels("-charging")}}


@cache
def spec():
    return load_surface("bar")


@dataclass(frozen=True)
class Slot:
    plugin: str
    gap: int
    config: dict

    def general(self):
        return {**self.config, **({"leadingGap": self.gap} if self.plugin in WITH_LEADING_GAP else {})}


def edge_length():
    return spec()["bar.padding.horizontal"] - 2 * PANEL_INSET


def spacer(expanding=False):
    return Slot(SPACER, 0, {"expanding": True} if expanding else {"expanding": False, "length": edge_length()})


def wrapper_slots():
    right_gap = spec()["bar.right.gap"]
    words = [word.strip() for word in spec()["bar.tray.callout"].split(",")]
    gaps = [right_gap - 2 * PANEL_SPACING - EMPTY_TRAY_WIDTH] + [right_gap - PANEL_SPACING] * (len(words) - 1)
    return [Slot(WRAPPERS[word], gap, {}) for word, gap in zip(words, gaps)]


def slots(primary, launcher):
    if not primary:
        return [spacer(), Slot(PAGER, 0, {}), spacer(True), Slot(CLOCK, 0, {}), spacer(True), spacer()]
    return [spacer(), Slot(launcher, 0, {}), Slot(PAGER, spec()["bar.left.gap"] - PANEL_SPACING, {}), spacer(True),
            Slot(CLOCK, 0, {}), spacer(True), Slot(VITALS, 0, {}), Slot(TRAY, 0, {}), *wrapper_slots(), spacer()]


def panel_properties():
    return {"location": "top", "height": spec()["bar.height"], "hiding": "autohide", "floating": False,
            "floatingApplets": True, "opacity": "translucent", "lengthMode": "fill"}


def tray_config():
    return {"extraItems": [], "shownItems": [MICROPHONE_ITEM], "hiddenItems": [], "showAllItems": False}


def animation_factor():
    return ANIMATION_STEPS[ANIMATION_STEPS.index(ANIMATION_DEFAULT) + 1]


def settings():
    return [
        Setting("kwinrc", "Desktops", "Number", str(spec()["bar.pager.desktops"])),
        Setting("kwinrc", "Desktops", "Rows", str(DESKTOP_ROWS)),
        Setting("kdeglobals", "KDE", "AnimationDurationFactor", str(animation_factor())),
        Setting("kwinrc", "Plugins", "ichor-screensEnabled", "true"),
    ]


def qt_colour(css):
    values, alpha = channels(css)
    return "#" + ("" if alpha == 1 else f"{byte(alpha):02x}") + "".join(f"{value:02x}" for value in values)


def ring(css):
    width, colour = re.fullmatch(r"0 0 0 (\d+)px (#[0-9a-fA-F]{6})", css).groups()
    return int(width), colour


def points(pixels):
    return pixels * POINTS_PER_PIXEL


def vitals_constants():
    b = spec()
    thread_top, _, thread_bottom = px(b["bar.vitals.threads.margin"])
    net_top, _, net_bottom = px(b["bar.vitals.net.row.margin"])
    return {
        "iconName": b["bar.vitals.icon.name"],
        "iconSize": b["bar.vitals.icon.size"],
        "colourLow": b["bar.vitals.load.low.colour.bone"],
        "colourWarm": b["bar.vitals.load.mid.colour.copper"],
        "colourHot": b["bar.vitals.load.high.colour.art"],
        "warmFrom": b["bar.vitals.load.low.threshold"],
        "hotFrom": b["bar.vitals.load.high.threshold"],
        "threadWarmFrom": b["bar.vitals.threads.bar.threshold.warm"],
        "threadHotFrom": b["bar.vitals.threads.bar.threshold.hot"],
        "meterWarmFrom": b["bar.vitals.meter.threshold.warm"],
        "meterHotFrom": b["bar.vitals.meter.threshold.hot"],
        "cardWidth": b["bar.vitals.card.width"],
        "cardPadding": b["bar.vitals.card.padding"],
        "cardMargin": b["bar.vitals.card.offset.top"] - b["bar.height"],
        "hoverDelay": b["bar.vitals.hover.delay"],
        "leaveFade": b["bar.vitals.leave.fade"],
        "graphWindow": b["bar.vitals.cpu.graph.window"],
        "header": {
            "title": b["bar.vitals.card.header.title"],
            "size": points(b["bar.vitals.card.header.font.size"]),
            "weight": b["bar.vitals.card.header.font.weight"],
            "colour": b["bar.vitals.card.header.colour.ivory"],
            "gap": b["bar.vitals.card.header.margin-bottom"],
            "uptimePrefix": b["bar.vitals.card.header.right.prefix"],
            "uptimeHours": b["bar.vitals.card.header.right.hours"],
            "uptimeMinutes": b["bar.vitals.card.header.right.minutes"],
        },
        "label": {"size": points(b["bar.vitals.label.font-size"]), "colour": b["bar.vitals.label.colour.fog"]},
        "cpu": {
            "label": b["bar.vitals.cpu.label"],
            "gap": b["bar.vitals.cpu.row.gap"],
            "valueSize": points(b["bar.vitals.cpu.value.font.size"]),
            "valueWeight": b["bar.vitals.cpu.value.font.weight"],
            "valueColour": b["bar.vitals.cpu.value.colour.ivory"],
            "unitSize": points(b["bar.vitals.cpu.unit.font-size"]),
            "unitColour": b["bar.vitals.cpu.unit.colour.fog"],
            "graphWidth": b["bar.vitals.cpu.graph.width"],
            "graphHeight": b["bar.vitals.cpu.graph.height"],
            "graphStroke": b["bar.vitals.cpu.graph.stroke.colour"],
            "graphFill": qt_colour(b["bar.vitals.cpu.graph.fill"]),
            "graphStrokeWidth": b["bar.vitals.cpu.graph.stroke.width"],
        },
        "threads": {
            "gap": b["bar.vitals.threads.gap"],
            "height": b["bar.vitals.threads.height"],
            "marginTop": thread_top,
            "marginBottom": thread_bottom,
            "minHeight": b["bar.vitals.threads.bar.min-height"],
            "radius": b["bar.vitals.threads.bar.radius"],
            "colour": qt_colour(b["bar.vitals.threads.bar.colour.normal"]),
            "colourWarm": b["bar.vitals.threads.bar.colour.warm.copper"],
            "colourHot": b["bar.vitals.threads.bar.colour.hot.art"],
        },
        "rows": {
            "gap": b["bar.vitals.row.margin-bottom"],
            "itemGap": b["bar.vitals.row.gap"],
            "labelGap": b["bar.vitals.row.label.margin-bottom"],
            "iconSize": b["bar.vitals.row.icon.size"],
            "iconColour": b["bar.vitals.row.icon.colour.fog"],
            "labelSize": points(b["bar.vitals.row.label.font-size"]),
            "valueColour": b["bar.vitals.row.value.colour.bone"],
            "meterHeight": b["bar.vitals.meter.height"],
            "meterRadius": b["bar.vitals.meter.radius"],
            "meterTrack": b["bar.vitals.meter.track.colour.smoke"],
            "meterFill": b["bar.vitals.meter.fill.colour.bone"],
            "meterFillWarm": b["bar.vitals.meter.fill.colour.warm.copper"],
            "meterFillHot": b["bar.vitals.meter.fill.colour.hot.art"],
            "memory": {"icon": b["bar.vitals.row.memory.icon"], "label": b["bar.vitals.row.memory.label"]},
            "gpu": {"icon": b["bar.vitals.row.gpu.icon"], "label": b["bar.vitals.row.gpu.label"],
                    "separator": b["bar.vitals.row.gpu.label.separator"]},
            "temp": {"icon": b["bar.vitals.row.temp.icon"], "label": b["bar.vitals.row.temp.label"]},
            "disk": {"icon": b["bar.vitals.row.disk.icon"], "label": DISK_LABEL},
        },
        "net": {
            "gap": b["bar.vitals.net.row.gap"],
            "paddingY": px(b["bar.vitals.net.row.padding"])[0],
            "marginTop": net_top,
            "marginBottom": net_bottom,
            "size": points(b["bar.vitals.net.row.font-size"]),
            "borderWidth": b["bar.vitals.net.row.border.size"],
            "borderColour": qt_colour(b["bar.vitals.card.border.colour.gline"]),
            "iconGap": b["bar.vitals.net.icon.gap"],
            "downIcon": b["bar.vitals.net.down.icon"],
            "downIconSize": b["bar.vitals.net.down.icon.size"],
            "downColour": b["bar.vitals.net.down.colour.lichen"],
            "upIcon": b["bar.vitals.net.up.icon"],
            "upIconSize": b["bar.vitals.net.up.icon.size"],
            "upColour": b["bar.vitals.net.up.colour.plum"],
        },
        "processes": {
            "count": b["bar.vitals.proc.count"],
            "rowHeight": b["bar.vitals.proc.row.height"],
            "size": points(b["bar.vitals.proc.row.font-size"]),
            "cpuWidth": b["bar.vitals.proc.cpu.width"],
            "memoryWidth": b["bar.vitals.proc.mem.width"],
        },
        "footer": {
            "text": b["bar.vitals.footer.text"],
            "icon": b["bar.vitals.footer.icon"],
            "iconSize": b["bar.vitals.footer.icon.size"],
            "marginTop": b["bar.vitals.footer.margin-top"],
            "gap": b["bar.vitals.footer.gap"],
        },
    }


def vitals_glyphs():
    v = vitals_constants()
    names = [v["iconName"], *(v["rows"][row]["icon"] for row in ("memory", "gpu", "temp", "disk")),
             v["net"]["downIcon"], v["net"]["upIcon"], v["footer"]["icon"]]
    return tuple(dict.fromkeys(names))


def qml_constants():
    b = spec()
    inset_y, inset_x = px(b["bar.hot.inset"])
    ring_width, ring_colour = ring(b["bar.badge.ring"])
    constants = {
        "glyphSize": b["bar.tray.icon.size"],
        "markSize": b["bar.mark.size"],
        "leftGap": b["bar.left.gap"],
        "rightGap": b["bar.right.gap"],
        "boneColour": b["bar.text.colour.bone"],
        "trayIcons": tray_icons(),
        "pager": {
            "gap": b["bar.pager.gap"],
            "desktops": b["bar.pager.desktops"],
            "dotSize": b["bar.pager.dot.size"],
            "dotRadius": b["bar.pager.dot.radius"],
            "dotBorderWidth": b["bar.pager.dot.border.width"],
            "dotBorderColour": b["bar.pager.dot.border.colour.fog"],
            "occupiedColour": b["bar.pager.occupied.background.fog"],
            "occupiedOpacity": b["bar.pager.occupied.opacity"],
            "activeWidth": b["bar.pager.active.width"],
            "activeColour": b["bar.pager.active.colour.art"],
        },
        "clock": {
            "pointSize": b["bar.clock.font-size"] * POINTS_PER_PIXEL,
            "timeWeight": b["bar.clock.font-weight"],
            "timeColour": b["bar.clock.colour.bone"],
            "dateWeight": b["bar.clock.date.font-weight"],
            "dateColour": b["bar.clock.date.colour.fog"],
            "dateGap": b["bar.clock.date.margin-right"],
        },
        "hot": {
            "insetX": inset_x,
            "insetY": inset_y,
            "radius": b["bar.hot.radius"],
            "colour": qt_colour(b["bar.hot.background"]),
        },
        "badge": {
            "size": b["bar.badge.size"],
            "offset": b["bar.badge.offset"],
            "colour": b["bar.badge.colour.alarm"],
            "ringWidth": ring_width,
            "ringColour": ring_colour,
        },
        "separator": {
            "width": b["bar.separator.width"],
            "height": b["bar.separator.height"],
            "colour": qt_colour(b["bar.separator.colour"]),
        },
        "vitals": vitals_constants(),
    }
    return ".pragma library\n\n" + "".join(f"var {name} = {json.dumps(value)};\n" for name, value in constants.items())


def chart_boxes(width, primary, launcher_width):
    b = spec()
    size, gap, edge = b["bar.tray.icon.size"], b["bar.right.gap"], b["bar.padding.horizontal"]
    dots = b["bar.pager.desktops"]
    pager_width = b["bar.pager.active.width"] + (dots - 1) * (b["bar.pager.dot.size"] + b["bar.pager.gap"])
    pager_left = edge + (launcher_width + b["bar.left.gap"] if primary else 0)
    boxes = {"pager": (pager_left, pager_left + pager_width), "clock": (width / 2, width / 2)}
    if not primary:
        return boxes
    right = width - edge
    for key in reversed(("network", "audio", "power", "notifications")):
        boxes[b[f"bar.tray.icon.{key}"]] = (right - size, right)
        right -= size + gap
    boxes["separator"] = (right - b["bar.separator.width"], right)
    right -= b["bar.separator.width"] + gap
    boxes[b["bar.vitals.icon.name"]] = (right - size, right)
    return boxes


def desired(state, slices):
    launcher = next((plugin for plugin in LAUNCHERS if plugin in state["known"]), LAUNCHERS[-1])
    screens = []
    for screen in state["screens"]:
        primary = screen["index"] == 0
        image = slices.get(str(screen["index"]))
        screens.append({
            "index": screen["index"],
            "panel": panel_properties(),
            "slots": [{"plugin": slot.plugin, "config": slot.general()} for slot in slots(primary, launcher)],
            "tray": tray_config() if primary else {},
            "wallpaper": Path(image).as_uri() if image else None,
        })
    return {"screens": screens}


def main():
    parser = argparse.ArgumentParser()
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--settings", action="store_true")
    choice.add_argument("--qml-constants", action="store_true")
    choice.add_argument("--desktops", action="store_true")
    choice.add_argument("--desired", nargs=2, metavar=("STATE_JSON", "SLICES_JSON"))
    args = parser.parse_args()
    if args.settings:
        sys.stdout.write("".join(f"{s.file}\t{s.group}\t{s.key}\t{s.value}\n" for s in settings()))
    elif args.qml_constants:
        sys.stdout.write(qml_constants())
    elif args.desktops:
        sys.stdout.write(f"{spec()['bar.pager.desktops']} {DESKTOP_ROWS}\n")
    else:
        state, slices = (json.loads(Path(path).read_text()) for path in args.desired)
        json.dump(desired(state, slices), sys.stdout, indent=1)
        sys.stdout.write("\n")


if __name__ == "__main__":
    main()
