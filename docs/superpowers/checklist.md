# Ichor checklist

Done when `vm/fedora-vm reset` + `./install` gives the chart v5 desktop. Plans in `plans/` are build references.

- [x] 01 Install skeleton and VM test bench
- [x] 02 Spec values extracted from the chart
- [x] 03 Klassy, Darkly, Better Blur DX, Rounded Corners, Plasma version lock
- [x] 03b Colours, fonts, decorations, Darkly controls, effects, cursor, icons
- [x] 04a Plasma style: glass, widget art, symbolic icons (done), install and apply, one VM look
- [ ] 04d.1 VM key and pointer helpers
- [ ] 04b Bar, tray, panorama wallpaper
- [ ] 04c Kickoff and KRunner
- [ ] 04d Overview and Alt+Tab
- [ ] 05 Lock, SDDM login, splash
- [ ] 06a Ghostty, zsh and Starship, fastfetch
- [ ] 06b htop, btop, graphs, cava
- [ ] 06c Neovim, Claude Code theme
- [ ] 07 Herdr, Spotify
- [ ] Wallpapers: the chart's 19, installed under their chart names (built on ichor-plan08; VM check pending)
- [ ] 08 Upgrade guard, final run from reset

Running: `ichor-lanes` (run wf_45330b56-2fb; script ichor-lanes-wf_45330b56-2fb.js). Lanes at once: 04c here, 04d/05/06a-06b/06c/07 in worktrees ../dotfiles-{overview,lock,apps,nvim,media}, Plan 08 drafted in ../dotfiles-plan08. Then: VM check 04b-04d, merge lanes, VM check 05-07 while Plan 08 builds, final full run. Resume with resumeFromRunId.
