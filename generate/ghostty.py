import argparse
import re
from functools import cache
from pathlib import Path

from generate.chart import load_surface, source
from generate.launcher import busctl_keys, key_code
from generate.look import Setting

INCLUDE_LINE = "config-file = ?ichor/config.ghostty"
LOCAL_INCLUDE = "config-file = ?../local.ghostty"
CHROME = "ghostty.chrome."
SPLITS = "gh-splits."
ABBREVIATIONS = (("gc.", CHROME), ("gs.", SPLITS))
PLACEHOLDER = re.compile(r"\{([^{}]+)\}")
DATA_URL = re.compile(r'url\("(data:image/svg\+xml,[^"]*)"\)')
NEW_TAB_RULE = "[data-page=term] .tb::before"
RIGHT_BUTTONS_RULE = "[data-page=term] .tb .wb::before"
TAB_CLOSE_RULE = ".tabs>div.on::before,.tabs>div.hv::before"
SEPARATOR_RULE = ".tabs>div:not(.on):not(.hv)+div:not(.on):not(.hv)::before"
RING_BUTTONS = ("minimize", "maximize", "close")
TERMINAL_SERVICE = "com.mitchellh.ghostty.desktop"
TERMINAL_EXEC = "ghostty --gtk-single-instance=true"
TERMINAL_SHORTCUT = "Ctrl+Alt+T"
KONSOLE_SERVICE = "org.kde.konsole.desktop"


@cache
def spec():
    return load_surface("ghostty") | load_surface("gh-splits") | load_surface("gh-chrome")


def setting(name):
    return spec()[f"gh-chrome.setting.{name}"]


def bold_colour():
    return load_surface("htop")["htop.term.fg.bold"]


def flag(value):
    return "true" if value else "false"


def keybind_trigger(shortcut):
    return shortcut.lower()


def theme():
    palette = [f"palette = {n}={next(v for k, v in spec().items() if k.startswith(f'ghostty.ansi.{n}.'))}" for n in range(16)]
    return "\n".join([
        *palette,
        f"background = {spec()[CHROME + 'win.background.void']}",
        f"foreground = {spec()[CHROME + 'term.color']}",
        f"cursor-color = {spec()[CHROME + 'cursor.background.art']}",
        f"cursor-text = {spec()[CHROME + 'cursor.text-color.void']}",
        f"selection-background = {spec()[CHROME + 'selection.background.clot']}",
        f"selection-foreground = {spec()[CHROME + 'selection.text-color.ivory']}",
    ]) + "\n"


def integration_features():
    features = [item.strip() for item in setting("shell-integration-features").split(",")]
    return ",".join("no-title" if item == "title" else item for item in features)


def config():
    lines = [
        f"theme = {setting('theme')}",
        *theme().splitlines(),
        'font-family = ""',
        f"font-family = {setting('font-family')}",
        f"font-size = {setting('font-size')}",
        f"adjust-cell-height = {setting('adjust-cell-height')}",
        *([f"bold-color = {bold_colour()}"] if setting("bold-is-bright") else []),
        f"background-opacity = {setting('background-opacity')}",
        f"background-blur = {flag(setting('background-blur'))}",
        f"window-padding-x = {setting('window-padding-x')}",
        f"window-padding-y = {setting('window-padding-y')}",
        f"window-padding-balance = {flag(setting('window-padding-balance'))}",
        f"cursor-style = {setting('cursor-style')}",
        f"cursor-style-blink = {flag(setting('cursor-style-blink'))}",
        f"shell-integration-features = {integration_features()}",
        f"window-decoration = {setting('window-decoration')}",
        f"gtk-toolbar-style = {setting('gtk-toolbar-style')}",
        f"window-show-tab-bar = {setting('window-show-tab-bar')}",
        f"gtk-wide-tabs = {flag(setting('gtk-wide-tabs'))}",
        "window-theme = ghostty",
        f"window-titlebar-background = {setting('window-titlebar-background.crypt')}",
        f"gtk-custom-css = {setting('gtk-custom-css')}",
        f"unfocused-split-opacity = {setting('unfocused-split-opacity')}",
        f"split-divider-color = {setting('split-divider-color.seam')}",
        f"quick-terminal-position = {setting('quick-terminal-position')}",
        f"quick-terminal-size = {setting('quick-terminal-size')}%",
        f"keybind = {keybind_trigger(spec()['gh-splits.shortcut.tab-overview'])}=toggle_tab_overview",
        LOCAL_INCLUDE,
    ]
    return "\n".join(lines) + "\n"


