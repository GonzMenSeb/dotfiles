GHOSTTY_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor
F12_KEY=16777275

f12_registered() {
  busctl --user -j call org.kde.kglobalaccel /kglobalaccel org.kde.KGlobalAccel shortcutKeys as 4 \
    ichor-quick-terminal.desktop _launch "" "" 2>/dev/null | grep -q "$F12_KEY"
}

wait_for_f12() {
  local deadline=$((SECONDS + ${ICHOR_SHORTCUT_WAIT:-20})) rebuilt=0
  while :; do
    if f12_registered; then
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

  if wait_for_f12; then
    cp "$GHOSTTY_STATE/ghostty.wanted" "$GHOSTTY_STATE/ghostty.applied"
    changed "Ghostty reloaded, F12 quick terminal"
  else
    ok "F12 waits for the next login"
  fi
}
