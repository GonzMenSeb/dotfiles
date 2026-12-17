import argparse
import json
from functools import cache
from pathlib import Path

from generate import fetchmark
from generate.chart import load_surface
from generate.shellchart import FIXTURE, NERD

SCHEMA = "https://github.com/fastfetch-cli/fastfetch/raw/2.68.1/doc/json_schema.json"
ESC = "\u001b"
MARK_DIR = "~/.config/ichor/shell/fastfetch"
GROUPS = ("system", "hardware", "desktop", "work")
LAYOUTS = ("config", "compact", "text")
PERCENT_TYPES = ["num", "num-color", "bar", "bar-monochrome"]
BAR_CHARS = {"elapsed": "━", "total": "─"}
SWATCH = "▀"
RULE = "─"
TEES = ("├", "┤")
PANEL_INDENT = {"config": "fffetch.newtab.panel.indent", "text": "fffetch.text.panel.indent", "compact": "fffetch.split.right.indent"}
MARK_POSITION = {"config": "newtab", "text": "text", "compact": "split"}
COMPACT_ROWS = ("os", "uptime", "packages", "memory", "/", "/data")
USAGE_PREFIX = {"memory": "", "/": "size-", "/data": "size-"}
FOLDERS = ("/", "/data")


@cache
def spec():
    return load_surface("fffetch")


@cache
def fixture():
    return json.loads(FIXTURE.read_text())


def tint(colour):
    return "{##" + colour.lstrip("#") + "}"


def truecolor(colour, escape):
    red, green, blue = (int(colour[i:i + 2], 16) for i in (1, 3, 5))
    return f"{escape}[38;2;{red};{green};{blue}m"


def bone(text):
    return tint(spec()["fffetch.panel.row.value.color"]) + text


def fog(text):
    return tint(spec()["fffetch.panel.row.unit.color"]) + text


def separator():
    return tint(spec()["fffetch.panel.row.separator.color"]) + spec()["fffetch.panel.row.separator.text"]


def slash():
    return tint(spec()["fffetch.panel.row.slash.color"]) + spec()["fffetch.panel.row.slash.text"]


def field(prefix, name):
    return "{" + prefix + name + "}"


def usage_full(prefix):
    head = field(prefix, "percentage-bar") + "  " + field(prefix, "percentage") + "  " + field(prefix, "used")
    return bone(head) + slash() + fog(field(prefix, "total"))


def usage_compact(prefix, label):
    return bone(field(prefix, "percentage-bar") + "  " + field(prefix, "percentage") + "  ") + fog(label)


def printed(parts):
    return "".join(truecolor(colour, r"\033") + text for colour, text in parts)


def command(tool, script):
    return {"text": f"command -v {tool} >/dev/null || exit 0; {script}"}


def podman():
    s = spec()
    value, unit = s["fffetch.panel.row.value.color"], s["fffetch.panel.row.unit.color"]
    line = printed([(value, "%s"), (unit, " running"), (s["fffetch.panel.row.separator.color"], s["fffetch.panel.row.separator.text"]),
                    (value, "%s"), (unit, " images")])
    return command("podman", f"r=$(podman ps -q 2>/dev/null | wc -l); i=$(podman images -q 2>/dev/null | wc -l); printf '{line}' \"$r\" \"$i\"")


def tailnet():
    s = spec()
    up = printed([(s["fffetch.panel.row.value.color"], "%s"), (s["fffetch.panel.row.separator.color"], s["fffetch.panel.row.separator.text"]),
                  (s["fffetch.panel.row.unit.color"], s["fffetch.tailnet.up.suffix"])])
    down = printed([(s["fffetch.tailnet.down.color"], s["fffetch.tailnet.down.text"])])
    return command("tailscale", f"ip=$(tailscale ip -4 2>/dev/null | head -n 1); if [ -n \"$ip\" ]; then printf '{up}' \"$ip\"; else printf '{down}'; fi")


COMMANDS = {"podman": podman, "tailnet": tailnet}


def rows():
    return {
        "os": ("os", bone("{name} {version-id}") + separator() + fog("{arch}")),
        "kernel": ("kernel", bone("{release}")),
        "uptime": ("uptime", bone("{?days}{days}d {?}{hours}h {minutes}m")),
        "packages": ("packages", bone("{rpm}") + fog(" rpm") + separator() + bone("{flatpak-all}") + fog(" flatpak")),
        "cpu": ("cpu", bone("{name:-17}") + separator() + bone("{cores-logical}") + fog(" threads") + separator() + bone("{freq-max}")),
        "gpu": ("gpu", bone("{vendor} {name:-26}") + separator() + bone("{dedicated-total}")),
        "memory": ("memory", usage_full(USAGE_PREFIX["memory"])),
        "/": ("disk", usage_full(USAGE_PREFIX["/"])),
        "/data": ("disk", usage_full(USAGE_PREFIX["/data"])),
        "plasma": ("de", bone("{pretty-name} {version}")),
        display_key(): ("display", bone("{width}×{height}") + separator() + bone("{refresh-rate}") + fog(" Hz")
                   + "{?is-primary}" + separator() + fog("primary") + "{?}"),
        "ghostty": ("terminalfont", bone("{name}") + separator() + bone("{size}") + fog(" pt")),
        "terminal": ("terminal", bone("{pretty-name} {version}")),
        "shell": ("shell", bone("{pretty-name} {version}")),
        "podman": ("command", bone("{result}")),
        "tailnet": ("command", bone("{result}")),
    }


