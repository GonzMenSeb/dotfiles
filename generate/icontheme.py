import argparse
import configparser
import os
import shutil
from pathlib import Path

from generate import symbolic
from generate.chart import CHART

APP_TILES = {
    "term": ["com.mitchellh.ghostty"],
    "folder": ["org.kde.dolphin", "system-file-manager"],
    "globe": ["firefox", "org.mozilla.firefox"],
    "code": ["vscode", "com.visualstudio.code", "visual-studio-code"],
    "hash": ["com.slack.Slack", "slack"],
    "chat": ["com.discordapp.Discord", "discord"],
    "waves": ["com.spotify.Client", "spotify-client", "spotify"],
    "pad": ["steam", "com.valvesoftware.Steam"],
    "gem": ["md.obsidian.Obsidian", "obsidian"],
    "pen": ["kate", "org.kde.kate"],
    "pulse": ["utilities-system-monitor", "ksysguard", "ksysguardd"],
    "sliders": ["preferences-system", "systemsettings"],
    "crop": ["spectacle", "accessories-screenshot-tool"],
    "image": ["gwenview", "org.kde.gwenview"],
    "doc": ["okular", "org.kde.okular", "graphics-viewer-document"],
}
FOLDERS = ["folder", "inode-directory", "folder-open", "user-home", "user-desktop", "folder-documents", "folder-download",
           "folder-downloads", "folder-music", "folder-pictures", "folder-videos", "folder-templates", "folder-public",
           "folder-publicshare", "folder-temp", "folder-remote", "folder-network", "folder-cloud", "stock_folder"]
EXTENSIONS = (".svg", ".png", ".xpm")
SCALABLE = {"Size": "48", "MinSize": "8", "MaxSize": "512", "Type": "Scalable"}
SYMBOLIC = "symbolic"


class IndexTheme(configparser.ConfigParser):
    def __init__(self):
        super().__init__(interpolation=None, strict=False)

    def optionxform(self, optionstr):
        return optionstr


def read_index(path):
    parser = IndexTheme()
    parser.read(path, encoding="utf-8")
    return parser


def theme_chain(base, roots):
    chain, pending = [], [base]
    while pending:
        name = pending.pop(0)
        if name in (theme for theme, _ in chain):
            continue
        path = next((root / name for root in roots if (root / name / "index.theme").exists()), None)
        if path is None:
            continue
        chain.append((name, path))
        inherits = read_index(path / "index.theme")["Icon Theme"].get("Inherits", "")
        pending += [parent for parent in inherits.split(",") if parent]
    return chain


def inherited_icons(chain):
    indexes = {name: read_index(path / "index.theme") for name, path in chain}
    icons = {}
    for name, path in chain:
        for directory in indexes[name]["Icon Theme"].get("Directories", "").split(","):
            folder = path / directory
            if not directory or not folder.is_dir():
                continue
            for file in sorted(folder.iterdir()):
                if file.suffix in EXTENSIONS and icons.setdefault(file.stem, (name, {}))[0] == name:
                    icons[file.stem][1].setdefault(directory, file)
    return {stem: (theme, files, indexes[theme]) for stem, (theme, files) in icons.items()}


def captured(name, shipped):
    base = name.removesuffix("-symbolic")
    if base != name and base in shipped and shipped[base][0] == SYMBOLIC:
        return False
    parts = name.split("-")
    return name not in shipped and any("-".join(parts[:i]) in shipped for i in range(1, len(parts)))


def build(target, icons, base, roots):
    if target.exists():
        shutil.rmtree(target)
    shipped = {}
    for glyph, names in APP_TILES.items():
        shipped |= {name: ("apps/scalable", (icons / "apps" / f"{glyph}.svg").read_text()) for name in names}
    shipped |= {name: ("places/scalable", (icons / "places" / "folder.svg").read_text()) for name in FOLDERS}
    for glyph, (inner, colour) in symbolic.glyphs().items():
        svg = symbolic.themed(inner, colour)
        shipped |= {name: (SYMBOLIC, svg) for name in (glyph, *symbolic.NAMES.get(glyph, ()))}
    for name, (directory, svg) in sorted(shipped.items()):
        (target / directory).mkdir(parents=True, exist_ok=True)
        (target / directory / f"{name}.svg").write_text(svg)

    sections = {"apps/scalable": {"Context": "Applications", **SCALABLE}, "places/scalable": {"Context": "Places", **SCALABLE},
                SYMBOLIC: {"Size": "16", "MinSize": "8", "MaxSize": "512", "Type": "Scalable"}}
    for name, (theme, files, index) in sorted(inherited_icons(theme_chain(base, roots)).items()):
        if not captured(name, shipped):
            continue
        for directory, file in sorted(files.items()):
            mirror = f"inherited/{theme}/{directory}"
            (target / mirror).mkdir(parents=True, exist_ok=True)
            os.symlink(file, target / mirror / file.name)
            sections[mirror] = dict(index[directory]) if index.has_section(directory) else {}

    lines = ["[Icon Theme]", "Name=Ichor", "Comment=Ichor app tiles and chart glyphs over Papirus-Dark",
             f"Inherits={base},hicolor", "FollowsColorScheme=true", "Directories=" + ",".join(sections)]
    for directory, keys in sections.items():
        lines += ["", f"[{directory}]", *(f"{key}={value}" for key, value in keys.items())]
    (target / "index.theme").write_text("\n".join(lines) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("target", type=Path)
    parser.add_argument("--base", default="Papirus-Dark")
    parser.add_argument("--roots", type=Path, nargs="+", default=[Path("/usr/local/share/icons"), Path("/usr/share/icons")])
    args = parser.parse_args()
    build(args.target, CHART.parent / "icons" / "ichor", args.base, args.roots)


if __name__ == "__main__":
    main()
