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

Paused 09:25 Dec 17 (user moving PCs): `ichor-lanes-resume` stopped during "combine: plan 08 into ichor" (merge aborted, tree clean at ad4e2ea). Resume with resumeFromRunId wf_4ac59c8e-cd2: it redoes the plan08 merge (conflicts in tests/vm/test_ghostty.py, test_overview.py, test_switcher.py), then the final full run. 06b open: htop "Avg" label hardcoded in htop 3.5, htop process-row test misses on ~120 tasks, braille mesh 0.88 vs 0.98 (interpolated data, not the analytic surface). Not rerun after fixes: test_launcher kickoff, test_overview card shadow.
