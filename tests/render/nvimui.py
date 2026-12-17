import json
import os
import queue
import shutil
import subprocess
import tempfile
import threading
import time
from dataclasses import astuple, dataclass
from pathlib import Path

import msgpack


@dataclass(frozen=True)
class Cell:
    ch: str
    fg: str | None
    bg: str | None
    sp: str | None
    bold: bool
    italic: bool
    underline: bool
    undercurl: bool
    reverse: bool


@dataclass(frozen=True)
class Run:
    text: str
    fg: str | None
    bg: str | None
    bold: bool
    italic: bool
    underline: bool
    undercurl: bool


COLOURS = (("fg", "foreground"), ("bg", "background"), ("sp", "special"))
FLAGS = ("bold", "italic", "underline", "undercurl", "reverse")


def to_hex(value):
    return None if value is None or value < 0 else f"#{value:06x}"


def from_hex(value):
    return None if value is None else int(value[1:], 16)


class Grid:
    def __init__(self, rows=0, cols=0):
        self.rows, self.cols = rows, cols
        self.defaults = {"fg": None, "bg": None}
        self.attrs = {}
        self.chars = []
        self.hls = []
        self.resize(rows, cols)

    def resize(self, rows, cols):
        self.rows, self.cols = rows, cols
        self.chars = [[" "] * cols for _ in range(rows)]
        self.hls = [[0] * cols for _ in range(rows)]

    def apply(self, events):
        for name, *calls in events:
            handler = getattr(self, f"on_{name}", None)
            for args in calls if handler else ():
                handler(*args)

    def on_default_colors_set(self, rgb_fg, rgb_bg, *_):
        self.defaults = {"fg": to_hex(rgb_fg or None), "bg": to_hex(rgb_bg or None)}

    def on_hl_attr_define(self, hl_id, rgb_attr, *_):
        self.attrs[hl_id] = rgb_attr

    def on_grid_resize(self, _grid, cols, rows):
        self.resize(rows, cols)

    def on_grid_clear(self, _grid):
        self.resize(self.rows, self.cols)

    def on_grid_line(self, _grid, row, col, cells, *_):
        hl = 0
        for cell in cells:
            text, hl, repeat = cell[0], (cell[1] if len(cell) > 1 else hl), (cell[2] if len(cell) > 2 else 1)
            for _ in range(repeat):
                self.chars[row][col] = text
                self.hls[row][col] = hl
                col += 1

    def on_grid_scroll(self, _grid, top, bottom, left, right, rows, _cols):
        order = range(top, bottom - rows) if rows > 0 else range(bottom - 1, top - rows - 1, -1)
        for target in order:
            source = target + rows
            self.chars[target][left:right] = self.chars[source][left:right]
            self.hls[target][left:right] = self.hls[source][left:right]

    def cell(self, row, col):
        attr = self.attrs.get(self.hls[row][col], {})
        colours = {key: to_hex(attr[name]) if name in attr else self.defaults.get(key) for key, name in COLOURS}
        return Cell(self.chars[row][col], colours["fg"], colours["bg"], colours["sp"],
                    *(bool(attr.get(flag)) for flag in FLAGS))

    def text(self, row):
        return "".join(self.chars[row])

    def runs(self, row):
        runs = []
        for col in range(self.cols):
            cell = self.cell(row, col)
            attributes = (cell.fg, cell.bg, cell.bold, cell.italic, cell.underline, cell.undercurl)
            if runs and runs[-1][1] == attributes:
                runs[-1][0].append(cell.ch)
            else:
                runs.append(([cell.ch], attributes))
        return [Run("".join(chars), *attributes) for chars, attributes in runs]

    def to_json(self):
        cells = [[list(astuple(self.cell(row, col))) for col in range(self.cols)] for row in range(self.rows)]
        return json.dumps({"rows": self.rows, "cols": self.cols, "cells": cells}, ensure_ascii=False)

    @classmethod
    def from_json(cls, text):
        data = json.loads(text)
        grid = cls(data["rows"], data["cols"])
        ids = {}
        for row, line in enumerate(data["cells"]):
            for col, (ch, fg, bg, sp, *flags) in enumerate(line):
                key = (fg, bg, sp, *flags)
                if key not in ids:
                    ids[key] = len(ids) + 1
                    attr = {name: from_hex(value) for (_, name), value in zip(COLOURS, (fg, bg, sp)) if value}
                    attr.update({flag: True for flag, on in zip(FLAGS, flags) if on})
                    grid.attrs[ids[key]] = attr
                grid.chars[row][col], grid.hls[row][col] = ch, ids[key]
        return grid


