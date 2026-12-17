import re
from typing import NamedTuple

SGR = re.compile(r"\x1b\[([0-9;]*)m")


class Cell(NamedTuple):
    ch: str
    fg: str | None
    bold: bool


def parse(text):
    fg, bold = None, False
    rows = []
    for line in text.splitlines():
        cells, at = [], 0
        for found in SGR.finditer(line):
            cells.extend(Cell(ch, fg, bold) for ch in line[at:found.start()])
            at = found.end()
            codes = [int(code or 0) for code in found.group(1).split(";")]
            while codes:
                code = codes.pop(0)
                if code == 0:
                    fg, bold = None, False
                elif code == 1:
                    bold = True
                elif code == 22:
                    bold = False
                elif code == 39:
                    fg = None
                elif code == 38 and codes[:1] == [2] and len(codes) >= 4:
                    fg = "#%02x%02x%02x" % tuple(codes[1:4])
                    del codes[:4]
                else:
                    raise ValueError(f"unsupported SGR code {code} in {found.group()!r}")
        cells.extend(Cell(ch, fg, bold) for ch in line[at:])
        rows.append(cells)
    return rows


def differences(expected, text):
    printed = parse(text)
    if len(printed) != len(expected):
        return [f"{len(printed)} rows, the chart has {len(expected)}"]
    found = []
    for number, (wanted_row, cells) in enumerate(zip(expected, printed)):
        if len(cells) != len(wanted_row):
            found.append(f"row {number}: {len(cells)} cells, the chart has {len(wanted_row)}")
            continue
        for column, ((char, fg, bold), cell) in enumerate(zip(wanted_row, cells)):
            shown = (cell.ch,) if char == " " else (cell.ch, cell.fg, cell.bold)
            wanted = (char,) if char == " " else (char, fg, bold)
            if shown != wanted:
                found.append(f"row {number} column {column}: {shown} instead of {wanted}")
    return found
