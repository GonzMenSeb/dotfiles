import argparse
import json
import re
import sys
from dataclasses import dataclass

from generate.chart import CHART, load_surface

KLASSY = "klassy/klassyrc"
KLASSY_SMALL_BUTTON = 16
KLASSY_BUTTONS = ("Minimize", "Maximize", "Close")
FONT_WEIGHTS = {"Medium": 500}


@dataclass(frozen=True)
class Setting:
    file: str
    group: str
    key: str
    value: str


def palette():
    return json.loads((CHART.parent / "spec" / "tokens.json").read_text())["palette"]


def channels(colour):
    if colour.startswith("#"):
        return [int(colour[i:i + 2], 16) for i in (1, 3, 5)], 1.0
    numbers = [float(n) for n in re.findall(r"[\d.]+", colour)]
    return [int(n) for n in numbers[:3]], numbers[3] if len(numbers) > 3 else 1.0


def rgb(colour):
    return ",".join(map(str, channels(colour)[0]))


def byte(alpha):
    return int(alpha * 255 + 0.5)


def rgba(colour):
    values, alpha = channels(colour)
    return ",".join(map(str, [*values, byte(alpha)]))


def css_shadow(text):
    _, y, blur, spread = ([int(n) for n in re.findall(r"-?\d+(?=px|\s)", text.split("rgba")[0])] + [0, 0])[:4]
    return {"y": y, "blur": blur, "spread": spread, "alpha": channels("rgba" + text.split("rgba")[1])[1]}


def px(text):
    return [int(n) for n in re.findall(r"-?\d+", text)]


def qfont(text):
    name, size = re.fullmatch(r"(.+) (\d+) pt", text).groups()
    style = next((word for word in FONT_WEIGHTS if name.endswith(" " + word)), "")
    family = name.removesuffix(" " + style) if style else name
    return f"{family},{size},-1,5,{FONT_WEIGHTS.get(style, 400)},0,0,0,0,0,0,0,0,0,0,1,{style},0,0"


def button_colours(windows, close, active):
    ring = windows["windows.buttons.rest.ring_color" if active else "windows.buttons.inactive.ring_color"]
    hover = windows["windows.buttons.hover.close.background" if close else "windows.buttons.hover.background"]
    pressed = windows["windows.buttons.pressed.background"]
    glyph = channels(windows["windows.buttons.hover.glyph_color"])[0]
    return json.dumps({
        "IconNormal": [0, *glyph],
        "IconHover": glyph,
        "IconPress": channels(windows["windows.buttons.pressed.glyph_color"])[0],
        "BackgroundNormal": [0, *channels(hover)[0]],
        "BackgroundHover": channels(hover)[0],
        "BackgroundPress": channels(pressed)[0],
        "OutlineNormal": channels(ring)[0],
        "OutlineHover": channels(hover)[0],
        "OutlinePress": channels(pressed)[0],
    }, separators=(",", ":"))


