import argparse
import math
import re
from functools import cache
from pathlib import Path

from generate.chart import load_surface
from generate.termchart import committed

MODES = {"Bar": 1, "Text": 2, "Graph": 3}
METER_OF_LABEL = {"Load": "LoadAverage", "Host": "Hostname"}
FIELD_OF_HEADER = {"PRI": "PRIORITY", "NI": "NICE", "RES": "M_RESIDENT", "PRIV": "M_PRIV", "S": "STATE",
                   "CPU%": "PERCENT_CPU", "MEM%": "PERCENT_MEM", "TIME+": "TIME"}
SORT_DIRECTION = {"▽": -1, "△": 1}
HTOP_RULINGS = {
    "hide_kernel_threads": 1, "hide_userland_threads": 1, "shadow_other_users": 1, "show_program_path": 0,
    "highlight_base_name": 1, "highlight_megabytes": 1, "highlight_threads": 1, "screen_tabs": 0,
    "detailed_cpu_time": 0, "cpu_count_from_one": 0, "show_cpu_usage": 1, "show_cpu_frequency": 0,
    "show_cpu_temperature": 0, "show_cached_memory": 1, "account_guest_in_cpu_meter": 0,
}
HTOP_SCREEN_RULINGS = {"tree_view_always_by_pid": 0}
BTOP_GRADIENTS = ("cpu", "temp", "used", "available", "cached", "free", "download", "upload", "process")
UNCHARTED_THEME_TOKENS = {"proc_pause_bg": "smoke", "proc_follow_bg": "smoke", "proc_banner_bg": "smoke",
                          "followed_bg": "smoke", "proc_banner_fg": "ivory", "followed_fg": "ivory"}
BTOP_RULINGS = {
    "theme_background": False, "truecolor": True, "graph_symbol": "braille", "rounded_corners": True,
    "clock_format": "%H:%M:%S", "cpu_single_graph": True, "show_swap": False, "swap_disk": False,
    "show_io_stat": False, "io_mode": False, "show_battery": False, "show_cpu_watts": False,
    "save_config_on_exit": False,
}


@cache
def htop():
    return load_surface("htop")


@cache
def btop():
    return load_surface("btop")


def meters(column):
    labels = htop()[f"htop.screen.columns.{column}.meters"].split(", ")
    words = htop()[f"htop.screen.columns.{column}.modes"].split()
    words += [words[-1]] * (len(labels) - len(words))
    return [METER_OF_LABEL.get(label, label) for label in labels], [MODES[word] for word in words]


def column_lines():
    lines, column = [], 0
    while f"htop.screen.columns.{column}.meters" in htop():
        names, modes = meters(column)
        lines += [f"column_meters_{column}={' '.join(names)}", f"column_meter_modes_{column}={' '.join(map(str, modes))}"]
        column += 1
    return lines


def header_columns():
    row = committed()["htop"]["hero"][htop()["htop.screen.colheader.row"]]
    marker = htop()["htop.colheader.sort.marker"]
    text = row["text"].replace(marker, " ")
    return [(FIELD_OF_HEADER.get(match.group(), match.group()), row["roles"][match.start()]) for match in re.finditer(r"\S+", text)]


def tree_view():
    function_bar = committed()["htop"]["hero"][htop()["htop.screen.rows"] - 1]["text"]
    return int(f"F5{htop()['htop.fbar.f5.label.tree_mode']}" in function_bar)


def screen_lines():
    columns = header_columns()
    sort_field = next(field for field, role in columns if role == htop()["htop.colheader.sort.attr"])
    direction = SORT_DIRECTION[htop()["htop.colheader.sort.marker"]]
    return [f"screen:Main={' '.join(field for field, _ in columns)}",
            f".sort_key={sort_field}", f".tree_sort_key={sort_field}",
            f".sort_direction={direction}", f".tree_sort_direction={direction}",
            f".tree_view={tree_view()}",
            *(f".{key}={value}" for key, value in HTOP_SCREEN_RULINGS.items())]


def htoprc() -> str:
    lines = ["config_reader_min_version=3", f"color_scheme={htop()['htop.scheme.number']}",
             *(f"{key}={value}" for key, value in HTOP_RULINGS.items()),
             f"header_margin={int(htop()['htop.screen.pad'] > 0)}",
             f"header_layout={htop()['htop.screen.header_layout']}",
             *column_lines(), *screen_lines()]
    return "\n".join(lines) + "\n"


def channels(colour):
    return [int(colour[i:i + 2], 16) for i in (1, 3, 5)]


def btop_gradient(stops: list[str]) -> list[str]:
    start, mid, end = map(channels, stops)
    steps = btop()["btop.gradient.interp.mid_pct"]
    gradient = []
    for step in range(btop()["btop.gradient.interp.steps"] + 1):
        low, high, offset = (start, mid, 0) if step <= steps else (mid, end, steps)
        gradient.append("#" + "".join(f"{a + math.trunc((step - offset) * (b - a) / steps):02x}" for a, b in zip(low, high)))
    return gradient


def theme_line(key, colour):
    return f'theme[{key}]="{colour}"'


def btop_theme() -> str:
    plain = sorted((key.removeprefix("btop.theme.") for key in btop() if key.startswith("btop.theme.")), key=lambda key: key != "main_bg")
    lines = [theme_line(key, btop()[f"btop.theme.{key}"]) for key in plain]
    for name in BTOP_GRADIENTS:
        for position, part in enumerate(("start", "mid", "end")):
            lines.append(theme_line(f"{name}_{part}", btop()[f"btop.gradient.{name}.stop{position}"]))
    lines += [theme_line(key, btop()[f"btop.token.{token}"]) for key, token in UNCHARTED_THEME_TOKENS.items()]
    return "\n".join(lines) + "\n"


def conf_value(value):
    return str(value).lower() if isinstance(value, bool) else f'"{value}"' if isinstance(value, str) else str(value)


def btop_conf() -> str:
    settings = {"color_theme": Path(btop()["btop.files.theme"]).stem, **BTOP_RULINGS,
                "update_ms": btop()["btop.cpu.title.interval.ms"]}
    return "".join(f"{key} = {conf_value(value)}\n" for key, value in settings.items())


def main():
    parser = argparse.ArgumentParser(description="Generate the htop and btop configuration from the spec")
    parser.add_argument("--htoprc", action="store_true")
    parser.add_argument("--htop-floor", action="store_true")
    parser.add_argument("--btop-conf", action="store_true")
    parser.add_argument("--btop-theme", action="store_true")
    arguments = parser.parse_args()
    if arguments.htoprc:
        print(htoprc(), end="")
    elif arguments.htop_floor:
        print(htop()["htop.files.htop.min_version"])
    elif arguments.btop_conf:
        print(btop_conf(), end="")
    elif arguments.btop_theme:
        print(btop_theme(), end="")
    else:
        parser.error("give --htoprc, --htop-floor, --btop-conf or --btop-theme")


if __name__ == "__main__":
    main()
