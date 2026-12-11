#!/bin/bash
# Apply Mendo's Omarchy look from this dotfiles checkout.
# Safe to run again: it links the theme and icon set, backs up any
# file it replaces, and only installs the font if it is missing.
set -euo pipefail

repo=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
cfg=${XDG_CONFIG_HOME:-$HOME/.config}
stamp=$(date +%Y%m%d-%H%M%S)

backup() { [[ -e $1 && ! -L $1 ]] && mv "$1" "$1.bak-$stamp" && echo "Backed up $1"; return 0; }
link() { mkdir -p "$(dirname "$2")"; backup "$2"; ln -sfn "$1" "$2"; echo "Linked $2"; }

# Theme and icon set: symlinks into the repo count as your own, so Omarchy
# keeps every file (hyprland.lua, neovim.lua, shell.*.toml).
theme=${THEME:-void-earth}   # or THEME=void-amber
for t in void-amber void-earth; do
  link "$repo/omarchy/themes/$t" "$cfg/omarchy/themes/$t"
done
link "$repo/omarchy/icons/void-line" "$cfg/omarchy/icons/void-line"

# Look'n'feel: gaps, rounding, glow on, snappy motion.
link "$repo/hypr/looknfeel.lua" "$cfg/hypr/looknfeel.lua"

# Bar and dock: copied, because `omarchy dock ...` rewrites this file.
backup "$cfg/omarchy/shell.json"
cp "$repo/omarchy/shell.json" "$cfg/omarchy/shell.json"
echo "Wrote $cfg/omarchy/shell.json"

# Wallpaper: grain and the Omarchy mark, drawn at this screen's size.
for t in void-amber void-earth; do
  OMARCHY_THEME_DIR="$cfg/omarchy/themes/$t" \
    "$repo/bin/void-amber-wallpaper" "${WALLPAPER_SIZE_W:-3840}" "${WALLPAPER_SIZE_H:-2160}"
done

omarchy theme set "$theme"
omarchy icons set void-line

# Font: Fira Code Nerd Font, default sizes.
if ! fc-list | grep -q "FiraCode Nerd Font"; then
  omarchy-pkg-add ttf-firacode-nerd
fi
omarchy font set "FiraCode Nerd Font"

echo "Done. Dock is set to show only when the pointer reaches the bottom edge."
