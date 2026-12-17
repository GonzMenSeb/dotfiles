import argparse
import re
import sys
from pathlib import Path

LOCK = Path(__file__).resolve().parents[1] / "lock"
COPR_URL = re.compile(r"^https://download\.copr\.fedorainfracloud\.org/results/([^/]+)/([^/]+)/")
SOURCES_LINE = re.compile(r"^SHA512 \((.+)\) = ([0-9a-f]+)$")
KWIN_REQUIRE = re.compile(r"^(kwin(\(|\s+[<>=])|libkwin\.so)")
KWIN_PIN = re.compile(r"^kwin(?:\([^)]*\))? = (\S+)$")


def bump_abi(lines, newest):
    bumped = []
    for line in lines:
        name = line.rsplit("-", 2)[0]
        if name not in newest:
            raise LookupError(name)
        bumped.append(f"{name}-{newest[name]}")
    return bumped


def plasma_source_rows(rows, old_version):
    segment = f"/stable/plasma/{old_version}/"
    return [row for row in rows if row[1] == old_version and segment in row[2]]


def bumped_source(row, new_version, sha256):
    name, old_version, url, _ = row
    head, _, file_name = url.rsplit("/", 2)
    return (name, new_version, f"{head}/{new_version}/{file_name.replace(old_version, new_version)}", sha256)


def fedora_sha512(sources_text, file_name):
    for line in sources_text.splitlines():
        match = SOURCES_LINE.match(line.strip())
        if match and match.group(1) == file_name:
            return match.group(2)
    return None


def copr_project(url):
    match = COPR_URL.match(url)
    return match.groups() if match else None


def rpm_parts(file_name):
    name, version, release = file_name.removesuffix(".rpm").rsplit(".", 1)[0].rsplit("-", 2)
    return name, f"{version}-{release}"


def bumped_copr(row, location, sha256):
    return (row[0], rpm_parts(location.rsplit("/", 1)[1])[1], location, sha256)


def kwin_coupled(requires_lines):
    return any(KWIN_REQUIRE.match(line.strip()) for line in requires_lines)


def pins_other_kwin(requires_lines, version):
    accepted = {version, version.split("-")[0]}
    pins = (KWIN_PIN.match(line.strip()) for line in requires_lines)
    return any(pin and pin.group(1) not in accepted for pin in pins)


def read_rows(path):
    return [tuple(line.split("\t")) for line in Path(path).read_text().splitlines() if line.strip()]


def write_rows(path, rows):
    Path(path).write_text("".join("\t".join(row) + "\n" for row in rows))


def replace_row(rows, row):
    return [row if existing[0] == row[0] else existing for existing in rows]


def named(rows, name):
    return next(row for row in rows if row[0] == name)


def build_parser():
    parser = argparse.ArgumentParser(prog="lockbump")
    parser.add_argument("--lock", type=Path, default=LOCK)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("abi-names")
    commands.add_parser("abi")
    commands.add_parser("coupled")
    commands.add_parser("copr-rows")
    source_urls = commands.add_parser("source-urls")
    source_urls.add_argument("old_version")
    source_urls.add_argument("new_version")
    set_source = commands.add_parser("set-source")
    set_source.add_argument("name")
    set_source.add_argument("new_version")
    set_source.add_argument("sha256")
    sha512 = commands.add_parser("sha512")
    sha512.add_argument("file_name")
    pins = commands.add_parser("pins-other")
    pins.add_argument("version")
    set_copr = commands.add_parser("set-copr")
    set_copr.add_argument("name")
    set_copr.add_argument("location")
    set_copr.add_argument("sha256")
    return parser


def stdin_lines():
    return [line.strip() for line in sys.stdin if line.strip()]


def run(args):
    abi_file = args.lock / "abi.tested"
    downloads = args.lock / "downloads.tsv"
    if args.command == "abi-names":
        for line in abi_file.read_text().split():
            print(line.rsplit("-", 2)[0])
    elif args.command == "abi":
        newest = dict(line.split() for line in stdin_lines())
        abi_file.write_text("".join(f"{line}\n" for line in bump_abi(abi_file.read_text().split(), newest)))
    elif args.command == "source-urls":
        for row in plasma_source_rows(read_rows(downloads), args.old_version):
            print(row[0], bumped_source(row, args.new_version, "")[2], sep="\t")
    elif args.command == "set-source":
        rows = read_rows(downloads)
        write_rows(downloads, replace_row(rows, bumped_source(named(rows, args.name), args.new_version, args.sha256)))
    elif args.command == "sha512":
        digest = fedora_sha512(sys.stdin.read(), args.file_name)
        if digest is None:
            return 1
        print(digest)
    elif args.command == "copr-rows":
        for name, version, url, _ in read_rows(downloads):
            project = copr_project(url)
            if name.endswith("-rpm") and project:
                print(name, "/".join(project), rpm_parts(url.rsplit("/", 1)[1])[0], version, url, sep="\t")
    elif args.command == "coupled":
        return 0 if kwin_coupled(stdin_lines()) else 1
    elif args.command == "pins-other":
        return 0 if pins_other_kwin(stdin_lines(), args.version) else 1
    elif args.command == "set-copr":
        rows = read_rows(downloads)
        write_rows(downloads, replace_row(rows, bumped_copr(named(rows, args.name), args.location, args.sha256)))
    return 0


def main(argv=None):
    try:
        return run(build_parser().parse_args(argv))
    except LookupError as missing:
        print(f"ichor: Fedora has no {missing} for the new release", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
