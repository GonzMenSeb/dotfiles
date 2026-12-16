import argparse
import json
import math
import re
import shutil
import struct
from functools import cache
from operator import mul
from pathlib import Path

from generate import panorama, png, qmlmetrics, shadow, symbolic
from generate.chart import load_surface
from generate.look import Setting, byte, channels, palette
from generate.panorama import PANORAMA, Screen, canvas_rect, slice_svg
from generate.shadow import BoxShadow, Margins

QT_DATE_FORMATS = {"lock": "dddd · d MMMM", "login": "ddd d MMM · HH:mm", "hours": "HH", "minutes": "mm"}
LOGIN_TEXT = {"usernamePlaceholder": "Username", "loginFailed": "Login failed"}
LOCK_TEXT = {"unlockFailed": "Unlocking failed", "restartLabel": "Restart", "shutdownLabel": "Shut down"}
NETWORK_ICONS = ("network-wired-activated", *(f"network-wireless-{level}" for level in range(0, 101, 20)), "network-mobile-")
GREETERS = Path(__file__).resolve().parents[1] / "greeters"
FALLBACK_SHELL = "org.kde.plasma.desktop"

SOF_MARKERS = frozenset(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}
MIN_SIGMA = 0.25
COVERAGE_GRID = 4
SLAB_LIMITS = (1 / 8, 1.0)
SLAB_PER_RADIUS = 1 / 32

