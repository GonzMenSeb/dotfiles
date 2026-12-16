import re

from generate import icons
from generate.chart import js_object, load_surface

CHART = js_object("desktop.html", "I")
COLOURS = load_surface("icons")
OFF = COLOURS["icons.color.off"]
SCHEME = ('<defs><style type="text/css" id="current-color-scheme">'
          f'.ColorScheme-Text{{color:{COLOURS["icons.color.rest"]};}}</style></defs>')
BATTERY_LEVELS = range(0, 101, 10)


def chart_parts(pattern, glyph, count):
    found = re.findall(pattern, CHART[glyph])
    if len(found) != count:
        raise ValueError(f"chart glyph {glyph}: expected {count} of {pattern}, found {found}")
    return found


def subpaths(d):
    found = re.findall(r"M[^M]*", d)
    if "".join(found) != d:
        raise ValueError(f"path {d} does not split into M subpaths")
    return found


def attributes(element):
    return dict(re.findall(r'(\S+)="([^"]*)"', element))


PLAIN_PATH = r'<path d="([^"]+)"/>'
VOL_ARCS = chart_parts(PLAIN_PATH, "vol", 2)[1]
WIFI_ARCS = chart_parts(PLAIN_PATH, "wifi", 1)[0]
DIM = chart_parts(r'opacity="([^"]+)"', "wifi1", 1)[0]
SLASH = chart_parts(r'(M4 4[^M"]*)', "belloff", 1)[0]
BATT_BODY, BATT_FILL = chart_parts(r"<rect [^>]*/>", "batt", 2)


def wireless(*levels):
    return tuple(name for level in levels for name in
                 (f"network-wireless-{level}", f"network-wireless-{level}-locked", f"network-wireless-connected-{level:02d}"))


NAMES = {
    "ichor-mark": ("start-here-kde", "start-here"),
    "ichor-power": ("system-shutdown",),
    "ichor-restart": ("system-reboot",),
    "ichor-moon": ("system-suspend",),
    "ichor-lock": ("system-lock-screen",),
    "ichor-logout": ("system-log-out",),
    "ichor-vol": ("audio-volume-high", "audio-volume-high-warning", "audio-volume-high-danger"),
    "ichor-mute": ("audio-volume-muted",),
    "ichor-mic": ("audio-input-microphone", "microphone-sensitivity-high", "microphone-sensitivity-medium",
                  "microphone-sensitivity-low"),
    "ichor-sun": ("video-display-brightness",),
    "ichor-kbd": ("keyboard-layout", "input-keyboard-brightness"),
    "ichor-bell": ("notifications", "notification-inactive", "notification-active"),
    "ichor-belloff": ("notifications-disabled",),
    "ichor-bt": ("network-bluetooth", "network-bluetooth-activated"),
    "ichor-wifi": ("network-wireless", *wireless(100)),
    "ichor-wifi2": wireless(80, 60),
    "ichor-wifi1": wireless(40, 20),
    "ichor-net": ("network-wired", "network-wired-activated"),
    "ichor-bolt": ("battery-ac-adapter", *(f"battery-{level:03d}-charging" for level in BATTERY_LEVELS)),
    "ichor-vol-medium": ("audio-volume-medium",),
    "ichor-vol-low": ("audio-volume-low",),
    "ichor-mic-off": ("microphone-sensitivity-muted", "audio-input-microphone-muted"),
    "ichor-bt-off": ("network-bluetooth-inactive",),
    "ichor-wifi0": wireless(0),
    "ichor-wifi-off": ("network-wireless-disconnected", "network-wireless-off", "network-offline", "network-disconnect"),
    "ichor-net-off": ("network-wired-disconnected",),
    **{f"ichor-batt-{level:03d}": (f"battery-{level:03d}", "battery-full") if level == 100 else (f"battery-{level:03d}",)
       for level in BATTERY_LEVELS},
    "ichor-batt-off": ("battery-missing",),
}


def themed(inner, colour=None, stroke=None):
    paint = f'fill="none" stroke="{colour}" color="{colour}"' if colour else 'class="ColorScheme-Text" fill="none" stroke="currentColor"'
    width = f' stroke-width="{icons.number(stroke)}"' if stroke is not None else ""
    return icons.symbolic(f"{SCHEME}<g {paint}{width}>{inner}</g>")


def levelled(glyph, arcs, reached):
    drawn = "".join(f'<path d="{d}"/>' if index < reached else f'<path d="{d}" opacity="{DIM}"/>'
                    for index, d in enumerate(subpaths(arcs)))
    return CHART[glyph].replace(f'<path d="{arcs}"/>', drawn)


def crossed(inner):
    return inner + f'<path d="{SLASH}"/>'


def battery(level):
    body, fill = attributes(BATT_BODY), attributes(BATT_FILL)
    width = (float(body["width"]) - 2 * (float(fill["x"]) - float(body["x"]))) * level / 100
    level_fill = BATT_FILL.replace(f'width="{fill["width"]}"', f'width="{icons.number(width)}"') if level else ""
    return CHART["batt"].replace(BATT_FILL, level_fill)


def derived():
    return {
        "ichor-vol-low": (levelled("vol", VOL_ARCS, 0), None),
        "ichor-vol-medium": (levelled("vol", VOL_ARCS, 1), None),
        "ichor-wifi0": (levelled("wifi", WIFI_ARCS, 0), None),
        "ichor-wifi-off": (crossed(CHART["wifi"]), OFF),
        "ichor-net-off": (crossed(CHART["net"]), OFF),
        "ichor-mic-off": (crossed(CHART["mic"]), OFF),
        "ichor-bt-off": (crossed(CHART["bt"]), OFF),
        **{f"ichor-batt-{level:03d}": (battery(level), None) for level in BATTERY_LEVELS},
        "ichor-batt-off": (crossed(battery(0)), OFF),
    }


def glyphs():
    return {f"ichor-{name}": (inner, None) for name, inner in CHART.items()} | derived()
