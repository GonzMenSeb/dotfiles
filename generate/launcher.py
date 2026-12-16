import argparse
import json
import re
import shutil
import sys
from functools import cache
from pathlib import Path

from generate import icons
from generate.bar import POINTS_PER_PIXEL
from generate.chart import js_object, load_surface
from generate.icontheme import APP_TILES
from generate.look import Setting, palette, px

PACKAGE = Path(__file__).resolve().parents[1] / "plasmoids" / "org.ichor.launcher"

FREE_FLOATING = Setting("krunnerrc", "General", "FreeFloating", "true")
GROUP_PATTERNS = ("^exec://", "^file://", "^krunner_systemsettings_")
GROUPS = ("applications", "files", "settings")
HINTS = ("01", "02", "03", "04")
RESULT_LIMIT = 15  # milou lib/ResultsView.qml: the stock list's limit
POWER = ("01", "02", "03", "04")
POWER_ACTIONS = ("lock-screen", "suspend", "reboot", "shutdown")

PINNED_DESKTOP_IDS = {
    "Firefox": ["org.mozilla.firefox.desktop"],
    "Ghostty": ["com.mitchellh.ghostty.desktop"],
    "Dolphin": ["org.kde.dolphin.desktop"],
    "Code": ["com.microsoft.VSCode.desktop", "com.visualstudio.code.desktop"],
    "Slack": ["com.slack.Slack.desktop", "slack.desktop"],
    "Discord": ["com.discordapp.Discord.desktop", "discord.desktop"],
    "Spotify": ["com.spotify.Client.desktop"],
    "Steam": ["steam.desktop", "com.valvesoftware.Steam.desktop"],
    "Obsidian": ["md.obsidian.Obsidian.desktop"],
    "Kate": ["org.kde.kate.desktop"],
    "Monitor": ["org.kde.plasma-systemmonitor.desktop"],
    "Settings": ["systemsettings.desktop"],
}

ROWS = {
    "appRowHeight": "launcher.krunner.result.app.selected.height",
    "appTile": "launcher.krunner.result.app.selected.tile.size",
    "appSubtitleColor": "launcher.krunner.result.app.selected.subtitle.colour.bone",
    "appHint": "launcher.krunner.result.app.selected.hint",
    "actionRowHeight": "launcher.krunner.result.app.action.height",
    "actionTile": "launcher.krunner.result.app.action.tile.size",
    "fileRowHeight": "launcher.krunner.result.file.height",
    "fileIconSize": "launcher.krunner.result.file.icon.size",
    "settingRowHeight": "launcher.krunner.result.setting.height",
    "settingTrailing": "launcher.krunner.result.setting.trailing",
    "itemGap": "launcher.mi.gap",
    "itemPadding": "launcher.mi.padding",
    "itemRadius": "launcher.mi.radius",
    "itemFontSize": "launcher.mi.font-size",
    "itemColor": "launcher.mi.colour.bone",
    "itemHover": "launcher.mi.hover.background",
    "itemHoverColor": "launcher.mi.hover.colour.ivory",
    "kbdFontSize": "launcher.mi.kbd.font.size",
    "kbdColor": "launcher.mi.kbd.colour.mute",
    "kbdHoverColor": "launcher.mi.hover.kbd.colour.fog",
    "subtitleFontSize": "launcher.lab.font-size",
    "subtitleColor": "launcher.lab.colour.fog",
    "sectionFontSize": "launcher.kickoff.section.label.font-size",
    "sectionWeight": "launcher.kickoff.section.label.font-weight",
    "sectionColor": "launcher.kickoff.section.label.colour.fog",
}

