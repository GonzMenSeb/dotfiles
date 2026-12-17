import argparse
import json
import re
import shutil
from pathlib import Path

from generate import greeter, look, plasmastyle, qmlmetrics
from generate.look import Setting

PACKAGE_ID = "org.ichor.desktop"
EFFECT_ID = "ichor_login"
STOCK_EFFECT = "login"
SPLASH_ENGINE = "KSplashQML"
EFFECT_TEMPLATE = greeter.GREETERS / "kwin-login" / "main.js"
FADE_TOKEN = "@FADE_MS@"
SPLASH_ENTRIES = {
    "background": "lock.splash.background",
    "markSize": "lock.splash.mark.size",
    "markTop": "lock.splash.mark.top",
    "hairlineWidth": "lock.splash.hairline.width",
    "hairlineHeight": "lock.splash.hairline.height",
    "hairlineRadius": "lock.splash.hairline.radius",
    "hairlineMarginTop": "lock.splash.hairline.margin_top",
    "track": "lock.splash.hairline.track",
    "fill": "lock.splash.hairline.fill.color.art",
    "fadeMs": "lock.splash.fade_duration",
    "grainOpacity": "lock.grain.opacity",
}
DEFAULT_SLOTS = (
    ("kdeglobals", "KDE", "widgetStyle"),
    ("kdeglobals", "General", "ColorScheme"),
    ("kdeglobals", "Icons", "Theme"),
    ("plasmarc", "Theme", "name"),
    ("kcminputrc", "Mouse", "cursorTheme"),
    ("kwinrc", "org.kde.kdecoration2", "library"),
    ("kwinrc", "org.kde.kdecoration2", "theme"),
    ("ksplashrc", "KSplash", "Theme"),
)


def splash_metrics() -> dict:
    return {key: greeter.lock()[entry] for key, entry in SPLASH_ENTRIES.items()}


def color_scheme() -> str:
    general = re.search(r"^\[General\]\n((?:[^\[\n].*\n)+)", look.colors(), re.M).group(1)
    return dict(line.split("=", 1) for line in general.splitlines())["ColorScheme"]


def defaults() -> str:
    known = {(row.file, row.group, row.key): row.value for row in [*look.settings(), *plasmastyle.settings(), *settings()]}
    known[("kdeglobals", "General", "ColorScheme")] = color_scheme()
    blocks: dict[tuple[str, str], list[str]] = {}
    for file, group, key in DEFAULT_SLOTS:
        blocks.setdefault((file, group), []).append(f"{key}={known[(file, group, key)]}")
    return "\n".join(f"[{file}][{group}]\n" + "".join(f"{line}\n" for line in lines) for (file, group), lines in blocks.items())


def metadata() -> str:
    return json.dumps({"KPackageStructure": "Plasma/LookAndFeel", "KPlugin": {"Id": PACKAGE_ID, "Name": "Ichor"},
                       "X-Plasma-APIVersion": "2"}, indent=2) + "\n"


def mark() -> str:
    spec = greeter.lock()
    return greeter.glyph("mark", spec["lock.splash.mark.color.bone"], spec["lock.splash.mark.stroke_width"])


def build(target: Path) -> None:
    shutil.rmtree(target, ignore_errors=True)
    greeter.write_tree(target, {
        "metadata.json": metadata(),
        "contents/defaults": defaults(),
        "contents/splash/qmldir": greeter.qmldir([]),
        "contents/splash/Metrics.qml": qmlmetrics.singleton("Metrics", splash_metrics()),
        "contents/splash/images/mark.svg": mark(),
        "contents/splash/images/grain.svg": greeter.grain_svg(),
    })
    shutil.copyfile(greeter.GREETERS / "splash" / "Splash.qml", target / "contents" / "splash" / "Splash.qml")


def effect_metadata() -> str:
    return json.dumps({"KPackageStructure": "KWin/Effect", "X-Plasma-API": "javascript",
                       "KPlugin": {"Id": EFFECT_ID, "Name": "Ichor login", "Description": "Fade the Ichor splash into the desktop",
                                   "EnabledByDefault": False}}, indent=2) + "\n"


def login_effect(target: Path) -> None:
    shutil.rmtree(target, ignore_errors=True)
    script = EFFECT_TEMPLATE.read_text().replace(FADE_TOKEN, str(greeter.lock()["lock.splash.fade_duration"]))
    greeter.write_tree(target, {"metadata.json": effect_metadata(), "contents/code/main.js": script})


def settings() -> list[Setting]:
    return [Setting("ksplashrc", "KSplash", "Engine", SPLASH_ENGINE),
            Setting("ksplashrc", "KSplash", "Theme", PACKAGE_ID),
            Setting("kwinrc", "Plugins", f"{STOCK_EFFECT}Enabled", "false"),
            Setting("kwinrc", "Plugins", f"{EFFECT_ID}Enabled", "true")]


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--build", type=Path, metavar="DIR")
    group.add_argument("--login-effect", type=Path, metavar="DIR")
    group.add_argument("--settings", action="store_true")
    args = parser.parse_args()
    if args.build:
        build(args.build)
    elif args.login_effect:
        login_effect(args.login_effect)
    else:
        print("".join(f"{s.file}\t{s.group}\t{s.key}\t{s.value}\n" for s in settings()), end="")


if __name__ == "__main__":
    main()
