from generate import icons
from generate.chart import js_object, load_surface

SCHEME = ('<defs><style type="text/css" id="current-color-scheme">'
          f'.ColorScheme-Text{{color:{load_surface("icons")["icons.color.rest"]};}}</style></defs>')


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
    "ichor-bell": ("notifications", "notification-inactive"),
    "ichor-belloff": ("notifications-disabled",),
    "ichor-bt": ("network-bluetooth", "network-bluetooth-activated"),
    "ichor-wifi": ("network-wireless", *wireless(100)),
    "ichor-wifi2": wireless(80, 60),
    "ichor-wifi1": wireless(40, 20),
    "ichor-net": ("network-wired", "network-wired-activated"),
    "ichor-bolt": tuple(f"battery-{level:03d}-charging" for level in range(0, 101, 10)),
}


def themed(inner, colour=None):
    paint = f'fill="none" stroke="{colour}" color="{colour}"' if colour else 'class="ColorScheme-Text" fill="none" stroke="currentColor"'
    return icons.symbolic(f"{SCHEME}<g {paint}>{inner}</g>")


def glyphs():
    return {f"ichor-{name}": (inner, None) for name, inner in js_object("desktop.html", "I").items()}
