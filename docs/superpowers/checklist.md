# Ichor checklist

Done when `vm/fedora-vm reset` + `./install` gives the chart v5 desktop. Plans in `plans/` are build references.

- [x] 01 Install skeleton and VM test bench
- [x] 02 Spec values extracted from the chart
- [x] 03 Klassy, Darkly, Better Blur DX, Rounded Corners, Plasma version lock
- [x] 03b Colours, fonts, decorations, Darkly controls, effects, cursor, icons
- [x] 04a Plasma style: glass, widget art, symbolic icons (done), install and apply, one VM look
- [x] 04d.1 VM key and pointer helpers
- [x] 04b Bar, tray, panorama wallpaper
- [x] 04c Kickoff and KRunner
- [x] 04d Overview and Alt+Tab
- [x] 05 Lock, SDDM login, splash
- [x] 06a Ghostty, zsh and Starship, fastfetch
- [ ] 06b htop, btop, graphs, cava
- [x] 06c Neovim, Claude Code theme
- [x] 07 Herdr, Spotify
- [x] Wallpapers: the chart's 19, installed under their chart names
- [ ] 08 Upgrade guard, final run from reset

Running (task w9g5wg3xh, run wf_4ac59c8e-cd2): final full run in its fix loop (agent a29d6f34c19a8b44c). Plan 08 merged (2a29ad9), 06b leftovers merged (8228b07: patched htop "CPU" caption, htop rows by pid, braille mesh from the analytic surface). Fedora pushed Plasma 6.8.4-3 overnight; lock bumped to it (a794b93). First --vm-full pass broke at install level (second-install, handoff, herdr/btop/cava setUpClass errors); being fixed. Resume with resumeFromRunId.
