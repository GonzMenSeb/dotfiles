import json
import re
from typing import Any
from pathlib import Path

CHART = Path(__file__).resolve().parents[1] / "chart"


def source(file):
    return (CHART / file).read_text()


def line_of(file, snippet):
    return [number for number, line in enumerate(source(file).splitlines(), 1) if snippet in line]


def js_object(file: str, name: str) -> Any:
    text = source(file)
    match = re.search(rf"^const {re.escape(name)}=", text, re.M)
    if not match:
        raise KeyError(f"no const {name} in {file}")
    return _Literal(text, match.end(), lambda ident: js_object(file, ident)).value()


class _Literal:
    def __init__(self, text, pos, resolve):
        self.text, self.pos, self.resolve = text, pos, resolve

    def value(self):
        result = self._term()
        while self._peek() == "+":
            self.pos += 1
            result += self._term()
        return result

    def _term(self):
        char = self._peek()
        if char == "{":
            return self._object()
        if char == "[":
            return self._array()
        if char in "'\"":
            return self._string(char)
        number = re.compile(r"-?\d+(\.\d+)?").match(self.text, self.pos)
        if number:
            self.pos = number.end()
            return float(number.group()) if number.group(1) else int(number.group())
        ident = re.compile(r"[A-Za-z_$][\w$]*").match(self.text, self.pos)
        if ident:
            self.pos = ident.end()
            return self.resolve(ident.group())
        raise ValueError(f"unexpected {self.text[self.pos:self.pos + 20]!r}")

    def _object(self):
        self.pos += 1
        result = {}
        while self._peek() != "}":
            key_char = self._peek()
            if key_char in "'\"":
                key = self._string(key_char)
            else:
                key = re.compile(r"[A-Za-z_$][\w$]*").match(self.text, self.pos).group()
                self.pos += len(key)
            self._expect(":")
            result[key] = self.value()
            if self._peek() == ",":
                self.pos += 1
        self.pos += 1
        return result

    def _array(self):
        self.pos += 1
        result = []
        while self._peek() != "]":
            result.append(self.value())
            if self._peek() == ",":
                self.pos += 1
        self.pos += 1
        return result

    def _string(self, quote):
        self.pos += 1
        out = []
        while self.text[self.pos] != quote:
            if self.text[self.pos] == "\\":
                self.pos += 1
                out.append({"n": "\n", "t": "\t"}.get(self.text[self.pos], self.text[self.pos]))
            else:
                out.append(self.text[self.pos])
            self.pos += 1
        self.pos += 1
        return "".join(out)

    def _peek(self):
        while self.text[self.pos].isspace():
            self.pos += 1
        return self.text[self.pos]

    def _expect(self, char):
        if self._peek() != char:
            raise ValueError(f"expected {char!r} at {self.text[self.pos:self.pos + 20]!r}")
        self.pos += 1


def load_surface(section: str) -> Any:
    return json.loads((CHART.parent / "spec" / "surfaces" / f"{section}.json").read_text())
