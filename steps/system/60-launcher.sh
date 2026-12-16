source "$ICHOR_REPO/lib/plasmoids.sh"

LAUNCHER_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor

step_main() {
  local work staged
  work=$(mktemp -d)
  staged=$work/org.ichor.launcher
  cp -r "$ICHOR_REPO/plasmoids/org.ichor.launcher" "$staged"
  (cd "$ICHOR_REPO" && python3 -m generate.launcher --kickoff "$staged")
  install_plasmoid org.ichor.launcher "$staged"

  printf 'plasmoid %s\n' "$(content_hash "$staged")" >"$work/launcher.wanted"
  place_file "$work/launcher.wanted" "$LAUNCHER_STATE/launcher.wanted"
  rm -rf "$work"
}
