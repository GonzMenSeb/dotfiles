import argparse
import os
import shutil
from pathlib import Path

from generate import greeter, look, panorama, qmlmetrics

THEME = "ichor"
FACTS = "/etc/ichor/greeter-facts.conf"
GREETERS = Path(__file__).resolve().parents[1] / "greeters"
FACE = "faces/.face.icon"
METADATA = {"Name": "Ichor", "Type": "sddm-theme", "MainScript": "Main.qml", "ConfigFile": "theme.conf", "Theme-Id": THEME,
            "Theme-API": "2.0", "QtVersion": "6"}


def metadata() -> str:
    return "[SddmGreeterTheme]\n" + "".join(f"{key}={value}\n" for key, value in METADATA.items())


def theme_conf() -> str:
    return f"[General]\n{greeter.lock()['lock.login.background_key']}{panorama.PANORAMA.name}\n"


def glyphs() -> dict[str, str]:
    lock = greeter.lock()
    fog, bone = lock["lock.login.session_item.color.fog"], lock["lock.login.corner_right.button.color.bone"]
    return {
        "chev": greeter.glyph("chev", lock["lock.login.field.submit.color.ivory"]),
        "mark": greeter.glyph("mark", lock["lock.login.corner_left.color.fog"]),
        **{name: greeter.glyph(name, fog) for name in ("user", "grid", "chevd")},
        **{name: greeter.glyph(name, bone) for name in ("moon", "restart", "power")},
        "avatar": face(),
    }


def face() -> str:
    lock = greeter.lock()
    return greeter.glyph(lock["lock.login.avatar.icon"], lock["lock.login.avatar.icon_color.bone"], lock["lock.login.avatar.icon_stroke"])


def qml_types(directory) -> list[str]:
    return sorted(path.stem for path in directory.glob("*.qml") if path.stem != "Main")


def qmldir(types) -> str:
    return "".join(["singleton Metrics 1.0 Metrics.qml\n", *(f"{name} 1.0 {name}.qml\n" for name in types)])


def dropin() -> str:
    cursor = {row.key: row.value for row in look.settings() if (row.file, row.group) == ("kcminputrc", "Mouse")}
    return f"[Theme]\nCurrent={THEME}\nCursorTheme={cursor['cursorTheme']}\nCursorSize={cursor['cursorSize']}\n"


def facts_unit() -> str:
    return ("[Unit]\nDescription=Ichor login screen facts\nBefore=display-manager.service\n\n"
            "[Service]\nType=oneshot\nExecStart=/usr/local/libexec/ichor-greeter-facts\n\n"
            "[Install]\nWantedBy=display-manager.service\n")


def build(target: Path, facts: str = FACTS) -> None:
    shutil.rmtree(target, ignore_errors=True)
    types = sorted({*qml_types(GREETERS / "common"), *qml_types(GREETERS / "sddm")})
    files = {"metadata.desktop": metadata(), "theme.conf": theme_conf(), "qmldir": qmldir(types),
             "Metrics.qml": qmlmetrics.singleton("Metrics", greeter.login_metrics()), FACE: face(),
             "images/grain.svg": greeter.grain_svg(), "images/avatar-shadow.png": greeter.avatar_shadow()[0],
             **{f"glyphs/{name}.svg": svg for name, svg in glyphs().items()}}
    for relative, content in files.items():
        (target / relative).parent.mkdir(parents=True, exist_ok=True)
        (target / relative).write_bytes(content if isinstance(content, bytes) else content.encode())
    for source in (*(GREETERS / "common").glob("*.qml"), *(GREETERS / "sddm").glob("*.qml"), panorama.PANORAMA):
        shutil.copyfile(source, target / source.name)
    os.symlink(facts, target / "theme.conf.user")


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--build", type=Path, metavar="DIR")
    group.add_argument("--dropin", action="store_true")
    group.add_argument("--facts-unit", action="store_true")
    parser.add_argument("--facts", default=FACTS)
    args = parser.parse_args()
    if args.build:
        build(args.build, args.facts)
    elif args.dropin:
        print(dropin(), end="")
    else:
        print(facts_unit(), end="")


if __name__ == "__main__":
    main()
