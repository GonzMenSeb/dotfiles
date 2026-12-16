import argparse
import hashlib
import json
import sys
from functools import cache
from pathlib import Path

from generate.chart import load_surface
from generate.look import Setting, css_shadow, palette
from generate.qmlmetrics import singleton

MAX_WIDTH_SHARE = 0.9
PACKAGE_STRUCTURE = "KWin/WindowSwitcher"

DIRECT = {
    "glassPadding": "switcher.glass.padding",
    "glassGap": "switcher.glass.gap",
    "glassBorder": "switcher.glass.border_width",
    "glassRadius": "switcher.glass.radius",
    "cardWidth": "switcher.card.width",
    "cardPadding": "switcher.card.padding",
    "cardRadius": "switcher.card.radius",
    "selectedBackground": "switcher.card.selected.background",
    "selectedRingWidth": "switcher.card.selected.ring_width",
    "selectedRingColor": "switcher.card.selected.ring_color",
    "thumbHeight": "switcher.thumb.height",
    "thumbRadius": "switcher.thumb.radius",
    "thumbBackground": "switcher.thumb.background",
    "labelMarginTop": "switcher.label.margin_top",
    "labelGap": "switcher.label.gap",
    "labelFontSize": "switcher.label.font_size",
    "labelIconSize": "switcher.label.icon.size",
    "labelColorSelected": "switcher.label.color.selected",
    "labelColorRest": "switcher.label.color.rest",
}
COMPUTED = (
    "switcher.thumb.outline",
    "switcher.wallpaper.dim",
)
SPEC_KEYS = (*DIRECT.values(), *COMPUTED)

MAIN_QML = """import QtQuick
import org.kde.kwin as KWin

KWin.TabBoxSwitcher {
}
"""
QMLDIR = "singleton Metrics 1.0 Metrics.qml\n"


@cache
def spec():
    return load_surface("switcher")


def metrics():
    s = spec()
    outline = css_shadow(s["switcher.thumb.outline"])
    return {
        **{name: s[key] for name, key in DIRECT.items()},
        "thumbOutline": outline["spread"],
        "thumbOutlineAlpha": outline["alpha"],
        "backdropColor": palette()["abyss"],
        "backdropAlpha": round(1 - s["switcher.wallpaper.dim"], 4),
        "maxWidthShare": MAX_WIDTH_SHARE,
    }


def tree(package_id):
    metadata = {
        "KPackageStructure": PACKAGE_STRUCTURE,
        "KPlugin": {"Id": package_id, "Name": "Ichor", "Description": "The Ichor window switcher", "License": "GPL"},
        "X-Plasma-API": "declarativeappletscript",
    }
    return {
        "metadata.json": json.dumps(metadata, indent=2, sort_keys=True) + "\n",
        "contents/ui/main.qml": MAIN_QML,
        "contents/ui/Metrics.qml": singleton("Metrics", metrics()),
        "contents/ui/qmldir": QMLDIR,
    }


def package_id():
    digest = hashlib.sha256()
    for path, text in sorted(tree("").items()):
        digest.update(json.dumps([path, text]).encode())
    return "ichor-" + digest.hexdigest()[:8]


def build(target: Path) -> None:
    for path, text in tree(package_id()).items():
        file = Path(target) / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)


def settings():
    return [
        Setting("kwinrc", "TabBox", "LayoutName", package_id()),
        Setting("kwinrc", "TabBox", "DesktopMode", "1"),
        Setting("kwinrc", "TabBox", "MultiScreenMode", "0"),
        Setting("kwinrc", "TabBox", "ShowScreenMode", "0"),
        Setting("kwinrc", "TabBox", "HighlightWindows", "false"),
    ]


def main():
    parser = argparse.ArgumentParser()
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--build", type=Path, metavar="DIR")
    choice.add_argument("--settings", action="store_true")
    choice.add_argument("--id", action="store_true")
    args = parser.parse_args()
    if args.build:
        build(args.build)
    elif args.settings:
        sys.stdout.write("".join(f"{s.file}\t{s.group}\t{s.key}\t{s.value}\n" for s in settings()))
    else:
        print(package_id())


if __name__ == "__main__":
    main()
