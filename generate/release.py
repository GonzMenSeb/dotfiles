import argparse
import sys
from pathlib import Path

LOCK = Path(__file__).resolve().parents[1] / "lock"


def tested_kwins(path=LOCK / "kwin.tested"):
    return [line.strip() for line in Path(path).read_text().splitlines() if line.strip()]


def tested_kwin(path=LOCK / "kwin.tested"):
    return tested_kwins(path)[-1]


def tested_set(path=LOCK / "plasma.tested"):
    return dict(line.split() for line in Path(path).read_text().splitlines() if line.strip())


def forward_targets(tested, installed):
    return sorted(f"{name}-{evr}" for name, evr in tested.items() if name in installed and installed[name] != evr)


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--target", action="store_true", help="print the tested KWin")
    mode.add_argument("--forward", action="store_true", help="read installed 'name evr' lines, print what moves to the tested set")
    args = parser.parse_args()
    if args.target:
        print(tested_kwin())
        return
    installed = dict(line.split() for line in sys.stdin if line.strip())
    for target in forward_targets(tested_set(), installed):
        print(target)


if __name__ == "__main__":
    main()
