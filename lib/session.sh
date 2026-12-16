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
  import_session_variables DISPLAY XAUTHORITY
  [[ -n ${WAYLAND_DISPLAY:-} ]]
}

import_session_variables() {
  local name value
  while IFS='=' read -r name value; do
    if [[ " $* " == *" $name "* && -z ${!name:-} ]]; then
      export "$name=$value"
    fi
  done < <(systemctl --user show-environment 2>/dev/null)
}

running_kwin() {
  busctl --user call org.kde.KWin /KWin org.kde.KWin supportInformation 2>/dev/null |
    sed -n 's/.*KWin version: \([^\\"]*\).*/\1/p'
}

run_session_part() {
  if ! session_env; then
    say "ichor: session skipped (no Plasma session)"
    return 0
  fi
  local running installed
  running=$(running_kwin)
  installed=$(rpm -q --qf '%{VERSION}' kwin 2>/dev/null || true)
  if [[ -n $running && -n $installed && $running != "$installed" ]]; then
    say "ichor: session skipped (log out and back in to load KWin $installed)"
    return 0
  fi
  run_part session
}
