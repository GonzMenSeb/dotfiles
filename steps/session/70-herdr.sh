HERDR_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor

step_main() {
  local wanted=$HERDR_STATE/herdr.wanted live=$HERDR_STATE/herdr.live layout
  if [[ ! -e $wanted ]]; then
    ok "herdr is not installed"
    return 0
  fi
  if cmp -s "$wanted" "$live"; then
    ok "herdr layout already selected"
    return 0
  fi

  dbus-send --session --type=signal /KIconLoader org.kde.KIconLoader.iconChanged int32:0 || true
  if ! pgrep -u "$(id -u)" -x herdr-app >/dev/null; then
    cp "$wanted" "$live"
    ok "herdr layout selected for its next start"
    return 0
  fi
  layout=$(cd "$ICHOR_REPO" && python3 -m generate.herdr --values | sed -n 's/^layout=//p')
  if "$HOME/.local/bin/herdr-app" do layout.switch "{\"name\":\"$layout\"}" >/dev/null; then
    cp "$wanted" "$live"
    changed "herdr switched to $layout"
  else
    error "warning: the running herdr did not switch to $layout; the next install tries again"
  fi
}
