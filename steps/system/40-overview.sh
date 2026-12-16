source "$ICHOR_REPO/lib/kconfig.sh"

OVERVIEW_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor

step_main() {
  local work nevra
  work=$(mktemp -d)
  (cd "$ICHOR_REPO" && python3 -m generate.overview --settings) >"$work/settings.tsv"
  apply_settings "$work/settings.tsv"

  nevra=$(rpm -q --qf '%{NEVRA}\n' ichor-overview)
  { cat "$work/settings.tsv"; printf '%s\n' "$nevra"; } | sha256sum | cut -d' ' -f1 >"$work/overview.wanted"
  place_file "$work/overview.wanted" "$OVERVIEW_STATE/overview.wanted"
  discard_work "$work"
}
