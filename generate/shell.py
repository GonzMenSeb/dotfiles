import argparse
import re
import unicodedata
from functools import cache
from pathlib import Path

from generate.chart import load_surface, source
from generate.shellchart import NERD

TITLE_SUFFIX = ""
PROMPT_STATES = ("conflicted", "deleted", "renamed", "modified", "typechanged", "staged", "untracked")
PLACEHOLDER = "​"
CAP_LEFT, CAP_RIGHT = "", ""
PRODUCTION = "(.*[-_.])?prod(uction)?([-_.].*)?"
IMAGE_EXTENSIONS = ("png", "jpg", "jpeg", "gif", "bmp", "tiff", "webp", "svg", "avif", "ico")
PALETTE_NAMES = ("bone", "fog", "mute", "ash", "art")
GIT_COLOURS = (
    ("color.status.changed", "M"),
    ("color.status.untracked", "??"),
    ("color.decorate.HEAD", "HEAD -> "),
    ("color.decorate.branch", "main"),
    ("color.decorate.remoteBranch", "origin/main"),
)
CONFIG_DIR = "${XDG_CONFIG_HOME:-$HOME/.config}/ichor/shell"


@cache
def spec():
    return load_surface("ffterm") | load_surface("ghostty")


def ansi_slot(role):
    found = [int(key.split(".")[2]) for key, value in spec().items()
             if key.startswith("ffterm.ansi.") and key.endswith(".role") and role in value]
    if len(found) != 1:
        raise KeyError(f"{len(found)} ANSI slots have a role containing {role!r}")
    return found[0]


def ansi_name(slot):
    return next(key.split(".")[3] for key in spec() if key.startswith(f"ffterm.ansi.{slot}.") and key.endswith(".hex"))


def sgr(slot):
    return 30 + slot if slot < 8 else 90 + slot - 8


def log_slot(text):
    return int(re.search(rf"T\('{re.escape(text)}',A\[(\d+)\]\)", source("terminal.html")).group(1))


def git_colours():
    return [(key, ansi_name(log_slot(text)).replace("-", "")) for key, text in GIT_COLOURS]


def toml_string(text):
    escaped = []
    for char in text:
        if char in '"\\':
            escaped.append("\\" + char)
        elif unicodedata.category(char) in ("Co", "Cf", "Cc", "Cs"):
            escaped.append(f"\\u{ord(char):04x}" if ord(char) <= 0xFFFF else f"\\U{ord(char):08x}")
        else:
            escaped.append(char)
    return '"' + "".join(escaped) + '"'


def toml_value(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return "[" + ", ".join(map(toml_value, value)) + "]"
    if isinstance(value, str):
        return toml_string(value)
    return str(value)


def toml_document(sections):
    blocks = []
    for header, values in sections:
        lines = [header] if header else []
        lines += [f"{key} = {toml_value(value)}" for key, value in values.items()]
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks) + "\n"


def chip_format(body):
    return f" [{CAP_LEFT}](fg:ash)[{body}]($style)[{CAP_RIGHT}](fg:ash)"


def starship_toml():
    s = spec()
    dirty = s["ghostty.prompt.dirty.glyph"]
    arrow = s["ghostty.prompt.arrow.glyph"]
    states = "".join(f"${state}" for state in PROMPT_STATES)
    production = ansi_name(ansi_slot("Production context"))
    sections = [
        ("", {
            "add_newline": False,
            "palette": "ichor",
            "format": "$directory$git_branch$git_status$status$character",
            "right_format": "$cmd_duration$kubernetes$terraform",
        }),
        ("[palettes.ichor]", {name: s[f"ffterm.palette.{name}"] for name in PALETTE_NAMES}),
        ("[directory]", {
            "style": "bone",
            "truncation_length": 2,
            "fish_style_pwd_dir_length": 1,
            "truncate_to_repo": False,
            "read_only": "",
            "format": "[$path]($style) ",
        }),
        ("[git_branch]", {"symbol": NERD["branch"] + " ", "style": "fog", "format": "[$symbol$branch]($style) "}),
        ("[git_status]", {
            "format": f"([{dirty}](art){states} )([$ahead_behind](mute) )",
            **{state: PLACEHOLDER for state in PROMPT_STATES},
            "ahead": "⇡${count}",
            "behind": "⇣${count}",
            "diverged": "⇕⇡${ahead_count}⇣${behind_count}",
        }),
        ("[status]", {
            "disabled": False,
            "symbol": s["ghostty.prompt.error.glyph"],
            "style": "art",
            "format": "[$symbol $status]($style) ",
        }),
        ("[character]", {"success_symbol": f"[{arrow}](fog)", "error_symbol": f"[{arrow}](fog)"}),
        ("[cmd_duration]", {
            "min_time": round(s["ffterm.prompt.duration.threshold"] * 1000),
            "style": "mute",
            "format": "[$duration]($style)",
        }),
        ("[kubernetes]", {
            "disabled": False,
            "symbol": NERD["helm"] + " ",
            "style": "fg:fog bg:ash",
            "detect_extensions": ["yaml", "yml"],
            "format": chip_format("$symbol$context( · $namespace)"),
        }),
        ("[[kubernetes.contexts]]", {"context_pattern": PRODUCTION, "style": f"fg:{production} bg:ash"}),
        ("[terraform]", {
            "symbol": NERD["tf"] + " ",
            "style": "fg:fog bg:ash",
            "detect_extensions": [],
            "detect_files": [],
            "detect_folders": [".terraform"],
            "format": chip_format("$symbol$workspace"),
        }),
    ]
    return toml_document(sections)