KICKOFF = {
    "width": "launcher.kickoff.width",
    "padding": "launcher.kickoff.padding",
    "searchHeight": "launcher.kickoff.search.height",
    "searchFontSize": "launcher.kickoff.search.font-size",
    "searchIconSize": "launcher.kickoff.search.icon.size",
    "placeholder": "launcher.kickoff.search.placeholder",
    "placeholderColor": "launcher.kickoff.search.placeholder.colour.mute",
    "inputRadius": "launcher.input.base.radius",
    "inputColor": "launcher.input.base.background.ash",
    "inputBorder": "launcher.input.base.border.seam",
    "inputGap": "launcher.input.base.gap",
    "inputPadding": "launcher.input.base.padding",
    "focusBorder": "launcher.kickoff.search.focus.border.art",
    "focusText": "launcher.input.focus.text.colour.ivory",
    "pinnedTitle": "launcher.kickoff.pinned.header.title",
    "pinnedLink": "launcher.kickoff.pinned.header.link",
    "linkIconSize": "launcher.kickoff.pinned.header.link.icon.size",
    "columns": "launcher.kickoff.pinned.columns",
    "cellGap": "launcher.kickoff.pinned.cell.gap",
    "cellRadius": "launcher.kickoff.pinned.cell.radius",
    "cellSelected": "launcher.kickoff.pinned.cell.selected.background",
    "tileSize": "launcher.kickoff.pinned.tile.size",
    "labelFontSize": "launcher.kickoff.pinned.label.font-size",
    "labelColor": "launcher.kickoff.pinned.label.colour.idle.bone",
    "labelSelectedColor": "launcher.kickoff.pinned.label.colour.selected.ivory",
    "recentTitle": "launcher.kickoff.recent.title",
    "recentSeparator": "launcher.kickoff.recent.separator",
    "recentCount": "launcher.kickoff.recent.count",
    "recentRowHeight": "launcher.kickoff.recent.row.height",
    "recentIconSize": "launcher.kickoff.recent.icon.size",
    "recentNameFontSize": "launcher.kickoff.recent.name.font-size",
    "footerMarginTop": "launcher.kickoff.footer.margin-top",
    "footerPaddingTop": "launcher.kickoff.footer.padding-top",
    "footerBorderWidth": "launcher.kickoff.footer.border-top.size",
    "footerBorderColor": "launcher.glass.border.colour.gline",
    "footerGap": "launcher.kickoff.footer.gap",
    "avatarSize": "launcher.kickoff.user.avatar.size",
    "avatarIconSize": "launcher.kickoff.user.avatar.icon.size",
    "avatarRingColor": "launcher.kickoff.user.avatar.ring.colour.ox",
    "avatarRingWidth": "launcher.kickoff.user.avatar.ring.width",
    "userFontSize": "launcher.kickoff.user.name.font-size",
    "powerGap": "launcher.kickoff.power.gap",
    "powerButtonWidth": "launcher.kickoff.power.button.width",
    "powerIconSize": "launcher.kickoff.power.button.icon.size",
    "powerButtonHeight": "launcher.btn.height",
    "powerButtonRadius": "launcher.btn.radius",
}

KRUNNER = {
    "padding": "launcher.krunner.padding",
    "inputHeight": "launcher.krunner.input.height",
    "inputFontSize": "launcher.krunner.input.font-size",
    "inputColor": "launcher.krunner.input.colour.ivory",
    "inputIconSize": "launcher.krunner.input.icon.size",
    "inputGap": "launcher.input.base.gap",
    "inputPadding": "launcher.input.base.padding",
    "caretWidth": "launcher.krunner.caret.width",
    "caretHeight": "launcher.krunner.caret.height",
    "caretColor": "launcher.krunner.caret.colour.art",
    "dividerHeight": "launcher.krunner.divider.height",
    "dividerColor": "launcher.krunner.divider.colour.gline",
    "footerFontSize": "launcher.krunner.footer.font-size",
    "footerGap": "launcher.krunner.footer.gap",
    "footerColor": "launcher.krunner.footer.colour.mute",
}

KICKOFF_GLYPHS = {
    "search": ("ivory",),
    "chev": ("fog",),
    "doc": ("fog", "ivory"),
    "image": ("fog", "ivory"),
    "folder": ("fog", "ivory"),
    "user": ("bone",),
    "lock": ("bone",),
    "moon": ("bone",),
    "restart": ("bone",),
    "power": ("bone",),
}
KRUNNER_GLYPHS = {
    "search": ("fog",),
    "doc": ("fog", "ivory"),
    "image": ("fog", "ivory"),
    "folder": ("fog", "ivory"),
}