def klassy(windows):
    padding = px(windows["windows.titlebar.padding"])[1]
    slack = KLASSY_SMALL_BUTTON - windows["windows.buttons.diameter"]
    margin = (windows["windows.titlebar.height"] - KLASSY_SMALL_BUTTON) // 2
    rows = {
        ("Global", "MigratedPre674"): "true",
        ("Windeco", "ButtonShape"): "SmallCircle",
        ("Windeco", "IconSize"): "Small",
        ("Windeco", "ButtonOutlineWidth"): str(windows["windows.buttons.ring_width"]),
        ("Windeco", "WindowCornerRadius"): str(windows["windows.frame.corner_radius"]),
        ("Windeco", "BoldTitle"): "false",
        ("Windeco", "DrawTitleBarSeparator"): "false",
        ("Windeco", "AnimationsEnabled"): "false",
        ("TitleBarSpacing", "TitleBarHeightFromButtons"): "true",
        ("TitleBarSpacing", "LockTitleBarTopBottomMargins"): "true",
        ("TitleBarSpacing", "TitleBarTopMargin"): str(margin),
        ("TitleBarSpacing", "TitleBarBottomMargin"): str(margin),
        ("TitleBarSpacing", "LockTitleBarLeftRightMargins"): "true",
        ("TitleBarSpacing", "TitleBarLeftMargin"): str(padding - slack // 2),
        ("TitleBarSpacing", "TitleBarRightMargin"): str(padding - slack // 2),
        ("TitleBarSpacing", "PercentMaximizedTopBottomMargins"): "100",
        ("ButtonSizing", "ScaleBackgroundPercent"): "100",
        ("ButtonSizing", "LockButtonSpacingLeftRight"): "true",
        ("ButtonSizing", "ButtonSpacingLeft"): str(windows["windows.buttons.gap"] - slack),
        ("ButtonSizing", "ButtonSpacingRight"): str(windows["windows.buttons.gap"] - slack),
        ("WindowOutlineStyle", "WindowOutlineThickness"): str(px(windows["windows.frame.outline"])[0]),
        ("WindowOutlineStyle", "ColorizeWindowOutlineWithButton"): "false",
        ("ShadowStyle", "ShadowCss"): "true",
    }
    outlines = {"Active": windows["windows.frame.outline"], "Inactive": windows["windows.frame.shadow.inactive.outline"]}
    for state, active in (("Active", True), ("Inactive", False)):
        shadow = css_shadow(windows[f"windows.frame.shadow.{state.lower()}"])
        values, alpha = channels("rgba" + outlines[state].split("rgba")[1])
        rows |= {
            ("ShadowStyle", f"ShadowSize{state}"): "Large",
            ("ShadowStyle", f"ShadowCssOffsetY{state}"): str(shadow["y"]),
            ("ShadowStyle", f"ShadowCssBlur{state}"): str(shadow["blur"]),
            ("ShadowStyle", f"ShadowCssSpread{state}"): str(shadow["spread"]),
            ("ShadowStyle", f"ShadowStrength{state}"): str(byte(shadow["alpha"])),
            ("ShadowStyle", f"ShadowColor{state}"): "0,0,0",
            ("WindowOutlineStyle", f"WindowOutlineStyle{state}"): "CustomColor",
            ("WindowOutlineStyle", f"WindowOutlineCustomColor{state}"): ",".join(map(str, values)),
            ("WindowOutlineStyle", f"WindowOutlineCustomColorOpacity{state}"): str(round(alpha * 100)),
            ("ButtonColors", f"ButtonIconOpacity{state}"): "100",
            ("ButtonColors", f"ButtonBackgroundOpacity{state}"): "100",
            ("ButtonColors", f"AdjustBackgroundColorOnPoorContrast{state}"): "false",
            ("ButtonColors", f"OnPoorIconContrast{state}"): "Nothing",
        }
        for kind in ("", "Close"):
            rows |= {
                ("ButtonBehaviour", f"Show{kind}IconNormally{state}"): "false",
                ("ButtonBehaviour", f"Show{kind}BackgroundNormally{state}"): "false",
                ("ButtonBehaviour", f"Show{kind}OutlineNormally{state}"): "true",
                ("ButtonBehaviour", f"VaryColor{kind}Outline{state}"): "No",
                ("ButtonBehaviour", f"VaryColor{kind}Background{state}"): "No",
            }
            for event in ("OnHover", "OnPress"):
                for part in ("Icon", "Background", "Outline"):
                    rows[("ButtonBehaviour", f"Show{kind}{part}{event}{state}")] = "true"
        for button in KLASSY_BUTTONS:
            rows[("ButtonColors", f"ButtonOverrideColors{state}{button}")] = button_colours(windows, button == "Close", active)
    return [Setting(KLASSY, group, key, value) for (group, key), value in rows.items()]


def darkly(menus, widgets):
    shadow = css_shadow(menus["menus.menu.shadow"])
    background, tint = channels(menus["menus.menu.background"])
    vertical, horizontal = px(menus["menus.separator.margin"])
    rows = {
        ("Common", "CornerRadius"): str(menus["menus.menu.radius"]),
        ("Common", "ControlRadius"): str(widgets["widgets.button.radius"]),
        ("Common", "CheckBoxRadius"): str(widgets["widgets.checkbox.radius"]),
        ("Common", "MenuItemHeight"): str((menus["menus.row.height"] - 20) // 2),
        ("Common", "ShadowCss"): "true",
        ("Common", "ShadowCssOffsetY"): str(shadow["y"]),
        ("Common", "ShadowCssBlur"): str(shadow["blur"]),
        ("Common", "ShadowCssSpread"): str(shadow["spread"]),
        ("Common", "ShadowStrength"): str(byte(shadow["alpha"])),
        ("Common", "ShadowColor"): "0,0,0",
        ("Common", "FancyMargins"): "false",
        ("Style", "MenuOpacity"): str(round(tint * 100)),
        ("Style", "MenuBackgroundColor"): ",".join(map(str, background)),
        ("Style", "MenuOutlineColor"): rgba(menus["menus.menu.border"].split("solid ")[1]),
        ("Style", "MenuInsetHighlightColor"): rgba("rgba" + menus["menus.menu.highlight_inset"].split("rgba")[1]),
        ("Style", "MenuHoverColor"): rgba(menus["menus.row_hover.background"]),
        ("Style", "MenuHoverInset"): "false",
        ("Style", "MenuFramePadding"): str(menus["menus.menu.padding"] + px(menus["menus.menu.border"])[0]),
        ("Style", "MenuSeparatorMargin"): str(vertical),
        ("Style", "MenuSeparatorInset"): str(horizontal),
        ("Style", "MenuSeparatorColor"): rgba(menus["menus.separator.color"]),
        ("Style", "MenuItemSidePadding"): str(px(menus["menus.row_item.padding"])[1]),
        ("Style", "MenuIconSize"): str(menus["menus.icon.size"]),
        ("Style", "MenuIconTextGap"): str(menus["menus.row_item.gap"]),
        ("Style", "MenuIconColor"): rgb(menus["menus.row_item.icon_color_fog"]),
        ("Style", "MenuShortcutColor"): rgb(menus["menus.row_item.right_text.color_mute"]),
        ("Style", "MenuShortcutHoverColor"): rgb(menus["menus.row_hover.shortcut_color_fog"]),
        ("Style", "MenuShortcutPixelSize"): str(menus["menus.row_item.right_text.font.size"]),
        ("Style", "MenuItemDrawStrongFocus"): "true",
    } | {("Style", key): value for key, value in darkly_controls(widgets).items()}
    return [Setting("darklyrc", group, key, value) for (group, key), value in rows.items()]


def border_colour(border):
    return border.split("solid ")[1]


def darkly_controls(widgets):
    w = lambda key: widgets[f"widgets.{key}"]
    focus_ring = w("input.focus.ring")
    tooltip_shadow = css_shadow(w("tooltip.shadow"))
    padding_y, padding_x = px(w("tooltip.padding"))
    return {
        "ButtonBackgroundColor": rgb(w("button.background.ash")),
        "ButtonBorderColor": rgb(border_colour(w("button.border"))),
        "ButtonHoverColor": rgb(w("button_secondary.hover.background.smoke")),
        "ButtonDefaultColor": rgb(w("button_primary.background.blood")),
        "ButtonDefaultHoverColor": rgb(w("button_primary.hover.background")),
        "ButtonDefaultPressedColor": rgb(w("button_primary.pressed.background")),
        "ButtonDefaultTextColor": rgb(w("button_primary.color.ivory")),
        "FocusRingColor": rgb(w("button.focus.ring_outer.art")),
        "FocusRingGapColor": rgb(w("button.focus.gap_ring.void")),
        "FocusRingGap": str(w("button.focus.gap_ring_width")),
        "FocusRingWidth": str(w("button.focus.ring_outer_width") - w("button.focus.gap_ring_width")),
        "InputBackgroundColor": rgb(w("input.background.ash")),
        "InputBorderColor": rgb(border_colour(w("input.border"))),
        "InputFocusBorderColor": rgb(w("input.focus.border_color.art")),
        "InputFocusRingColor": rgba("rgba" + focus_ring.split("rgba")[1]),
        "InputFocusRingWidth": str(w("input.focus.ring_width")),
        "CheckBoxBorderColor": rgb(border_colour(w("checkbox.border"))),
        "CheckBoxBorderWidth": w("checkbox.border").split("px")[0],
        "CheckBoxCheckedColor": rgb(w("checkbox.on.background.blood")),
        "CheckMarkColor": rgb(w("checkbox.check.color")),
        "CheckMarkWidth": f'{w("checkbox.check.stroke") * w("checkbox.check.size") / w("icon.viewbox"):g}',
        "RadioCheckedColor": rgb(w("radio.on.border_color.art")),
        "RadioDotInset": str(w("radio.on.dot_inset")),
        "ProgressTrackColor": rgb(w("meter.track.smoke")),
        "ProgressFillColor": rgb(w("progress.fill.art")),
        "ProgressThickness": str(w("meter.height")),
        "SliderTrackColor": rgb(w("slider.track.background.smoke")),
        "SliderFillColor": rgb(w("slider.fill.background.bone")),
        "SliderThumbColor": rgb(w("slider.thumb.background.ivory")),
        "SliderTrackThickness": str(w("slider.track.height")),
        "SliderThumbSize": str(w("slider.thumb.size")),
        "ScrollBarWidth": str(w("scrollbar.width")),
        "ScrollBarThumbInset": str(w("scrollbar.thumb.inset_x")),
        "ScrollBarThumbColor": rgba(w("scrollbar.thumb.background")),
        "ScrollBarThumbHoverColor": rgba(w("scrollbar.thumb_hover.background")),
        "ScrollBarThumbRadius": str(w("scrollbar.thumb.radius")),
        "ScrollBarMarginEnd": str(w("scrollbar.right")),
        "ScrollBarMarginEdges": str(w("scrollbar.top")),
        "ToolTipRadius": str(w("tooltip.radius")),
        "ToolTipBackgroundColor": rgba(w("tooltip.background")),
        "ToolTipBorderColor": rgba(border_colour(w("tooltip.border"))),
        "ToolTipPaddingX": str(padding_x),
        "ToolTipPaddingY": str(padding_y),
        "ToolTipShadowCss": "true",
        "ToolTipShadowCssOffsetY": str(tooltip_shadow["y"]),
        "ToolTipShadowCssBlur": str(tooltip_shadow["blur"]),
        "ToolTipShadowCssSpread": str(tooltip_shadow["spread"]),
        "ToolTipShadowCssStrength": str(byte(tooltip_shadow["alpha"])),
    }


def settings():
    windows, menus, widgets = load_surface("windows"), load_surface("menus"), load_surface("widgets")
    geometry, type_, concept = load_surface("geometry"), load_surface("type"), load_surface("concept")
    fonts = {key.removeprefix("type.kde_fonts."): value for key, value in type_.items() if key.startswith("type.kde_fonts.")}
    rows = [
        Setting("kdeglobals", "General", "font", qfont(fonts["general"])),
        Setting("kdeglobals", "General", "fixed", qfont(fonts["fixed"])),
        Setting("kdeglobals", "General", "smallestReadableFont", qfont(fonts["small"])),
        Setting("kdeglobals", "General", "toolBarFont", qfont(fonts["toolbar_menu"])),
        Setting("kdeglobals", "General", "menuFont", qfont(fonts["toolbar_menu"])),
        Setting("kdeglobals", "WM", "activeFont", qfont(fonts["window_title"])),
        Setting("kdeglobals", "General", "XftAntialias", str(fonts["rendering.antialiasing"] == "on").lower()),
        Setting("kdeglobals", "General", "XftHintStyle", "hint" + fonts["rendering.hinting"]),
        Setting("kdeglobals", "General", "XftSubPixel", "none" if "greyscale" in fonts["rendering"] else "rgb"),
        Setting("kdeglobals", "KDE", "widgetStyle", "Darkly"),
        Setting("kdeglobals", "Icons", "Theme", "Ichor"),
        Setting("kdeglobals", "General", "accentColorFromWallpaper", "false"),
        Setting("kdeglobals", "Colors:Header/Inactive", "ForegroundNormal", rgb(windows["windows.title.color.inactive"])),
        Setting("kwinrc", "org.kde.kdecoration2", "library", "org.kde.klassy"),
        Setting("kwinrc", "org.kde.kdecoration2", "theme", "Klassy"),
        Setting("kwinrc", "org.kde.kdecoration2", "BorderSize", "None"),
        Setting("kwinrc", "org.kde.kdecoration2", "BorderSizeAuto", "false"),
        Setting("kwinrc", "org.kde.kdecoration2", "ButtonsOnLeft", ""),
        Setting("kwinrc", "org.kde.kdecoration2", "ButtonsOnRight", "IAX"),
        Setting("kwinrc", "Plugins", "blurEnabled", "false"),
        Setting("kwinrc", "Plugins", "better_blur_dxEnabled", "true"),
        Setting("kwinrc", "Plugins", "kwin4_effect_shapecornersEnabled", "true"),
        Setting("kwinrc", "Effect-better-blur-dx", "BlurStrength", str(geometry["geometry.glass.better_blur_dx.strength"])),
        Setting("kwinrc", "Effect-better-blur-dx", "NoiseStrength", str(geometry["geometry.glass.better_blur_dx.noise"])),
        Setting("kwinrc", "Effect-better-blur-dx", "Saturation", str(menus["menus.menu.saturate"])),
        Setting("kwinrc", "Round-Corners", "Size", str(windows["windows.frame.corner_radius"])),
        Setting("kwinrc", "Round-Corners", "InactiveCornerRadius", str(windows["windows.frame.corner_radius"])),
        Setting("kwinrc", "Round-Corners", "UseSquircleShape", "false"),
        Setting("kwinrc", "Round-Corners", "UseNativeDecorationShadows", "true"),
        Setting("kwinrc", "Round-Corners", "AnimationDuration", "0"),
        *(Setting("kwinrc", "Round-Corners", f"{state}{outline}Thickness", "0")
          for state in ("", "Inactive") for outline in ("Outline", "SecondOutline", "OuterOutline")),
        Setting("kcminputrc", "Mouse", "cursorTheme", concept["concept.stack.cursor.theme"].replace(" ", "-")),
        Setting("kcminputrc", "Mouse", "cursorSize", str(concept["concept.stack.cursor.size"])),
    ]
    return rows + klassy(windows) + darkly(menus, widgets)


def colors():
    t = {name: rgb(value) for name, value in palette().items()}
    shared = {"DecorationFocus": t["art"], "DecorationHover": t["ox"], "ForegroundActive": t["art"], "ForegroundInactive": t["fog"],
              "ForegroundLink": t["dusk"], "ForegroundNegative": t["alarm"], "ForegroundNeutral": t["copper"],
              "ForegroundNormal": t["bone"], "ForegroundPositive": t["lichen"], "ForegroundVisited": t["plum"]}
    groups = {
        "Colors:Button": {"BackgroundNormal": t["ash"], "BackgroundAlternate": t["blood"]},
        "Colors:Complementary": {"BackgroundNormal": t["abyss"], "BackgroundAlternate": t["void"]},
        "Colors:Header": {"BackgroundNormal": t["crypt"], "BackgroundAlternate": t["crypt"]},
        "Colors:Header][Inactive": {"BackgroundNormal": t["crypt"], "BackgroundAlternate": t["crypt"],
                                    "ForegroundNormal": t["mute"], "ForegroundInactive": t["mute"]},
        "Colors:Selection": {"BackgroundNormal": t["clot"], "BackgroundAlternate": t["clot"], "ForegroundNormal": t["ivory"],
                             "ForegroundActive": t["ivory"]},
        "Colors:Tooltip": {"BackgroundNormal": t["ash"], "BackgroundAlternate": t["ash"], "ForegroundInactive": t["mute"]},
        "Colors:View": {"BackgroundNormal": t["void"], "BackgroundAlternate": t["void"]},
        "Colors:Window": {"BackgroundNormal": t["crypt"], "BackgroundAlternate": t["ash"]},
    }
    sections = {
        "ColorEffects:Disabled": {"Color": t["mute"], "ColorAmount": "0", "ColorEffect": "0", "ContrastAmount": "0.63",
                                  "ContrastEffect": "1", "IntensityAmount": "0", "IntensityEffect": "0"},
        "ColorEffects:Inactive": {"ChangeSelectionColor": "true", "Color": t["mute"], "ColorAmount": "0", "ColorEffect": "0",
                                  "ContrastAmount": "0", "ContrastEffect": "0", "Enable": "false", "IntensityAmount": "0",
                                  "IntensityEffect": "0"},
        **{name: shared | values for name, values in groups.items()},
        "General": {"ColorScheme": "Ichor", "Name": "Ichor", "shadeSortColumn": "true"},
        "KDE": {"contrast": "4"},
        "WM": {"activeBackground": t["crypt"], "activeBlend": t["bone"], "activeForeground": t["bone"],
               "inactiveBackground": t["crypt"], "inactiveBlend": t["mute"], "inactiveForeground": t["mute"]},
    }
    return "\n".join(f"[{name}]\n" + "".join(f"{key}={value}\n" for key, value in sorted(keys.items()))
                     for name, keys in sorted(sections.items()))


def fonts_conf():
    edits = [("rgba", "<const>none</const>"), ("hinting", "<bool>true</bool>"), ("hintstyle", "<const>hintslight</const>"),
             ("antialias", "<bool>true</bool>")]
    matches = "".join(f' <match target="pattern"><edit mode="assign" name="{name}">{value}</edit></match>\n' for name, value in edits)
    return f'<?xml version="1.0"?>\n<!DOCTYPE fontconfig SYSTEM "fonts.dtd">\n<fontconfig>\n{matches}</fontconfig>\n'


def main():
    parser = argparse.ArgumentParser()
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--settings", action="store_true")
    choice.add_argument("--colors", action="store_true")
    choice.add_argument("--fonts-conf", action="store_true")
    args = parser.parse_args()
    if args.settings:
        sys.stdout.write("".join(f"{s.file}\t{s.group}\t{s.key}\t{s.value}\n" for s in settings()))
    elif args.colors:
        sys.stdout.write(colors())
    else:
        sys.stdout.write(fonts_conf())


if __name__ == "__main__":
    main()
