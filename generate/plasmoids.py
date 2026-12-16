import argparse
import json
import shutil
import subprocess
import tarfile
from dataclasses import dataclass
from pathlib import Path

from generate import bar

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "plasmoids"
FORK_PATCHES = SOURCES / "forks"
GLYPHS = ROOT / "icons/ichor/symbolic"

OWN = {"pager": (), "clock": (), "vitals": bar.vitals_glyphs()}
COMMON = {"IchorGlyph.qml": "contents/ui", "main.xml": "contents/config"}
LEADING_GAP_ENTRY = """    <entry name="leadingGap" type="Int">
      <default>0</default>
    </entry>
"""
DROPPED_METADATA = ("X-Plasma-NotificationAreaCategory", "X-Plasma-DBusActivationService", "X-Plasma-Provides")


@dataclass(frozen=True)
class Fork:
    source: str
    directory: str
    stock: str
    plugin: str


FORKS = {
    "network": Fork("plasma-nm-source", "applet", "org.kde.plasma.networkmanagement", "org.ichor.network"),
    "volume": Fork("plasma-pa-source", "applet", "org.kde.plasma.volume", "org.ichor.volume"),
    "power": Fork("powerdevil-source", "applets/batterymonitor", "org.kde.plasma.battery", "org.ichor.power"),
}


def plugin_id(name):
    return f"org.ichor.{name}"


def reset(destination):
    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir(parents=True)


def add_common(destination):
    for file, directory in COMMON.items():
        (destination / directory).mkdir(parents=True, exist_ok=True)
        shutil.copy(SOURCES / "common" / file, destination / directory / file)
    (destination / "contents/code").mkdir(parents=True, exist_ok=True)
    (destination / "contents/code/ichor.js").write_text(bar.qml_constants())


def build_plasmoid(name, target):
    destination = target / plugin_id(name)
    reset(destination)
    shutil.copytree(SOURCES / name, destination, dirs_exist_ok=True)
    add_common(destination)
    for glyph in OWN[name]:
        (destination / "contents/icons").mkdir(parents=True, exist_ok=True)
        shutil.copy(GLYPHS / f"{glyph}.svg", destination / "contents/icons" / f"{glyph}.svg")


def fork_metadata(text, plugin):
    metadata = json.loads(text)
    for key in DROPPED_METADATA:
        metadata.pop(key, None)
        metadata["KPlugin"].pop(key, None)
    metadata["KPlugin"]["Id"] = plugin
    metadata["KPackageStructure"] = "Plasma/Applet"
    metadata["X-Plasma-API-Minimum-Version"] = "6.0"
    return json.dumps(metadata, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def fork_config(text):
    marker = '<group name="General">'
    start = text.index(marker)
    line_end = text.index("\n", start) + 1
    return text[:line_end] + LEADING_GAP_ENTRY + text[line_end:]


def lay_out_fork(name, tarball, destination):
    fork = FORKS[name]
    reset(destination)
    add_common(destination)
    with tarfile.open(tarball) as archive:
        top = archive.getmembers()[0].name.split("/")[0]
        directory = f"{top}/{fork.directory}/"
        for member in archive.getmembers():
            relative = member.name.removeprefix(directory)
            if not member.isfile() or not member.name.startswith(directory) or "/" in relative:
                continue
            content = archive.extractfile(member).read().decode()
            if relative.endswith(".qml"):
                target = destination / "contents/ui" / relative
            elif relative == "main.xml":
                target, content = destination / "contents/config/main.xml", fork_config(content)
            elif relative == "metadata.json":
                target, content = destination / "metadata.json", fork_metadata(content, fork.plugin)
            else:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content)


def build_fork(name, tarball, target):
    destination = target / FORKS[name].plugin
    lay_out_fork(name, tarball, destination)
    subprocess.run(["patch", "-p1", "--forward", "--batch", "--no-backup-if-mismatch", "-s", "-i", str(FORK_PATCHES / f"{name}.patch")],
                   cwd=destination, check=True)


def build_all(target, tarballs=None):
    target.mkdir(parents=True, exist_ok=True)
    for name in OWN:
        build_plasmoid(name, target)
    for name, tarball in (tarballs or {}).items():
        build_fork(name, Path(tarball), target)
    return [plugin_id(name) for name in OWN] + [FORKS[name].plugin for name in (tarballs or {})]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("target", type=Path, nargs="?")
    parser.add_argument("--tarball", action="append", default=[], metavar="FORK=PATH")
    parser.add_argument("--sources", action="store_true")
    args = parser.parse_args()
    if args.sources:
        for name, fork in FORKS.items():
            print(name, fork.source)
        return
    tarballs = dict(item.split("=", 1) for item in args.tarball)
    for built in build_all(args.target, tarballs):
        print(built)


if __name__ == "__main__":
    main()