LOGIN_ENTRIES = {
    "wallpaperOpacity": "lock.login.wallpaper.opacity",
    "overlay": "lock.login.overlay.background",
    "dateTop": "lock.login.date.top",
    "dateSize": "lock.login.date.font_size",
    "dateWeight": "lock.login.date.font_weight",
    "dateColour": "lock.login.date.color.fog",
    "columnTop": "lock.login.column.top",
    "columnWidth": "lock.login.column.width",
    "avatarSize": "lock.login.avatar.size",
    "avatarHighlight": "lock.login.avatar.background_highlight",
    "avatarBase": "lock.login.avatar.background_base",
    "avatarRingInner": "lock.login.avatar.ring_inner.ox",
    "avatarRingInnerWidth": "lock.login.avatar.ring_inner_width",
    "avatarRingOuter": "lock.login.avatar.ring_outer",
    "avatarRingOuterWidth": "lock.login.avatar.ring_outer_width",
    "avatarIconSize": "lock.login.avatar.icon_size",
    "nameSize": "lock.login.name.font_size",
    "nameWeight": "lock.login.name.font_weight",
    "nameColour": "lock.login.name.color.ivory",
    "nameMarginTop": "lock.login.name.margin_top",
    "fieldMarginTop": "lock.login.field.margin_top",
    "fieldHeight": "lock.login.field.height",
    "fieldRadius": "lock.login.field.radius",
    "fieldGap": "lock.login.field.gap",
    "fieldFill": "lock.login.field.background",
    "fieldBorder": "lock.login.field.border_color",
    "fieldRingWidth": "lock.login.field.focus_ring_width",
    "placeholder": "lock.login.field.placeholder.text",
    "placeholderColour": "lock.login.field.placeholder.color.mute",
    "placeholderSize": "lock.login.field.placeholder.font_size",
    "submitSize": "lock.login.field.submit.size",
    "submitFill": "lock.login.field.submit.background.blood",
    "submitIconSize": "lock.login.field.submit.icon_size",
    "passwordColour": "lock.password.text.color.bone",
    "maskGlyph": "lock.password.text.mask_glyph",
    "maskSize": "lock.password.text.font_size",
    "maskSpacing": "lock.password.text.letter_spacing",
    "hintSize": "lock.password.hint.font_size",
    "hintMarginTop": "lock.password.hint.margin_top",
    "sessionRowMarginTop": "lock.login.session_row.margin_top",
    "sessionGap": "lock.login.session_row.gap",
    "otherUser": "lock.login.session_row.other_user",
    "sessionItemGap": "lock.login.session_item.gap",
    "sessionItemSize": "lock.login.session_item.font_size",
    "sessionItemIconSize": "lock.login.session_item.icon_size",
    "sessionChevronSize": "lock.login.session_item.chevron_size",
    "sessionColour": "lock.login.session_item.color.fog",
    "cornerRight": "lock.login.corner_right.right",
    "cornerRightBottom": "lock.login.corner_right.bottom",
    "cornerRightGap": "lock.login.corner_right.gap",
    "cornerButtonIconSize": "lock.login.corner_right.button.icon_size",
    "cornerLeft": "lock.login.corner_left.left",
    "cornerLeftBottom": "lock.login.corner_left.bottom",
    "cornerGap": "lock.login.corner_left.gap",
    "cornerSize": "lock.login.corner_left.font_size",
    "cornerIconSize": "lock.login.corner_left.icon_size",
    "cornerColour": "lock.login.corner_left.color.fog",
    "separator": "lock.login.corner_left.separator",
}
PASSWORD_ENTRIES = {
    "overlay": "lock.lockscreen.overlay.background",
    "wallpaperOpacity": "lock.lockscreen.wallpaper.opacity",
    "pillTop": "lock.password.top",
    "pillWidth": "lock.password.width",
    "pillHeight": "lock.password.field.height",
    "pillRadius": "lock.password.field.radius",
    "pillGap": "lock.password.field.gap",
    "pillFill": "lock.password.field.background",
    "maskColour": "lock.password.text.color.bone",
    "maskGlyph": "lock.password.text.mask_glyph",
    "maskSize": "lock.password.text.font_size",
    "maskTracking": "lock.password.text.letter_spacing",
    "submitSize": "lock.password.submit.size",
    "submitColour": "lock.password.submit.background.blood",
    "submitIconSize": "lock.password.submit.icon_size",
    "hintMarginTop": "lock.password.hint.margin_top",
    "hintSize": "lock.password.hint.font_size",
    "hintColour": "lock.password.hint.color.fog",
    "hintMethods": "lock.password.hint.methods",
}
CLOCK_ENTRIES = {
    "clockTop": "lock.clock.top",
    "dateSize": "lock.clock.date.font_size",
    "dateWeight": "lock.clock.date.font_weight",
    "dateColour": "lock.clock.date.color.fog",
    "digitsGap": "lock.clock.digits.gap",
    "digitsMarginTop": "lock.clock.digits.margin_top",
    "digitSize": "lock.clock.hours.font_size",
    "digitWeight": "lock.clock.digits.font_weight",
    "digitLineHeight": "lock.clock.digits.line_height",
    "colonGap": "lock.clock.colon.gap",
    "colonDot": "lock.clock.colon.dot_size",
    "hairlineWidth": "lock.clock.hairline.width",
    "hairlineHeight": "lock.clock.hairline.height",
    "hairlineMarginTop": "lock.clock.hairline.margin_top",
    "hairlinePeak": "lock.clock.hairline.peak_color",
}
CORNER_ENTRIES = {
    "cornerLeft": "lock.corner_left.left",
    "cornerLeftBottom": "lock.corner_left.bottom",
    "cornerGap": "lock.corner_left.gap",
    "cornerSize": "lock.corner_left.font_size",
    "cornerIconSize": "lock.corner_left.icon_size",
    "cornerColour": "lock.corner_left.color.fog",
    "cornerRight": "lock.corner_right.right",
    "cornerRightBottom": "lock.corner_right.bottom",
    "cornerRightGap": "lock.corner_right.gap",
    "cornerButtonIconSize": "lock.corner_right.button.icon_size",
}
GRADIENT = re.compile(r"circle at ([\d.]+)% ([\d.]+)%,\s*#\w+,\s*#\w+ ([\d.]+)%")
STOP = re.compile(r"(#[0-9a-fA-F]{6}) ([\d.]+)%")

