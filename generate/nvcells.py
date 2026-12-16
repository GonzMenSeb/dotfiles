import json
import re
import subprocess
import sys

from generate.chart import CHART, source

OUT = CHART.parent / "spec" / "nvim" / "chart-data.json"
PAGE = "terminal.html"
TAB_WIDTH = 4

REPORT = r"""
const hero = [], columns = [];
for (let n = HERO_FIRST; n < HERO_FIRST + HERO_ROWS && n <= GO.length; n++) {
  const cells = [], at = [];
  let col = 0;
  for (const [cls, text] of tok(GO[n - 1], 'go', GOOV[n])) {
    for (const ch of text.replace(/\t/g, ' '.repeat(TAB_WIDTH))) {
      if (/\S/.test(ch)) { cells.push([ch, cls]); at.push(col); }
      col++;
    }
  }
  hero.push(cells); columns.push(at);
}
process.stdout.write(JSON.stringify({
  go: GO, go_overrides: GOOV, tree: TREE, hero, columns,
  sets: {mods: [...L.go.mods].sort(), types: [...L.go.types].sort()},
  state: {first: heroEd.first, rows: heroEd.rows, cursor: heroEd.cur, diagnostics: heroEd.diag, git: heroEd.git, scope: heroEd.scope},
  syntax: SYNTAX, diff_rows: DIFF, grep_rows: GREP,
}));
"""


def literal(text, start):
    depth, quote, i = 0, None, start
    while i < len(text):
        char = text[i]
        if quote:
            if char == "\\":
                i += 1
            elif char == quote:
                quote = None
        elif char in "'\"":
            quote = char
        elif char in "[{":
            depth += 1
        elif char in "]}":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
        i += 1
    raise ValueError(f"unterminated literal at {start}")


def declaration(text, name, after=0):
    found = re.compile(rf"const {name}=").search(text, after)
    if not found:
        raise KeyError(name)
    return f"const {name}=" + literal(text, found.end()) + ";"


def class_colours(text):
    start = text.index("/* tokens */")
    block = text[start:text.index("}", text.index(".nv-sel", start))]
    colours = {}
    for selectors, colour in re.findall(r"((?:\.nv-\w+,?)+)\{color:(#[0-9a-fA-F]{6})", block):
        for name in re.findall(r"\.nv-(\w+)", selectors):
            colours[name] = colour.lower()
    return colours


def syntax_rows(rows):
    return [{"groups": re.split(r",\s*", re.sub(r"\s*\([^)]*\)", "", row[0])), "hex": row[2]} for row in rows]


def chart_data():
    text = source(PAGE)
    tokenizer = text[text.index("const S=a=>"):text.index("const hlLine")]
    hero = re.search(r"const heroEd=\{lines:GO,lang:'go',first:(\d+),rows:(\d+)", text)
    after_diff = text.index("const DF=")
    after_syntax = text.index("/* ---------- syntax table")
    program = "\n".join([
        f"const HERO_FIRST={hero.group(1)},HERO_ROWS={hero.group(2)},TAB_WIDTH={TAB_WIDTH};",
        tokenizer,
        declaration(text, "GO"),
        declaration(text, "GOOV"),
        declaration(text, "TREE"),
        declaration(text, "heroEd"),
        re.search(r"^L\.go\.mods\.add\('[^']*'\);", text, re.M).group(),
        declaration(text, "R", after_diff).replace("const R=", "const DIFF=", 1),
        declaration(text, "RES", after_diff).replace("const RES=", "const GREP=", 1),
        declaration(text, "R", after_syntax).replace("const R=", "const SYNTAX=", 1),
        REPORT,
    ])
    reported = json.loads(subprocess.run(["node", "-"], input=program, capture_output=True, text=True, check=True).stdout)
    colours = class_colours(text)
    return {
        "go": reported["go"],
        "go_overrides": reported["go_overrides"],
        "tree": reported["tree"],
        "hero_cells": [[[ch, colours[cls]] for ch, cls in line] for line in reported["hero"]],
        "hero_columns": reported["columns"],
        "sets": reported["sets"],
        "hero_state": reported["state"],
        "syntax_rows": syntax_rows(reported["syntax"]),
        "diff_rows": reported["diff_rows"],
        "grep_rows": reported["grep_rows"],
    }


def render(data):
    dump = lambda value: json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    members = []
    for key, value in data.items():
        if isinstance(value, list):
            members.append(f'"{key}":[\n' + ",\n".join(dump(item) for item in value) + "\n]")
        else:
            members.append(f'"{key}":{dump(value)}')
    return "{\n" + ",\n".join(members) + "\n}\n"


def main():
    text = render(chart_data())
    if "--write" in sys.argv:
        OUT.parent.mkdir(exist_ok=True)
        OUT.write_text(text)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
