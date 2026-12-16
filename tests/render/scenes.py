import json
import subprocess
from collections import namedtuple
from functools import cache
from pathlib import Path

from generate import nvimsite
from generate.chart import load_surface
from generate.nvcells import OUT

PALETTE = json.loads(nvimsite.TOKENS.read_text())["palette"]
FILE = "internal/proxy/health.go"
GIT_ENV = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}
SEVERITIES = {"e": "ERROR", "w": "WARN"}


@cache
def chart():
    return json.loads(OUT.read_text())


@cache
def gutter():
    nv = load_surface("nv")
    return nv["nv.editor.sign.width"] + nv["nv.editor.number.width"] + nv["nv.editor.gap.width"]


def expand(line):
    return line.replace("\t", " " * load_surface("nv")["nv.editor.tabstop"])


def byte_column(line, column):
    width = load_surface("nv")["nv.editor.tabstop"]
    for index, char in enumerate(line):
        span = width if char == "\t" else 1
        if column < span:
            return index
        column -= span
    return len(line)


Entry = namedtuple("Entry", "path is_dir is_open git")


def tree_entries():
    stack = []
    for row in chart()["tree"][1:]:
        del stack[len(row.get("im", "")):]
        yield Entry(Path(*stack, row["n"]), bool(row.get("dir")), bool(row.get("open")), row.get("g"))
        if row.get("dir"):
            stack.append(row["n"])


def committed_health():
    marks = chart()["hero_state"]["git"]
    lines = []
    for number, line in enumerate(chart()["go"], 1):
        mark = marks.get(str(number))
        if mark != "a":
            lines.append(f"{line} // before" if mark == "c" else line)
        if mark == "d":
            lines.append("\t// removed")
    return "\n".join(lines) + "\n"


def hero_project(root):
    data = chart()
    project = Path(root) / data["tree"][0]["n"]
    working = {}
    for path, is_dir, _, state in tree_entries():
        if is_dir:
            (project / path).mkdir(parents=True, exist_ok=True)
        elif path.name == "health.go":
            working[path] = ("\n".join(data["go"]) + "\n", committed_health())
        else:
            text = f"{path.name}\n"
            working[path] = (text, None if state == "U" else f"{path.name} before\n" if state == "M" else text)
    git = lambda *args: subprocess.run(["git", "-c", "commit.gpgsign=false", "-c", "user.name=ichor", "-c", "user.email=ichor@example.invalid",
                                        *args], cwd=project, env={**GIT_ENV, "PATH": "/usr/bin:/bin"}, check=True, capture_output=True)
    git("init", "-q", "-b", "main")
    for path, (_, committed) in working.items():
        if committed is not None:
            (project / path).write_text(committed)
    git("add", "-A")
    git("commit", "-q", "-m", "edge-proxies")
    for path, (text, _) in working.items():
        (project / path).write_text(text)
    return project


def code_column(number, text):
    line = chart()["go"][number - 1]
    return gutter() + len(expand(line[:line.index(text)]))


def diagnostics_step():
    data = chart()
    items = []
    for number, spec in data["hero_state"]["diagnostics"].items():
        line = data["go"][int(number) - 1]
        start = line.index(spec["at"])
        items.append(f'{{lnum = {int(number) - 1}, col = {start}, end_col = {start + len(spec["at"])}, '
                     f'severity = vim.diagnostic.severity.{SEVERITIES[spec["sev"]]}, message = {json.dumps(spec["msg"])}}}')
    return {"lua": "vim.diagnostic.set(vim.api.nvim_create_namespace('ichor-scene'), 0, {" + ", ".join(items) + "})"}


def report_step(expressions):
    lines = ", ".join(f'"{name}=" .. tostring({expression})' for name, expression in expressions.items())
    return {"lua": f"vim.api.nvim_buf_set_lines(0, 0, -1, false, {{{lines}}}); vim.fn.winrestview({{topline = 1}})"}


def hl_expression(group, attribute="fg"):
    return (f'(function() local value = vim.api.nvim_get_hl(0, {{name = "{group}", link = false}}).{attribute} '
            f'return value and string.format("#%06x", value) end)()')


MESSAGES = '(vim.api.nvim_exec2("messages", {output = true}).output:gsub("\\n", " | "))'


def extended(scene, *steps):
    return {**scene, "setup": [*scene["setup"], *steps]}


def line_row(grid, number, left=0):
    load = load_surface("nv")
    start = left + load["nv.editor.sign.width"]
    for row in range(grid.rows):
        if grid.text(row)[start:start + load["nv.editor.number.width"]].strip() == str(number):
            return row
    raise LookupError(f"line {number} is not on screen")


def read_report(grid, left=0):
    pairs = (grid.text(row)[left + gutter():].rstrip().partition("=") for row in range(grid.rows))
    return {name: value for name, equals, value in pairs if equals}


def syntax_scene(project):
    state = chart()["hero_state"]
    line, column = state["cursor"]
    return {
        "rows": load_surface("nv")["nv.screen.rows"],
        "cols": 120,
        "cwd": str(project),
        "setup": [
            {"ex": f"edit {FILE}"},
            {"lua": f"vim.fn.winrestview({{topline = {state['first']}, lnum = {line}, "
                    f"col = {byte_column(chart()['go'][line - 1], column)}}})"},
        ],
    }


def open_directories_step(project):
    paths = [str(project / entry.path) for entry in tree_entries() if entry.is_open]
    return {"lua": f"""
local manager, filesystem = require('neo-tree.sources.manager'), require('neo-tree.sources.filesystem')
for _, path in ipairs({{{", ".join(map(json.dumps, paths))}}}) do
  local state = manager.get_state('filesystem')
  local node = state.tree:get_node(path)
  if node and not node:is_expanded() then filesystem.toggle_directory(state, node) end
  vim.wait(3000, function() local current = state.tree:get_node(path); return current and current:is_expanded() end, 20)
end"""}


def hero_scene(project):
    state = chart()["hero_state"]
    line, column = state["cursor"]
    return {
        "rows": load_surface("nv")["nv.screen.rows"],
        "cols": 150,
        "cwd": str(project),
        "timeout": 40,
        "setup": [
            {"ex": f"edit {FILE}"},
            {"lua": "for _, name in ipairs({'internal/proxy/pool.go', 'deploy/terraform/main.tf', 'README.md'}) do "
                    "vim.cmd.badd(name); vim.fn.bufload(name) end"},
            diagnostics_step(),
            {"ex": "Neotree show"},
            {"lua": "vim.wait(3000, function() return require('neo-tree.sources.manager').get_state('filesystem').tree ~= nil end, 20)"},
            open_directories_step(project),
            {"ex": f"Neotree show reveal_file={FILE}"},
            {"lua": "vim.bo.modified = true"},
            {"lua": "vim.wait(5000, function() return vim.b.gitsigns_status_dict ~= nil end)"},
            {"lua": f"vim.fn.winrestview({{topline = {state['first']}, lnum = {line}, "
                    f"col = {byte_column(chart()['go'][line - 1], column)}}})"},
        ],
    }