class Nvim:
    def __init__(self, nvim, argv, env, cwd):
        self.process = subprocess.Popen([str(nvim), "--embed", *argv], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, env=env, cwd=cwd)
        self.messages = queue.Queue()
        self.unpacker = msgpack.Unpacker(raw=False)
        self.next_id = 0
        self.grid = Grid()
        self.reader = threading.Thread(target=self.read, daemon=True)
        self.reader.start()

    def read(self):
        while chunk := self.process.stdout.read1(65536):
            self.unpacker.feed(chunk)
            for message in self.unpacker:
                self.messages.put(message)
        self.messages.put(None)

    def send(self, message):
        self.process.stdin.write(msgpack.packb(message, use_bin_type=True))
        self.process.stdin.flush()

    def handle(self, message):
        if message is None:
            raise RuntimeError("nvim exited")
        kind, *rest = message
        if kind == 2 and rest[0] == "redraw":
            self.grid.apply(rest[1])
        elif kind == 0:
            self.send([1, rest[0], "not handled by the test rig", None])

    def request(self, method, *args, timeout=20):
        self.next_id += 1
        self.send([0, self.next_id, method, list(args)])
        deadline = time.monotonic() + timeout
        while True:
            try:
                message = self.messages.get(timeout=max(deadline - time.monotonic(), 0.001))
            except queue.Empty:
                raise TimeoutError(f"nvim did not answer {method} in {timeout} s") from None
            if message and message[0] == 1 and message[1] == self.next_id:
                if message[2]:
                    raise RuntimeError(f"{method}: {message[2]}")
                return message[3]
            self.handle(message)

    def settle(self, quiet, timeout):
        deadline = time.monotonic() + timeout
        while True:
            wait = min(quiet, deadline - time.monotonic())
            if wait <= 0:
                raise TimeoutError(f"nvim kept redrawing for {timeout} s")
            try:
                self.handle(self.messages.get(timeout=wait))
            except queue.Empty:
                return

    def close(self):
        self.process.kill()
        self.process.wait()
        self.reader.join()
        self.process.stdin.close()
        self.process.stdout.close()


def step_call(step):
    if "ex" in step:
        return "nvim_command", step["ex"]
    if "lua" in step:
        return "nvim_exec_lua", step["lua"], []
    if "keys" in step:
        return "nvim_input", step["keys"]
    raise ValueError(f"unknown scene step {step}")


def run_scene(scene, nvim="nvim", env=None):
    work = Path(tempfile.mkdtemp(prefix="ichor-scene-"))
    try:
        dirs = {name: work / name for name in ("XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_DATA_HOME")}
        for name, path in dirs.items():
            path.mkdir()
        for name, text in scene.get("config", {}).items():
            file = dirs["XDG_CONFIG_HOME"] / "nvim" / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(text)
        full_env = {**os.environ, **{name: str(path) for name, path in dirs.items()}, **(env or {})}
        timeout = scene.get("timeout", 20)
        session = Nvim(nvim, scene.get("args", []), full_env, scene.get("cwd"))
        try:
            session.request("nvim_ui_attach", scene["cols"], scene["rows"], {"ext_linegrid": True, "rgb": True},
                            timeout=timeout)
            for step in scene.get("setup", []):
                session.request(*step_call(step), timeout=timeout)
            session.settle(scene.get("settle", 0.4), timeout)
            return session.grid
        finally:
            session.close()
    finally:
        shutil.rmtree(work, ignore_errors=True)
