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

- [x] **01 Test bench and install skeleton**: done. Final review fixes are in dotfiles 9818232 and fce38ba, and pc-setup 8ccda97 and 3795233 (pushed). VM suite 5/5 green.
- [x] **02 Spec**: done in 3a620c0, review fixes in 0fcf846. Tokens, 42 grounded surfaces (`entries` are machine-safe, `derived` are paraphrases), and 9 real contradictions in `spec/conflicts.json`, each side cited by line. Icons are in `icons/ichor/`. `generate.chart.load_surface(id)` returns `{key: value}` from entries only.
- [x] **03 Packages and lock**: done. Tasks 3f1f758..2d52513, review fixes in the commit after 0fc3780. VM verified: cached builds with the key in their Release, Plasma held before builddep, 92 packages locked, a second run makes no change.
- [ ] **03b Desktop look** (`docs/superpowers/plans/2026-12-15-ichor-03b-desktop-look.md`, ledger `.superpowers/sdd/2026-12-15-ichor-03b-desktop-look/progress.md`)
  - [x] Task 1, kconfig writer
  - [x] Task 2, `generate/look.py`
  - [x] Task 3, `generate/icontheme.py`
  - [x] Task 4, steps and look checks. The VM suite passes 15/15.
  - [x] Task 5, measured geometry. `tests/vm/test_geometry.py` passes 8/8 live: title bar, rings, both shadows match the CSS Gaussian to within 0.006, menu rows, and the 90% tint. pc-setup `session` now quiets the test session (wallet via ksecretd, dimming, blanking, autolock). A full `tests/run --vm` from reset is running (log in scratchpad `vm-suite.log`).
  - [x] Task 6, Darkly controls (2ffedb7). `ichor-controls.patch` adds 46+2 [Style] keys (stock defaults); `FancyMargins=false`; the gallery passes 20/20 live.
  - [ ] Final: a full `tests/run --vm` from reset is running (scratchpad `vm-suite.log`), and an Opus final reviewer is running in the background on `review-1c994cb..2ffedb7.diff` (Plan 03 commit 5efb5d4 excluded). Next: re-grade the findings, do ONE fix pass, copy the rulings and minors into this journal, delete the 03b workspace, and mark 03b done.
  - Research for Plans 04–07 is complete. Each file in `.superpowers/research/` has per-element verdicts:
    - 04-bar-monitors
    - 04-launcher
    - 04-tray-notify
    - 04-overview-switcher
    - 04-plasma-style-icons
    - 05-lock-login-splash
    - 06-ghostty
    - 06-shell-fetch
    - 06-htop-btop
    - 06-graphs-cava
    - 06-neovim
    - 06-claude-code
    - 07-herdr
    - 07-spotify
  - Open calls the researchers flagged, which I settle when writing each plan:
    - Overview: the stock effect's QML is compiled in.
    - KRunner: its QML is compiled into the krunner binary.
    - Tray applet sizes: 22 px stock against the chart's 16 px.
    - Login: Fedora 45 ships Plasma Login Manager, whose greeter is compiled in, so SDDM is the faithful route.
    - Lock: the QML ships as a Plasma/Shell package.
  - Task 6, my part:
    - Done: the `generate/look.py` darkly_controls rows, with test_darkly_controls_follow_the_chart_widgets RED→GREEN.
    - Done: the command-driven gallery, and `Controls` in `tests/vm/test_geometry.py`. It has 11 checks, all RED on ichor1 Darkly.
    - Remaining: the agent's patch, then a VM run, then the commit.
- [ ] 04 Shell surfaces: four plans, committed.
  - Order:
    1. 04a (`2026-12-16-ichor-04a-plasma-style.md`, 6 tasks)
    2. 04d Task 1 (the QMP `fedora-vm key`/`pointer` helpers)
    3. 04b (`…04b-bar.md`, 12 tasks)
    4. 04c (`…04c-launcher.md`, 6 tasks)
    5. The rest of 04d (`…04d-overview-switcher.md`, 10 tasks)
  - Ruling: one pointer and key mechanism. 04d Task 1's host-side QMP commands serve 04b and 04c too; 04b's ydotool helper is dropped.
  - Execution: subagent-driven, one implementer per task. Only one agent uses the VM at a time.
- [ ] 05 Lock, login, splash
- [ ] 06 Terminal: Ghostty, zsh/Starship, fastfetch, htop, btop, cava, graphs (gnuplot in `packages/`), Neovim
- [ ] 07 Apps: `herdr-ichor`, `claude-code-ichor`, Spotify/Spicetify
- [ ] 08 Guard, upgrade, performance, look gate, Ansible handoff

