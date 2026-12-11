# Mendo's Omarchy look

Opinionated look for Omarchy 4.6, built from the picks on Dec 10–11, 2026.
Matte-black was the starting point; everything here is written from scratch.

## What it is

| Part | Choice | Where |
|------|--------|-------|
| Ground | Void, pure `#000000` | `omarchy/themes/void-amber/colors.toml` |
| Accent | Amber `#e68e0d` | same |
| Code colors, second theme | Amber and teal (void-amber): amber keywords and functions, teal strings and numbers, grey comments | `colors.toml`, `neovim.lua` |
| Code colors (default) | Earth (void-earth): brick keywords, sage functions, olive strings, pink numbers, gold types; same ground, accent and surfaces | `omarchy/themes/void-earth/` |
| Windows | Islands: no border, rounding 12, gaps 7 in / 22 out | `hypr/looknfeel.lua` |
| Focus | Amber glow (shadow in the accent) | `themes/void-amber/hyprland.lua` |
| Surfaces | Flat, no blur, no transparency | `hypr/looknfeel.lua` |
| Bar | Top, clear; layout and own buttons in docs/decisions.md | `omarchy/shell.json` |
| Dock | Hidden until the pointer reaches the bottom edge | `omarchy/shell.json` (`dock.visibility = "hidden"`) |
| Popups, menus, launcher, notifications | Hairline: 1px `#3a3a3a`, amber only on the selected row | `themes/void-amber/shell.*.toml` |
| App icons | void-line: amber strokes, one teal detail, dark tile | `omarchy/icons/void-line/` |
| Wallpaper | Film grain with the Omarchy mark | `bin/void-amber-wallpaper` |
| Font | FiraCode Nerd Font, base size 12, terminal 11pt | `apply-look.sh` |
| Motion | Snappy: short ease-out curve, about twice the default speed | `hypr/looknfeel.lua` |

## Apply it (in the VM first)

```bash
git clone https://github.com/GonzMenSeb/dotfiles ~/dotfiles
~/dotfiles/apply-look.sh
```

The script links the theme and icon set into `~/.config/omarchy/`, links
`looknfeel.lua`, copies `shell.json` (backing up what was there), draws the
wallpaper, sets theme, icons and font, and installs `ttf-firacode-nerd` only
if it is missing. It starts on void-earth, your default; run with `THEME=void-amber` for amber and teal, or switch any time with `omarchy theme set void-amber`. For a non-4K screen, set the wallpaper size first:
`WALLPAPER_SIZE_W=2560 WALLPAPER_SIZE_H=1440 ~/dotfiles/apply-look.sh`.

A VM runs with animations off by default, so the snappy motion only shows
on real hardware or after turning animations on.

## Notes

- The theme is linked, not installed with `omarchy theme install`, because a
  git-installed theme loses its `.lua` files and `shell.*.toml` overrides.
- void-line has 15 icons for 13 apps so far (terminal, browser, agent, Claude Code,
  Files, btop, Neovim, Obsidian, Tailscale, Slack, Docker, Spotify, Foot).
  Every other app keeps its packaged icon until the set grows.
- Later this folder becomes one Ansible role (`roles/look`) that runs the
  same steps.
