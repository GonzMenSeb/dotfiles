LAUNCHER_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor
KRUNNER_BINARY=/usr/bin/ichor-krunner
KRUNNER_NAME=org.kde.krunner
KGLOBALACCEL=(org.kde.kglobalaccel /kglobalaccel org.kde.KGlobalAccel)
LAUNCHER_ACTION=(plasmashell "activate application launcher" "" "")
KRUNNER_ACTION=(org.kde.krunner.desktop _launch "" "")
PART_SETTLED=1

owner_field() {
  local line
  while read -r line; do
    if [[ $line == "$1="* ]]; then
      printf '%s\n' "${line#*=}"
      return 0
    fi
  done < <(busctl --user status "$KRUNNER_NAME" 2>/dev/null)
  return 0
}

retire_stock_krunner() {
  local exe
  exe=$(owner_field Exe)
  if [[ -z $exe || $exe == "$KRUNNER_BINARY" ]]; then
    return 0
  fi
  systemctl --user stop plasma-krunner.service 2>/dev/null || true
  exe=$(owner_field Exe)
  if [[ -n $exe && $exe != "$KRUNNER_BINARY" ]]; then
    kill "$(owner_field PID)" 2>/dev/null || true
  fi
}

shortcut_keys() {
  busctl --user call "${KGLOBALACCEL[@]}" shortcutKeys as 4 "$@" 2>/dev/null || true
}

set_shortcut_keys() {
  local keys=$1
  shift
  busctl --user call "${KGLOBALACCEL[@]}" setForeignShortcutKeys 'asa(ai)' 4 "$@" $keys >/dev/null
}

wait_for_launcher_keys() {
  local attempt keys
  for ((attempt = 0; attempt <= ${ICHOR_SHORTCUT_WAIT:-20} * 2; attempt++)); do
    keys=$(shortcut_keys "${LAUNCHER_ACTION[@]}")
    if [[ -n $keys && $keys != "a(ai) 0" ]]; then
      printf '%s\n' "$keys"
      return 0
    fi
    if ((attempt < ${ICHOR_SHORTCUT_WAIT:-20} * 2)); then
      sleep 0.5
    fi
  done
  return 1
}

apply_krunner() {
  local work current
  systemctl --user daemon-reload
  busctl --user call org.freedesktop.DBus /org/freedesktop/DBus org.freedesktop.DBus ReloadConfig >/dev/null
  systemctl --user stop ichor-krunner.service 2>/dev/null || true
  retire_stock_krunner

  if ! current=$(wait_for_launcher_keys); then
    PART_SETTLED=0
    ok "shortcuts wait for plasmashell (retried at next login)"
    return 0
  fi
  work=$(mktemp -d)
  set_shortcut_keys "$(cd "$ICHOR_REPO" && python3 -m generate.launcher --launcher-keys-without-krunner <<<"$current")" "${LAUNCHER_ACTION[@]}"
  set_shortcut_keys "$(cd "$ICHOR_REPO" && python3 -m generate.launcher --krunner-keys)" "${KRUNNER_ACTION[@]}"
  shortcut_keys "${LAUNCHER_ACTION[@]}" >"$work/launcher"
  shortcut_keys "${KRUNNER_ACTION[@]}" >"$work/krunner"
  if ! (cd "$ICHOR_REPO" && python3 -m generate.launcher --shortcuts-settled "$work/launcher" "$work/krunner"); then
    PART_SETTLED=0
    ok "shortcuts wait for plasmashell (retried at next login)"
  fi
  discard_work "$work"
}

apply_launcher_part() {
  case $1 in
    plasmoid) systemctl --user restart plasma-plasmashell.service ;;
    krunner) apply_krunner ;;
  esac
}

step_main() {
  local wanted=$LAUNCHER_STATE/launcher.wanted applied=$LAUNCHER_STATE/launcher.applied line part hash work moved=0
  local lines=()
  if [[ ! -e $wanted ]] || cmp -s "$wanted" "$applied"; then
    ok "launcher already applied to this session"
    return 0
  fi
  mapfile -t lines <"$wanted"
  work=$(mktemp)
  for line in "${lines[@]}"; do
    read -r part hash <<<"$line"
    if grep -qxF "$part $hash" "$applied" 2>/dev/null; then
      printf '%s %s\n' "$part" "$hash" >>"$work"
      continue
    fi
    PART_SETTLED=1
    apply_launcher_part "$part"
    if ((PART_SETTLED)); then
      printf '%s %s\n' "$part" "$hash" >>"$work"
      moved=1
    fi
  done
  cp "$work" "$applied"
  rm -f "$work"
  if ((moved)); then
    changed "launcher applied to this session"
  fi
}
