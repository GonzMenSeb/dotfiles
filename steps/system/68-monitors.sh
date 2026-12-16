source "$ICHOR_REPO/lib/shell.sh"
source "$ICHOR_REPO/lib/userconf.sh"

step_main() {
  ensure_rpms htop

  local floor version work config=${XDG_CONFIG_HOME:-$HOME/.config}
  floor=$(cd "$ICHOR_REPO" && python3 -m generate.monitors --htop-floor)
  version=$(htop --version | awk '{ print $2; exit }')
  if ! version_at_least "${version:-0}" "$floor"; then
    error "htop $floor or newer is required, found ${version:-none}"
    return 1
  fi

  work=$(mktemp -d)
  (cd "$ICHOR_REPO" && python3 -m generate.monitors --htoprc) >"$work/htoprc"
  place_user_config "$work/htoprc" "$config/htop/htoprc"
  find "$work" -delete
}
