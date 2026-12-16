import argparse
import configparser
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from generate import look
from generate.release import tested_kwin, tested_kwins

FEDORA = ("fedora", "45")
SHIPPED = re.compile(r"qt6/plugins/kwin/effects/plugins/([^/]+)\.so$")
SUMMARY = "Ichor: the desktop is off its tested state"
KWIN = "org.kde.KWin"
EFFECTS = ("/Effects", "org.kde.kwin.Effects")
NOTIFICATIONS = ("org.freedesktop.Notifications", "/org/freedesktop/Notifications", "org.freedesktop.Notifications")


def expected():
    rows = {(setting.file, setting.group, setting.key): setting.value for setting in look.settings()}
    return {
        "tested": tested_kwins(),
        "target": tested_kwin(),
        "decoration": rows[("kwinrc", "org.kde.kdecoration2", "library")],
        "widget_style": rows[("kdeglobals", "KDE", "widgetStyle")],
    }


def held_line(newest):
    return f"KWin {newest} is held until the bench tests it: run ./upgrade on the test bench."


def held_kwin(facts, wanted):
    newest = facts["newest"]
    return newest if newest and newest != facts["kwin_installed"] and newest not in wanted["tested"] else ""


def findings(facts, wanted):
    found = []
    if tuple(facts["os"]) != FEDORA:
        found.append(f"This is {' '.join(facts['os'])}, not Fedora 45: reinstall on Fedora 45 KDE Plasma.")
    installed, running = facts["kwin_installed"], facts["kwin_running"]
    if installed not in wanted["tested"]:
        found.append(f"KWin {installed or '(not installed)'} has not passed the Ichor tests: run ./upgrade on the test bench, then git pull && ./install.")
    elif installed != wanted["target"]:
        found.append(f"KWin {installed} is older than the tested {wanted['target']}: run ./install.")
    if running and installed and running != installed.split("-")[0]:
        found.append(f"KWin {running} is running but {installed} is installed: log out and back in.")
    for name in facts["enabled"]:
        if name in facts["available"]:
            if facts["supported"].get(name) and name not in facts["loaded"]:
                found.append(f"The effect {name} is enabled but not loaded: log out and back in, or run ./install.")
        elif name in facts["shipped"]:
            found.append(f"The effect {name} is enabled but KWin does not list it: run ./install, then log out and back in.")
    if facts["decoration"] != wanted["decoration"]:
        found.append(f"The window decoration is {facts['decoration'] or 'none'}, not {wanted['decoration']}: run ./install.")
    if facts["widget_style"] != wanted["widget_style"]:
        found.append(f"The widget style is {facts['widget_style'] or 'none'}, not {wanted['widget_style']}: run ./install.")
    held = held_kwin(facts, wanted)
    if held:
        found.append(held_line(held))
    return found


def run(*command):
    try:
        result = subprocess.run(command, capture_output=True, text=True)
    except OSError:
        return ""
    return result.stdout if result.returncode == 0 else ""


def busctl(*arguments):
    try:
        result = subprocess.run(["busctl", "--user", "-j", *arguments], capture_output=True, text=True)
    except OSError:
        return None
    return json.loads(result.stdout)["data"] if result.returncode == 0 and result.stdout.strip() else None


def effects_property(name):
    return busctl("get-property", KWIN, *EFFECTS, name) or []


def effect_supported(name):
    answer = busctl("call", KWIN, *EFFECTS, "isEffectSupported", "s", name)
    return bool(answer and answer[0])


def parse_support(text):
    version = re.search(r"^KWin version: (\S+)", text, re.M)
    decoration = re.search(r"^Decoration\n=+\nPlugin: (\S+)", text, re.M)
    return (version.group(1) if version else "", decoration.group(1) if decoration else "")


def read_ini(path):
    parser = configparser.ConfigParser(strict=False, interpolation=None, delimiters=("=",))
    parser.optionxform = str
    parser.read(path, encoding="utf-8")
    return parser


def enabled_effects(kwinrc):
    config = read_ini(kwinrc)
    plugins = config["Plugins"] if config.has_section("Plugins") else {}
    return sorted(key.removesuffix("Enabled") for key, value in plugins.items() if key.endswith("Enabled") and value.strip() == "true")


def os_release():
    fields = {}
    for line in Path(os.environ.get("ICHOR_OS_RELEASE", "/etc/os-release")).read_text().splitlines():
        key, _, value = line.partition("=")
        fields[key] = value.strip("\"'")
    return fields.get("ID", ""), fields.get("VERSION_ID", "")


def shipped_effects():
    rpms = sorted(Path(os.environ.get("ICHOR_LOCAL_REPO", "/var/lib/ichor/repo")).glob("*.rpm"))
    listing = run("rpm", "-qlp", *map(str, rpms)) if rpms else ""
    return sorted({match.group(1) for line in listing.splitlines() if (match := SHIPPED.search(line))})


def newest_kwin():
    found = run("dnf5", "repoquery", "-C", "-q", "--latest-limit", "1", "--qf", "%{evr}\n", "kwin").split()
    return found[0] if found else ""


def collect():
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    support = busctl("call", KWIN, "/KWin", KWIN, "supportInformation")
    running, decoration = parse_support(support[0] if support else "")
    enabled = enabled_effects(config / "kwinrc")
    return {
        "os": os_release(),
        "kwin_installed": os.environ.get("ICHOR_KWIN_VERSION") or run("rpm", "-q", "--qf", "%{VERSION}-%{RELEASE}", "kwin").strip(),
        "kwin_running": running,
        "decoration": decoration,
        "enabled": enabled,
        "available": effects_property("listOfEffects"),
        "supported": {name: effect_supported(name) for name in enabled},
        "loaded": effects_property("loadedEffects"),
        "shipped": shipped_effects(),
        "newest": newest_kwin(),
        "widget_style": read_ini(config / "kdeglobals").get("KDE", "widgetStyle", fallback=""),
    }


def notify(lines):
    answer = busctl("call", *NOTIFICATIONS, "Notify", "susssasa{sv}i", "Ichor", "0", "dialog-warning", SUMMARY, "\n".join(lines), "0", "0", "0")
    return answer[0] if answer else None


def state_file():
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "ichor" / "held.notified"


def notify_once(lines, held, state, send=notify):
    if held and lines == [held_line(held)] and state.exists() and state.read_text().strip() == held:
        return None
    identifier = send(lines)
    if identifier is not None and held:
        state.parent.mkdir(parents=True, exist_ok=True)
        state.write_text(held + "\n")
    return identifier


def main(argv=None):
    parser = argparse.ArgumentParser(prog="generate.guard")
    parser.add_argument("--notify", action="store_true")
    args = parser.parse_args(argv)
    facts, wanted = collect(), expected()
    lines = findings(facts, wanted)
    if not lines:
        print("ichor: guard ok")
        return 0
    for line in lines:
        print(f"ichor: {line}")
    if args.notify:
        identifier = notify_once(lines, held_kwin(facts, wanted), state_file())
        if identifier is not None:
            print(f"ichor: notified {identifier}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
