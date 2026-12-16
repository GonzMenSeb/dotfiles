step_main() {
  local units=${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user
  local wants=$units/plasma-workspace.target.wants
  local name unit rendered reload=0
  for name in ichor-session ichor-guard; do
    unit=$units/$name.service
    rendered=$(sed "s|@ICHOR_REPO@|$ICHOR_REPO|" "$ICHOR_REPO/systemd/$name.service")
    if [[ -f $unit && $(<"$unit") == "$rendered" && -L $wants/$name.service ]]; then
      ok "login unit $name.service"
      continue
    fi
    mkdir -p "$wants"
    printf '%s\n' "$rendered" >"$unit"
    ln -sfn "../$name.service" "$wants/$name.service"
    reload=1
    changed "login unit $name.service"
  done
  ((reload == 0)) || systemctl --user daemon-reload 2>/dev/null || true
}