def compact_formats():
    return {
        "os": bone("{name} {version-id}"),
        "uptime": bone("{?days}{days}d {?}{hours}h {minutes}m"),
        "packages": bone("{rpm}") + fog(" rpm") + separator() + bone("{flatpak-all}") + fog(" flatpak"),
        **{label: usage_compact(prefix, label) for label, prefix in USAGE_PREFIX.items()},
    }


def extras(label):
    if label in COMMANDS:
        return COMMANDS[label]()
    result = {}
    if label in FOLDERS:
        result["folders"] = label
    if label in USAGE_PREFIX:
        limit = spec()["fffetch.alert.threshold.memory_or_disk"]
        result["percent"] = {"green": limit, "yellow": limit}
    return result


def title_row(indent):
    s = spec()
    bold = "bold_" if s["fffetch.panel.title.user.weight"] >= 600 else ""
    user = "{#" + bold + s["fffetch.panel.title.user.color"] + "}{user-name}{#}"
    host = "{#" + bold + s["fffetch.panel.title.host.color"] + "}{host-name}{#}"
    at = tint(s["fffetch.panel.title.at.color"]) + s["fffetch.panel.title.user_host_separator"]
    return {"type": "title", "key": " ", "format": " " * indent + user + at + host}


def palette_row(indent):
    s = spec()
    swatches = s["fffetch.panel.palette.swatches"]
    cell = SWATCH * s["fffetch.panel.palette.swatch.width"]
    gap = " " * s["fffetch.panel.palette.swatch.gap"]
    drawn = "".join(f"{ESC}[38;5;{i};48;5;{i + swatches}m{cell}{ESC}[0m{gap}" for i in range(swatches))
    return {"type": "custom", "key": " ", "format": " " * indent + drawn}


def border(layout):
    s = spec()
    column = s[PANEL_INDENT[layout]] + s["fffetch.panel.width"]
    return f"{ESC}[{column}G{tint(s['fffetch.panel.color.frame'])}{s['fffetch.panel.frame.border.left']}"


def joints(position):
    top_left, top_right, bottom_left, bottom_right = spec()["fffetch.cell.box_line.corner_chars"]
    return {"top": (top_left, top_right), "middle": TEES, "bottom": (bottom_left, bottom_right)}[position]


def rule_row(position, label=None):
    s = spec()
    width = s["fffetch.panel.width"]
    frame, name = tint(s["fffetch.panel.color.frame"]), tint(s["fffetch.panel.rule.label.color"])
    left, right = joints(position)
    if label is None:
        return {"type": "custom", "key": " ", "format": frame + left + RULE * (width - 2) + right}
    lead = RULE * s["fffetch.panel.rule.label.leading_rule"]
    tail = RULE * (width - len(lead) - len(label) - 4)
    return {"type": "custom", "key": " ", "format": f"{frame}{left}{lead} {name}{label}{frame} {tail}{right}"}


def panel_key(icon, label):
    s = spec()
    return (tint(s["fffetch.panel.color.frame"]) + s["fffetch.panel.frame.border.left"] + tint(s["fffetch.panel.row.icon.color"])
            + " " * s["fffetch.panel.row.icon.indent"] + NERD[icon] + " " * s["fffetch.panel.row.icon.gap"]
            + tint(s["fffetch.panel.row.key.color"]) + label)


def key_width():
    s = spec()
    columns_before_value = (len(s["fffetch.panel.frame.border.left"]) + s["fffetch.panel.row.icon.indent"] + 1
                            + s["fffetch.panel.row.icon.gap"] + s["fffetch.panel.key.width"] + s["fffetch.panel.row.key.gap"])
    return columns_before_value + 1


def display_key():
    return f"{{name:-{spec()['fffetch.panel.key.width'] - 1}}}"


def row_label(icon, key, layout):
    if icon == "display":
        return display_key()
    if icon == "term" and layout == "text":
        return "terminal"
    return key


