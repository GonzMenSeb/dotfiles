source "$ICHOR_REPO/lib/download.sh"

HERDR_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor
HERDR_HOME=${HERDR_APP_HOME:-${XDG_CONFIG_HOME:-$HOME/.config}/herdr-app}
HERDR_DATA=${XDG_DATA_HOME:-$HOME/.local/share}
HERDR_BIN=$HOME/.local/bin

herdr_generate() { (cd "$ICHOR_REPO" && python3 -m generate.herdr "$@"); }

herdr_merge() {
  local kind=$1 key=$2 file=$3 result
  shift 3
  result=$(herdr_generate --merge "$kind" "$file" "$@")
  case $result in
    ok) ok "herdr-app $kind.json" ;;
    created | changed) changed "herdr-app $kind.json" ;;
    invalid) error "warning: $file is not a JSON object, so it was left as it is and $key is not set" ;;
  esac
}

herdr_running() { pgrep -u "$(id -u)" -x herdr-app >/dev/null; }

install_herdr_app() {
  local work=$1 archive
  archive=$(fetch_pinned herdr-app)
  mkdir "$work/app"
  tar -xzf "$archive" -C "$work/app"
  sync_dir "$work/app/herdr-app" "$HERDR_DATA/herdr-app" "herdr-app"
  ensure_link "$HERDR_DATA/herdr-app/herdr-app" "$HERDR_BIN/herdr-app"
}

install_herdr_core() {
  local work=$1 archive link=0
  archive=$(fetch_pinned herdr-core)
  mkdir "$work/core"
  tar -xzf "$archive" -C "$work/core"
  place_executable "$work/core/herdr-core" "$HERDR_BIN/herdr-core"
  if [[ $(readlink "$HERDR_BIN/hc" 2>/dev/null) == herdr-core ]]; then
    link=1
  elif ! command -v hc >/dev/null 2>&1 && [[ ! -e $HERDR_BIN/hc && ! -L $HERDR_BIN/hc ]]; then
    link=1
  fi
  if ((link)); then
    ensure_link herdr-core "$HERDR_BIN/hc"
  else
    ok "hc is provided by another install"
  fi
}

install_herdr_entry() {
  local work=$1 before
  before=$(tally changed)
  herdr_generate --desktop "$HERDR_BIN/herdr-app" >"$work/herdr-app.desktop"
  place_file "$work/herdr-app.desktop" "$HERDR_DATA/applications/herdr-app.desktop"
  place_file "$work/app/herdr-app/herdr-app.svg" "$HERDR_DATA/icons/hicolor/scalable/apps/herdr-app.svg"
  if [[ $(tally changed) != "$before" ]] && command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$HERDR_DATA/applications" 2>/dev/null || true
  fi
}

herdr_ichor_stamp() {
  local source=$1 mod
  {
    (cd "$source" && sha256sum layouts/ichor.json layouts/ichor.svg themes/ichor.json programs.ichor.json)
    for mod in "$source"/mods/ichor-*/; do
      [[ -d $mod ]] || continue
      printf '%s  %s\n' "$(content_hash "$mod")" "$(basename "$mod")"
    done
    herdr_generate --values
  } | sha256sum | cut -d' ' -f1
}

place_herdr_ichor() {
  local source=$1 mod piece need=0
  if ! cmp -s "$HERDR_STATE/herdr.wanted" "$HERDR_STATE/herdr.applied"; then
    need=1
  fi
  for piece in layouts/ichor.json themes/ichor.json; do
    [[ -e $HERDR_HOME/$piece ]] || need=1
  done
  for mod in "$source"/mods/ichor-*/; do
    [[ -d $HERDR_HOME/mods/$(basename "$mod") ]] || need=1
  done
  if ((! need)); then
    ok "herdr-ichor layout"
    return 0
  fi

  place_file "$source/layouts/ichor.json" "$HERDR_HOME/layouts/ichor.json"
  place_file "$source/layouts/ichor.svg" "$HERDR_HOME/layouts/ichor.svg"
  place_file "$source/themes/ichor.json" "$HERDR_HOME/themes/ichor.json"
  for mod in "$source"/mods/ichor-*/; do
    mod=${mod%/}
    sync_dir "$mod" "$HERDR_HOME/mods/$(basename "$mod")" "herdr mod $(basename "$mod")"
  done
  for mod in "$HERDR_HOME"/mods/ichor-*/; do
    mod=${mod%/}
    [[ -d $mod && ! -d $source/mods/$(basename "$mod") ]] || continue
    find "$mod" -delete
    changed "removed herdr mod $(basename "$mod")"
  done

  herdr_merge programs programs "$HERDR_HOME/programs.json" "$source/programs.ichor.json"
  herdr_merge settings updates "$HERDR_HOME/settings.json"
  if herdr_running; then
    ok "herdr is running: the session part switches its layout"
  else
    herdr_merge shared layout "$HERDR_HOME/shared.json"
  fi
  rm -f "$HERDR_STATE/herdr.live"
  cp "$HERDR_STATE/herdr.wanted" "$HERDR_STATE/herdr.applied"
}

step_main() {
  local work archive
  ensure_rpms git mesa-vulkan-drivers

  work=$(mktemp -d)
  install_herdr_app "$work"
  install_herdr_core "$work"
  install_herdr_entry "$work"

  archive=$(fetch_pinned herdr-ichor-source)
  mkdir "$work/ichor"
  tar -xzf "$archive" -C "$work/ichor" --strip-components=1
  herdr_ichor_stamp "$work/ichor" >"$work/herdr.wanted"
  place_file "$work/herdr.wanted" "$HERDR_STATE/herdr.wanted"
  place_herdr_ichor "$work/ichor"
  find "$work" -delete
}
