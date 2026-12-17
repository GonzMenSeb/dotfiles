import json
import math
import re
import shlex
import time

from generate import ghostty as chart
from generate.look import channels as css_colour
from generate.shadow import alpha, padding, parse
from tests.vm import vm
from tests.vm.pictures import channels, close_to, luminance, settle

ORIGIN = (80, 60)
APP_CLASS = "com.mitchellh.ghostty"
PROBE_CAPTION = "ichor-probe"
BACKDROP_CAPTION = "ichor-backdrop"
BACKDROP_STRIPES = "stripes"
BACKDROP_GREY = "grey"
NEW_TAB_SETTLE = 0.5
RENDER_SETTLE = 1.5
PARK_GAP = 150
BACKDROP_GAP = 300
LAYER_BREAK = re.compile(r",(?![^()]*\))")

F12_KEY = 16777275
SHORTCUT_KEYS = "busctl --user -j call org.kde.kglobalaccel /kglobalaccel org.kde.KGlobalAccel shortcutKeys as 4 ichor-quick-terminal.desktop _launch '' ''"
EFFECTS = "busctl --user call org.kde.KWin /Effects org.kde.kwin.Effects"
PANE_SETTLE = 0.7
OVERVIEW_SETTLE = 1.0
DESKTOP_WAIT = 240
IDLE_COMMAND = "sleep 600"

BLOCK = "█"
WHITE_ROW, BOLD_ROW, ANSI_ROW = 0, 1, 2
CURSOR_ROW = ANSI_ROW + 8
WHITE_RUN = 20
SWATCH_RUN = 4
GO_FILE = "/tmp/ichor-cells-go"
SIZE_FILE = "/tmp/ichor-size"


def spec(name):
    return chart.lookup(name)


def ansi(number):
    return next(value for key, value in chart.spec().items() if key.startswith(f"ghostty.ansi.{number}."))


def pixels(text):
    return int(text.removesuffix("px"))


def on_windows(condition, body):
    return f"for (const w of workspace.windowList()) {{ if ({condition}) {{ {body} }} }}"


def launch_command(caption, cwd=None, command=None):
    argv = ["systemd-run", "--user", "--collect", "ghostty", "--gtk-single-instance=false"]
    if caption is not None:
        argv.append(f"--title={shlex.quote(caption)}")
    if cwd is not None:
        argv.append(f"--working-directory={shlex.quote(cwd)}")
    line = " ".join(argv)
    return f"{line} -e {command}" if command else line


def windows(condition):
    fields = "id: String(w.internalId), caption: w.caption, x: w.x, y: w.y, width: w.width, height: w.height"
    query = f"(() => {{ const found = []; for (const w of workspace.windowList()) {{ if ({condition}) {{ found.push({{{fields}}}); }} }} return found; }})()"
    return json.loads(vm.kwin_eval(query))


def frame_of(window_id):
    found = windows(f'String(w.internalId) === "{window_id}"')
    return {key: found[0][key] for key in ("x", "y", "width", "height")} if found else None


def open_window(caption, size, tabs=1, cwd=None, command=None):
    condition = f'w.caption === "{caption}"' if caption is not None else f'w.resourceClass === "{APP_CLASS}"'
    known = {w["id"] for w in windows(condition)}
    vm.in_session(launch_command(caption, cwd, command), check=True)
    fresh = []

    def appeared():
        nonlocal fresh
        fresh = [w for w in windows(condition) if w["id"] not in known]
        return bool(fresh)

    settle(appeared, "the Ghostty window")
    window_id = fresh[0]["id"]
    wanted = {"x": ORIGIN[0], "y": ORIGIN[1], "width": size[0], "height": size[1]}
    place = f"w.frameGeometry = {{x: {wanted['x']}, y: {wanted['y']}, width: {wanted['width']}, height: {wanted['height']}}}; workspace.activeWindow = w;"
    vm.kwin_script(on_windows(f'String(w.internalId) === "{window_id}"', place), "ichor-ghostty-place")
    settle(lambda: frame_of(window_id) == wanted, f"the Ghostty window at {wanted}")
    for _ in range(tabs - 1):
        vm.chord("ctrl", "shift", "t")
        time.sleep(NEW_TAB_SETTLE)
    if command and tabs > 1:
        vm.chord("alt", "1")
    time.sleep(RENDER_SETTLE)
    return frame_of(window_id)


