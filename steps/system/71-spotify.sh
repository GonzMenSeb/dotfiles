source "$ICHOR_REPO/lib/download.sh"
source "$ICHOR_REPO/lib/flatpak.sh"

SPOTIFY_REF=com.spotify.Client
SPOTIFY_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor
SPOTIFY_PREFS=$HOME/.var/app/$SPOTIFY_REF/config/spotify/prefs
SPICETIFY_HOME=${XDG_DATA_HOME:-$HOME/.local/share}/ichor/spicetify
SPICETIFY_THEME=${XDG_CONFIG_HOME:-$HOME/.config}/spicetify/Themes/Ichor

spicetify_generate() { (cd "$ICHOR_REPO" && python3 -m generate.spicetify "$@"); }

stage_spicetify() {
  local work=$1 archive css_map commit
  commit=$(flatpak_pin "$SPOTIFY_REF" commit)
  archive=$(fetch_pinned spicetify)
  css_map=$(fetch_pinned spicetify-css-map)
  mkdir "$work/spicetify"
  tar -xzf "$archive" -C "$work/spicetify"
  cp "$css_map" "$work/spicetify/css-map.json"
  sync_dir "$work/spicetify" "$SPICETIFY_HOME" "spicetify"
  ensure_link "$SPICETIFY_HOME/spicetify" "$HOME/.local/bin/spicetify"
  spicetify_generate --stamp "$commit" "$(sha256_of "$archive")" "$(sha256_of "$css_map")" >"$work/spotify.wanted"
}

place_spotify_theme() {
  local work=$1
  spicetify_generate --color-ini >"$work/color.ini"
  spicetify_generate --user-css >"$work/user.css"
  place_file "$work/color.ini" "$SPICETIFY_THEME/color.ini"
  place_file "$work/user.css" "$SPICETIFY_THEME/user.css"
}

seed_spotify_prefs() {
  if [[ -e $SPOTIFY_PREFS ]]; then
    ok "spotify prefs"
    return 0
  fi
  mkdir -p "$(dirname "$SPOTIFY_PREFS")"
  printf 'app.last-launched-version="%s"\n' "$(flatpak_pin "$SPOTIFY_REF" version)" >"$SPOTIFY_PREFS"
  changed "spotify prefs"
}

step_main() {
  local work
  ensure_rpms flatpak
  ensure_flathub_remote
  ensure_flatpak_at_pin "$SPOTIFY_REF"

  work=$(mktemp -d)
  stage_spicetify "$work"
  place_spotify_theme "$work"
  seed_spotify_prefs
  place_file "$work/spotify.wanted" "$SPOTIFY_STATE/spotify.wanted"
  find "$work" -delete
}
