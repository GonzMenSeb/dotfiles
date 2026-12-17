say() { printf '%s\n' "$*"; }
error() { printf 'ichor: %s\n' "$*" >&2; }

changed() { printf '  changed  %s\n' "$*"; echo changed >>"$ICHOR_TALLY"; }
ok() { printf '  ok       %s\n' "$*"; echo ok >>"$ICHOR_TALLY"; }

tally() { grep -cx "$1" "$ICHOR_TALLY" || true; }

ichor_cache() { printf '%s\n' "${ICHOR_CACHE:-${XDG_CACHE_HOME:-$HOME/.cache}/ichor}"; }

install_lock_path() {
  local runtime=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
  [[ -d $runtime ]] || runtime=/tmp/ichor-$(id -u)
  mkdir -p "$runtime"
  printf '%s/ichor-install.lock' "$runtime"
}

hold_install_lock() {
  local wait=(-n)
  [[ -z ${ICHOR_LOCK_WAIT:-} ]] || wait=(-w "$ICHOR_LOCK_WAIT")
  exec 9>"$(install_lock_path)"
  flock "${wait[@]}" 9 || { error "another install is running"; return 1; }
}

restart_plasmashell() {
  systemctl --user reset-failed plasma-plasmashell.service
  systemctl --user restart plasma-plasmashell.service
}

discard_work() {
  rm -f "$1"/*
  rmdir "$1"
}

now_us() { NOW_US=${EPOCHREALTIME/[.,]/}; }

run_part() {
  local part=$1 step status part_began step_began elapsed
  ICHOR_TALLY=$(mktemp)
  now_us
  part_began=$NOW_US
  say "ichor: $part part"
  for step in "$ICHOR_STEPS/$part"/*.sh; do
    [[ -e $step ]] || continue
    say "$(basename "$step" .sh)"
    now_us
    step_began=$NOW_US
    # Run as a plain statement: bash ignores set -e inside anything called from && or ||.
    set +e
    (
      set -e
      source "$step"
      step_main
    ) 9>&-
    status=$?
    set -e
    now_us
    say "  took     $(((NOW_US - step_began) / 1000)) ms"
    if ((status != 0)); then
      error "$part step $(basename "$step") failed"
      rm -f "$ICHOR_TALLY"
      exit 4
    fi
  done
  now_us
  elapsed=$((NOW_US - part_began))
  say "ichor: $part changed=$(tally changed) ok=$(tally ok) in $((elapsed / 1000000)).$((elapsed % 1000000 / 100000))s"
  rm -f "$ICHOR_TALLY"
}

as_root() {
  if (($(id -u) == 0)); then
    "$@"
  elif sudo -n true 2>/dev/null || [[ -t 0 ]]; then
    sudo "$@"
  else
    error "sudo needs a password and there is no terminal to ask on: run install from a terminal"
    return 1
  fi
}

ensure_rpms() {
  local package missing=()
  for package; do
    rpm -q "$package" >/dev/null 2>&1 || missing+=("$package")
  done
  if ((${#missing[@]} == 0)); then
    ok "packages: $*"
    return 0
  fi
  as_root dnf install -y -q "${missing[@]}"
  changed "installed ${missing[*]}"
}

SYNCED=0
sync_dir_with() {
  local run=$1 source=$2 target=$3 label=$4
  if diff -rq --no-dereference "$source" "$target" >/dev/null 2>&1; then
    ok "$label"
    return 0
  fi
  $run rm -rf "$target"
  $run install -d -m 755 "$target"
  $run cp -r --no-preserve=ownership "$source"/. "$target"/
  $run chmod -R a+rX "$target"
  changed "$label"
  SYNCED=1
}

sync_dir() { sync_dir_with "" "$@"; }
sync_dir_as_root() { sync_dir_with as_root "$@"; }

place_file() {
  local source=$1 target=$2
  if cmp -s "$source" "$target"; then
    ok "${target/#$HOME/\~}"
    return 0
  fi
  install -D -m 644 "$source" "$target"
  changed "${target/#$HOME/\~}"
}

PLACED=0
place_file_as_root() {
  local source=$1 target=$2 mode=${3:-644}
  if cmp -s "$source" "$target" && [[ $(stat -c %a "$target") == "$mode" ]]; then
    ok "$target"
    return 0
  fi
  as_root install -D -m "$mode" "$source" "$target"
  PLACED=1
  changed "$target"
}

restore_labels() {
  if command -v restorecon >/dev/null; then
    as_root restorecon -R "$@"
  fi
}

LINE_ADDED=0
ensure_line() {
  local file=$1 line=$2
  LINE_ADDED=0
  if grep -qxF -- "$line" "$file" 2>/dev/null; then
    ok "${file/#$HOME/\~}"
    return 0
  fi
  mkdir -p "$(dirname "$file")"
  if [[ -s $file && -n $(tail -c1 "$file") ]]; then
    printf '\n' >>"$file"
  fi
  printf '%s\n' "$line" >>"$file"
  LINE_ADDED=1
  changed "${file/#$HOME/\~}"
}

place_executable() {
  local source=$1 target=$2
  if cmp -s "$source" "$target" && [[ -x $target ]]; then
    ok "${target/#$HOME/\~}"
    return 0
  fi
  install -D -m 755 "$source" "$target"
  changed "${target/#$HOME/\~}"
}

ensure_link() {
  local target=$1 link=$2
  if [[ $(readlink "$link" 2>/dev/null) == "$target" ]]; then
    ok "${link/#$HOME/\~}"
    return 0
  fi
  mkdir -p "$(dirname "$link")"
  ln -sfn "$target" "$link"
  changed "${link/#$HOME/\~}"
}

stage_dir() {
  local fresh=$1 kept=$2
  if [[ -d $kept && $(content_hash "$fresh") == "$(content_hash "$kept")" ]]; then
    return 0
  fi
  mkdir -p "$(dirname "$kept")"
  rm -rf "$kept"
  mv "$fresh" "$kept"
}

content_hash() {
  (
    cd "$1"
    find . -type f -exec sha256sum {} +
    find . -type l -printf '%p -> %l\n'
  ) | LC_ALL=C sort | sha256sum | cut -d' ' -f1
}
