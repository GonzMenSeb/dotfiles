import json
import re
import shlex

from tests.term.ghostty import parse_show_config
from tests.term.grid import Grid
from tests.vm import vm

GUEST_REPO = "~/dotfiles"
TERMINAL_ENV = {"LANG": "C.UTF-8", "TERM": "xterm-ghostty"}


def capture(argv, cols, rows, env=None, sends=(), snapshots=(), timeout=20, fifo=None, cwd=None):
    options = [f"--cols {cols}", f"--rows {rows}", f"--timeout {timeout}"]
    if cwd:
        options.append(f"--cwd {shlex.quote(cwd)}")
    options += [f"--env {shlex.quote(f'{name}={value}')}" for name, value in {**TERMINAL_ENV, **(env or {})}.items()]
    options += [f"--send {shlex.quote(f'{at}:{text}')}" for at, text in sends]
    options += [f"--snapshot {at}" for at in snapshots]
    if fifo:
        options.append(f"--fifo {shlex.quote(fifo)}")
    command = f"cd {GUEST_REPO} && python3 -m tests.term.capture {' '.join(options)} -- {shlex.join(argv)}"
    return json.loads(vm.ssh(command).stdout)


def grids(result):
    return [Grid.from_capture(result, index) for index in range(len(result["snapshots"]))]


def ghostty_colours():
    return parse_show_config(vm.ssh("ghostty +show-config").stdout)


def section(output, step):
    found, inside = [], False
    for line in output.splitlines():
        if re.fullmatch(r"\d\d-[\w-]+", line) or line.startswith("ichor:"):
            inside = line == step
        elif inside and not line.startswith("  took "):
            found.append(line)
    return found


def file_hash(path):
    return vm.ssh(f"sha256sum {path}").stdout.split()[0]