QT_KEYS = {"Meta": 0x01000022, "Space": 0x20, "Return": 0x01000004, "Escape": 0x01000000, "Tab": 0x01000001}
QT_MODIFIERS = {"Shift": 0x02000000, "Ctrl": 0x04000000, "Alt": 0x08000000, "Meta": 0x10000000}
QT_KEY_F1 = 0x01000030
SEQUENCE_CODES = 4


@cache
def spec():
    return load_surface("launcher")


@cache
def bar_spec():
    return load_surface("bar")


def named(table):
    return {name: spec()[key] for name, key in table.items()}


def gradient(text):
    angle, top, bottom = re.fullmatch(r"linear-gradient\((\d+)deg,\s*(#\w+),\s*(#\w+)\)", text).groups()
    return int(angle), top, bottom


def groups():
    return [[spec()[f"launcher.krunner.group.{name}"], pattern] for name, pattern in zip(GROUPS, GROUP_PATTERNS)]


def row_values():
    return {
        **named(ROWS),
        "groupFirstMargins": px(spec()["launcher.krunner.group.first.margin"]),
        "groupNextMargins": px(spec()["launcher.krunner.group.next.margin"]),
        "groups": groups(),
        "glyphByIcon": app_glyphs(),
        "tileOriginX": -icons.CANVAS_ORIGIN[0],
        "tileOriginY": -icons.CANVAS_ORIGIN[1],
        "tileMargin": icons.CANVAS_MARGIN,
    }


def with_point_sizes(values):
    return values | {name.replace("FontSize", "PointSize"): size * POINTS_PER_PIXEL
                     for name, size in values.items() if name.endswith("FontSize")}


def kickoff_values():
    s, b = spec(), bar_spec()
    ring = re.fullmatch(r"0 0 0 (\d+)px (rgba\(.*\))", s["launcher.kickoff.search.focus.ring"])
    row_gap, column_gap = px(s["launcher.kickoff.pinned.gap"])
    angle, avatar_top, avatar_bottom = gradient(s["launcher.kickoff.user.avatar.background"])
    hot_y, hot_x = px(b["bar.hot.inset"])
    by_id = {candidate: slot["glyph"] for slot in pinned() for candidate in slot["candidates"]}
    power_icons = [s[f"launcher.kickoff.power.{number}.icon"] for number in POWER]
    return with_point_sizes({
        **named(KICKOFF),
        **row_values(),
        "focusRingWidth": int(ring.group(1)),
        "focusRingColor": ring.group(2),
        "rowGap": row_gap,
        "columnGap": column_gap,
        "cellPadding": px(s["launcher.kickoff.pinned.cell.padding"])[0],
        "pinnedHeaderMargins": px(s["launcher.kickoff.pinned.header.margin"]),
        "recentTitleMargins": px(s["launcher.kickoff.recent.title.margin"]),
        "avatarAngle": angle,
        "avatarTop": avatar_top,
        "avatarBottom": avatar_bottom,
        "avatarCanvas": s["launcher.kickoff.user.avatar.size"] + 2 * s["launcher.kickoff.user.avatar.ring.width"],
        "powerIcons": power_icons,
        "powerActions": list(POWER_ACTIONS),
        "powerGlyphById": dict(zip(POWER_ACTIONS, power_icons)),
        "markSize": b["bar.mark.size"],
        "hotInsetX": hot_x,
        "hotInsetY": hot_y,
        "hotRadius": b["bar.hot.radius"],
        "hotColor": b["bar.hot.background"],
        "pinned": pinned(),
        "glyphByDesktopId": by_id,
    })


def krunner_values():
    s = spec()
    divider_margins = px(s["launcher.krunner.divider.margin"])
    footer_padding = px(s["launcher.krunner.footer.padding"])
    return with_point_sizes({
        **named(KRUNNER),
        **row_values(),
        "dividerMargins": divider_margins,
        "footerPadding": footer_padding,
        "hints": [s[f"launcher.krunner.footer.hint.{number}"] for number in HINTS],
        "resultLimit": RESULT_LIMIT,
    })


