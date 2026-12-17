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

Running (task w9tay3vb4, run wf_e2473762-25d `ichor-final-three`): third full run from reset passed 403/406 (vmfull3). No more full VM runs (user). One agent fixes the last three with targeted reruns only: test_screenlock test_22_colon_breathes, test_herdr Installed test_rerun_after_herdr_ran_changes_nothing, test_zz_quick_terminal_reboot; then ticks 06b and 08 and leaves the VM running for the user.