COMMON_ENTRIES = {
    "floor": ("lock", "lock.wallpaper.floor_fill"),
    "grainOpacity": ("lock", "lock.grain.opacity"),
    "grainTile": ("lock", "lock.grain.tile_size"),
    "cropSliceHeight": ("lock", "lock.wallpaper.slice_height"),
    "glassFill": ("lock", "lock.glass.background.gpop"),
    "glassBorder": ("lock", "lock.glass.border_color.gline"),
    "glassBlur": ("lock", "lock.glass.blur"),
    "glassSaturate": ("lock", "lock.glass.saturate"),
    "glassRadius": ("lock", "lock.glass.radius"),
    "fontFamily": ("lock", "lock.stage.font_family"),
    "stageLineHeight": ("lock", "lock.stage.line_height"),
    "ghostWidth": ("lock", "lock.corner_right.button.width"),
    "ghostHeight": ("lock", "lock.button.height"),
    "ghostRadius": ("lock", "lock.button.radius"),
    "ghostColour": ("lock", "lock.corner_right.button.color.bone"),
    "menuFill": ("menus", "menus.menu.background"),
    "menuRadius": ("menus", "menus.menu.radius"),
    "menuPadding": ("menus", "menus.menu.padding"),
    "menuRowHeight": ("menus", "menus.row.height"),
    "menuRowRadius": ("menus", "menus.row.radius"),
    "menuRowGap": ("menus", "menus.row_item.gap"),
    "menuRowSize": ("menus", "menus.row_item.font_size"),
    "menuRowColour": ("menus", "menus.row_item.color_bone"),
    "menuHoverFill": ("menus", "menus.row_hover.background"),
    "menuHoverColour": ("menus", "menus.row_hover.color_ivory"),
    "menuIconSize": ("menus", "menus.icon.size"),
}


@cache
def lock():
    return load_surface("lock")


@cache
def surface(name):
    return load_surface(name)


def jpeg_width(path):
    data = path.read_bytes()
    position = 2
    while position + 9 <= len(data):
        marker = data[position + 1]
        if marker in SOF_MARKERS:
            return struct.unpack(">H", data[position + 7:position + 9])[0]
        position += 2 + struct.unpack(">H", data[position + 2:position + 4])[0]
    raise ValueError(f"{path} has no frame header")


@cache
def image_scale():
    return jpeg_width(PANORAMA) / lock()["lock.wallpaper.image.width"]


def centre():
    low, high = (int(edge) for edge in lock()["lock.wallpaper.center_monitor_x_range"].split(".."))
    return (low + high) / 2


def crop(width: int, height: int) -> tuple[float, float, float, float]:
    slice_height = lock()["lock.wallpaper.slice_height"]
    visible = slice_height * width / height
    scale = image_scale()
    return (centre() - visible / 2) * scale, 0, visible * scale, slice_height * scale


def reference_backdrop_svg(width: int, height: int, overlay: str) -> str:
    screen = Screen(0, 0, 0, width, height, 1)
    left, top, span_x, span_y = canvas_rect(screen, screen)
    svg = slice_svg(screen, screen, PANORAMA, lock()["lock.lockscreen.wallpaper.opacity"])
    cover = (f'<rect x="{panorama.number(left)}" y="{panorama.number(top)}" width="{panorama.number(span_x)}" '
             f'height="{panorama.number(span_y)}" fill="{overlay}"/>')
    return svg.replace("</svg>\n", f"{cover}</svg>\n")


def grain_svg() -> str:
    tile = lock()["lock.grain.tile_size"]
    return (f'<svg xmlns="{panorama.SVG_NAMESPACE}" width="{tile}" height="{tile}"><filter id="n">'
            f'<feTurbulence type="fractalNoise" baseFrequency="{lock()["lock.grain.base_frequency"]}" '
            f'numOctaves="{lock()["lock.grain.octaves"]}" stitchTiles="{panorama.NOISE_STITCH}"/>'
            f'<feColorMatrix values="{surface("monitors")["monitors.grain.color_matrix"]}"/></filter>'
            f'<rect width="{tile}" height="{tile}" filter="url(#n)"/></svg>\n')


