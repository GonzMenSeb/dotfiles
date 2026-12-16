import argparse
from functools import cache
from pathlib import Path

from generate.chart import load_surface
from generate.look import Setting

INCLUDE_LINE = "config-file = ?ichor/config.ghostty"
LOCAL_INCLUDE = "config-file = ?../local.ghostty"
CHROME = "ghostty.chrome."


@cache
def spec():
    return load_surface("ghostty") | load_surface("gh-splits") | load_surface("gh-chrome")


def setting(name):
    return spec()[f"gh-chrome.setting.{name}"]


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
        *(["bold-color = bright"] if setting("bold-is-bright") else []),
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


def css():
    return ""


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
    return [Setting("kwinrc", "Plugins", "slidingpopupsEnabled", "true")]


def write(target):
    files = {
        "ichor/config.ghostty": config(),
        "ichor/ichor.css": css(),
        "themes/Ichor": theme(),
        "applications/ichor-quick-terminal.desktop": desktop_entry(),
        "kwin.tsv": "".join(f"{s.file}\t{s.group}\t{s.key}\t{s.value}\n" for s in settings()),
    }
    for relative, text in files.items():
        path = target / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", required=True, metavar="DIR", type=Path)
    write(parser.parse_args().write)


if __name__ == "__main__":
    main()