def chart_rule(selector):
    return re.search(re.escape(selector) + r"\{([^}]*)\}", source("terminal.html")).group(1)


def data_uri(svg):
    return "data:image/svg+xml," + svg.replace("%", "%25").replace("<", "%3C").replace(">", "%3E").replace("#", "%23")


def ring_glyph(name, colour):
    size, stroke = spec()[CHROME + "buttons.glyph.size"], spec()[CHROME + "buttons.glyph.stroke"]
    shape = spec()[CHROME + f"buttons.glyph.{name}"]
    shape = (shape if shape.startswith("<") else f'<path d="{shape}"/>').replace('"', "'")
    return data_uri(f"<svg xmlns='http://www.w3.org/2000/svg' width='{size}' height='{size}' viewBox='0 0 24 24' fill='none' "
                    f"stroke='{colour}' stroke-width='{stroke}' stroke-linecap='round' stroke-linejoin='round'>{shape}</svg>")


@cache
def glyphs():
    new_tab, right, close = (DATA_URL.findall(chart_rule(rule)) for rule in (NEW_TAB_RULE, RIGHT_BUTTONS_RULE, TAB_CLOSE_RULE))
    ivory = spec()[CHROME + "buttons.hover.glyph.ivory"]
    return {
        "new-tab": new_tab[0],
        "split-arrow": new_tab[1],
        "overview": right[0],
        "menu": right[1],
        "tab-close": close[0],
        **{f"ring-{name}-ivory": ring_glyph(name, ivory) for name in RING_BUTTONS},
    }


def plus_x():
    return int(re.search(r"\)\s+(\d+)px 50%/", chart_rule(NEW_TAB_RULE)).group(1))


def divider_height():
    return int(re.search(r"linear-gradient\([^)]*\)\s+\d+px 50%/1px (\d+)px", chart_rule(NEW_TAB_RULE)).group(1))


def separator_size():
    width, height = re.search(r"width:(\d+)px;height:(\d+)px", chart_rule(SEPARATOR_RULE)).groups()
    return int(width), int(height)


def lookup(name):
    for short, full in ABBREVIATIONS:
        if name.startswith(short):
            return spec()[full + name[len(short):]]
    return spec()[name]


def number(value):
    return str(int(value)) if value == int(value) else str(value)


def last_layer(shadow):
    depth, start = 0, 0
    for index, char in enumerate(shadow):
        depth += {"(": 1, ")": -1}.get(char, 0)
        if char == "," and depth == 0:
            start = index + 1
    return shadow[start:]


def render(value):
    if callable(value):
        return value(lookup)
    return PLACEHOLDER.sub(lambda m: f'url("{glyphs()[m.group(1)[2:]]}")' if m.group(1).startswith("g:") else str(lookup(m.group(1))), value)


def placed(glyph, size, position="center"):
    return {"background-image": f"{{g:{glyph}}}", "background-position": position, "background-size": size,
            "background-repeat": "no-repeat"}


def active_line(colour):
    left, right = "{gc.tab.active.line.left}px", "{gc.tab.active.line.right}px"
    edge = f"calc(100% - {right})"
    return f"linear-gradient(to right, transparent {left}, {colour} {left}, {colour} {edge}, transparent {edge})"


def ring_states():
    fills = {"minimize": "{gc.buttons.hover.background.smoke}", "maximize": "{gc.buttons.hover.background.smoke}",
             "close": "{gc.buttons.close-hover.background.blood}"}
    pressed = "{gc.buttons.pressed.background.ox}"
    return [(f"windowcontrols > button.{name}:{state}",
             {"background-color": fill, "border-color": fill, **placed(f"ring-{name}-ivory", "{gc.buttons.glyph.size}px")})
            for name in RING_BUTTONS for state, fill in (("hover", fills[name]), ("active", pressed))]


