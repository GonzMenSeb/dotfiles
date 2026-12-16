import json
import re
import subprocess
from collections import namedtuple
from functools import cache
from pathlib import Path

from generate import nvimsite
from generate.chart import load_surface
from generate.nvcells import OUT

PALETTE = json.loads(nvimsite.TOKENS.read_text())["palette"]
ANSI = json.loads(nvimsite.TOKENS.read_text())["ansi"]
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


def git(project, *args):
    return subprocess.run(["git", "-c", "commit.gpgsign=false", "-c", "user.name=ichor", "-c", "user.email=ichor@example.invalid", *args],
                          cwd=project, env={**GIT_ENV, "PATH": "/usr/bin:/bin"}, check=True, capture_output=True)


def commit_all(project, working):
    project.mkdir(parents=True, exist_ok=True)
    git(project, "init", "-q", "-b", "main")
    for path, (_, committed) in working.items():
        if committed is not None:
            (project / path).parent.mkdir(parents=True, exist_ok=True)
            (project / path).write_text(committed)
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "edge-proxies")
    for path, (text, _) in working.items():
        (project / path).write_text(text)


def grep_file_text(path):
    rows = {int(row[1]): row[3] for row in chart()["grep_rows"] if row[0] == str(path)}
    if not rows:
        return f"{path.name}\n"
    return "".join(f"{rows.get(number, f'// {path.name}')}\n" for number in range(1, max(rows) + 1))


def source_line(path, number):
    if path == FILE:
        return chart()["go"][number - 1]
    return next(row[3] for row in chart()["grep_rows"] if row[0] == path and int(row[1]) == number)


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
            text = grep_file_text(path)
            working[path] = (text, None if state == "U" else f"{path.name} before\n" if state == "M" else text)
    for row in data["grep_rows"]:
        path = Path(row[0])
        if path not in working and path.name != "health.go":
            working[path] = (grep_file_text(path),) * 2
    commit_all(project, working)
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


def hero_scene(project, tree=True, cols=150, rows=None):
    state = chart()["hero_state"]
    line, column = state["cursor"]
    tree_steps = [
        {"ex": "Neotree show"},
        {"lua": "vim.wait(3000, function() return require('neo-tree.sources.manager').get_state('filesystem').tree ~= nil end, 20)"},
        open_directories_step(project),
        {"ex": f"Neotree show reveal_file={FILE}"},
    ]
    return {
        "rows": rows or load_surface("nv")["nv.screen.rows"],
        "cols": cols,
        "cwd": str(project),
        "timeout": 40,
        "setup": [
            {"ex": f"edit {FILE}"},
            {"lua": "for _, name in ipairs({'internal/proxy/pool.go', 'deploy/terraform/main.tf', 'README.md'}) do "
                    "vim.cmd.badd(name); vim.fn.bufload(name) end"},
            diagnostics_step(),
            *(tree_steps if tree else []),
            {"lua": "vim.bo.modified = true"},
            {"lua": "vim.wait(5000, function() return vim.b.gitsigns_status_dict ~= nil end)"},
            {"lua": f"vim.fn.winrestview({{topline = {state['first']}, lnum = {line}, "
                    f"col = {byte_column(chart()['go'][line - 1], column)}}})"},
        ],
    }


HOVER_LINES = [
    "```go",
    "func WithTimeout(parent Context, timeout time.Duration) (Context, CancelFunc)",
    "```",
    "---",
    "WithTimeout returns WithDeadline(parent, time.Now().Add(timeout)).",
    "Canceling this context releases resources associated with it, so",
    "call cancel as soon as the operations in this Context complete.",
    "",
    "[context.WithTimeout on pkg.go.dev](https://pkg.go.dev/context#WithTimeout)",
]


def hover_scene(project):
    return extended(hero_scene(project), {"lua": f"vim.lsp.util.open_floating_preview(vim.split({json.dumps(chr(10).join(HOVER_LINES))}, '\\n'), "
                                                 "'markdown', {max_width = 80, focus = false, close_events = {'InsertCharPre'}})"})


def diff_texts():
    left, right, folds = [], [], {"left": [], "right": []}
    for kind, left_number, left_text, right_number, right_text, *_ in chart()["diff_rows"]:
        if kind == "fold":
            count, first = re.fullmatch(r"\+--- *(\d+) lines: (.*)", left_text).groups()
            block = [first, *(f"// unchanged {index}" for index in range(1, int(count)))]
            for side, lines in (("left", left), ("right", right)):
                folds[side].append((len(lines) + 1, len(lines) + len(block)))
                lines.extend(block)
            continue
        if left_text is not None:
            left.append(left_text)
        if right_text is not None:
            right.append(right_text)
    return "\n".join(left) + "\n", "\n".join(right) + "\n", folds


def diff_paths(root):
    return Path(root) / "diff-project", Path(root) / "old" / "pool.go"


def diff_project(root):
    left, right, _ = diff_texts()
    project, old = diff_paths(root)
    old.parent.mkdir(parents=True, exist_ok=True)
    old.write_text(left)
    commit_all(project, {Path("pool.go"): (right, left)})


def quiet_project(root):
    quiet = Path(root) / "quiet"
    quiet.mkdir(parents=True, exist_ok=True)
    (quiet / "same.txt").write_text("one\ntwo\n")


def prepare(root):
    diff_project(root)
    quiet_project(root)
    return hero_project(root)


TERMINAL_COLOURS = "".join(f"\\033[{30 + index if index < 8 else 82 + index}m{index:x}" for index in range(16))


def diff_scene(root):
    project, old = diff_paths(root)
    folds = diff_texts()[2]
    rows = load_surface("nv-review")["nv-review.diff.layout.terminal-rows"]
    chrome = 3
    ranges = "{" + ", ".join("{" + ", ".join(f"{{{first}, {last}}}" for first, last in folds[side]) + "}" for side in ("left", "right")) + "}"
    return {
        "rows": len(chart()["diff_rows"]) + rows + chrome,
        "cols": 150,
        "cwd": str(project),
        "args": ["-d", str(old), "pool.go"],
        "timeout": 40,
        "setup": [
            {"lua": f"local ranges = {ranges} for side, window in ipairs(vim.api.nvim_tabpage_list_wins(0)) do "
                    "vim.api.nvim_win_call(window, function() vim.wo.foldmethod = 'manual' "
                    "for _, range in ipairs(ranges[side]) do vim.cmd(range[1] .. ',' .. range[2] .. 'fold') end end) end"},
            {"lua": "vim.cmd.wincmd('l')"},
            {"ex": f"botright {rows}split"},
            {"ex": f"terminal printf '{TERMINAL_COLOURS}\\n'; cat"},
        ],
    }


QUERY = "Timeout"


def grep_scene(project):
    open_grep = f"""
local done = false
require('telescope.builtin').live_grep({{default_text = '{QUERY}', on_complete = {{function(picker)
  for index = 1, picker.manager:num_results() do
    local entry = picker.manager:get_entry(index)
    if entry.filename:find('{FILE}', 1, true) and entry.lnum == 23 then picker:set_selection(picker:get_row(index)) end
  end
  done = true
end}}}})
vim.wait(5000, function() return done end, 20)"""
    return extended(hero_scene(project, tree=False, cols=149, rows=34), {"lua": open_grep})
