source "$ICHOR_REPO/lib/kconfig.sh"
source "$ICHOR_REPO/lib/download.sh"

BAR_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor
PLASMOID_DIR=${XDG_DATA_HOME:-$HOME/.local/share}/plasma/plasmoids
SCREENS_SCRIPT_DIR=${XDG_DATA_HOME:-$HOME/.local/share}/kwin/scripts/ichor-screens
SCREENS_UNIT=${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/ichor-screens.service

place_screens_unit() {
  local rendered=$1 reload=0
  cmp -s "$rendered" "$SCREENS_UNIT" || reload=1
  place_file "$rendered" "$SCREENS_UNIT"
  if ((reload)); then
    systemctl --user daemon-reload 2>/dev/null || true
  fi
}

step_main() {
  local work plasmoid fork source tarball
  local built=() tarballs=()
  ensure_rpms librsvg2-tools patch

  work=$(mktemp -d)
  (cd "$ICHOR_REPO" && python3 -m generate.bar --settings) >"$work/settings.tsv"
  apply_settings "$work/settings.tsv"

  while read -r fork source; do
    tarball=$(fetch_pinned "$source")
    tarballs+=(--tarball "$fork=$tarball")
  done < <(cd "$ICHOR_REPO" && python3 -m generate.plasmoids --sources)

  mkdir -p "$BAR_STATE"
  (cd "$ICHOR_REPO" && python3 -m generate.plasmoids "$BAR_STATE/build" "${tarballs[@]}") >"$work/built"
  mapfile -t built <"$work/built"
  for plasmoid in "${built[@]}"; do
    sync_dir "$BAR_STATE/build/$plasmoid" "$PLASMOID_DIR/$plasmoid" "plasmoid $plasmoid"
  done

  {
    for plasmoid in "${built[@]}"; do
      content_hash "$BAR_STATE/build/$plasmoid"
    done
    rpm -q --qf '%{NAME}-%{EVR}\n' ichor-notifications 2>/dev/null || true
  } | sha256sum | cut -d' ' -f1 >"$work/bar.wanted"
  place_file "$work/bar.wanted" "$BAR_STATE/bar.wanted"

  sync_dir "$ICHOR_REPO/kwin/ichor-screens" "$SCREENS_SCRIPT_DIR" "kwin script ichor-screens"
  content_hash "$SCREENS_SCRIPT_DIR" >"$work/screens.wanted"
  place_file "$work/screens.wanted" "$BAR_STATE/screens.wanted"
  sed "s|@ICHOR_REPO@|$ICHOR_REPO|" "$ICHOR_REPO/systemd/ichor-screens.service" >"$work/ichor-screens.service"
  place_screens_unit "$work/ichor-screens.service"
  discard_work "$work"
}
