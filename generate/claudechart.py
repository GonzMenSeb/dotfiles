import json
import re
import subprocess
import sys
from html.parser import HTMLParser

from generate.chart import CHART, js_object, source
from generate.nvcells import declaration

OUT = CHART.parent / "spec" / "claude" / "chart-data.json"
PAGE = "terminal.html"
GLYPHS = {
    "dir": "", "branch": "", "tree": "", "up": "⇡", "dn": "⇣",
    "on": "━", "off": "─", "dot": "●", "ring": "○",
}
BOLD = "font-weight:600"


def theme_tokens():
    text = source(PAGE)
    palette = text.rindex("const K=", 0, text.index("const GROUPS="))
    program = "\n".join([
        declaration(text, "K", palette),
        declaration(text, "GROUPS"),
        "process.stdout.write(JSON.stringify(GROUPS));",
    ])
    groups = json.loads(subprocess.run(["node", "-"], input=program, capture_output=True, text=True, check=True).stdout)
    tokens = {name: colour.lower() for _, entries in groups for name, colour, _ in entries}
    bad = {name: colour for name, colour in tokens.items() if not re.fullmatch(r"#[0-9a-f]{6}", colour or "")}
    if bad:
        raise ValueError(f"theme tokens without a hex colour: {bad}")
    return tokens


def spinner_verbs():
    return js_object(PAGE, "VERBS")


def hero_tip():
    found = re.search(r"t\('Ichor tip: ',K\.fog\)\+t\('([^']*)'", source(PAGE))
    return found.group(1)


class Row(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cells = []
        self.styles = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "span":
            style = attrs.get("style", "")
            colour = re.search(r"color:(#[0-9a-fA-F]{6})", style)
            outer_colour, outer_bold = self.styles[-1] if self.styles else (None, False)
            self.styles.append((colour.group(1).lower() if colour else outer_colour, BOLD in style or outer_bold))
        elif tag == "i":
            self.add(GLYPHS[re.search(r"cc-g-(\w+)", attrs["class"]).group(1)])

    def handle_endtag(self, tag):
        if tag == "span":
            self.styles.pop()

    def handle_data(self, data):
        for char in data:
            self.add(char)

    def add(self, char):
        colour, bold = self.styles[-1] if self.styles else (None, False)
        self.cells.append([char, colour, bold])


def strip_rows(html):
    rows = []
    for body in re.findall(r'<div class="cc-r">(.*?)</div>', html, re.S):
        row = Row()
        row.feed(body)
        row.close()
        rows.append(row.cells)
    return rows


def strips():
    found = {}
    for name, html in re.findall(r"<!--sl:([a-z0-9-]+)-->(.*?)<!--/sl:\1-->", source(PAGE), re.S):
        rows = strip_rows(html)
        if found.setdefault(name, rows) != rows:
            raise ValueError(f"strip {name} is drawn differently in two places")
    return found


def chart_data():
    return {"theme_tokens": theme_tokens(), "spinner_verbs": spinner_verbs(), "hero_tip": hero_tip(), "strips": strips()}


def render(data):
    dump = lambda value: json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    strip_lines = ",\n".join(f'{dump(name)}:[\n' + ",\n".join(dump(row) for row in rows) + "\n]" for name, rows in data["strips"].items())
    members = [f'"{key}":{dump(value)}' for key, value in data.items() if key != "strips"]
    members.append('"strips":{\n' + strip_lines + "\n}")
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
