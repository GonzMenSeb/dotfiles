GHOSTTY_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor
F12_KEY=16777275
KGLOBALACCEL=(org.kde.kglobalaccel /kglobalaccel org.kde.KGlobalAccel)
GHOSTTY_SERVICE=com.mitchellh.ghostty.desktop
KONSOLE_SERVICE=org.kde.konsole.desktop

f12_registered() {
  busctl --user -j call org.kde.kglobalaccel /kglobalaccel org.kde.KGlobalAccel shortcutKeys as 4 \
    ichor-quick-terminal.desktop _launch "" "" 2>/dev/null | grep -q "$F12_KEY"
}

launch_has_key() {
  busctl --user -j call "${KGLOBALACCEL[@]}" shortcutKeys as 4 "$1" _launch "" "" 2>/dev/null | grep -qw "$2"
}

terminal_bound() {
  launch_has_key "$GHOSTTY_SERVICE" "$1" && ! launch_has_key "$KONSOLE_SERVICE" "$1"
}

set_launch_keys() {
  local service=$1 keys=$2
  busctl --user call "${KGLOBALACCEL[@]}" setForeignShortcutKeys 'asa(ai)' 4 "$service" _launch "" "" $keys >/dev/null
}

bind_terminal() {
  local code=$1 keys=$2
  if launch_has_key "$KONSOLE_SERVICE" "$code"; then
    set_launch_keys "$KONSOLE_SERVICE" 0
  fi
  if ! launch_has_key "$GHOSTTY_SERVICE" "$code"; then
    set_launch_keys "$GHOSTTY_SERVICE" "$keys"
  fi
}

wait_for_shortcuts() {
  local code keys deadline=$((SECONDS + ${ICHOR_SHORTCUT_WAIT:-20})) rebuilt=0
  code=$(cd "$ICHOR_REPO" && python3 -m generate.ghostty --terminal-code)
  keys=$(cd "$ICHOR_REPO" && python3 -m generate.ghostty --terminal-keys)
  while :; do
    bind_terminal "$code" "$keys"
    if f12_registered && terminal_bound "$code"; then
      return 0
    fi
    if ((!rebuilt)); then
      kbuildsycoca6 >/dev/null 2>&1 || true
      rebuilt=1
    fi
    if ((SECONDS >= deadline)); then
      return 1
    fi
    sleep 1
  done
}

step_main() {
  if [[ ! -e $GHOSTTY_STATE/ghostty.wanted ]] || cmp -s "$GHOSTTY_STATE/ghostty.wanted" "$GHOSTTY_STATE/ghostty.applied"; then
    ok "Ghostty already applied to this session"
    return 0
  fi

  if busctl --user status com.mitchellh.ghostty >/dev/null 2>&1; then
    busctl --user call com.mitchellh.ghostty /com/mitchellh/ghostty org.gtk.Actions Activate 'sava{sv}' reload-config 0 0 >/dev/null
  fi
  if [[ $(busctl --user call org.kde.KWin /Effects org.kde.kwin.Effects isEffectLoaded s slidingpopups) == "b false" ]]; then
    busctl --user call org.kde.KWin /Effects org.kde.kwin.Effects loadEffect s slidingpopups >/dev/null
  fi

  if wait_for_shortcuts; then
    cp "$GHOSTTY_STATE/ghostty.wanted" "$GHOSTTY_STATE/ghostty.applied"
    changed "Ghostty reloaded, F12 quick terminal, Ctrl+Alt+T"
  else
    ok "F12 and Ctrl+Alt+T wait for the next login"
  fi
}
