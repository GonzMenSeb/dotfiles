step_main() {
  local units=${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user
  local unit=$units/ichor-session.service wants=$units/plasma-workspace.target.wants
  local rendered
  rendered=$(sed "s|@ICHOR_REPO@|$ICHOR_REPO|" "$ICHOR_REPO/systemd/ichor-session.service")

  if [[ -f $unit && $(<"$unit") == "$rendered" && -L $wants/ichor-session.service ]]; then
    ok "login unit ichor-session.service"
    return 0
  fi
  mkdir -p "$wants"
  printf '%s\n' "$rendered" >"$unit"
  ln -sfn ../ichor-session.service "$wants/ichor-session.service"
  systemctl --user daemon-reload 2>/dev/null || true
  changed "login unit ichor-session.service"
}
