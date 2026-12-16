import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

from generate.chart import CHART, load_surface

ROOT = CHART.parent
SITE = ROOT / "nvim" / "site"
TOKENS = ROOT / "spec" / "tokens.json"
CHART_DATA = ROOT / "spec" / "nvim" / "chart-data.json"

PLUGINS = [
    ("plenary", "nvim-plenary"),
    ("nui", "nvim-nui"),
    ("web-devicons", "nvim-web-devicons"),
    ("lualine", "nvim-lualine"),
    ("bufferline", "nvim-bufferline"),
    ("neo-tree", "nvim-neo-tree"),
    ("telescope", "nvim-telescope"),
    ("gitsigns", "nvim-gitsigns"),
    ("indent-blankline", "nvim-indent-blankline"),
    ("lspconfig", "nvim-lspconfig"),
]
QUERIES = "nvim-treesitter-queries"
PARSERS = {
    "go": ("ts-go", ""),
    "printf": ("ts-printf", ""),
    "hcl": ("ts-hcl", ""),
    "terraform": ("ts-hcl", "dialects/terraform"),
}
DIFF_WASHES = {
    "diff_add": "nv-review.diff.added.background",
    "diff_change": "nv-review.diff.changed.background",
    "diff_text": "nv-review.diff.changed-text.background",
    "diff_delete": "nv-review.diff.missing.background",
}
HEX = re.compile(r"#[0-9a-fA-F]{6}")
QUERY_PRIORITY = 130
KEY_INPUTS = (
    TOKENS,
    CHART_DATA,
    ROOT / "generate" / "nvimsite.py",
    ROOT / "spec" / "surfaces" / "nv.json",
    ROOT / "spec" / "surfaces" / "nv-review.json",
)


def source_names():
    names = [lock for _, lock in PLUGINS] + [QUERIES]
    for lock, _ in PARSERS.values():
        if lock not in names:
            names.append(lock)
    return names


def fingerprint():
    digest = hashlib.sha256()
    for file in sorted(SITE.rglob("*")):
        if file.is_file():
            digest.update(f"{file.relative_to(SITE)}\0".encode() + file.read_bytes())
    for file in KEY_INPUTS:
        digest.update(file.read_bytes())
    names = set(source_names())
    digest.update("".join(line for line in (ROOT / "lock" / "downloads.tsv").read_text().splitlines(True)
                          if line.split("\t")[0] in names).encode())
    return digest.hexdigest()[:16]


def palette_lua():
    tokens = json.loads(TOKENS.read_text())
    colours = dict(tokens["palette"])
    colours["hairline"] = HEX.search(load_surface("nv")["nv.bufferline.buffer.separator"]).group().lower()
    review = load_surface("nv-review")
    colours.update({name: review[key].lower() for name, key in DIFF_WASHES.items()})
    lines = ["return {", *(f'  {name} = "{value}",' for name, value in colours.items()), "  ansi = {"]
    lines += [f'    [{index}] = "{value}",' for index, value in enumerate(tokens["ansi"])]
    return "\n".join([*lines, "  },", "}", ""])


def go_queries():
    sets = json.loads(CHART_DATA.read_text())["sets"]

    def block(field, kind, capture, names):
        listed = " ".join(f'"{name}"' for name in names)
        return (f"((selector_expression\n  {field}: ({kind}) @{capture})\n"
                f"  (#any-of? @{capture} {listed})\n  (#set! priority {QUERY_PRIORITY}))\n")

    return ";; extends\n\n" + "\n".join([
        block("operand", "identifier", "module", sets["mods"]),
        block("field", "field_identifier", "type", sets["types"]),
    ])


def unpack(archive, work):
    with tarfile.open(archive) as tar:
        tar.extractall(work, filter="data")
    (top,) = work.iterdir()
    return top


def compile_parser(compiler, grammar, subdirectory, output):
    src = grammar / subdirectory / "src"
    files = [src / "parser.c", *(scanner for scanner in [src / "scanner.c"] if scanner.exists())]
    output.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([str(compiler), "-shared", "-fPIC", "-O2", "-g0", f"-ffile-prefix-map={grammar}=.", "-I", str(src),
                    *map(str, files), "-o", str(output)], check=True)


def build(target, sources, compiler="gcc"):
    target = Path(target)
    shutil.copytree(SITE, target, dirs_exist_ok=True)
    (target / "lua" / "ichor" / "palette.lua").write_text(palette_lua())
    after = target / "after" / "queries" / "go" / "highlights.scm"
    after.parent.mkdir(parents=True, exist_ok=True)
    after.write_text(go_queries())

    with tempfile.TemporaryDirectory(prefix="ichor-nvimsite-") as scratch:
        scratch = Path(scratch)
        for directory, lock in PLUGINS:
            destination = target / "pack" / "ichor" / "opt" / directory
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(unpack(sources[lock], scratch / f"plugin-{directory}"), destination)

        queries = unpack(sources[QUERIES], scratch / "queries") / "runtime" / "queries"
        for language in PARSERS:
            shutil.copytree(queries / language, target / "queries" / language)

        grammars = {}
        for language, (lock, subdirectory) in PARSERS.items():
            if lock not in grammars:
                grammars[lock] = unpack(sources[lock], scratch / f"grammar-{lock}")
            compile_parser(compiler, grammars[lock], subdirectory, target / "parser" / f"{language}.so")


def main():
    parser = argparse.ArgumentParser()
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--sources", action="store_true")
    choice.add_argument("--key", action="store_true")
    choice.add_argument("--palette", action="store_true")
    choice.add_argument("--go-queries", action="store_true")
    choice.add_argument("--build", type=Path, metavar="DIR")
    parser.add_argument("pairs", nargs="*", metavar="NAME=PATH")
    args = parser.parse_args()
    if args.build:
        build(args.build, {name: Path(path) for name, _, path in (pair.partition("=") for pair in args.pairs)})
    elif args.pairs:
        parser.error("NAME=PATH pairs belong to --build")
    elif args.sources:
        sys.stdout.write("".join(f"{name}\n" for name in source_names()))
    elif args.key:
        print(fingerprint())
    elif args.palette:
        sys.stdout.write(palette_lua())
    else:
        sys.stdout.write(go_queries())


if __name__ == "__main__":
    main()
