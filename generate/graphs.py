import argparse
import json
import re
from functools import cache
from pathlib import Path

from generate.chart import load_surface
from generate.termchart import committed

AXES = ("x", "y", "z", "cb")
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
Z_RANGE = (0, 250)
CB_RANGE = (30, 240)
CONTOUR_LEVELS = "50,50,200"
CB_TICS_STEP = 50
HOUR_TICS = "0,3,21"
LIGHTING = "primary 0.5 specular 0.2"
TITLE = "p95 latency · bank proxy pool"
SUBTITLE = "hour × weekday · last 28 days · ms"
TITLE_AT = (0.04, 0.95)
SUBTITLE_AT = (0.04, 0.915)
PEAK_POINT = {"type": 7, "size": 1.3}
PEAK_LABEL_OFFSET = "1.5,1"
DATA_FILE = "p95.dat"
SCRIPT_PREFIXES = ("gr.torus.", "gr.mesh.", "gr.canvas.", "gr.braille.")
RAMP = re.compile(r"\[\d+,\d+,\d+\](,\[\d+,\d+,\d+\])*")
RGB = re.compile(r"\d+,\d+,\d+")
HEX = re.compile(r"#[0-9a-fA-F]{6}")


CAVA_INPUT = {"method": "pulse", "source": "auto"}
CAVA_OUTPUT_METHOD = "noncurses"
CAVA_MONO = "mono"


@cache
def gr():
    return load_surface("gr")


@cache
def cava():
    return load_surface("gr-cava")


CAVA_VARIANTS = (Path(cava()["gr-cava.cava.config.file"]).name, cava()["gr-cava.cava.config.variant.pulse"],
                 cava()["gr-cava.cava.config.variant.mono"])


def colour(name):
    return gr()[f"gr.latency.{name}.color"]


def rgb(name):
    return f'rgb "{colour(name)}"'


def palette_stops():
    names = [key.split(".")[3] for key in gr() if key.startswith("gr.latency.palette.") and key.endswith(".position")]
    return sorted((gr()[f"gr.latency.palette.{name}.position"], colour(f"palette.{name}")) for name in names)


def palette_line():
    stops = ", ".join(f'{position:g} "{value}"' for position, value in palette_stops())
    return f"set palette defined ({stops})"


def terminal_line():
    surface = gr()
    font = f"{surface['gr.latency.labels.font.family']},{surface['gr.latency.labels.size']}"
    size = f"{surface['gr.latency.image.width']},{surface['gr.latency.image.height']}"
    return (f'set terminal {surface["gr.latency.terminal.name"]} scroll size {size} enhanced '
            f'font "{font}" background rgb "{surface["gr.latency.background"]}"')


def ichor_gp() -> str:
    lines = [terminal_line(), palette_line(),
             f"set border linecolor {rgb('floor')}",
             f"set grid xtics ytics ztics linecolor {rgb('grid')}",
             *(f"set {axis}tics textcolor {rgb('ticks')}" for axis in AXES),
             *(f"set {axis}label textcolor {rgb('ticks')}" for axis in AXES),
             f"set key textcolor {rgb('ticks')}",
             f"set pm3d border linecolor {rgb('facets')}"]
    return "\n".join(lines) + "\n"


def peak():
    lat = committed()["graphs"]["lat"]
    value, hour, day = max((value, hour, day) for hour, row in enumerate(lat) for day, value in enumerate(row))
    return hour, day, value


def p95_dat() -> str:
    lat = committed()["graphs"]["lat"]
    return "\n\n".join("\n".join(f"{hour} {day} {value:.2f}" for day, value in enumerate(row)) for hour, row in enumerate(lat)) + "\n"


def latency_gp() -> str:
    surface = gr()
    hour, day, value = peak()
    label = f"{WEEKDAYS[day]} {hour:02d}:00  {round(value)} ms"
    lines = [
        f"set view {surface['gr.mesh.rotation.x']}, {360 - surface['gr.mesh.rotation.z.base']}",
        "set pm3d interpolate 4,4",
        f"set zrange [{Z_RANGE[0]}:{Z_RANGE[1]}]",
        f"set cbrange [{CB_RANGE[0]}:{CB_RANGE[1]}]",
        f"set xtics {HOUR_TICS} format \"%02.0f\"",
        "set ytics (" + ", ".join(f'"{name}" {number}' for number, name in enumerate(WEEKDAYS)) + ")",
        f"set cbtics {CB_TICS_STEP}",
        f'set xlabel "hour" textcolor {rgb("palette.mute")}',
        f'set zlabel "ms" textcolor {rgb("palette.mute")}',
        "unset ylabel",
        "unset key",
        "set contour base",
        "set cntrlabel onecolor",
        f"set cntrparam levels incremental {CONTOUR_LEVELS}",
        f"set pm3d lighting {LIGHTING}",
        f'set label 1 "{TITLE}" at screen {TITLE_AT[0]},{TITLE_AT[1]} textcolor {rgb("palette.bone")}',
        f'set label 2 "{SUBTITLE}" at screen {SUBTITLE_AT[0]},{SUBTITLE_AT[1]} textcolor {rgb("palette.mute")}',
        f'set label 3 "{label}" at {hour},{day},{value:.0f} point pointtype {PEAK_POINT["type"]} pointsize {PEAK_POINT["size"]} '
        f'linecolor {rgb("peak")} offset {PEAK_LABEL_OFFSET} front textcolor {rgb("palette.bone")}',
        f"splot '{DATA_FILE}' using 1:2:3 with pm3d nocontours notitle, '' using 1:2:3 with lines linecolor {rgb('floor')} nosurface notitle",
    ]
    return "\n".join(lines) + "\n"


