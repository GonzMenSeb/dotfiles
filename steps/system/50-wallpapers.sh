WALLPAPERS_BUILD=${XDG_STATE_HOME:-$HOME/.local/state}/ichor/build/wallpapers
WALLPAPERS_ROOT=/usr/local/share/wallpapers

step_main() {
  local package name work
  work=$(mktemp -d)
  (cd "$ICHOR_REPO" && python3 -m generate.wallpapers "$work/wallpapers")
  stage_dir "$work/wallpapers" "$WALLPAPERS_BUILD"
  rm -rf "$work"
  for package in "$WALLPAPERS_BUILD"/*/; do
    name=$(basename "$package")
    sync_dir_as_root "${package%/}" "$WALLPAPERS_ROOT/$name" "wallpaper $name"
  done
}