## State

## Decisions made on the user's behalf

Plans 01 and 02. The full ledgers are deleted; these lines are the record.

- `unlock` waits for the passphrase field's border colour, which the test fixtures check, or for 25 unpaused seconds under `GL=1`.
- `OUTPUTS=n` adds one virtio GPU per monitor, because QEMU 6.2 leaves extra heads disconnected. `RESOLUTION` fixes each mode.
- The test VM gets passwordless sudo and autologin. Neither ever comes from the dotfiles.
- All Monaspace Neon static cuts are installed, Wide and SemiWide included.
- The install lock lives in `/run/user/<uid>` even when `XDG_RUNTIME_DIR` is unset.
- Spec: paraphrased values go to `derived`, and generators must not read them.
  - A single colour word in a snippet grounds that colour.
  - Drawn glyph runs are counted, and expressions are evaluated against the chart's constants.
- App tiles are drawn on a 64 px canvas so the drop shadow fits.
- Deferred minors:
  - Plan 01:
    - preflight message when `kwin` is missing
    - curl stall timeout
    - empty filename after a failed fetch
    - unit `ExecStart` with spaces in the path
    - guest path `~/dotfiles` hardcoded
    - login-unit test should require an exit timestamp
    - second-run test trusts step counts
    - "guard off" only logged
    - README lacks the sudo rule
  - Plan 02:
    - tile shadow clipped by about 1/255 at the edges
    - per-size tiles below 38 px
    - tile values hard-coded
    - unit synonyms
    - chart-page styling entries
    - misleading Herdr ANSI keys
    - `line_of` unused

Plan 04 decisions (made on the user's behalf, under the exactness rule; approach B extended):
- D1: a generated Plasma style, ichor. It ships no colors file, and its plasmarc has no AdaptiveTransparency or ContrastEffect.
- D2: the bar.
  - It is an auto-hiding 30 px panel on every monitor, kept in shape by an evaluateScript reconcile at login and on screen changes.
  - It uses custom pager, clock and vitals plasmoids.
  - The tray hosts StatusNotifier items only, with four wrapper applets drawing 16 px glyphs, 14 px gaps and the alarm dot.
- D3: the panorama wallpaper is sliced per screen and re-sliced when the screens change.
- D4: Kickoff is forked (design call 16).
- D5: KRunner is forked: Plasma 6.8.4's krunner is built locally as a separate binary and started through a user D-Bus service override for org.kde.krunner. No system file is replaced.
- D6: Overview is forked: KWin 6.8.4's overview becomes an out-of-tree effect, the same model as Better Blur DX. The stock overview is disabled.
- D7: Alt+Tab uses an Ichor tabbox switcher package.
- D8: the chart's radius ladder (desktop.html:327) wins over the OSD pill mock, so the OSD is one 14 px glass.

Plan 03 decisions:
- Better Blur DX and Rounded Corners come from pinned RPM files (url and sha256) in the local repo, not from enabled COPRs.
- The lock holds every installed package whose VERSION equals kwin's, plus the Ichor RPMs. Plasma is held before builddep.
- Builds are Qt6 only. Patches add keys with stock defaults, and Plan 03b writes the values.
- gnuplot moves to Plan 06.
- Darkly's CSS shadow keys are `ShadowCss*` in `[Common]` and apply to every Darkly popup.
- `tests/run` uses the newest available Python 3.
- Deferred minors from Plan 03:
  - the lock set matches by exact VERSION
  - a missing kwin is not caught inside `ichor_lock_set`
  - an empty cache entry passes a literal `*.rpm`
  - old cache keys are never pruned
  - the merge drops TOML comments
  - `tee` is not atomic
  - the shadow radius setting has no visible effect
  - a large offsetY gives negative padding
  - Klassy `ShadowSize=None` still disables the CSS shadow
  - the ring width skips GTK CSD buttons
  - `fetch_pinned` ignores the copy already in the local repo
  - Two more go to 03b Task 6: checkable menu items, and `MenuPressedColor`.

- **`pc-setup` (pushed):**
  - 09f6ca5: thermal guard, 2 CPUs, Fedora OVMF
  - e78b199: `session`/`push`/`shot`, prompt-aware `unlock`
  - e351197: `OUTPUTS` and `RESOLUTION`
  - caa8835: passwordless sudo for the test user
  - 8ccda97, 3795233: cool guard pauses, the field-border unlock probe, guarded `install`
- **`dotfiles` (local branch `ichor`, not pushed):**
  - f168464: install skeleton
  - fb85e2a: downloads and fonts
  - a8d2827: session part and unit
  - df2c9c6: VM reliability suite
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
