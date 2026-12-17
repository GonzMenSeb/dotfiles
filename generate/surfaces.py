import ast
import json
import math
import re
import urllib.parse
from functools import cache
from pathlib import Path

from generate.chart import CHART, js_object, source

SURFACES = CHART.parent / "spec" / "surfaces"
COLOUR_ALIASES = {"arterial": "art", "oxblood": "ox", "deletion": "del"}
NUMBER_WORDS = {word: n for n, word in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen".split())}
NUMBER_WORDS |= {"once": 1, "twice": 2}
HEX = re.compile(r"#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?")
FONT_SHORTHAND = re.compile(r"^(?:(\d{3})\s+)?(\d+(?:\.\d+)?)px(?:/([\d.]+)(px)?)?")


@cache
def palette() -> dict[str, str]:
    return js_object("desktop.html", "P")


@cache
def css_variables(page) -> dict[str, str]:
    blocks = " ".join(re.findall(r":root\{([^}]*)\}", source(page)))
    return {name: value.strip() for name, value in re.findall(r"--([\w-]+):([^;}]+)", blocks)}


def resolve_variables(text, page):
    for _ in range(4):
        text = re.sub(r"var\(--([\w-]+)\)", lambda m: css_variables(page).get(m.group(1), m.group(0)), text)
    return text


def number_forms(value):
    text = repr(value) if isinstance(value, float) else str(value)
    forms = {text}
    if text.endswith(".0"):
        forms.add(text[:-2])
    if text.startswith("0."):
        forms.add(text[1:])
    return forms


def number_in(text, value):
    if any(re.search(rf"(?<![\w.]){re.escape(form)}(?![\d.]*\d)", text) for form in number_forms(value)):
        return True
    return any(NUMBER_WORDS.get(word) == value for word in re.findall(r"[a-z]+", text.lower()))


def colour_word_in(text, entry):
    owners = {entry.get("token")} | set(re.split(r"[._-]", entry["key"].lower()))
    words = {word for word in re.findall(r"[a-z]+", text.lower()) if COLOUR_ALIASES.get(word, word) in palette()}
    for word in words:
        name = COLOUR_ALIASES.get(word, word)
        if palette()[name] == entry["value"].lower() and (word in owners or name in owners or len(words) == 1):
            return True
    return False


def constant(page, name, line=None):
    value = js_object(page, name, line)
    if not isinstance(value, (int, float)):
        raise KeyError(name)
    return value


def arithmetic(expression, names):
    functions = {"Math.round": lambda x: math.floor(x + 0.5), "Math.max": max, "Math.min": min,
                 "Math.floor": math.floor, "Math.ceil": math.ceil}

    def walk(node):
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            left, right = walk(node.left), walk(node.right)
            return {ast.Add: left + right, ast.Sub: left - right, ast.Mult: left * right,
                    ast.Div: left / right if right else math.inf}[type(node.op)]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -walk(node.operand)
        if isinstance(node, ast.Name):
            return names(node.id)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
            return functions[f"{node.func.value.id}.{node.func.attr}"](*map(walk, node.args))
        raise ValueError(ast.dump(node))

    return walk(ast.parse(expression, mode="eval"))


MEMBER = re.compile(r"\b(?!Math\b)([A-Z][A-Za-z0-9_]*)(?:\.([A-Za-z_]\w*)\b|\[(['\"])([^'\"]+)\3\])")


def member_value(page, match, line):
    try:
        return str(js_object(page, match.group(1), line)[match.group(2) or match.group(4)])
    except (KeyError, TypeError, ValueError, IndexError):
        return None


def resolve(text, page, line):
    text = resolve_variables(text, page)
    return MEMBER.sub(lambda m: member_value(page, m, line) or m.group(0), text)


def evaluate(expression, page, bindings, line=None):
    text = resolve_variables(expression, page)
    if any(member_value(page, m, line) is None for m in MEMBER.finditer(text)):
        return None
    text = MEMBER.sub(lambda m: member_value(page, m, line), text)
    try:
        return arithmetic(text.strip(), lambda name: bindings[name] if name in bindings else constant(page, name, line))
    except (SyntaxError, ValueError, KeyError, TypeError):
        return text


def same(evaluated, value):
    if evaluated is None or isinstance(value, bool):
        return False
    if isinstance(value, (int, float)):
        return isinstance(evaluated, (int, float)) and math.isclose(evaluated, value, abs_tol=0.005)
    return " ".join(str(evaluated).lower().split()) == " ".join(str(value).lower().split())


def bindings_stated(bindings, snippet):
    return bool(bindings) and all(
        re.search(rf"(?<![\w.]){re.escape(name)}\s*=\s*{re.escape(str(value))}(?![\w.])", snippet)
        for name, value in bindings.items())


def value_grounded(entry):
    page = entry["file"]
    snippet = urllib.parse.unquote(entry["snippet"])
    value = entry["value"]
    if "counted" in entry:
        return isinstance(value, int) and snippet.count(entry["counted"]) == value
    expression = entry.get("expression")
    if expression and (expression in snippet or bindings_stated(entry.get("bindings"), snippet)) and same(evaluate(expression, page, entry.get("bindings", {}), entry["line"]), value):
        return True
    resolved = resolve(snippet, page, entry["line"])
    if isinstance(value, bool):
        return re.search(rf"\b{str(value).lower()}\b", resolved.lower()) is not None
    if isinstance(value, (int, float)):
        return number_in(resolved, value)
    if isinstance(value, str) and HEX.fullmatch(value):
        return value.lower() in resolved.lower() or colour_word_in(resolved, entry)
    return isinstance(value, str) and value in resolved


COLOUR = re.compile(r"#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?|rgba?\([\d., ]+\)")


def canonical_colour(entry):
    value = entry["value"]
    if not isinstance(value, str):
        return entry
    if value in palette():
        return {**entry, "token": value, "value": palette()[value]}
    token = re.fullmatch(r"var\(--([\w-]+)\)(?:=.*)?", value)
    resolved = token and resolve_variables(f"var(--{token.group(1)})", entry["file"]).strip()
    if token and COLOUR.fullmatch(resolved):
        return {**entry, "token": token.group(1), "value": resolved.lower()}
    return entry


def font_parts(entry):
    match = isinstance(entry["value"], str) and FONT_SHORTHAND.match(entry["value"])
    if not match:
        return []
    weight, size, line_height, line_height_px = match.groups()
    number = lambda text: float(text) if "." in text else int(text)
    parts = [{**entry, "key": f"{entry['key']}.size", "value": number(size), "unit": "px"}]
    if weight:
        parts.append({**entry, "key": f"{entry['key']}.weight", "value": int(weight), "unit": "weight"})
    if line_height:
        parts.append({**entry, "key": f"{entry['key']}.line_height", "value": number(line_height),
                      "unit": "px" if line_height_px else "ratio"})
    return parts


def normalize(surface):
    entries, derived = [], []
    seen = set()
    for item in surface["entries"] + surface.get("derived", []):
        item = canonical_colour(item)
        if value_grounded(item):
            entries.append(item)
            seen.add(item["key"])
            continue
        derived.append(item)
        for part in font_parts(item):
            if part["key"] not in seen and value_grounded(part):
                entries.append(part)
                seen.add(part["key"])
    return {**surface, "entries": entries, "derived": derived}


def main():
    for path in sorted(SURFACES.glob("*.json")):
        surface = normalize(json.loads(path.read_text()))
        path.write_text(json.dumps(surface, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
