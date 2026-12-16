SPLASH_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor

effects() {
  busctl --user call org.kde.KWin /Effects org.kde.kwin.Effects "$@" >/dev/null
}

step_main() {
  local wanted=$SPLASH_STATE/splash.wanted applied=$SPLASH_STATE/splash.applied
  if [[ ! -e $wanted ]] || cmp -s "$wanted" "$applied"; then
    ok "splash fade already swapped in this session"
    return 0
  fi
  effects unloadEffect s login
  effects loadEffect s ichor_login
  effects reconfigureEffect s ichor_login
  cp "$wanted" "$applied"
  changed "splash fade swapped in this session"
}