def close_all():
    vm.in_session("pkill -x ghostty")
    vm.wait_until(lambda: not windows(f'w.resourceClass === "{APP_CLASS}"'), 15)


def defocus():
    vm.kwin_script(on_windows("w.desktopWindow", "workspace.activeWindow = w;"), "ichor-defocus")


def hide_probe(hidden=True):
    vm.kwin_script(on_windows(f'w.caption === "{PROBE_CAPTION}"', f"w.minimized = {str(hidden).lower()};"), "ichor-probe-toggle")


def output_at(x, y):
    return next(o for o in vm.outputs() if o["x"] <= x < o["x"] + o["width"] and o["y"] <= y < o["y"] + o["height"])


def stop_backdrop():
    vm.in_session("pkill -f '[b]ackdrop.py'")
    vm.wait_until(lambda: not windows(f'w.caption === "{BACKDROP_CAPTION}"'), 10)


def start_backdrop(mode):
    stop_backdrop()
    output = output_at(*ORIGIN)
    argument = mode - output["x"] if isinstance(mode, int) else mode
    vm.in_session(f"(nohup python3 ~/dotfiles/tests/vm/backdrop.py {argument} >/tmp/backdrop.log 2>&1 &)")
    settle(lambda: windows(f'w.caption === "{BACKDROP_CAPTION}"'), "the backdrop window")
    rectangle = f"{{x: {output['x']}, y: {output['y']}, width: {output['width']}, height: {output['height']}}}"
    body = f"w.keepBelow = true; if (w.setMaximize) {{ w.setMaximize(false, false); }} w.frameGeometry = {rectangle};"
    vm.kwin_script(on_windows(f'w.caption === "{BACKDROP_CAPTION}"', body), "ichor-backdrop-place")
    time.sleep(RENDER_SETTLE)


def stage(mode=BACKDROP_GREY):
    hide_probe()
    start_backdrop(mode)


def unstage():
    stop_backdrop()
    hide_probe(False)


def park(frame):
    return frame["x"] + frame["width"] + PARK_GAP, frame["y"] + frame["height"] // 2


def content_origin(frame, tabs):
    top = spec("gc.header.height") + (spec("gc.tabbar.height") if tabs > 1 else 0)
    return frame["x"], frame["y"] + top


