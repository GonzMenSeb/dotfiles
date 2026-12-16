import argparse
import json
import sys
import tomllib
from pathlib import Path

ICHOR = "ichor"


def quoted(value):
    return json.dumps(value, ensure_ascii=False)


def entry(package):
    lines = ["[[packages]]"]
    lines += [f"{key} = {quoted(value)}" for key, value in package.items() if key != "conditions"]
    for condition in package.get("conditions", []):
        lines.append("[[packages.conditions]]")
        lines += [f"{key} = {quoted(value)}" for key, value in condition.items()]
    return "\n".join(lines)


def ichor_pins(current):
    parsed = tomllib.loads(current) if current.strip() else {}
    return [(package["name"], package["conditions"][0]["value"])
            for package in parsed.get("packages", []) if package.get("comment") == ICHOR]


def merge(current, ours):
    parsed = tomllib.loads(current) if current.strip() else {}
    kept = [package for package in parsed.get("packages", []) if package.get("comment") != ICHOR]
    pinned = [{"name": name, "comment": ICHOR, "conditions": [{"key": "evr", "comparator": "=", "value": evr}]}
              for name, evr in sorted(ours)]
    return "\n\n".join([f"version = {quoted(parsed.get('version', '1.0'))}", *map(entry, kept + pinned)]) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--merge", type=Path, required=True)
    parser.add_argument("--release", nargs="+", metavar="NAME")
    parser.add_argument("--hold", action="store_true", help="add the stdin pins, keep the other Ichor pins")
    parser.add_argument("--release-all", action="store_true", help="drop every Ichor pin")
    args = parser.parse_args()
    current = args.merge.read_text() if args.merge.exists() else ""
    if args.release_all:
        ours = []
    elif args.release:
        ours = [pin for pin in ichor_pins(current) if pin[0] not in args.release]
    else:
        ours = [tuple(line.split()) for line in sys.stdin if line.strip()]
        if args.hold:
            held = {name for name, _ in ours}
            ours += [pin for pin in ichor_pins(current) if pin[0] not in held]
    sys.stdout.write(merge(current, ours))


if __name__ == "__main__":
    main()
