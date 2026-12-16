import argparse
import re
from functools import cache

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


@cache
def htop():
    return load_surface("htop")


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


def main():
    parser = argparse.ArgumentParser(description="Generate the htop and btop configuration from the spec")
    parser.add_argument("--htoprc", action="store_true")
    parser.add_argument("--htop-floor", action="store_true")
    arguments = parser.parse_args()
    if arguments.htoprc:
        print(htoprc(), end="")
    elif arguments.htop_floor:
        print(htop()["htop.files.htop.min_version"])
    else:
        parser.error("give --htoprc or --htop-floor")


if __name__ == "__main__":
    main()
