import fcntl
import json
import os
import pwd
import re
import select
import signal
import struct
import subprocess
import sys
import termios
import time
from functools import cache
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
BASE_PATH = "/usr/local/bin:/usr/bin"
DEFAULT = "default"
ZERO_WIDTH = "​"
ZERO_WIDTH_MARK = "̴"
EXPECT_TIMEOUT = 20
POLL = 0.05
QUIET = 0.4
DRAIN_LIMIT = 5.0
EXIT_WAIT = 2.0


def child_env(script_env):
    user = pwd.getpwuid(os.getuid()).pw_name
    return {
        "PATH": BASE_PATH,
        "USER": user,
        "LOGNAME": user,
        "TERM": "xterm-ghostty",
        "COLORTERM": "truecolor",
        "LANG": "C.UTF-8",
        "XDG_RUNTIME_DIR": f"/run/user/{os.getuid()}",
        **script_env,
    }


class ApcFilter:
    def __init__(self):
        self.commands = []
        self.held = b""
        self.inside = None

    def feed(self, data):
        data, self.held = self.held + data, b""
        passed, start = bytearray(), 0
        while start < len(data):
            if self.inside is None:
                esc = data.find(b"\x1b", start)
                if esc < 0:
                    passed += data[start:]
                    break
                passed += data[start:esc]
                if esc + 1 == len(data):
                    self.held = data[esc:]
                    break
                if data[esc + 1:esc + 2] == b"_":
                    self.inside, start = bytearray(), esc + 2
                else:
                    passed += b"\x1b"
                    start = esc + 1
            else:
                end = data.find(b"\x1b\\", start)
                if end < 0:
                    cut = len(data) - 1 if data.endswith(b"\x1b") else len(data)
                    self.inside += data[start:cut]
                    self.held = data[cut:]
                    break
                self.inside += data[start:end]
                self.commands.append(self.inside.decode("latin-1"))
                self.inside, start = None, end + 2
        return bytes(passed)


def sgr_updates(attrs):
    values, changes, index = list(attrs) or [0], {}, 0
    while index < len(values):
        attr = values[index]
        index += 1
        if attr == 0:
            changes["fg"] = changes["bg"] = DEFAULT
        elif 30 <= attr <= 37:
            changes["fg"] = ("ansi", attr - 30)
        elif 90 <= attr <= 97:
            changes["fg"] = ("ansi", attr - 90 + 8)
        elif attr == 39:
            changes["fg"] = DEFAULT
        elif 40 <= attr <= 47:
            changes["bg"] = ("ansi", attr - 40)
        elif 100 <= attr <= 107:
            changes["bg"] = ("ansi", attr - 100 + 8)
        elif attr == 49:
            changes["bg"] = DEFAULT
        elif attr in (38, 48):
            side = "fg" if attr == 38 else "bg"
            mode = values[index] if index < len(values) else None
            if mode == 5 and index + 1 < len(values):
                number, index = values[index + 1], index + 2
                if number < 16:
                    changes[side] = ("ansi", number)
                else:
                    changes.pop(side, None)
            elif mode == 2 and index + 3 < len(values):
                red, green, blue = values[index + 1:index + 4]
                changes[side] = f"#{red:02x}{green:02x}{blue:02x}"
                index += 4
            else:
                index = len(values)
    return changes


def build_screen(cols, rows, master):
    import pyte

    class Screen(pyte.Screen):
        def __init__(self, *size):
            super().__init__(*size)
            self.titles = []

        def select_graphic_rendition(self, *attrs, **kwargs):
            super().select_graphic_rendition(*attrs, **kwargs)
            changes = sgr_updates(attrs)
            if changes:
                self.cursor.attrs = self.cursor.attrs._replace(**changes)

        def draw(self, data):
            super().draw(data.replace(ZERO_WIDTH, ZERO_WIDTH_MARK))

        def set_title(self, param):
            self.titles.append(param)
            super().set_title(param)

        def write_process_input(self, data):
            os.write(master, data.encode())

    return Screen(cols, rows)


def colour_of(value):
    if isinstance(value, tuple):
        return list(value)
    if re.fullmatch(r"[0-9a-fA-F]{6}", value):
        return "#" + value.lower()
    return value


