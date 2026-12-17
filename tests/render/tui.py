import argparse
import fcntl
import json
import os
import pty
import select
import struct
import sys
import termios
import time


def read_for(fd, seconds):
    chunks, deadline = [], time.monotonic() + seconds
    while (left := deadline - time.monotonic()) > 0:
        if not select.select([fd], [], [], left)[0]:
            break
        try:
            data = os.read(fd, 65536)
        except OSError:
            break
        if not data:
            break
        chunks.append(data)
    return b"".join(chunks)


def run(argv, cwd, rows, cols, settle=3.0, exit_keys=b":q\r"):
    pid, fd = pty.fork()
    if pid == 0:
        fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        os.chdir(cwd)
        os.execvp(argv[0], argv)
    output = read_for(fd, settle)
    os.write(fd, exit_keys)
    output += read_for(fd, 10)
    _, status = os.waitpid(pid, 0)
    os.close(fd)
    return output.decode("latin-1"), os.waitstatus_to_exitcode(status)


def main():
    parser = argparse.ArgumentParser(description="Run a command under a pty, quit it, and print what it wrote as JSON.")
    parser.add_argument("--cwd", default=".")
    parser.add_argument("--rows", type=int, default=40)
    parser.add_argument("--cols", type=int, default=150)
    parser.add_argument("argv", nargs="+")
    arguments = parser.parse_args()
    output, code = run(arguments.argv, arguments.cwd, arguments.rows, arguments.cols)
    sys.stdout.write(json.dumps({"output": output, "exit": code}))


if __name__ == "__main__":
    main()
