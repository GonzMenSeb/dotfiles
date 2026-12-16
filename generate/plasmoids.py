import argparse
import shutil
from pathlib import Path

from generate import bar

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "plasmoids"
GLYPHS = ROOT / "icons/ichor/symbolic"

OWN = {"pager": (), "clock": (), "vitals": bar.vitals_glyphs()}
COMMON = {"IchorGlyph.qml": "contents/ui", "main.xml": "contents/config"}


def plugin_id(name):
    return f"org.ichor.{name}"


def build_plasmoid(name, target):
    destination = target / plugin_id(name)
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(SOURCES / name, destination)
    for file, directory in COMMON.items():
        (destination / directory).mkdir(parents=True, exist_ok=True)
        shutil.copy(SOURCES / "common" / file, destination / directory / file)
    (destination / "contents/code").mkdir(parents=True, exist_ok=True)
    (destination / "contents/code/ichor.js").write_text(bar.qml_constants())
    for glyph in OWN[name]:
        (destination / "contents/icons").mkdir(parents=True, exist_ok=True)
        shutil.copy(GLYPHS / f"{glyph}.svg", destination / "contents/icons" / f"{glyph}.svg")


def build_all(target):
    target.mkdir(parents=True, exist_ok=True)
    for name in OWN:
        build_plasmoid(name, target)
    return [plugin_id(name) for name in OWN]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("target", type=Path)
    for built in build_all(parser.parse_args().target):
        print(built)


if __name__ == "__main__":
    main()