HEADER_START_LEAD = 5
HIDDEN = {"opacity": "0"}
HOVER_FILL = {"background-color": "{gs.button-hover.background}", "border-radius": "{gs.button-hover.radius}px"}
SPLIT_PART = {"min-height": "{gc.newtab-button.height}px", "padding": "0", "margin": "0"}
RING_INNER = lambda v: number(v("gc.buttons.ring.size") - 2 * v("gc.buttons.ring.border"))
RIGHT_BUTTON = {"min-height": "{gc.right-buttons.height}px", "min-width": lambda v: f"{number(v('gc.right-buttons.width') / 2)}px"}

RULES = [
    ("window.csd", {"--window-radius": "{gc.win.radius}px", "box-shadow": "{gc.win.shadow}", "outline": "none"}),
    ("window.csd:backdrop", {"box-shadow": "{gc.win.unfocused.shadow}"}),
    ("toolbarview > .top-bar .collapse-spacing", {"padding": "0"}),
    ("toolbarview > .top-bar headerbar", {
        "min-height": "{gc.header.height}px", "padding": "{gc.header.padding}",
        "background": "{gc.header.background.crypt}", "box-shadow": "none"}),
    ("headerbar > windowhandle > box", {"padding": "0", "min-height": "{gc.header.height}px"}),
    ("headerbar .title", {"font": "{gc.title.font-weight} {gc.title.font-size}px {gc.font.ui}", "color": "{gc.title.color.bone}"}),
    ("window:backdrop headerbar .title", {"color": "{gc.title.unfocused.color.mute}"}),
    ("windowcontrols", {"border-spacing": "{gc.buttons.gap}px"}),
    ("windowcontrols > .icon", {"min-width": "0", "min-height": "0", "margin": "0", "padding": "0", "-gtk-icon-size": "0", **HIDDEN}),
    ("windowcontrols > button", {
        "min-width": lambda v: f"{RING_INNER(v)}px", "min-height": lambda v: f"{RING_INNER(v)}px", "padding": "0",
        "margin": lambda v: f"{number((v('gc.header.height') - v('gc.buttons.ring.size')) / 2)}px 0",
        "border-radius": "50%", "border": "{gc.buttons.ring.border}px solid {gc.buttons.ring.color.fog}",
        "background": "none", "box-shadow": "none"}),
    ("windowcontrols > button > image", {**HIDDEN, "padding": "0", "min-width": "0", "min-height": "0", "-gtk-icon-size": "0"}),
    *ring_states(),
    ("window:backdrop windowcontrols > button", {"border-color": "{gc.buttons.unfocused.ring.seam}"}),
    ("headerbar splitbutton", {
        "min-width": "{gc.newtab-button.width}px", "min-height": "{gc.newtab-button.height}px",
        "border-radius": "{gc.newtab-button.radius}px", "margin-left": f"-{HEADER_START_LEAD}px"}),
    ("headerbar splitbutton > button", {
        **placed("new-tab", "{gc.newtab-button.plus.size}px", lambda v: f"{plus_x()}px 50%"), **SPLIT_PART,
        "min-width": "{gc.newtab-button.divider.x}px"}),
    ("headerbar splitbutton image", HIDDEN),
    ("headerbar splitbutton arrow", HIDDEN),
    ("headerbar splitbutton > separator", {
        "min-width": lambda v: f"{separator_size()[0]}px", "min-height": lambda v: f"{divider_height()}px",
        "background": "{gc.newtab-button.divider.color}"}),
    ("headerbar splitbutton > menubutton > button", {
        **placed("split-arrow", "{gc.newtab-button.arrow.size}px"), **SPLIT_PART,
        "min-width": lambda v: f"{number(v('gc.newtab-button.width') - v('gc.newtab-button.divider.x') - separator_size()[0])}px"}),
    ("headerbar box.end > box > button", {**RIGHT_BUTTON, **placed("overview", "{gc.right-buttons.overview.size}px")}),
    ("headerbar box.end > box > menubutton > button", {**RIGHT_BUTTON, **placed("menu", "{gc.right-buttons.menu.size}px")}),
    ("headerbar box.end > box > button image", HIDDEN),
    ("headerbar box.end > box > menubutton > button image", HIDDEN),
    ("headerbar splitbutton:hover", HOVER_FILL),
    ("headerbar box.end > box > button:hover", HOVER_FILL),
    ("headerbar box.end > box > menubutton > button:hover", HOVER_FILL),
    ("window:backdrop headerbar splitbutton", {"opacity": "{gc.unfocused.header-buttons.opacity}"}),
    ("window:backdrop headerbar box.end > box > button", {"opacity": "{gc.unfocused.header-buttons.opacity}"}),
    ("window:backdrop headerbar box.end > box > menubutton", {"opacity": "{gc.unfocused.header-buttons.opacity}"}),
    ("toolbarview > .top-bar:backdrop > windowhandle", {"filter": "none"}),
    ("tabbar .box", {
        "min-height": "{gc.tabbar.height}px", "padding": "{gc.tabbar.padding}", "background": "{gc.tabbar.background.crypt}",
        "box-shadow": "{gc.tabbar.bottom-line}"}),
    ("tabbar tabbox", {"padding": "0", "min-height": "{gc.tabbar.height}px"}),
    ("toolbarview > .top-bar .collapse-spacing tabbar tabbox", {"padding": "0"}),
    ("tabbar tabbox > tabboxchild", {"border-radius": "{gc.tab.radius}"}),
    ("tabbar tab", {
        "min-width": "{gc.tab.min-width}px", "padding": "{gc.tab.padding}",
        "font": "{gc.tab.font.weight} {gc.tab.font.size}px {gc.font.ui}", "color": "{gc.tab.color.fog}",
        "border-radius": "{gc.tab.radius}", "background": "none"}),
    ("tabbar tab:hover", {
        "background-color": "{gc.tab.hover.background.ash}", "color": "{gc.tab.hover.color.bone}",
        "border-radius": "{gc.tab.hover.radius}"}),
    ("tabbar tab:selected", {
        "background-color": "{gc.tab.active.background.void}", "color": "{gc.tab.active.color.ivory}",
        "font-weight": "{gc.tab.active.font-weight}", "background-image": active_line("{gc.tab.active.line.color.art}"),
        "background-size": "100% {gc.tab.active.line.height}px", "background-position": "top", "background-repeat": "no-repeat"}),
    ("window:backdrop tabbar tab:selected", {
        "color": "{gc.tab.unfocused.active-color.bone}",
        "background-image": active_line("{gc.tab.unfocused.active-line.mute}")}),
    ("tabbox > separator", {
        "min-width": lambda v: f"{separator_size()[0]}px", "min-height": lambda v: f"{separator_size()[1]}px",
        "margin-top": "{gc.tab.separator.top}px", "background": "{gc.tab.separator.color.seam}"}),
    ("tab button.tab-close-button", {
        "min-width": "{gc.tab.close.size}px", "min-height": "{gc.tab.close.size}px", "margin-right": "{gc.tab.close.right}px",
        "border-radius": "50%", **placed("tab-close", "{gc.tab.close.glyph.size}px")}),
    ("tab button.tab-close-button > image", HIDDEN),
    ("popover.menu > contents > stack > box, popover.menu > contents > scrolledwindow > viewport > stack > box", {"padding": "0"}),
    ("popover.menu > contents", {
        "background": "{gs.menu.background.gmenu}", "border-radius": "{gs.menu.radius}px", "padding": "{gs.menu.padding}px",
        "border": "{gs.menu.border}", "box-shadow": "{gs.menu.shadow}",
        "backdrop-filter": "blur({gs.menu.blur}px) saturate({gs.menu.saturate}%)",
        "min-width": lambda v: f"{number(v('gs.menu.width') - 2 * v('gs.menu.padding'))}px"}),
    ("popover.menu modelbutton", {
        "min-height": "{gs.menu.item.height}px", "padding": "{gs.menu.item.padding}", "border-radius": "{gs.menu.item.radius}px",
        "font-size": "{gs.menu.item.font-size}px", "font-family": "{gs.menu.item.font-family}",
        "color": "{gs.menu.item.color.bone}"}),
    ("popover.menu modelbutton:hover", {
        "background": "{gs.menu.item.hover.background}", "color": "{gs.menu.item.hover.color.ivory}"}),
    ("popover.menu modelbutton accelerator", {
        "color": "{gs.menu.shortcut.color.mute}", "font-size": "{gs.menu.shortcut.font.size}px"}),
    ("popover.menu modelbutton:hover accelerator", {"color": "{gs.menu.item.hover.shortcut.color.fog}"}),
    ("taboverview > .overview", {"background": "{gs.overview.background}"}),
    ("taboverview searchbar entry", {
        "background": "{gs.overview.search.background.ash}", "border": "1px solid {gs.overview.search.border.seam}",
        "border-radius": "{gs.overview.search.radius}px", "min-height": "{gs.overview.search.height}px",
        "color": "{gs.overview.search.color.mute}", "font-size": "{gs.overview.search.font-size}px"}),
    ("taboverview tabthumbnail .card", {
        "border-radius": "{gs.overview.card.thumb.radius}px", "background": "{gs.overview.card.thumb.background}",
        "box-shadow": "{gs.overview.card.thumb.shadow}"}),
    ("taboverview tabgridchild:focus .card", {
        "outline": "none", "box-shadow": lambda v: (f"{last_layer(v('gs.overview.card.thumb.shadow'))}, "
                                 f"0 0 0 4px {v('gs.overview.card.selected.ring.color.art')}, "
                                 f"0 0 0 2px {v('gs.overview.card.selected.ring.gap-color')}")}),
    ("taboverview tabthumbnail .tab-title", {
        "font-size": "{gs.overview.card.title.font-size}px", "color": "{gs.overview.card.title.color.fog}"}),
    ("taboverview tabgridchild:focus .tab-title", {
        "color": "{gs.overview.card.selected.title.color.ivory}", "font-weight": "{gs.overview.card.selected.title.font-weight}"}),
    ("taboverview .new-tab-button", {
        "min-height": "{gs.overview.new-tab.height}px", "padding": "{gs.overview.new-tab.padding}",
        "border-radius": "{gs.overview.new-tab.radius}px", "background": "{gs.overview.new-tab.background.blood}",
        "color": "{gs.overview.new-tab.color.ivory}",
        "font": "{gs.overview.new-tab.font.weight} {gs.overview.new-tab.font.size}px {gc.font.ui}",
        "box-shadow": "{gs.overview.new-tab.shadow}", "margin-bottom": "{gs.overview.new-tab.bottom}px"}),
]


