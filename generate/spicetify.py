import argparse
import hashlib
import re
import sys
from pathlib import Path

from generate.chart import load_surface

CLIENT_CLASSES_1_2_95 = {
    "selected": "q8suB2R_XkoUyIeZ",
    "active": "TiaWL1ubrITBXdmD",
    "playingIcon": "POVCTaiu08g8SWXr",
    "card": "_kx6PbIX2n8MJzEV",
    "nowPlaying": "D6h5CmuWxAEBIDN9",
    "chipSelected": "e-10451-legacy-chip__inner--selected",
}
COLOR_KEYS = tuple(match[1] for key in load_surface("spbuild") if (match := re.fullmatch(r"spbuild\.colorini\.([a-z-]+)\.hex", key)))
FONT_SELECTORS = ["body", "button", "input", "select", "textarea"]
SELECTED_ROW = '[role="row"][aria-selected="true"] > .main-trackList-trackListRow'
PATH_KEYS = ("spotify_path", "prefs_path")
DEPLOYS = ("stock", "themed")
UNREACHABLE_UPDATE_CHECK = "0"


def color_ini() -> str:
    build = load_surface("spbuild")
    lines = [build["spbuild.colorini.section"], *(f"{key} = {build[f'spbuild.colorini.{key}.hex']}" for key in COLOR_KEYS)]
    return "\n".join(lines) + "\n"


def rule(selectors: list[str], declarations: list[tuple[str, str]]) -> str:
    separator = ",\n"
    body = "".join(f"  {name}: {value};\n" for name, value in declarations)
    return f"{separator.join(selectors)} {{\n{body}}}\n"


def user_css() -> str:
    build, sp = load_surface("spbuild"), load_surface("sp")

    def usercss(name):
        return build[f"spbuild.usercss.{name}"]

    radius = f"{usercss('corner.radius')}px"
    card = f".{CLIENT_CLASSES_1_2_95['card']}"
    active_chip = f".{CLIENT_CLASSES_1_2_95['chipSelected']}"
    fade = f"linear-gradient({usercss('actionbar.gradient.from')}, transparent {usercss('actionbar.gradient.length')}px) !important"
    outline = f"{usercss('focus.outline.width')}px solid var(--spice-button-active)"
    return "\n".join([
        rule([":root"], [(usercss("font.root.var"), usercss("font.family")),
                         ("--encore-title-font-stack", usercss("font.title.stack")),
                         ("--encore-body-font-stack", usercss("font.body.stack"))]),
        rule(FONT_SELECTORS, [("font-family", usercss("font.important"))]),
        rule([usercss("frame.selector"), ".Root__now-playing-bar"], [("background", usercss("frame.background"))]),
        rule([".Root__nav-bar", ".Root__main-view", f".{CLIENT_CLASSES_1_2_95['nowPlaying']}", card, ".main-card-imageContainer img"],
             [("border-radius", radius)]),
        rule([f".{CLIENT_CLASSES_1_2_95['nowPlaying']}"], [("background-color", sp["sp.nowplaying.background.crypt"])]),
        rule([card], [("background", "transparent")]),
        rule([f"{card}:hover", f"{card}:focus-within", f"{card}[data-context-menu-open=true]"],
             [("background", sp["sp.card.hover.fill"])]),
        rule([active_chip], [*((name, sp["sp.chip.active.background.seam"]) for name in ("--background-base", "--background-highlight", "--background-press")),
                             ("--text-base", sp["sp.chip.active.colour.ivory"])]),
        rule([usercss("header.selector")], [("background", usercss("header.gradient"))]),
        rule([usercss("header.overlay.selector")], [("background", usercss("header.overlay.background"))]),
        rule([usercss("actionbar.selector")], [("background", fade)]),
        rule([usercss("home.header.selector")], [("background", usercss("home.header.background"))]),
        rule([".main-trackList-trackListRow:hover", ".main-trackList-trackListRow:focus-within"],
             [("background-color", "var(--spice-highlight)")]),
        rule([SELECTED_ROW, f"{SELECTED_ROW}:hover"], [("background-color", usercss("selected.row.background"))]),
        rule(['[role="row"][aria-selected="true"] .main-trackList-rowMainContentTitle'],
             [("color", sp["sp.tracklist.row.selected.title.colour.ivory"])]),
        rule([".encore-bright-accent-set"], [("--background-base", "var(--spice-button)"),
                                             ("--background-highlight", "var(--spice-button)"),
                                             ("--background-press", "var(--spice-button-active)"),
                                             ("--text-base", usercss("play.glyph.fill"))]),
        rule([usercss("progress.selector")], [("--progress-bar-height", f"{usercss('progress.height')}px"),
                                              ("--fg-color", "var(--spice-text)"),
                                              ("--is-active-fg-color", "var(--spice-text)"),
                                              ("--bg-color", usercss("progress.track"))]),
        rule([usercss("progress.knob.selector")], [("background", usercss("progress.knob.background"))]),
        rule([usercss("focus.selector")], [("outline", outline), ("outline-offset", f"{usercss('focus.outline.offset')}px")]),
    ])


