OVERVIEW_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor
FORK=ichor_overview
STOCK=overview

effect() {
  busctl --user call org.kde.KWin /Effects org.kde.kwin.Effects "$@"
}

step_main() {
  local wanted=$OVERVIEW_STATE/overview.wanted applied=$OVERVIEW_STATE/overview.applied
  if [[ ! -e $wanted ]] || cmp -s "$wanted" "$applied"; then
    ok "overview already applied to this session"
    return 0
  fi

  effect unloadEffect s "$STOCK" >/dev/null
  effect unloadEffect s "$FORK" >/dev/null
  effect loadEffect s "$FORK" >/dev/null
  if [[ $(effect isEffectLoaded s "$FORK") != "b true" ]]; then
    error "overview: KWin did not load the $FORK effect"
    return 1
  fi
  effect reconfigureEffect s "$FORK" >/dev/null
  busctl --user call org.kde.KWin /KWin org.kde.KWin reconfigure >/dev/null

  cp "$wanted" "$applied"
  changed "overview applied to this session"
}