def snapshot(screen):
    grid, zero_width = [], []
    for y in range(screen.lines):
        row, marks = [], 0
        for x in range(screen.columns):
            cell = screen.buffer[y][x]
            marks += cell.data.count(ZERO_WIDTH_MARK)
            row.append([cell.data.replace(ZERO_WIDTH_MARK, ""), colour_of(cell.fg), colour_of(cell.bg), bool(cell.bold)])
        grid.append(row)
        zero_width.append(marks)
    return grid, zero_width


def pump(master, stream, apc, seconds):
    if not select.select([master], [], [], seconds)[0]:
        return False
    try:
        data = os.read(master, 65536)
    except OSError:
        return None
    if not data:
        return None
    stream.feed(apc.feed(data))
    return True


def settle(master, stream, apc):
    limit = time.monotonic() + DRAIN_LIMIT
    while time.monotonic() < limit and pump(master, stream, apc, QUIET):
        pass


def start(script, env, cwd):
    master, slave = os.openpty()
    cell_width, cell_height = script.get("cell", (0, 0))
    size = (script["rows"], script["cols"], script["cols"] * cell_width, script["rows"] * cell_height)
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", *size))
    pid = os.fork()
    if pid == 0:
        try:
            os.close(master)
            os.login_tty(slave)
            os.chdir(cwd)
            os.execvpe(script["argv"][0], script["argv"], env)
        finally:
            os._exit(127)
    os.close(slave)
    return pid, master


def stop(pid):
    for number in (signal.SIGHUP, signal.SIGKILL):
        try:
            os.killpg(pid, number)
        except ProcessLookupError:
            return
        until = time.monotonic() + EXIT_WAIT
        while time.monotonic() < until:
            try:
                if os.waitpid(pid, os.WNOHANG)[0]:
                    return
            except ChildProcessError:
                return
            time.sleep(POLL)


def run(script):
    import pyte

    env = child_env(script.get("env", {}))
    cwd = script.get("cwd") or env["HOME"]
    pid, master = start(script, env, cwd)
    screen = build_screen(script["cols"], script["rows"], master)
    stream, apc = pyte.ByteStream(screen), ApcFilter()
    screens, zero_widths, unmatched = [], [], []
    try:
        for index, step in enumerate(script["steps"]):
            if step.get("before"):
                done = subprocess.run(step["before"], shell=True, env=env, cwd=cwd, stdin=subprocess.DEVNULL,
                                      stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
                if done.returncode:
                    raise SystemExit(f"step {index}: {step['before']!r} exited {done.returncode}: {done.stderr.strip()}")
            if step.get("send"):
                os.write(master, step["send"].encode())
            pattern = re.compile(step["expect"]) if step.get("expect") else None
            until = time.monotonic() + step.get("timeout", EXPECT_TIMEOUT)

            def shown():
                return pattern is None or bool(pattern.search("\n".join(screen.display).replace(ZERO_WIDTH_MARK, "")))

            alive = True
            while alive is not None and not shown() and time.monotonic() < until:
                alive = pump(master, stream, apc, POLL)
            if not shown():
                unmatched.append(index)
            settle(master, stream, apc)
            grid, zero_width = snapshot(screen)
            screens.append(grid)
            zero_widths.append(zero_width)
    finally:
        stop(pid)
        os.close(master)
    return {"screens": screens, "zero_width": zero_widths, "apc": apc.commands, "titles": screen.titles, "unmatched": unmatched}


@cache
def tokens():
    return json.loads((REPO / "spec" / "tokens.json").read_text())


@cache
def terminal_foreground():
    from generate.chart import load_surface
    return load_surface("ghostty")["ghostty.chrome.term.color"]


def resolve(colour, role):
    if role not in ("fg", "bg"):
        raise ValueError(f"role must be fg or bg, not {role!r}")
    if colour == DEFAULT:
        return terminal_foreground() if role == "fg" else None
    if isinstance(colour, (list, tuple)):
        kind, number = colour
        if kind != "ansi":
            raise ValueError(f"unknown colour {colour!r}")
        return tokens()["ansi"][number]
    return colour.lower()


def main():
    json.dump(run(json.load(sys.stdin)), sys.stdout)


if __name__ == "__main__":
    main()