@cache
def drawings():
    return symbolic.glyphs()


def glyph(name: str, colour: str, stroke: float = 1.5) -> str:
    return symbolic.themed(drawings()[f"ichor-{name}"][0], colour, stroke)


OFFLINE = next(key.removeprefix("ichor-") for key, names in symbolic.NAMES.items() if "network-offline" in names)
WIRELESS = re.compile(r"network-wireless-(\d+)")


def network_glyph(connection_icon: str) -> str:
    if connection_icon == "network-wired-activated" or connection_icon.startswith("network-mobile-"):
        return "net"
    strength = WIRELESS.fullmatch(connection_icon)
    if not strength:
        return OFFLINE
    level = int(strength.group(1))
    return "wifi" if level >= 80 else "wifi2" if level >= 40 else "wifi1"


def network_table() -> dict[str, str]:
    return {name: network_glyph(name) for name in NETWORK_ICONS}


def gradient_stops(css: str) -> list[tuple[float, str]]:
    return [(float(position) / 100, colour) for colour, position in STOP.findall(css)]


def gradient_at(stops: list[tuple[float, str]], along: float) -> str:
    for (start, first), (end, second) in zip(stops, stops[1:]):
        if along <= end:
            fraction = (along - start) / (end - start)
            low, high = channels(first)[0], channels(second)[0]
            return "#" + "".join(f"{int(a + (b - a) * fraction + 0.5):02x}" for a, b in zip(low, high))
    return stops[-1][1]


def split_list(css):
    parts, depth, start = [], 0, 0
    for index, char in enumerate(css):
        depth += (char == "(") - (char == ")")
        if char == "," and depth == 0:
            parts.append(css[start:index].strip())
            start = index + 1
    return [*parts, css[start:].strip()]


COLOUR = re.compile(r"rgba?\([^)]*\)|#[0-9a-fA-F]{6}")


def number(text):
    value = float(text)
    return int(value) if value.is_integer() else value


def layers(css):
    found = []
    for part in split_list(css):
        if part.startswith("inset"):
            continue
        colour = COLOUR.search(part).group()
        x, y, blur, spread, *_ = [*(number(n) for n in re.findall(r"-?\d*\.?\d+", part.replace(colour, ""))), 0, 0]
        if x:
            raise ValueError(f"horizontal shadow offsets are not drawn: {part}")
        rgb, alpha = channels(colour)
        found.append(BoxShadow(y, blur, spread, alpha, tuple(rgb)))
    return found


def shadow_margins(css) -> Margins:
    pads = [shadow.padding(layer) for layer in layers(css)]
    return Margins(*(math.ceil(max(pad[side] for pad in pads)) for side in range(4)))


def slabs(shape, corner, step):
    left, top, right, bottom = shape
    count = max(1, math.ceil(corner / step))
    size = corner / count
    found = []
    for index in range(count):
        for start, depth in ((top + index * size, corner - (index + 0.5) * size),
                             (bottom - corner + index * size, (index + 0.5) * size)):
            inset = corner - math.sqrt(max(0.0, corner * corner - depth * depth))
            found.append((start, start + size, left + inset, right - inset))
    if bottom - corner > top + corner:
        found.append((top + corner, bottom - corner, left, right))
    return found


def blurred_field(layer, box, radius, width, height):
    left, top, right, bottom = box
    sigma = max(layer.blur / 2, MIN_SIGMA)
    scale = sigma * math.sqrt(2)
    shape = (left - layer.spread, top + layer.y - layer.spread, right + layer.spread, bottom + layer.y + layer.spread)
    corner = min(max(0.0, radius + layer.spread), (shape[2] - shape[0]) / 2, (shape[3] - shape[1]) / 2)
    step = min(max(corner * SLAB_PER_RADIUS, SLAB_LIMITS[0]), SLAB_LIMITS[1])
    cut = slabs(shape, corner, step)
    rows = [[0.5 * (math.erf((end - (y + 0.5)) / scale) - math.erf((start - (y + 0.5)) / scale)) for start, end, _, _ in cut]
            for y in range(height)]
    columns = [[0.5 * (math.erf((b - (x + 0.5)) / scale) - math.erf((a - (x + 0.5)) / scale)) for _, _, a, b in cut]
               for x in range(width)]
    return [[layer.alpha * sum(map(mul, row, column)) for column in columns] for row in rows]


