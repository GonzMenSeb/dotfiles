# Ichor journal

Read this first after a context compaction. Update after every step.

## Goal

The `ichor` branch reproduces Ichor chart v5 exactly on `pc-setup`'s Fedora 45 VM. After `vm/fedora-vm reset` and `./install`, the desktop matches the chart and all tests pass.

- Nothing in the VM is set by hand. Every change lives in this repo, or, for VM config, in `pc-setup` (commit and push).
- Clean code that explains itself. No comments beyond the essential.
- Workflows for parallel work. Only one agent may use the VM at a time, and every agent prompt says whether it may.
- Ask the user only when something truly cannot be deduced.

## Sources of truth

- **Design:** `docs/superpowers/specs/2026-12-15-ichor-rice-design.md`. Calls 1–22 are binding.
- **Chart:** `chart/*.html`, sha-checked copies of artifact `7c6ecdc1-9495-47b4-8f15-cbf6261aed0e` version `1797364135-75b9`.
- **Plans:** `docs/superpowers/plans/2026-12-15-ichor-0N-*.md`.
- **Per-plan ledgers (git-ignored):** `.superpowers/sdd/<plan>/progress.md`.

## Checklist

- [ ] **01 Test bench and install skeleton**
  - Tasks 1–6 are done.
  - Task 7: the first VM run found a fonts-step trap bug (fixed) and a weak login-unit test (tightened). The re-run is going (bg task `bb0pl2b66`, log `scratchpad/vm-suite.log`).
  - Then: commit Task 7 and the `pc-setup` sudo change, run the final review.
- [ ] **02 Spec** (plan `2026-12-15-ichor-02-spec.md`)
  - Task 1 is green but not committed (`generate/chart.py`, `generate/tokens.py`, `spec/tokens.json`, `chart/SHA256SUMS`, `tests/unit/test_spec.py`). Commit it after Plan 01 Task 7.
  - Task 2: grounding tests written and RED. Workflow `wqcttyb42` (run `wf_3970c91d-58b`) is writing `spec/surfaces/*.json`.
  - Task 3 (icons) is green but not committed: `generate/icons.py` writes 78 symbolic glyphs, 15 app tiles and the folder tile under `icons/ichor/`; `tests/unit/test_icons.py`.
- [ ] 03 Desktop core: `packages/` (Klassy, Darkly, gnuplot), COPR add-ons, versionlock, colours, Plasma style, decoration, effects, cursor, icons, fonts
  - Research Workflow `w310zhxa3` (run `wf_ea04fcf5-aef`) is finding the Klassy, Darkly and gnuplot patch points and the dnf5 versionlock and local-repo recipe. Results go in its journal; write the Plan 03 doc from them.
- [ ] 04 Shell surfaces: plasmoids, bars, KRunner, tray, OSD, Overview, Alt+Tab, panorama
- [ ] 05 Lock, login, splash
- [ ] 06 Terminal: Ghostty, zsh/Starship, fastfetch, htop, btop, cava, graphs, Neovim
- [ ] 07 Apps: `herdr-ichor`, `claude-code-ichor`, Spotify/Spicetify
- [ ] 08 Guard, upgrade, performance, look gate, Ansible handoff

## State

- **`pc-setup` (pushed):**
  - 09f6ca5: thermal guard, 2 CPUs, Fedora OVMF
  - e78b199: `session`/`push`/`shot`, prompt-aware `unlock`
  - e351197: `OUTPUTS` and `RESOLUTION`
  - Uncommitted: `test_sudo_script` (passwordless sudo for the test user), waiting on the Task 7 run.
- **`dotfiles` (local branch `ichor`, not pushed):**
  - f168464: install skeleton
  - fb85e2a: downloads and fonts
  - a8d2827: session part and unit
  - Not pushed because the repo is public and the chart is private; ask the user once before the first push.

## VM facts

- **Run cycle:** `CPUS=2 vm/fedora-vm run &`, then `unlock`, then `session`. `unlock` waits for the blue passphrase field, or 25 s under `GL=1`. `session` sets autologin, passwordless sudo and the outputs, and prints `WAYLAND_DISPLAY`.
- **Thermal guard:** 97/87 °C, set by the user. Log in `vm/state/guard.log`. Never run two VM users at once.
- **Stopping:** use `vm/fedora-vm stop`, never `kill`, when possible. An unclean stop makes GRUB show its menu on the next boot.
- **Screenshots:** `shot` from inside the guest works with `GL=1`. `screenshot` uses QMP and is black under `GL=1`.
- **Rendering:** llvmpipe by default. KWin's blur is supported there but not enabled by default.
- **`OUTPUTS=3`:** one virtio GPU per monitor, because QEMU 6.2 leaves a second head on one GPU disconnected.
- **KDE Wallet** shows a first-run dialog on the first login.
- **Plasma Login Manager** autologin is in `/etc/plasmalogin.conf [Autologin]`.

## Bash rules learned

- `set -e` is ignored inside anything called from `&&` or `||`, including subshells. Run steps and helpers as plain statements, and report through flags rather than return codes.
- Generated heredocs that contain `EOF` need a different outer delimiter.
