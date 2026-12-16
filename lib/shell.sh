STARSHIP_BIN=${ICHOR_STARSHIP_BIN:-/usr/local/bin/starship}

version_at_least() { [[ $(printf '%s\n' "$2" "$1" | sort -V | head -n 1) == "$2" ]]; }

install_starship() {
  local archive=$1 work
  work=$(mktemp -d)
  tar -xzf "$archive" -C "$work" starship
  if cmp -s "$work/starship" "$STARSHIP_BIN"; then
    ok "starship"
  else
    as_root install -m 755 "$work/starship" "$STARSHIP_BIN"
    changed "starship installed to $STARSHIP_BIN"
  fi
  discard_work "$work"
}

place_zshrc() {
  local source=$1 target=$HOME/.zshrc backup=$HOME/.zshrc.pre-ichor number=0
  if [[ ! -L $target ]] && cmp -s "$source" "$target"; then
    ok "~/.zshrc"
    return 0
  fi
  if [[ -f $target && ! -L $target && $(head -n 1 "$target") == "$(head -n 1 "$source")" ]]; then
    install -m 644 "$source" "$target"
    changed "~/.zshrc"
    return 0
  fi
  if [[ -e $target || -L $target ]]; then
    while [[ -e $backup || -L $backup ]]; do
      number=$((number + 1))
      backup=$HOME/.zshrc.pre-ichor.$number
    done
    mv -n -- "$target" "$backup"
    if ((number > 0)); then
      say "ichor: ~/.zshrc.pre-ichor was already taken, so your previous ~/.zshrc is ${backup/#$HOME/\~} and is not sourced"
    fi
  fi
  install -m 644 "$source" "$target"
  changed "~/.zshrc"
}

ensure_login_shell() {
  local wanted=$1 user current
  user=$(id -un)
  current=$(getent passwd "$user" | cut -d: -f7)
  if [[ $current == "$wanted" ]]; then
    ok "login shell $wanted"
    return 0
  fi
  as_root usermod --shell "$wanted" "$user"
  changed "login shell $wanted"
}