def coverage(box, radius, x, y):
    left, top, right, bottom = box
    if x + 1 <= left or x >= right or y + 1 <= top or y >= bottom:
        return 0.0
    samples = [(x + (i + 0.5) / COVERAGE_GRID, y + (j + 0.5) / COVERAGE_GRID)
               for i in range(COVERAGE_GRID) for j in range(COVERAGE_GRID)]
    return sum(shadow.inside(box, radius, sx, sy) for sx, sy in samples) / len(samples)


def box_shadow_png(width: int, height: int, radius: float, css: str, fill: str | None = None) -> tuple[bytes, Margins]:
    found = layers(css)
    margins = shadow_margins(css)
    canvas_width, canvas_height = margins.left + width + margins.right, margins.top + height + margins.bottom
    box = (margins.left, margins.top, margins.left + width, margins.top + height)
    fields = [blurred_field(layer, box, radius, canvas_width, canvas_height) for layer in found]
    fill_rgb, fill_alpha = channels(fill) if fill else ([0, 0, 0], 0.0)
    pixels = bytearray()
    for y in range(canvas_height):
        for x in range(canvas_width):
            alpha, premultiplied = 0.0, [0.0, 0.0, 0.0]
            for layer, field in zip(reversed(found), reversed(fields)):
                a = field[y][x]
                premultiplied = [c * a + p * (1 - a) for c, p in zip(layer.colour, premultiplied)]
                alpha = a + alpha * (1 - a)
            covered = coverage(box, radius, x, y)
            alpha = covered * fill_alpha + (1 - covered) * alpha
            premultiplied = [covered * c * fill_alpha + (1 - covered) * p for c, p in zip(fill_rgb, premultiplied)]
            pixels += bytes([*(int(p / alpha + 0.5) if alpha else 0 for p in premultiplied), byte(alpha)])
    return png.encode(canvas_width, canvas_height, bytes(pixels)), margins


def padding_of(value) -> Margins:
    sides = [int(n) for n in re.findall(r"\d+", value)]
    if len(sides) == 3:
        sides.append(sides[1])
    return Margins(*(sides * 4 if len(sides) == 1 else sides * 2 if len(sides) == 2 else sides))


def inset_shadow():
    return next(part for part in split_list(lock()["lock.glass.shadow"]) if part.startswith("inset"))


def glass_highlight():
    return COLOUR.search(inset_shadow()).group()


def glass_highlight_width():
    inset = inset_shadow()
    offsets = re.findall(r"-?\d*\.?\d+", inset.replace(COLOUR.search(inset).group(), ""))
    return number(offsets[1])


def common_metrics() -> dict:
    metrics = {key: surface(name)[entry] for key, (name, entry) in COMMON_ENTRIES.items()}
    return metrics | {
        "cropCentre": centre(),
        "imageScale": image_scale(),
        "glassHighlight": glass_highlight(),
        "glassHighlightWidth": glass_highlight_width(),
        "glassBorderWidth": int(re.match(r"(\d+)px", lock()["lock.glass.border"]).group(1)),
        "menuRowPadding": padding_of(surface("menus")["menus.row_item.padding"]).left,
    }


def avatar_shadow() -> tuple[bytes, Margins]:
    size = lock()["lock.login.avatar.size"]
    return box_shadow_png(size, size, size / 2, lock()["lock.login.avatar.shadow"])


