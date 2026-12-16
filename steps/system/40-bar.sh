source "$ICHOR_REPO/lib/kconfig.sh"

BAR_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor
PLASMOID_DIR=${XDG_DATA_HOME:-$HOME/.local/share}/plasma/plasmoids

step_main() {
  local work plasmoid
  local built=()
  ensure_rpms librsvg2-tools

  work=$(mktemp -d)
  (cd "$ICHOR_REPO" && python3 -m generate.bar --settings) >"$work/settings.tsv"
  apply_settings "$work/settings.tsv"

  mkdir -p "$BAR_STATE"
  (cd "$ICHOR_REPO" && python3 -m generate.plasmoids "$BAR_STATE/build") >"$work/built"
  mapfile -t built <"$work/built"
  for plasmoid in "${built[@]}"; do
    sync_dir "$BAR_STATE/build/$plasmoid" "$PLASMOID_DIR/$plasmoid" "plasmoid $plasmoid"
  done

  content_hash "$BAR_STATE/build" >"$work/bar.wanted"
  place_file "$work/bar.wanted" "$BAR_STATE/bar.wanted"
  discard_work "$work"
}
