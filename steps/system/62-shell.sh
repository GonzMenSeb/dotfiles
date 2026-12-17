source "$ICHOR_REPO/lib/download.sh"
source "$ICHOR_REPO/lib/shell.sh"

FASTFETCH_FLOOR=2.68

step_main() {
  ensure_rpms zsh fastfetch

  local version archive work
  version=$(fastfetch --version | awk '{ print $2; exit }')
  if ! version_at_least "${version:-0}" "$FASTFETCH_FLOOR"; then
    error "fastfetch $FASTFETCH_FLOOR or newer is required, found ${version:-none}"
    return 1
  fi

  archive=$(fetch_pinned starship)
  install_starship "$archive"

  work=$(mktemp -d)
  (cd "$ICHOR_REPO" && python3 -m generate.shell --write "$work/shell")
  (cd "$ICHOR_REPO" && python3 -m generate.fastfetch --write "$work/shell/fastfetch")
  (cd "$ICHOR_REPO" && python3 -m generate.shell --zshrc) >"$work/zshrc"

  sync_dir "$work/shell" "${XDG_CONFIG_HOME:-$HOME/.config}/ichor/shell" "Ichor shell files"
  place_zshrc "$work/zshrc"
  ensure_login_shell /usr/bin/zsh
  find "$work" -delete
}
