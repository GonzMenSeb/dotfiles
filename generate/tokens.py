import json
import sys
from pathlib import Path

from generate.chart import js_object

OUT = Path(__file__).resolve().parents[1] / "spec" / "tokens.json"


def build():
    return {
        "palette": js_object("desktop.html", "P"),
        "ansi": [colour for _, colour in js_object("desktop.html", "A")],
        "icons": {
            "symbolic": js_object("desktop.html", "SET"),
            "apps": js_object("desktop.html", "AP"),
        },
    }


def main():
    text = json.dumps(build(), indent=2) + "\n"
    if "--print" in sys.argv:
        sys.stdout.write(text)
    else:
        OUT.write_text(text)


if __name__ == "__main__":
    main()