def css():
    return "\n".join(
        f"{selector} {{\n" + "".join(f"  {name}: {render(value)};\n" for name, value in properties.items()) + "}\n"
        for selector, properties in RULES)


def desktop_entry():
    return "\n".join([
        "[Desktop Entry]",
        "Type=Application",
        "Name=Ichor quick terminal",
        "Exec=ghostty +toggle-quick-terminal",
        "NoDisplay=true",
        f"X-KDE-Shortcuts={spec()['gh-splits.shortcut.quick-terminal']}",
    ]) + "\n"


def settings():
    return [
        Setting("kwinrc", "Plugins", "slidingpopupsEnabled", "true"),
        Setting("kdeglobals", "General", "TerminalApplication", TERMINAL_EXEC),
        Setting("kdeglobals", "General", "TerminalService", TERMINAL_SERVICE),
        Setting("kglobalshortcutsrc", f"services/{KONSOLE_SERVICE}", "_launch", "none"),
    ]


def terminal_code():
    return key_code(TERMINAL_SHORTCUT)


def terminal_keys():
    return busctl_keys([terminal_code()])


def write(target):
    files = {
        "ichor/config.ghostty": config(),
        "ichor/ichor.css": css(),
        "themes/Ichor": theme(),
        "applications/ichor-quick-terminal.desktop": desktop_entry(),
        "settings.tsv": "".join(f"{s.file}\t{s.group}\t{s.key}\t{s.value}\n" for s in settings()),
    }
    for relative, text in files.items():
        path = target / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


def main():
    parser = argparse.ArgumentParser()
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--write", metavar="DIR", type=Path)
    choice.add_argument("--terminal-code", action="store_true")
    choice.add_argument("--terminal-keys", action="store_true")
    args = parser.parse_args()
    if args.write:
        write(args.write)
    elif args.terminal_code:
        print(terminal_code())
    else:
        print(terminal_keys())


if __name__ == "__main__":
    main()