def backdrop_grey(picture, frame):
    colour = channels(picture.pixel(frame["x"] + frame["width"] + BACKDROP_GAP, frame["y"] + frame["height"] // 2))
    if len(set(colour)) != 1:
        raise RuntimeError(f"the grey backdrop is not under the window: {colour}")
    return colour


def as_channels(colour):
    return channels(colour) if isinstance(colour, str) else list(colour)


def brightness(colour):
    return sum(as_channels(colour)) / 3


def blend(top, opacity, bottom):
    return [opacity * t + (1 - opacity) * b for t, b in zip(as_channels(top), as_channels(bottom))]


def near(seen, want, tolerance):
    return all(abs(a - b) <= tolerance for a, b in zip(as_channels(seen), as_channels(want)))


def clusters(values, gap):
    groups = []
    for value in sorted(values):
        if groups and value - groups[-1][-1] <= gap:
            groups[-1].append(value)
        else:
            groups.append([value])
    return groups


def measure_run(picture, x, y, dx, dy, colour, tolerance):
    length = 0
    while 0 <= x < picture.width and 0 <= y < picture.height and close_to(picture.pixel(x, y), colour, tolerance):
        length += 1
        x, y = x + dx, y + dy
    return length


def band_width(values, window=8, threshold=6):
    for start in range(len(values) - window):
        if all(abs(values[i + 1] - values[i]) < threshold for i in range(start, start + window)):
            return start
    return len(values)


def blurred_layers(css):
    layers = [parse(layer) for layer in LAYER_BREAK.split(css) if "inset" not in layer]
    return [layer for layer in layers if layer.blur > 0]


def shadow_alpha(css, box, radius, x, y):
    clear = 1.0
    for layer in blurred_layers(css):
        clear *= 1 - alpha(layer, box, radius, x, y)
    return 1 - clear


def shadow_margin(css):
    return max(padding(layer).left for layer in blurred_layers(css))


def corner_offset(radius, row):
    if row >= radius:
        return 0
    return radius - math.sqrt(radius * radius - (radius - row - 0.5) ** 2)


def fit_radius(seen, candidates=range(4, 21)):
    errors = {r: sum(abs(seen[k] - corner_offset(r, k)) for k in range(len(seen))) for r in candidates}
    return min(errors, key=errors.get)


def corner_radius(picture, frame, outside, inside, side, candidates=range(4, 21)):
    direction = 1 if side == "left" else -1
    start = frame["x"] - 6 if side == "left" else frame["x"] + frame["width"] + 5
    filled = brightness(inside)
    limit = filled + 0.45 * (brightness(outside) - filled)
    reach = max(candidates) + 2
    span = range(start, start + direction * (reach + 12), direction)

    def covered(row):
        return sum(min(max((limit - luminance(picture.pixel(x, row))) / (limit - filled), 0), 1) for x in span)

    straight = covered(frame["y"] + reach + 4)
    return fit_radius([straight - covered(frame["y"] + k) for k in range(reach)], candidates)


def first_lit(picture, x, y, dx, dy, threshold, limit=60):
    for _ in range(limit):
        if luminance(picture.pixel(x, y)) >= threshold:
            return x, y
        x, y = x + dx, y + dy
    raise RuntimeError(f"no lit pixel within {limit} px of {(x, y)}")


def ringed_corner_radius(picture, box, threshold, candidates=range(4, 21)):
    middle_x, middle_y = box["x"] + box["width"] // 2, box["y"] + box["height"] // 2
    edge = first_lit(picture, box["x"] - 8, middle_y, 1, 0, threshold)[0]
    top = first_lit(picture, middle_x, box["y"] - 8, 0, 1, threshold)[1]
    reach = max(candidates) + 2
    seen = [first_lit(picture, edge - 2, top + k, 1, 0, threshold)[0] - edge for k in range(reach)]
    return fit_radius(seen, candidates)


def fixture_lines():
    reset = "\\033[0m"
    return [f"\\033[97m{BLOCK * WHITE_RUN}{reset}",
            f"\\033[1;31mB{reset}",
            *[f"\\033[{30 + n}m{BLOCK * SWATCH_RUN}{reset}" for n in range(8)]]


def fixture_command():
    lines = " ".join(shlex.quote(line) for line in fixture_lines())
    script = f"until [ -e {GO_FILE} ]; do sleep 0.2; done; stty size > {SIZE_FILE}; printf '%b\\n' {lines}; exec sleep 600"
    return f"sh -c {shlex.quote(script)}"


def grid_origin(picture, frame, tabs, search=48):
    left, top = content_origin(frame, tabs)
    bright = ansi(15)
    hits = [(x, y) for x in range(left, left + search) for y in range(top, top + search) if close_to(picture.pixel(x, y), bright, 2)]
    if not hits:
        raise RuntimeError(f"no bright block within {search} px of the terminal's top-left {(left, top)}")
    return min(x for x, _ in hits), min(y for _, y in hits)


def over(css, under):
    colour, opacity = css_colour(css)
    return blend(colour, opacity, under)


def seam_columns(picture, frame, row, colour, tolerance=2, margin=40):
    return [x for x in range(frame["x"] + margin, frame["x"] + frame["width"] - margin) if close_to(picture.pixel(x, row), colour, tolerance)]


def extent(picture, left, top, width, height, colour, tolerance):
    hits = [(x, y) for y in range(top, top + height) for x in range(left, left + width) if close_to(picture.pixel(x, y), colour, tolerance)]
    if not hits:
        return None
    return min(x for x, _ in hits), min(y for _, y in hits), max(x for x, _ in hits), max(y for _, y in hits)


def ring_edges(picture, frame, colour, tolerance=6, stride=8, minimum=20):
    rows = [y for y in range(frame["y"], frame["y"] + frame["height"])
            if sum(close_to(picture.pixel(x, y), colour, tolerance)
                   for x in range(frame["x"], frame["x"] + frame["width"], stride)) >= minimum]
    return clusters(rows, 1)


def find_hollow_cell(picture, left, top, width, height, colour, tolerance, cell):
    cell_width, cell_height = cell

    def inked(x, y):
        return close_to(picture.pixel(x, y), colour, tolerance)

    for y in range(top, top + height - cell_height):
        for x in range(left, left + width - cell_width):
            if (inked(x, y) and all(inked(x + dx, y) and inked(x + dx, y + cell_height - 1) for dx in range(cell_width))
                    and all(inked(x, y + dy) and inked(x + cell_width - 1, y + dy) for dy in range(cell_height))
                    and not inked(x + cell_width // 2, y + cell_height // 2)):
                return x, y
    return None


def f12_registered():
    return str(F12_KEY) in vm.in_session(SHORTCUT_KEYS)


def launch_codes(service):
    reply = json.loads(vm.in_session(f"busctl --user -j call org.kde.kglobalaccel /kglobalaccel org.kde.KGlobalAccel shortcutKeys as 4 {service} _launch '' ''"))
    return {code for struct in reply["data"][0] for keys in struct for code in keys}


def ctrl_alt_t_is_ghosttys():
    code = chart.terminal_code()
    return code in launch_codes(chart.TERMINAL_SERVICE) and code not in launch_codes(chart.KONSOLE_SERVICE)


def effect_state(name):
    return tuple(vm.in_session(f"{EFFECTS} {query} s {name}") == "b true" for query in ("isEffectLoaded", "isEffectSupported"))


def desktop_ready():
    try:
        return bool(windows("w.desktopWindow"))
    except (RuntimeError, ValueError, IndexError):
        return False


def wait_for_desktop():
    if not vm.wait_until(desktop_ready, DESKTOP_WAIT):
        raise RuntimeError(f"the desktop did not come back within {DESKTOP_WAIT} s")


def toggle_quick_terminal():
    ghostty = 'w.resourceClass.endsWith("ghostty")'
    known = {w["id"] for w in windows(ghostty)}
    vm.key("tap", "f12")
    fresh = []

    def appeared():
        nonlocal fresh
        fresh = [w for w in windows(ghostty) if w["id"] not in known]
        return bool(fresh)

    settle(appeared, "the quick terminal")
    return fresh[0]


def assert_quick_terminal(case):
    shown = toggle_quick_terminal()

    def spanned():
        frame = frame_of(shown["id"]) or {}
        return next((o for o in vm.outputs() if frame.get("x") == o["x"] and frame.get("width") == o["width"]), None)

    if not vm.wait_until(lambda: spanned() is not None, 30):
        raise RuntimeError(f"the quick terminal does not span an output: {frame_of(shown['id'])} on {vm.outputs()}")
    output = spanned()
    shown = {**shown, **frame_of(shown["id"])}
    case.assertEqual(shown["width"], output["width"])
    case.assertEqual(shown["y"], output["y"])
    case.assertAlmostEqual(shown["height"], round(chart.setting("quick-terminal-size") / 100 * output["height"]), delta=1)
    vm.key("tap", "f12")
    settle(lambda: not windows(f'String(w.internalId) === "{shown["id"]}"'), "the quick terminal to hide")
