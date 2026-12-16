source "$ICHOR_REPO/lib/kconfig.sh"

STYLE_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor
STYLE_TARGET=/usr/local/share/plasma/desktoptheme/ichor

step_main() {
  local work
  work=$(mktemp -d)
  (cd "$ICHOR_REPO" && python3 -m generate.plasmastyle --build "$work/ichor")
  (cd "$ICHOR_REPO" && python3 -m generate.plasmastyle --settings) >"$work/settings.tsv"
  (cd "$ICHOR_REPO" && python3 -m generate.plasmastyle --night-color) >"$work/night-color.tsv"

  sync_dir_as_root "$work/ichor" "$STYLE_TARGET" "Ichor Plasma style"
  apply_settings "$work/settings.tsv"

  mkdir -p "$STYLE_STATE"
  {
    content_hash "$work/ichor"
    cat "$work/settings.tsv" "$work/night-color.tsv"
  } | sha256sum | cut -d' ' -f1 >"$work/style.wanted"
  place_file "$work/style.wanted" "$STYLE_STATE/style.wanted"
  rm -rf "$work"
}
