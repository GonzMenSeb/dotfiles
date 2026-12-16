session_env() {
  local uid socket
  uid=$(id -u)
  pgrep -u "$uid" -x plasmashell >/dev/null || return 1
  export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$uid}
  export DBUS_SESSION_BUS_ADDRESS=${DBUS_SESSION_BUS_ADDRESS:-unix:path=$XDG_RUNTIME_DIR/bus}
  if [[ -z ${WAYLAND_DISPLAY:-} ]]; then
    for socket in "$XDG_RUNTIME_DIR"/wayland-[0-9]; do
      [[ -S $socket ]] && export WAYLAND_DISPLAY=${socket##*/} && break
    done
  fi
  [[ -n ${WAYLAND_DISPLAY:-} ]]
}

run_session_part() {
  if session_env; then
    run_part session
  else
    say "ichor: session skipped (no Plasma session)"
  fi
}
