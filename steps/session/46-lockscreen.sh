LOCK_SHELL=org.ichor.lockscreen
PROC=${ICHOR_PROC:-/proc}

kwin_runs_the_lock_shell() {
  local pid
  pid=$(pgrep -u "$(id -u)" -x kwin_wayland | head -n 1)
  [[ -n $pid ]] && tr '\0' '\n' <"$PROC/$pid/environ" 2>/dev/null | grep -qxF "PLASMA_DEFAULT_SHELL=$LOCK_SHELL"
}

step_main() {
  if kwin_runs_the_lock_shell; then
    ok "lock screen: Ichor"
  else
    ok "lock screen: Ichor from the next login"
  fi
}
