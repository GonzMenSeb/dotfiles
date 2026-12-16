SWITCHER_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor

step_main() {
  local applied=$SWITCHER_STATE/switcher.applied layout
  layout=$(kreadconfig6 --file kwinrc --group TabBox --key LayoutName)
  if [[ -f $applied && $(<"$applied") == "$layout" ]]; then
    ok "switcher already applied to this session"
    return 0
  fi

  busctl --user call org.kde.KWin /KWin org.kde.KWin reconfigure >/dev/null
  mkdir -p "$SWITCHER_STATE"
  printf '%s\n' "$layout" >"$applied"
  changed "switcher applied to this session"
}
