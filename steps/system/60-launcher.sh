source "$ICHOR_REPO/lib/plasmoids.sh"

LAUNCHER_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor
LAUNCHER_BUILD=$LAUNCHER_STATE/build/org.ichor.launcher

step_main() {
  local work
  work=$(mktemp -d)
  (cd "$ICHOR_REPO" && python3 -m generate.launcher --stage-kickoff "$LAUNCHER_BUILD")
  install_plasmoid org.ichor.launcher "$LAUNCHER_BUILD"

  printf 'plasmoid %s\n' "$(content_hash "$LAUNCHER_BUILD")" >"$work/launcher.wanted"
  place_file "$work/launcher.wanted" "$LAUNCHER_STATE/launcher.wanted"
  discard_work "$work"
}