def hooks() -> list[str]:
    selectors = re.findall(r"([^{}]+)\{", user_css())
    return sorted({name for selector in selectors for name in re.findall(r"\.([A-Za-z_][\w-]*)", selector)})


def config(spotify_path: str, prefs_path: str) -> list[tuple[str, str]]:
    build = load_surface("spbuild")
    return [("spotify_path", spotify_path),
            ("prefs_path", prefs_path),
            ("current_theme", build["spbuild.install.config.current_theme"]),
            ("color_scheme", build["spbuild.install.config.color_scheme"]),
            ("check_spicetify_update", UNREACHABLE_UPDATE_CHECK)]


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def stamp(commit: str, spicetify_sha: str, css_map_sha: str) -> dict[str, str]:
    settings = "".join(f"{key} {value}\n" for key, value in config("", "") if key not in PATH_KEYS)
    return {"tool": digest("\n".join([commit, spicetify_sha, css_map_sha])),
            "theme": digest(color_ini() + user_css() + settings)}


def decide(deploy: str, wanted: dict, applied: dict | None) -> str:
    if deploy not in DEPLOYS:
        raise ValueError(f"deploy must be one of {DEPLOYS}, not {deploy!r}")
    if deploy == "stock":
        return "backup apply"
    if not applied or applied.get("tool") != wanted["tool"]:
        return "restore backup apply"
    if applied.get("theme") != wanted["theme"]:
        return "apply"
    return "none"


def read_stamp(path: str) -> dict[str, str] | None:
    try:
        lines = Path(path).read_text().splitlines()
    except FileNotFoundError:
        return None
    return dict(pair for pair in (line.split() for line in lines) if len(pair) == 2) or None


def main(argv=None):
    parser = argparse.ArgumentParser()
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--color-ini", action="store_true")
    action.add_argument("--user-css", action="store_true")
    action.add_argument("--hooks", action="store_true")
    action.add_argument("--config", nargs=2, metavar=("SPOTIFY_PATH", "PREFS_PATH"))
    action.add_argument("--stamp", nargs=3, metavar=("COMMIT", "SPICETIFY_SHA", "CSS_MAP_SHA"))
    action.add_argument("--decide", nargs=3, metavar=("DEPLOY", "WANTED_FILE", "APPLIED_FILE"))
    args = parser.parse_args(argv)
    if args.color_ini:
        sys.stdout.write(color_ini())
    elif args.user_css:
        sys.stdout.write(user_css())
    elif args.hooks:
        sys.stdout.write("".join(f"{name}\n" for name in hooks()))
    elif args.config:
        sys.stdout.write("".join(f"{key}\t{value}\n" for key, value in config(*args.config)))
    elif args.stamp:
        sys.stdout.write("".join(f"{key} {value}\n" for key, value in stamp(*args.stamp).items()))
    else:
        deploy, wanted_file, applied_file = args.decide
        wanted = read_stamp(wanted_file)
        if not wanted or not {"tool", "theme"} <= set(wanted):
            parser.error(f"{wanted_file} holds no tool and theme stamp")
        try:
            print(decide(deploy, wanted, read_stamp(applied_file)))
        except ValueError as error:
            parser.error(str(error))
    return 0


if __name__ == "__main__":
    sys.exit(main())
