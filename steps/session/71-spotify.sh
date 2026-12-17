SPOTIFY_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor
SPOTIFY_DEPLOY=${XDG_DATA_HOME:-$HOME/.local/share}/flatpak/app/com.spotify.Client/x86_64/stable/active/files/extra/share/spotify
SPOTIFY_PREFS=$HOME/.var/app/com.spotify.Client/config/spotify/prefs
UNREACHABLE=http://127.0.0.1:9

spotify_deploy_state() {
  if [[ -e $SPOTIFY_DEPLOY/Apps/xpui/user.css && ! -e $SPOTIFY_DEPLOY/Apps/xpui.spa ]]; then
    echo themed
  else
    echo stock
  fi
}

spicetify_offline() {
  HTTPS_PROXY=$UNREACHABLE HTTP_PROXY=$UNREACHABLE NO_PROXY='' "$HOME/.local/bin/spicetify" "$@" </dev/null
}

run_spicetify() {
  local action=$1 key value word settings=()
  while IFS=$'\t' read -r key value; do
    settings+=("$key" "$value")
  done < <(cd "$ICHOR_REPO" && python3 -m generate.spicetify --config "$SPOTIFY_DEPLOY" "$SPOTIFY_PREFS")
  spicetify_offline config "${settings[@]}"
  for word in $action; do
    spicetify_offline -n "$word"
  done
}

spotify_running() {
  flatpak ps --columns=application | awk '$1 == "com.spotify.Client" { found = 1 } END { exit !found }'
}

step_main() {
  local wanted=$SPOTIFY_STATE/spotify.wanted applied=$SPOTIFY_STATE/spotify.applied action log
  if [[ ! -e $wanted || ! -d $SPOTIFY_DEPLOY/Apps ]]; then
    ok "spotify is not installed"
    return 0
  fi
  action=$(cd "$ICHOR_REPO" && python3 -m generate.spicetify --decide "$(spotify_deploy_state)" "$wanted" "$applied")
  if [[ $action == none ]]; then
    ok "spotify theme applied"
    return 0
  fi

  log=$(mktemp)
  if ! run_spicetify "$action" >"$log" 2>&1; then
    tail -n 20 "$log" >&2
    rm -f "$log"
    error "spicetify could not apply the Ichor theme to Spotify"
    return 1
  fi
  rm -f "$log"
  cp "$wanted" "$applied"
  changed "spotify themed ($action)"
  if spotify_running; then
    say "restart Spotify to see the theme"
  fi
}
