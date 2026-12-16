import argparse
import re
import sys
from functools import cache

from generate.chart import load_surface
from generate.look import Setting, css_shadow, px
from generate.qmlmetrics import singleton

EFFECT = "ichor_overview"
STOCK_EFFECT = "overview"
QT_DEVIATION_PER_RADIUS = 3.3333
POINTS_PER_CSS_PX = 0.75
CSS_DASH_IN_BORDER_WIDTHS = 3
ELECTRIC_BORDERS = {"top": 0, "top-right": 1, "right": 2, "bottom-right": 3, "bottom": 4, "bottom-left": 5, "left": 6, "top-left": 7}

DIRECT = {
    "floor": "geometry.wallpaper.backing_fill",
    "shade": "overview.shade.color",
    "cardBackground": "overview.window.background",
    "ringWidth": "overview.window.hover.ring_width",
    "ringColor": "overview.window.hover.ring_color",
    "stripThumbWidth": "overview.strip.thumb.width",
    "stripThumbHeight": "overview.strip.thumb.height",
    "stripThumbRadius": "overview.strip.thumb.radius",
    "stripThumbOpacity": "overview.strip.thumb.wallpaper_dim",
    "stripAddRadius": "overview.strip.add.radius",
    "stripAddIconSize": "overview.strip.add.icon.size",
    "stripAddIconColor": "overview.strip.add.icon.color",
    "stripGap": "overview.strip.gap",
    "stripActiveRingWidth": "overview.strip.active.ring_width",
    "stripActiveRingColor": "overview.strip.active.ring_color",
    "stripInactiveRingWidth": "overview.strip.inactive.ring_width",
    "stripInactiveRingColor": "overview.strip.inactive.ring_color",
    "stripTop": "overview.screen.main.strip.y",
    "portraitStripScale": "overview.screen.right.strip.scale",
    "searchWidth": "overview.search.width",
    "searchHeight": "overview.search.height",
    "searchRadius": "overview.search.radius",
    "searchBackground": "overview.search.background",
    "searchBorder": "overview.search.border_color",
    "searchBorderWidth": "overview.search.border_width",
    "searchIconSize": "overview.search.icon.size",
    "searchGap": "overview.search.gap",
    "searchPlaceholderColor": "overview.search.placeholder.color",
    "searchTextColor": "overview.token.ivory",
    "searchIconColor": "overview.token.fog",
    "labelIconSize": "overview.window.label.icon.size",
    "labelFontSize": "overview.window.label.font_size",
    "labelMarginTop": "overview.window.label.margin_top",
    "labelGap": "overview.window.label.gap",
    "labelColorHover": "overview.window.label.color.hover",
    "labelColorRest": "overview.window.label.color.rest",
}
COMPUTED = (
    "windows.frame.corner_radius",
    "overview.wallpaper.opacity.left",
    "overview.wallpaper.opacity.main",
    "overview.wallpaper.opacity.right",
    "overview.strip.add.width",
    "overview.strip.add.height",
    "overview.strip.add.border",
    "overview.search.font_size",
    "overview.search.padding",
    "overview.search.y",
    "overview.screen.left.strip.y",
    "overview.main.window1.y",
    "overview.left.window1.y",
    "overview.window.shadow",
    "overview.hot_corner",
)
SPEC_KEYS = (*DIRECT.values(), *COMPUTED)


@cache
def spec():
    return {**load_surface("overview"), **load_surface("windows"), **load_surface("geometry")}


def only(s, *keys):
    values = {s[key] for key in keys}
    if len(values) != 1:
        raise ValueError(f"{keys} disagree: {sorted(values, key=str)}")
    return values.pop()


def shadow_layers(text):
    return re.split(r",(?![^()]*\))", text)


def shadow_colour(layer):
    return re.search(r"rgba?\([^)]*\)|#[0-9a-fA-F]{6}", layer).group()


def blur_radius(css_blur):
    return round(css_blur / 2 * QT_DEVIATION_PER_RADIUS) - 1


def dashed_border(text):
    width, style, colour = re.fullmatch(r"(\d+)px (\w+) (.+)", text).groups()
    if style != "dashed":
        raise ValueError(f"expected a dashed border, got {text!r}")
    return int(width), colour


def metrics():
    s = spec()
    add_width, add_colour = dashed_border(s["overview.strip.add.border"])
    outline_layer, drop_layer = shadow_layers(s["overview.window.shadow"])
    outline, drop = css_shadow(outline_layer), css_shadow(drop_layer)
    thumb = s["overview.strip.thumb.height"]
    search_y, search_height = s["overview.search.y"], s["overview.search.height"]
    return {
        **{name: s[key] for name, key in DIRECT.items()},
        "wallpaperOpacity": only(s, *(f"overview.wallpaper.opacity.{screen}" for screen in ("left", "main", "right"))),
        "cardRadius": s["windows.frame.corner_radius"],
        "ringRadius": s["windows.frame.corner_radius"] + s["overview.window.hover.ring_width"],
        "stripAddSize": only(s, "overview.strip.add.width", "overview.strip.add.height"),
        "stripAddBorderWidth": add_width,
        "stripAddBorderColor": add_colour,
        "stripAddDash": CSS_DASH_IN_BORDER_WIDTHS,
        "searchFontPoints": s["overview.search.font_size"] * POINTS_PER_CSS_PX,
        "searchPadding": px(s["overview.search.padding"])[1],
        "searchGapBelowStrip": search_y - (s["overview.screen.main.strip.y"] + thumb),
        "heapGapBelowSearch": s["overview.main.window1.y"] - (search_y + search_height),
        "heapGapBelowStrip": s["overview.left.window1.y"] - (s["overview.screen.left.strip.y"] + thumb),
        "shadowOutline": outline["spread"],
        "shadowOutlineAlpha": outline["alpha"],
        "shadowOutlineColor": shadow_colour(outline_layer),
        "shadowColor": shadow_colour(drop_layer),
        "shadowOffsetY": drop["y"],
        "shadowBlur": drop["blur"],
        "shadowRadius": blur_radius(drop["blur"]),
        "shadowSamples": 2 * blur_radius(drop["blur"]) + 1,
        "shadowSpread": drop["spread"],
        "shadowAlpha": drop["alpha"],
    }


def metrics_qml():
    return singleton("IchorMetrics", metrics())


def settings():
    group = f"Effect-{EFFECT}"
    return [
        Setting("kwinrc", "Plugins", f"{STOCK_EFFECT}Enabled", "false"),
        Setting("kwinrc", "Plugins", f"{EFFECT}Enabled", "true"),
        Setting("kwinrc", group, "BorderActivate", str(ELECTRIC_BORDERS[spec()["overview.hot_corner"]])),
        Setting("kwinrc", group, "FilterWindows", "true"),
        Setting("kwinrc", group, "IgnoreMinimized", "false"),
        Setting("kwinrc", group, "OrganizedGrid", "true"),
    ]


def main():
    parser = argparse.ArgumentParser()
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--metrics", action="store_true")
    choice.add_argument("--settings", action="store_true")
    args = parser.parse_args()
    if args.metrics:
        sys.stdout.write(metrics_qml())
    else:
        sys.stdout.write("".join(f"{s.file}\t{s.group}\t{s.key}\t{s.value}\n" for s in settings()))


if __name__ == "__main__":
    main()
