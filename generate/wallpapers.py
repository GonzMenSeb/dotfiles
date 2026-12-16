import argparse
import json
import re
import shutil
from pathlib import Path

from generate.chart import CHART, load_surface

ORIGINALS = CHART.parent / "wallpapers"
SIZE = "3840x2160"
NAME_KEY = re.compile(r"wallpapers\.wallpaper\.([a-z0-9-]+)\.name")
COUNT_KEYS = ("wallpapers.originals.count", "wallpapers.rose.versions", "wallpapers.mathematics.count")


def names():
    spec = load_surface("wallpapers")
    found = {match[1]: value for key, value in spec.items() if (match := NAME_KEY.fullmatch(key))}
    expected = sum(spec[key] for key in COUNT_KEYS)
    if len(found) != expected:
        raise ValueError(f"the spec counts {expected} wallpapers but names {len(found)}")
    return found


def package_name(wallpaper):
    return f"ichor-{wallpaper}"


def original(wallpaper, directory=ORIGINALS):
    return directory / f"ichor-{wallpaper}-{SIZE}.jpg"


def build(target, originals=ORIGINALS):
    if target.exists():
        shutil.rmtree(target)
    for wallpaper, name in names().items():
        package = target / package_name(wallpaper)
        (package / "contents" / "images").mkdir(parents=True)
        shutil.copyfile(original(wallpaper, originals), package / "contents" / "images" / f"{SIZE}.jpg")
        metadata = {"KPlugin": {"Id": package_name(wallpaper), "Name": name}}
        (package / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=4) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("target", type=Path)
    build(parser.parse_args().target)


if __name__ == "__main__":
    main()