def avatar_gradient() -> dict:
    spec = lock()
    size = spec["lock.login.avatar.size"]
    across, down, stop = (float(part) / 100 for part in GRADIENT.search(spec["lock.login.avatar.background"]).groups())
    centre = (across * size, down * size)
    farthest = math.hypot(max(centre[0], size - centre[0]), max(centre[1], size - centre[1]))
    return {"avatarCentreX": round(centre[0], 3), "avatarCentreY": round(centre[1], 3),
            "avatarGradientRadius": round(stop * farthest, 3)}


def login_metrics() -> dict:
    spec = lock()
    field = padding_of(spec["lock.login.field.padding"])
    avatar = shadow_margins(spec["lock.login.avatar.shadow"])
    return common_metrics() | {key: spec[entry] for key, entry in LOGIN_ENTRIES.items()} | avatar_gradient() | {
        "fieldPaddingLeft": field.left,
        "fieldPaddingRight": field.right,
        "fieldRing": COLOUR.search(spec["lock.login.field.focus_ring"]).group(),
        "avatarShadowLeft": avatar.left,
        "avatarShadowTop": avatar.top,
        "dateFormat": QT_DATE_FORMATS["login"],
        "alarm": palette()["alarm"],
        **LOGIN_TEXT,
    }


def lock_pill_shadow() -> tuple[bytes, Margins]:
    return box_shadow_png(lock()["lock.password.width"], lock()["lock.password.field.height"],
                          lock()["lock.password.field.radius"], lock()["lock.glass.shadow"])


def colon_glow() -> tuple[bytes, Margins]:
    size = lock()["lock.clock.colon.dot_size"]
    return box_shadow_png(size, size, size / 2, lock()["lock.clock.colon.dot_glow"], lock()["lock.clock.colon.dot_color"])


def lock_metrics() -> dict:
    spec = lock()
    field = padding_of(spec["lock.password.field.padding"])
    hours, minutes = gradient_stops(spec["lock.clock.hours.gradient"]), gradient_stops(spec["lock.clock.minutes.gradient"])
    peak = channels(spec["lock.clock.hairline.peak_color"])[0]
    motion = surface("geometry")
    pill, glow = shadow_margins(spec["lock.glass.shadow"]), shadow_margins(spec["lock.clock.colon.dot_glow"])
    return common_metrics() | {key: spec[entry] for key, entry in (PASSWORD_ENTRIES | CLOCK_ENTRIES | CORNER_ENTRIES).items()} | {
        "pillPaddingLeft": field.left,
        "pillPaddingRight": field.right,
        "pillShadowLeft": pill.left,
        "pillShadowTop": pill.top,
        "dateTracking": round(spec["lock.clock.date.letter_spacing"] * spec["lock.clock.date.font_size"], 4),
        "digitTracking": round(spec["lock.clock.digits.letter_spacing"] * spec["lock.clock.hours.font_size"], 4),
        "dateFormat": QT_DATE_FORMATS["lock"],
        "hoursFormat": QT_DATE_FORMATS["hours"],
        "minutesFormat": QT_DATE_FORMATS["minutes"],
        "hoursStops": hours,
        "minutesStops": minutes,
        "hoursFlat": gradient_at(hours, 0.5),
        "minutesFlat": gradient_at(minutes, 0.5),
        "colonGlow": glow.left,
        "colonFrom": motion["geometry.motion.lock_colon.opacity_from"] / 100,
        "colonTo": motion["geometry.motion.lock_colon.opacity_to"] / 100,
        "colonPeriod": round(motion["geometry.motion.lock_colon.period"] * 1000),
        "hairlineEdge": f"rgba({peak[0]},{peak[1]},{peak[2]},0)",
        "hintSeparator": spec["lock.login.corner_left.separator"],
        "hintPasswordOnly": spec["lock.password.hint.methods"].rsplit(" or ", 1)[-1],
        "networkGlyphs": network_table(),
        "networkOffline": OFFLINE,
        "alarm": palette()["alarm"],
        **LOCK_TEXT,
    }


