from pathlib import Path

LATEST = "0" * 64

SCRIPT = r'''#!/bin/bash
echo "flatpak $*" >>"$FAKES/calls"
state=$FAKES/flatpak-state
mkdir -p "$state"
touch "$state/masks"
command=$1
shift
refs=() commit=
for argument; do
  case $argument in
    --commit=*) commit=${argument#--commit=} ;;
    -*) ;;
    *) refs+=("$argument") ;;
  esac
done
ref=${refs[-1]:-}
case $command in
  remotes) [ -e "$state/remotes" ] && cat "$state/remotes"; exit 0 ;;
  remote-add) echo flathub >>"$state/remotes" ;;
  info)
    [ -e "$state/commit" ] || { echo "error: $ref not installed" >&2; exit 1; }
    case " $* " in *" --show-commit "*) cat "$state/commit" ;; esac ;;
  install) echo "''' + LATEST + r'''" >"$state/commit" ;;
  update)
    [ -e "$FAKES/pruned" ] && { echo "error: commit $commit not found" >&2; exit 1; }
    echo "$commit" >"$state/commit" ;;
  mask)
    case " $* " in
      *" --remove "*) grep -vx "$ref" "$state/masks" >"$state/masks.new"; mv "$state/masks.new" "$state/masks" ;;
      *) if [ -z "$ref" ]; then sed 's/^/  /' "$state/masks"; else echo "$ref" >>"$state/masks"; fi ;;
    esac ;;
  ps) [ -e "$FAKES/running" ] && echo com.spotify.Client; exit 0 ;;
esac
'''


def install(fakes: Path) -> None:
    script = fakes / "flatpak"
    script.write_text(SCRIPT)
    script.chmod(0o755)


def commit(fakes: Path) -> str:
    return (fakes / "flatpak-state" / "commit").read_text().strip()


def masks(fakes: Path) -> list[str]:
    path = fakes / "flatpak-state" / "masks"
    return path.read_text().split() if path.exists() else []