def qml_literal(value):
    if isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        return "color", json.dumps(value)
    if isinstance(value, str) and re.match(r"rgba?\(", value):
        red, green, blue, *alpha = (float(n) for n in re.findall(r"\d*\.?\d+", value))
        return "color", f"Qt.rgba({red:g}/255, {green:g}/255, {blue:g}/255, {alpha[0] if alpha else 1:g})"
    if isinstance(value, str):
        return "string", json.dumps(value, ensure_ascii=False)
    if isinstance(value, (int, float)) and float(value).is_integer():
        return "int", str(int(value))
    if isinstance(value, float):
        return "real", repr(value)
    literal = json.dumps(value, ensure_ascii=False)
    return "var", f"({literal})" if isinstance(value, dict) else literal


def chart_qml(values):
    lines = ["pragma Singleton", "import QtQuick", "", "QtObject {"]
    for name in sorted(values):
        kind, literal = qml_literal(values[name])
        lines.append(f"    readonly property {kind} {name}: {literal}")
    return "\n".join([*lines, "}", ""])


@cache
def chart_glyphs():
    return js_object("desktop.html", "I")


def glyph_image(name, token):
    return icons.symbolic(chart_glyphs()[name]).replace("currentColor", palette()[token])


def tile_image(glyph, size, bead):
    s = spec()
    _, top, bottom = gradient(s["launcher.tile.background"])
    return icons.tile(chart_glyphs()[glyph], top, bottom, s["launcher.tile.colour.bone"], icons.tile_stroke(size), bead, size)


def avatar_image():
    s = spec()
    angle, top, bottom = gradient(s["launcher.kickoff.user.avatar.background"])
    size, ring = s["launcher.kickoff.user.avatar.size"], s["launcher.kickoff.user.avatar.ring.width"]
    glyph = s["launcher.kickoff.user.avatar.icon.size"]
    line = " ".join(f'{k}="{icons.number(v)}"' for k, v in icons.css_gradient_line(angle).items())
    canvas, middle = icons.number(size + 2 * ring), icons.number(size / 2)
    bone = palette()["bone"]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{canvas}" height="{canvas}" viewBox="{icons.number(-ring)} {icons.number(-ring)} {canvas} {canvas}">'
        f'<defs><linearGradient id="face" {line}><stop offset="0" stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/></linearGradient></defs>'
        f'<circle cx="{middle}" cy="{middle}" r="{icons.number(size / 2 + ring / 2)}" fill="none" '
        f'stroke="{s["launcher.kickoff.user.avatar.ring.colour.ox"]}" stroke-width="{icons.number(ring)}"/>'
        f'<circle cx="{middle}" cy="{middle}" r="{middle}" fill="url(#face)"/>'
        f'<svg x="{icons.number((size - glyph) / 2)}" y="{icons.number((size - glyph) / 2)}" width="{glyph}" height="{glyph}" viewBox="0 0 24 24" '
        f'fill="none" stroke="{bone}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">{chart_glyphs()["user"]}</svg></svg>\n'
    )


def images(kind):
    if kind not in ("kickoff", "krunner"):
        raise ValueError(kind)
    values = kickoff_values() if kind == "kickoff" else krunner_values()
    glyphs = KICKOFF_GLYPHS if kind == "kickoff" else KRUNNER_GLYPHS
    files = {f"glyph-{name}-{token}.svg": glyph_image(name, token) for name, tokens in glyphs.items() for token in tokens}
    sizes = {values["appTile"], values["actionTile"], *([values["tileSize"]] if kind == "kickoff" else [])}
    for glyph in APP_TILES:
        for size in sorted(sizes):
            files[f"tile-{glyph}-{size}.svg"] = tile_image(glyph, size, False)
        if kind == "kickoff":
            files[f"tile-{glyph}-{values['tileSize']}-bead.svg"] = tile_image(glyph, values["tileSize"], True)
    if kind == "kickoff":
        mark = bar_spec()
        files["avatar.svg"] = avatar_image()
        files["mark.svg"] = icons.symbolic(mark["bar.icon.mark.svg"]).replace("currentColor", mark["bar.mark.colour.bone"])
    return files


