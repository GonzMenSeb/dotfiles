source "$ICHOR_REPO/lib/kconfig.sh"

STYLE_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor

plasmashell_answers() {
  busctl --user call org.kde.plasmashell /PlasmaShell org.freedesktop.DBus.Peer Ping >/dev/null 2>&1
}

wait_for_plasmashell() {
  local attempt
  for ((attempt = 0; attempt < 30; attempt++)); do
    if plasmashell_answers; then
      return 0
    fi
    sleep 1
  done
  error "plasmashell did not answer within 30 s of its restart"
  return 1
}

step_main() {
  if [[ ! -e $STYLE_STATE/style.wanted ]] || cmp -s "$STYLE_STATE/style.wanted" "$STYLE_STATE/style.applied"; then
    ok "plasma style already applied to this session"
    return 0
  fi

  local night_color
  night_color=$(mktemp)
  (cd "$ICHOR_REPO" && python3 -m generate.plasmastyle --night-color) >"$night_color"
  KCONFIG_NOTIFY=1 apply_settings "$night_color" >/dev/null
  rm -f "$night_color"

  systemctl --user restart plasma-plasmashell.service
  wait_for_plasmashell

  cp "$STYLE_STATE/style.wanted" "$STYLE_STATE/style.applied"
  changed "plasma style applied to this session"
}
