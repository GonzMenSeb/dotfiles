source "$ICHOR_REPO/lib/kconfig.sh"

SWITCHER_ROOT=${XDG_DATA_HOME:-$HOME/.local/share}/kwin/tabbox

step_main() {
  local work id stale
  work=$(mktemp -d)
  id=$(cd "$ICHOR_REPO" && python3 -m generate.switcher --id)
  (cd "$ICHOR_REPO" && python3 -m generate.switcher --build "$work/package")
  sync_dir "$work/package" "$SWITCHER_ROOT/$id" "kwin switcher $id"

  stale=$(find "$SWITCHER_ROOT" -mindepth 1 -maxdepth 1 -type d -name 'ichor-*' ! -name "$id" -print -exec rm -r {} +)
  [[ -z $stale ]] || changed "removed old kwin switchers"

  (cd "$ICHOR_REPO" && python3 -m generate.switcher --settings) >"$work/settings.tsv"
  apply_settings "$work/settings.tsv"
  find "$work" -delete
}