def lock_settings() -> list[Setting]:
    red, green, blue = channels(lock()["lock.wallpaper.floor_fill"])[0]
    return [Setting("kscreenlockerrc", "Greeter", "WallpaperPlugin", "org.kde.color"),
            Setting("kscreenlockerrc", "Greeter/Wallpaper/org.kde.color/General", "Color", f"{red},{green},{blue}")]


def qml_types(directory) -> list[str]:
    return sorted(path.stem for path in directory.glob("*.qml") if path.stem not in ("Main", "LockScreen"))


def qmldir(types) -> str:
    return "".join(["singleton Metrics 1.0 Metrics.qml\n", *(f"{name} 1.0 {name}.qml\n" for name in types)])


def lock_metadata(shell_id: str) -> str:
    return json.dumps({"KPackageStructure": "Plasma/Shell", "KPlugin": {"Id": shell_id, "Name": "Ichor lock screen"},
                       "X-Plasma-APIVersion": "2", "X-Plasma-FallbackPackage": FALLBACK_SHELL}, indent=2) + "\n"


def lock_glyphs() -> dict[str, str]:
    spec, menus = lock(), surface("menus")
    fog, bone = spec["lock.corner_left.color.fog"], spec["lock.corner_right.button.color.bone"]
    resting, hot = menus["menus.row_item.icon_color_fog"], menus["menus.row_hover.icon_color_ivory"]
    return {
        "chev": glyph("chev", spec["lock.password.submit.color.ivory"]),
        "kbd": glyph("kbd", fog),
        **{name: glyph(name, fog) for name in {*network_table().values(), OFFLINE}},
        **{name: glyph(name, bone) for name in ("user", "moon", "power")},
        **{f"menu-{name}": glyph(name, resting) for name in ("restart", "power")},
        **{f"menu-{name}-hot": glyph(name, hot) for name in ("restart", "power")},
    }


def write_tree(target: Path, files: dict) -> None:
    for relative, content in files.items():
        (target / relative).parent.mkdir(parents=True, exist_ok=True)
        (target / relative).write_bytes(content if isinstance(content, bytes) else content.encode())


def build_lockscreen(target: Path, shell_id: str) -> None:
    shutil.rmtree(target, ignore_errors=True)
    package = target / "contents" / "lockscreen"
    types = sorted({*qml_types(GREETERS / "common"), *qml_types(GREETERS / "lockscreen")})
    files = {"metadata.json": lock_metadata(shell_id), "contents/lockscreen/qmldir": qmldir(types),
             "contents/lockscreen/Metrics.qml": qmlmetrics.singleton("Metrics", lock_metrics()),
             "contents/lockscreen/images/grain.svg": grain_svg(),
             "contents/lockscreen/images/pill-shadow.png": lock_pill_shadow()[0],
             "contents/lockscreen/images/colon-dot.png": colon_glow()[0],
             **{f"contents/lockscreen/glyphs/{name}.svg": svg for name, svg in lock_glyphs().items()}}
    write_tree(target, files)
    sources = (*(GREETERS / "common").glob("*.qml"), *(GREETERS / "lockscreen").glob("*.qml"), PANORAMA)
    for source in sources:
        shutil.copyfile(source, package / source.name)


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--reference-backdrop", nargs=3, metavar=("WIDTH", "HEIGHT", "OVERLAY"))
    group.add_argument("--grain", action="store_true")
    group.add_argument("--lockscreen", type=Path, metavar="DIR")
    group.add_argument("--lock-settings", action="store_true")
    parser.add_argument("--shell-id")
    args = parser.parse_args()
    if args.grain:
        print(grain_svg(), end="")
    elif args.lockscreen:
        build_lockscreen(args.lockscreen, args.shell_id or parser.error("--lockscreen needs --shell-id"))
    elif args.lock_settings:
        print("".join(f"{s.file}\t{s.group}\t{s.key}\t{s.value}\n" for s in lock_settings()), end="")
    else:
        width, height, overlay = args.reference_backdrop
        print(reference_backdrop_svg(int(width), int(height), overlay), end="")


if __name__ == "__main__":
    main()