def title_hook():
    return f"""autoload -Uz add-zsh-hook
_ichor_dir_title() {{
  REPLY=${{PWD:t}}
  [[ $PWD == "$HOME" ]] && REPLY='~'
  [[ -n $REPLY ]] || REPLY=/
}}
_ichor_title_precmd() {{
  local REPLY
  _ichor_dir_title
  print -rn -- $'\\e]2;'"$REPLY{TITLE_SUFFIX}"$'\\a'
}}
_ichor_title_preexec() {{
  local REPLY command=${{1%%$'\\n'*}}
  _ichor_dir_title
  command=${{command//[[:cntrl:]]/}}
  print -rn -- $'\\e]2;'"$REPLY : $command{TITLE_SUFFIX}"$'\\a'
}}
add-zsh-hook precmd _ichor_title_precmd
add-zsh-hook preexec _ichor_title_preexec
"""


def tool_colours():
    ls = ":".join([
        f"di={sgr(ansi_slot('Directories in ls'))}",
        f"ln={sgr(ansi_slot('Symlinks,'))}",
        f"ex={sgr(ansi_slot('Executables'))}",
        f"so={sgr(ansi_slot('Sockets and images'))}",
        *(f"*.{extension}={sgr(ansi_slot('Sockets and images'))}" for extension in IMAGE_EXTENSIONS),
    ])
    pairs = " ".join(f"{key}={value}" for key, value in git_colours())
    return f"""export LS_COLORS="${{LS_COLORS:+$LS_COLORS:}}{ls}"
export GREP_COLORS=mt={sgr(ansi_slot('grep and rg'))}
if [[ -z $RIPGREP_CONFIG_PATH ]]; then export RIPGREP_CONFIG_PATH=$_ichor_dir/ripgreprc; fi
_ichor_n=${{GIT_CONFIG_COUNT:-0}}
for _ichor_pair in {pairs}; do
  export "GIT_CONFIG_KEY_$_ichor_n=${{_ichor_pair%%=*}}" "GIT_CONFIG_VALUE_$_ichor_n=${{_ichor_pair#*=}}"
  (( ++_ichor_n ))
done
export GIT_CONFIG_COUNT=$_ichor_n
unset _ichor_n _ichor_pair
"""


FASTFETCH_PICKER = """_ichor_fastfetch() {
  [[ -o interactive && -t 1 ]] || return 0
  (( $+commands[fastfetch] )) || return 0
  case ${$(<"/proc/$PPID/comm"):-} in zsh|bash|fish|ksh) return 0 ;; esac
  local dir=$_ichor_dir/fastfetch image=0 layout
  [[ $TERM_PROGRAM == ghostty && -z "$SSH_CONNECTION$SSH_TTY$SSH_CLIENT$TMUX$STY$HERDR_PANE_ID" ]] && image=1
  if (( COLUMNS >= 100 )); then
    (( image )) && layout=config.jsonc || layout=text.jsonc
    fastfetch -c $dir/$layout
  elif (( image )); then
    fastfetch -c $dir/compact.jsonc
  else
    fastfetch -c $dir/compact.jsonc --file-raw $dir/ichor-mark-small.braille
  fi
  return 0
}
_ichor_fastfetch
unfunction _ichor_fastfetch
"""


def ichor_zsh():
    return f"""if [[ -n $ICHOR_ZSH_LOADED ]]; then return 0; fi
ICHOR_ZSH_LOADED=1
autoload -Uz compinit && compinit
ZLE_RPROMPT_INDENT=0
_ichor_dir={CONFIG_DIR}
export STARSHIP_CONFIG=${{STARSHIP_CONFIG:-$_ichor_dir/starship.toml}}
{tool_colours()}{title_hook()}{FASTFETCH_PICKER}unset _ichor_dir
if (( $+commands[starship] )); then eval "$(starship init zsh)"; fi
"""


def zshrc():
    return f"""source "{CONFIG_DIR}/ichor.zsh"
for ichor_rc in ~/.zshrc.pre-ichor ~/.zshrc.local; do
  if [[ -r $ichor_rc ]]; then source $ichor_rc; fi
done
unset ichor_rc
"""


def ripgreprc():
    return f"--colors=match:fg:{ansi_slot('grep and rg')}\n--colors=match:style:nobold\n"


def write(target):
    target.mkdir(parents=True, exist_ok=True)
    for name, text in (("ichor.zsh", ichor_zsh()), ("starship.toml", starship_toml()), ("ripgreprc", ripgreprc())):
        (target / name).write_text(text)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", metavar="DIR", type=Path)
    parser.add_argument("--zshrc", action="store_true")
    arguments = parser.parse_args()
    if arguments.zshrc:
        print(zshrc(), end="")
    elif arguments.write:
        write(arguments.write)
    else:
        parser.error("give --write DIR or --zshrc")


if __name__ == "__main__":
    main()