def full_modules(layout):
    table, modules, seen = rows(), [], set()
    for number, group in enumerate(GROUPS):
        modules.append(rule_row("top" if number == 0 else "middle", group))
        for icon, key in fixture()["groups"][group]:
            label = row_label(icon, key, layout)
            if label in seen:
                continue
            seen.add(label)
            module, format_ = table[label]
            modules.append({"type": module, "key": panel_key(icon, label), "format": format_ + border(layout), **extras(label)})
    modules.append(rule_row("bottom"))
    s = spec()
    return [title_row(s["fffetch.panel.title.indent"]), *modules, {"type": "break"}, palette_row(s["fffetch.panel.palette.indent"])]


def compact_modules():
    s = spec()
    table, formats = rows(), compact_formats()
    icons = {label: icon for group in fixture()["groups"].values() for icon, label in group}
    modules = [title_row(0)]
    for label in COMPACT_ROWS:
        key = tint(s["fffetch.panel.row.icon.color"]) + NERD[icons[label]] + " " * s["fffetch.split.right.icon.gap"]
        modules.append({"type": table[label][0], "key": key, "format": formats[label], **extras(label)})
    return [*modules, {"type": "break"}, palette_row(s["fffetch.split.right.palette.indent"])]


def logo(layout):
    s = spec()
    cell_width, cell_height = s["fffetch.cell.width"], s["fffetch.cell.height"]
    position = MARK_POSITION[layout]
    left = s[f"fffetch.mark.{position}.position.x_px"] // cell_width
    top = s[f"fffetch.mark.{position}.position.y_px"] // cell_height
    if layout == "text":
        columns, shape = s["fffetch.braille.cols"], {"type": "file-raw", "source": f"{MARK_DIR}/ichor-mark.braille"}
    elif layout == "compact":
        columns = s["fffetch.mark.small.render.width"] // cell_width
        shape = {"type": "kitty-direct", "source": f"{MARK_DIR}/ichor-mark-small.png", "width": columns,
                 "height": s["fffetch.mark.small.render.height"] // cell_height}
    else:
        columns = s["fffetch.mark.box.cols"]
        shape = {"type": "kitty-direct", "source": f"{MARK_DIR}/ichor-mark.png", "width": columns, "height": s["fffetch.mark.box.rows"]}
    return {**shape, "padding": {"top": top, "left": left, "right": s[PANEL_INDENT[layout]] - columns - left}}


def display(layout):
    s = spec()
    hot = s["fffetch.bar.fill.color.hot"]
    result = {
        "separator": "",
        "brightColor": False,
        "size": {"ndigits": 1},
        "color": {
            "keys": s["fffetch.panel.row.key.color"],
            "title": s["fffetch.panel.title.user.color"],
            "output": s["fffetch.panel.row.value.color"],
            "separator": s["fffetch.panel.row.separator.color"],
        },
        "percent": {"type": PERCENT_TYPES, "width": s["fffetch.bar.percent.width"], "color": {"green": s["fffetch.bar.fill.color"], "yellow": hot, "red": hot}},
        "bar": {
            "char": BAR_CHARS,
            "border": None,
            "color": {"elapsed": "auto", "total": s["fffetch.bar.track.color"]},
            "width": s["fffetch.bar.width.compact" if layout == "compact" else "fffetch.bar.width.full"],
        },
    }
    if layout != "compact":
        result["key"] = {"width": key_width()}
    return result


def layouts():
    return {
        layout: {
            "$schema": SCHEMA,
            "logo": logo(layout),
            "display": display(layout),
            "modules": compact_modules() if layout == "compact" else full_modules(layout),
        }
        for layout in LAYOUTS
    }


def braille(grid):
    s = spec()
    colours = {number: truecolor(s[f"fffetch.braille.color.{number}"], ESC) for number in (1, 2, 3)}
    lines = []
    for row in grid:
        line, current = [], None
        for bits, colour in row:
            if bits == 0:
                line.append(" ")
                continue
            if colour != current:
                line.append(colours[colour])
                current = colour
            line.append(chr(0x2800 + bits))
        lines.append("".join(line) + f"{ESC}[0m")
    return "\n".join(lines) + "\n"


def write(target):
    target.mkdir(parents=True, exist_ok=True)
    for name, config in layouts().items():
        (target / f"{name}.jsonc").write_text(json.dumps(config, ensure_ascii=False, indent=1) + "\n")
    marks = fixture()["marks"]
    scale = spec()["fffetch.mark.png.width"] // marks["full"]["w"]
    (target / "ichor-mark.braille").write_text(braille(marks["braille"]["cells"]))
    (target / "ichor-mark-small.braille").write_text(braille(marks["braille_small"]["cells"]))
    (target / "ichor-mark.png").write_bytes(fetchmark.png(marks["full"], scale))
    (target / "ichor-mark-small.png").write_bytes(fetchmark.png(marks["small"], scale))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", metavar="DIR", type=Path, required=True)
    write(parser.parse_args().write)


if __name__ == "__main__":
    main()
