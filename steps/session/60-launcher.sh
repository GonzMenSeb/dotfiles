LAUNCHER_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor

apply_launcher_part() {
  case $1 in
    plasmoid) systemctl --user restart plasma-plasmashell.service ;;
  esac
}

step_main() {
  local wanted=$LAUNCHER_STATE/launcher.wanted applied=$LAUNCHER_STATE/launcher.applied part hash
  if [[ ! -e $wanted ]] || cmp -s "$wanted" "$applied"; then
    ok "launcher already applied to this session"
    return 0
  fi
  while read -r part hash; do
    if ! grep -qxF "$part $hash" "$applied" 2>/dev/null; then
      apply_launcher_part "$part"
    fi
  done <"$wanted"
  cp "$wanted" "$applied"
  changed "launcher applied to this session"
}
