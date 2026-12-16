import argparse
import json
import sys

from tests.render.nvimui import run_scene


def main():
    parser = argparse.ArgumentParser(description="Run a scene given as JSON on stdin; print the painted grid as JSON.")
    parser.add_argument("--nvim", default="nvim")
    arguments = parser.parse_args()
    sys.stdout.write(run_scene(json.load(sys.stdin), arguments.nvim).to_json())


if __name__ == "__main__":
    main()