def pinned():
    s, slots, number = spec(), [], 1
    while f"launcher.kickoff.pinned.{number:02d}.app" in s:
        name = s[f"launcher.kickoff.pinned.{number:02d}.app"]
        slots.append({"name": name, "glyph": s[f"launcher.kickoff.pinned.{number:02d}.icon"], "candidates": PINNED_DESKTOP_IDS[name]})
        number += 1
    return slots


def app_glyphs():
    return {alias: glyph for glyph, aliases in APP_TILES.items() for alias in aliases}


def settings():
    return [FREE_FLOATING]


def key_code(text):
    *held, key = text.split("+")
    code = sum(QT_MODIFIERS[name] for name in held)
    if key in QT_KEYS:
        return code | QT_KEYS[key]
    if re.fullmatch(r"F\d+", key):
        return code | (QT_KEY_F1 + int(key[1:]) - 1)
    return code | ord(key.upper())


def krunner_keys():
    return [key_code(spec()["launcher.krunner.shortcut.primary"]), key_code(spec()["launcher.krunner.shortcut.secondary"])]


def busctl_keys(codes):
    return " ".join([str(len(codes)), *(f"{SEQUENCE_CODES} {code} 0 0 0" for code in codes)])


def parse_busctl_keys(text):
    _, count, *numbers = text.split()
    sequences, position = [], 0
    for _ in range(int(count)):
        length = int(numbers[position])
        sequences.append([int(n) for n in numbers[position + 1:position + 1 + length]])
        position += 1 + length
    return sequences


def without_keys(current, removed):
    return [sequence[0] for sequence in current if sequence[0] not in removed]


def settled(launcher_text, krunner_text):
    owned = set(krunner_keys())
    launcher = {sequence[0] for sequence in parse_busctl_keys(launcher_text)}
    krunner = {sequence[0] for sequence in parse_busctl_keys(krunner_text)}
    return krunner == owned and not launcher & owned


def stage_kickoff(target):
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(PACKAGE, target)
    write_files(target, kickoff_files())


def kickoff_files():
    return {"contents/ui/Chart.qml": chart_qml(kickoff_values()),
            **{f"contents/images/{name}": text for name, text in images("kickoff").items()}}


def krunner_files():
    return {"qml/Chart.qml": chart_qml(krunner_values()),
            **{f"qml/images/{name}": text for name, text in images("krunner").items()}}


def write_files(target, files):
    for name, text in files.items():
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


def main():
    parser = argparse.ArgumentParser()
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--kickoff", type=Path, metavar="DIR")
    choice.add_argument("--stage-kickoff", type=Path, metavar="DIR")
    choice.add_argument("--krunner-overlay", type=Path, metavar="DIR")
    choice.add_argument("--settings", action="store_true")
    choice.add_argument("--krunner-keys", action="store_true")
    choice.add_argument("--launcher-keys-without-krunner", action="store_true")
    choice.add_argument("--shortcuts-settled", nargs=2, type=Path, metavar=("LAUNCHER_KEYS", "KRUNNER_KEYS"))
    args = parser.parse_args()
    if args.kickoff:
        write_files(args.kickoff, kickoff_files())
    elif args.stage_kickoff:
        stage_kickoff(args.stage_kickoff)
    elif args.krunner_overlay:
        write_files(args.krunner_overlay, krunner_files())
    elif args.settings:
        sys.stdout.write("".join(f"{s.file}\t{s.group}\t{s.key}\t{s.value}\n" for s in settings()))
    elif args.krunner_keys:
        print(busctl_keys(krunner_keys()))
    elif args.shortcuts_settled:
        launcher_keys, krunner_keys_file = args.shortcuts_settled
        sys.exit(0 if settled(launcher_keys.read_text(), krunner_keys_file.read_text()) else 1)
    else:
        print(busctl_keys(without_keys(parse_busctl_keys(sys.stdin.read()), krunner_keys())))


if __name__ == "__main__":
    main()
