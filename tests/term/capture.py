import argparse
import base64
import contextlib
import errno
import json
import os
import random
import re
import select
import signal
import struct
import sys
import threading
import time

from tests.vm import ptyscreen

DEFAULT_TIMEOUT = 20.0
POLL = 0.05
TERM_WAIT = 2.0
SAMPLE_RATE = 44100
CHUNK_SECONDS = 0.02
FRAME_BYTES = struct.calcsize("<hh")
ESCAPES = {"e": "\x1b", "r": "\r", "n": "\n", "\\": "\\"}


class FifoFeeder(threading.Thread):
    def __init__(self, path, kind):
        super().__init__(daemon=True)
        if kind not in ("silence", "noise"):
            raise ValueError(f"fifo kind must be silence or noise, not {kind!r}")
        with contextlib.suppress(FileNotFoundError):
            os.unlink(path)
        os.mkfifo(path)
        self.path, self.kind, self.halt = path, kind, threading.Event()

    def run(self):
        fd = self.open_writer()
        if fd is None:
            return
        size = int(SAMPLE_RATE * CHUNK_SECONDS) * FRAME_BYTES
        noise = random.Random(0)
        due = time.monotonic()
        try:
            while not self.halt.is_set():
                os.write(fd, noise.randbytes(size) if self.kind == "noise" else bytes(size))
                due += CHUNK_SECONDS
                time.sleep(max(0.0, due - time.monotonic()))
        except OSError:
            pass
        finally:
            os.close(fd)

    def open_writer(self):
        while not self.halt.is_set():
            try:
                fd = os.open(self.path, os.O_WRONLY | os.O_NONBLOCK)
            except OSError as error:
                if error.errno != errno.ENXIO:
                    raise
                time.sleep(POLL)
                continue
            os.set_blocking(fd, True)
            return fd
        return None

    def close(self):
        self.halt.set()
        self.join(TERM_WAIT)
        with contextlib.suppress(FileNotFoundError):
            os.unlink(self.path)


def slot_numbers(ansi, aixterm):
    normal = sorted(code for code, name in ansi.items() if name != "default")
    bright = sorted(aixterm)
    return {**{ansi[code]: number for number, code in enumerate(normal)},
            **{aixterm[code]: len(normal) + number for number, code in enumerate(bright)}}


def encode_colour(value, slots):
    if value == "default":
        return value
    if value in slots:
        return slots[value]
    return "#" + value.lower()


def screen_cells(screen, fg_slots, bg_slots):
    return [[[cell.data, encode_colour(cell.fg, fg_slots), encode_colour(cell.bg, bg_slots), bool(cell.bold)]
             for cell in (screen.buffer[y][x] for x in range(screen.columns))]
            for y in range(screen.lines)]


def reap(pid):
    try:
        done, status = os.waitpid(pid, os.WNOHANG)
    except ChildProcessError:
        return 0
    return status if done else None


def terminate(pid):
    for number in (signal.SIGTERM, signal.SIGKILL):
        with contextlib.suppress(ProcessLookupError):
            os.killpg(pid, number)
        until = time.monotonic() + TERM_WAIT
        while time.monotonic() < until:
            if reap(pid) is not None:
                return
            time.sleep(POLL)


def capture(argv, cols, rows, env, sends, snapshots, timeout, fifo=None, cwd=None):
    import pyte
    from pyte import graphics

    fg_slots = slot_numbers(graphics.FG_ANSI, graphics.FG_AIXTERM)
    bg_slots = slot_numbers(graphics.BG_ANSI, graphics.BG_AIXTERM)
    child_env = ptyscreen.child_env({"HOME": os.path.expanduser("~"), **env})
    feeder = FifoFeeder(*fifo) if fifo else None
    pid, master = ptyscreen.start({"argv": argv, "cols": cols, "rows": rows}, child_env, cwd or child_env["HOME"])
    if feeder:
        feeder.start()

    class Screen(pyte.Screen):
        def write_process_input(self, data):
            os.write(master, data.encode())

    screen = Screen(cols, rows)
    stream, apc, raw, taken = pyte.ByteStream(screen), ptyscreen.ApcFilter(), bytearray(), []
    events = sorted([(at, 0, data) for at, data in sends] + [(at, 1, None) for at in snapshots], key=lambda event: event[:2])
    readable, status = True, None

    def read(limit):
        nonlocal readable
        while readable and select.select([master], [], [], limit)[0]:
            try:
                data = os.read(master, 65536)
            except OSError:
                data = b""
            if not data:
                readable = False
                return
            raw.extend(data)
            stream.feed(apc.feed(data))
            limit = 0

    def snapshot(at):
        taken.append({"at": at, "cells": screen_cells(screen, fg_slots, bg_slots)})

    started = time.monotonic()
    try:
        while status is None and time.monotonic() - started < timeout:
            elapsed = time.monotonic() - started
            while events and events[0][0] <= elapsed:
                at, kind, data = events.pop(0)
                if kind == 1:
                    snapshot(at)
                else:
                    with contextlib.suppress(OSError):
                        os.write(master, data)
            wait = min(POLL, events[0][0] - elapsed) if events else POLL
            if readable:
                read(max(wait, 0.0))
            else:
                time.sleep(max(wait, 0.0))
            status = reap(pid)
        read(0)
        if status is None:
            terminate(pid)
        for at, kind, _ in events:
            if kind == 1:
                snapshot(at)
    finally:
        os.close(master)
        if feeder:
            feeder.close()
    return {"exit": None if status is None else os.waitstatus_to_exitcode(status),
            "raw": base64.b64encode(bytes(raw)).decode(), "snapshots": taken}


def unescape(text):
    return re.sub(r"\\(.)", lambda match: ESCAPES.get(match.group(1), match.group(0)), text)


def parse_arguments(arguments):
    split = arguments.index("--") if "--" in arguments else len(arguments)
    parser = argparse.ArgumentParser(prog="python3 -m tests.term.capture")
    parser.add_argument("--cols", type=int, required=True)
    parser.add_argument("--rows", type=int, required=True)
    parser.add_argument("--cwd")
    parser.add_argument("--env", action="append", default=[])
    parser.add_argument("--send", action="append", default=[])
    parser.add_argument("--snapshot", type=float, action="append", default=[])
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    parser.add_argument("--fifo")
    options = parser.parse_args(arguments[:split])
    command = arguments[split + 1:]
    if not command:
        parser.error("no command after --")
    return options, command


def main(arguments):
    options, command = parse_arguments(arguments)
    sends = []
    for item in options.send:
        seconds, _, text = item.partition(":")
        sends.append((float(seconds), unescape(text).encode()))
    fifo = tuple(options.fifo.rpartition(":")[::2]) if options.fifo else None
    result = capture(command, options.cols, options.rows, dict(item.split("=", 1) for item in options.env),
                     sends, options.snapshot, options.timeout, fifo, options.cwd)
    json.dump(result, sys.stdout)


if __name__ == "__main__":
    main(sys.argv[1:])