def script_constant(key, value):
    if isinstance(value, str):
        if RAMP.fullmatch(value):
            value = tuple(tuple(stop) for stop in json.loads(f"[{value}]"))
        elif RGB.fullmatch(value):
            value = tuple(int(part) for part in value.split(","))
        elif HEX.fullmatch(value):
            value = tuple(int(value[at:at + 2], 16) for at in (1, 3, 5))
        elif not key.endswith(".glyph"):
            return None
    name = key.removeprefix("gr.").replace(".", "_").replace("-", "_").upper()
    return f"{name} = {ascii(value)}"


def script_values() -> str:
    lines = [script_constant(key, value) for key, value in sorted(gr().items()) if key.startswith(SCRIPT_PREFIXES)]
    lines += [f"WEEKDAYS = {WEEKDAYS!r}", f"LATENCY_Z_MAX = {Z_RANGE[1]!r}"]
    return "\n".join(line for line in lines if line) + "\n"


def cava_stops(variant):
    prefix = "gr-cava.gradient.pulse.stop" if variant == CAVA_VARIANTS[1] else "gr-cava.gradient.stop"
    return [cava()[f"{prefix}.{number}"] for number in range(1, cava()["gr-cava.cava.config.gradient_count"] + 1)]


def cava_config(variant: str) -> str:
    if variant not in CAVA_VARIANTS:
        raise ValueError(f"cava variant must be one of {', '.join(CAVA_VARIANTS)}, not {variant!r}")
    def value(name):
        return cava()[f"gr-cava.cava.config.{name}"]

    channels = CAVA_MONO if variant == CAVA_VARIANTS[2] else value("channels")
    sections = {
        "general": {name: value(name) for name in ("bars", "bar_width", "bar_spacing", "framerate", "sleep_timer")},
        "input": CAVA_INPUT,
        "output": {"method": CAVA_OUTPUT_METHOD, "channels": channels, "show_idle_bar_heads": value("show_idle_bar_heads")},
        "color": {"gradient": value("gradient"), "gradient_count": value("gradient_count"),
                  **{f"gradient_color_{number}": f"'{stop}'" for number, stop in enumerate(cava_stops(variant), 1)}},
        "smoothing": {name: value(name) for name in ("monstercat", "noise_reduction")},
    }
    return "\n".join(f"[{name}]\n" + "".join(f"{key} = {setting}\n" for key, setting in body.items())
                     for name, body in sections.items())


def cava_series() -> str:
    return ".".join(cava()["gr-cava.cava.config.version"].split(".")[:2])


def main():
    parser = argparse.ArgumentParser(description="Generate the gnuplot files and the graph samples from the spec")
    parser.add_argument("--ichor-gp", action="store_true")
    parser.add_argument("--latency-gp", action="store_true")
    parser.add_argument("--p95", action="store_true")
    parser.add_argument("--script-values", action="store_true")
    parser.add_argument("--cava", choices=CAVA_VARIANTS)
    parser.add_argument("--cava-variants", action="store_true")
    parser.add_argument("--cava-series", action="store_true")
    arguments = parser.parse_args()
    if arguments.ichor_gp:
        print(ichor_gp(), end="")
    elif arguments.latency_gp:
        print(latency_gp(), end="")
    elif arguments.p95:
        print(p95_dat(), end="")
    elif arguments.script_values:
        print(script_values(), end="")
    elif arguments.cava:
        print(cava_config(arguments.cava), end="")
    elif arguments.cava_variants:
        print("\n".join(CAVA_VARIANTS))
    elif arguments.cava_series:
        print(cava_series())
    else:
        parser.error("give --ichor-gp, --latency-gp, --p95, --script-values, --cava, --cava-variants or --cava-series")


if __name__ == "__main__":
    main()
