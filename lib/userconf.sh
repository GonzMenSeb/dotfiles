user_config_stamp() {
  printf '%s/ichor/files/%s' "${XDG_STATE_HOME:-$HOME/.local/state}" "$(printf '%s' "$1" | sha256sum | cut -d' ' -f1)"
}

place_user_config() {
  local source=$1 target=$2 mode=${3:-644}
  local label=${target/#$HOME/\~} stamp want
  stamp=$(user_config_stamp "$target")
  want=$(sha256sum <"$source" | cut -d' ' -f1)
  if [[ -e $target ]]; then
    if [[ -f $stamp && $(<"$stamp") == "$want" ]]; then
      ok "$label"
      return 0
    fi
    if cmp -s "$source" "$target"; then
      remember_stamp "$stamp" "$want"
      ok "$label"
      return 0
    fi
    if [[ ! -w $target ]]; then
      error "$label cannot be written"
      return 1
    fi
    cp --backup=numbered "$target" "$target.ichor-backup-$(date +%Y%m%d-%H%M%S)"
  elif ! mkdir -p "$(dirname "$target")" 2>/dev/null || [[ ! -w $(dirname "$target") ]]; then
    error "$label cannot be written"
    return 1
  fi
  if ! cat "$source" >"$target" 2>/dev/null; then
    error "$label cannot be written"
    return 1
  fi
  chmod "$mode" "$target"
  remember_stamp "$stamp" "$want"
  changed "$label"
}

remember_stamp() {
  mkdir -p "$(dirname "$1")"
  printf '%s\n' "$2" >"$1"
}

link_user_file() {
  local target=$1 link=$2
  local label=${link/#$HOME/\~}
  if [[ -L $link && $(readlink "$link") == "$target" ]]; then
    ok "$label"
  elif [[ -e $link || -L $link ]]; then
    ok "$label is yours; left alone"
  else
    mkdir -p "$(dirname "$link")"
    ln -s "$target" "$link"
    changed "$label"
  fi
}
