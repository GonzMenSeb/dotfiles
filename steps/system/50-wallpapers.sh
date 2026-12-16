WALLPAPERS_BUILD=${XDG_STATE_HOME:-$HOME/.local/state}/ichor/build/wallpapers
WALLPAPERS_ROOT=/usr/local/share/wallpapers

step_main() {
  local package name
  (cd "$ICHOR_REPO" && python3 -m generate.wallpapers "$WALLPAPERS_BUILD")
  for package in "$WALLPAPERS_BUILD"/*/; do
    name=$(basename "$package")
    sync_dir_as_root "${package%/}" "$WALLPAPERS_ROOT/$name" "wallpaper $name"
  done
}
