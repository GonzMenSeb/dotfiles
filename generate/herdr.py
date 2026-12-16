import argparse
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Callable

SELECTED_LAYOUT = "ichor"
UPDATES = "off"


def desktop_entry(executable: str) -> str:
    return "\n".join([
        "[Desktop Entry]",
        "Type=Application",
        "Name=Herdr",
        "Comment=Terminals and coding agents that keep running",
        f"Exec={executable}",
        "Icon=herdr-app",
        "Terminal=false",
        "Categories=Development;",
        "StartupWMClass=herdr-app",
        "",
    ])


def merge_programs(existing: dict, ours: dict) -> dict:
    current = existing.get("programs")
    return {**existing, "programs": {**(current if isinstance(current, dict) else {}), **ours["programs"]}}


def merge_settings(existing: dict) -> dict:
    return {**existing, "updates": UPDATES}


def merge_shared(existing: dict) -> dict:
    return {**existing, "layout": SELECTED_LAYOUT}


def render(data: dict) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def merge_file(path: Path, merge: Callable[[dict], dict]) -> str:
    path = Path(path)
    try:
        current = path.read_text()
    except FileNotFoundError:
        current = None
    if current is None:
        existing = {}
    else:
        try:
            existing = json.loads(current)
        except ValueError:
            return "invalid"
        if not isinstance(existing, dict):
            return "invalid"
    merged = merge(existing)
    if current is not None and merged == existing:
        return "ok"
    mode = path.stat().st_mode & 0o7777 if current is not None else 0o644
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(handle, "w") as out:
            out.write(render(merged))
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    except BaseException:
        os.unlink(temporary)
        raise
    return "created" if current is None else "changed"


def main(argv=None):
    parser = argparse.ArgumentParser()
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--desktop", metavar="EXECUTABLE")
    action.add_argument("--values", action="store_true")
    action.add_argument("--merge", choices=("programs", "settings", "shared"))
    parser.add_argument("target", nargs="?")
    parser.add_argument("programs_source", nargs="?")
    args = parser.parse_args(argv)
    if args.desktop is not None:
        sys.stdout.write(desktop_entry(args.desktop))
        return 0
    if args.values:
        sys.stdout.write(f"updates={UPDATES}\nlayout={SELECTED_LAYOUT}\n")
        return 0
    if not args.target or (args.merge == "programs") != bool(args.programs_source):
        parser.error("--merge needs TARGET, and PROGRAMS_SOURCE for programs only")
    merge = {"settings": merge_settings, "shared": merge_shared}.get(args.merge)
    if args.merge == "programs":
        ours = json.loads(Path(args.programs_source).read_text())
        merge = lambda existing: merge_programs(existing, ours)
    print(merge_file(Path(args.target), merge))
    return 0


if __name__ == "__main__":
    sys.exit(main())
