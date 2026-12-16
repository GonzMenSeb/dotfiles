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
- [x] **03b Desktop look**: done. Tasks cf22ef3..2ffedb7; review fixes in d555d0c. Closing VM run from a fresh reset: 41/41. It covers:
  - colours, fonts, Klassy, Darkly controls, Better Blur DX and Rounded Corners
  - the cursor and the Ichor icon theme, applied live to a running session
  - the user's own fontconfig and accent handled
- [ ] 04 Shell surfaces: four plans, committed.
  - Order:
    1. 04a (`2026-12-16-ichor-04a-plasma-style.md`, 6 tasks)
    2. 04d Task 1 (the QMP `fedora-vm key`/`pointer` helpers)
    3. 04b (`…04b-bar.md`, 12 tasks)
    4. 04c (`…04c-launcher.md`, 6 tasks)
    5. The rest of 04d (`…04d-overview-switcher.md`, 10 tasks)
  - Ruling: one pointer and key mechanism. 04d Task 1's host-side QMP commands serve 04b and 04c too; 04b's ydotool helper is dropped.
  - Execution: subagent-driven, one implementer per task. Only one agent uses the VM at a time.
  - Resumed after the usage limit:
    - 04a is executing again as workflow wf_dcc1523b-4f9. Task 1 restarts and judges the WIP an earlier implementer left behind.
    - Plans 06c and 07 were complete and are committed.
    - Plans 05, 06a and 06b are being drafted by workflow wf_149f60cf-d2b.
  - 04a execution (first run wf_3725e5af-877 stopped by the limit) runs tasks 1–6 in order, each with a fresh Opus implementer that alone uses the VM during its task.
    - The ledger is `.superpowers/sdd/2026-12-16-ichor-04a-plasma-style/progress.md`. Lines reading `Task N: complete` mark finished tasks.
    - If it stops early, resume with Workflow resumeFromRunId, or start the next task the ledger lacks.
    - After task 6: run review-package, then the Opus final reviewer, then one fix pass, then copy the rulings and minors here.
- [ ] 05–07: all five plans are drafted and committed. They execute after Plan 04, in this order: 05, 06a, 06b, 06c, 07.
  - `2026-12-17-ichor-05-lock-login-splash.md` (10 tasks). Its Task 2 must land before SDDM is enabled: it adds the pc-setup `greeter` and `login` helpers.
  - `…06a-ghostty-shell.md` (12 tasks)
  - `…06b-monitors-graphs.md`
  - `…06c-neovim-claude.md` (11 tasks)
  - `…07-apps.md` (10 tasks)
  - Cross-plan: `vm.type_text` is defined by both 05 and 06a. Whichever runs first creates it, and the other checks with `git grep` first.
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

Plan 03b decisions:
- Colour roles:
  - Selection is clot. View is void. Window and Header are crypt. Inputs are ash through a Darkly key.
  - Checked controls and progress take blood or art from the Darkly keys.
  - The open roles follow the palette.
  - A user's AccentColor is deleted, and accentColorFromWallpaper is set to false.
- Fonts follow the chart's KDE font table: 10 pt Geist, which is 13.33 px, rather than the mocks' 12.5 px. This is recorded in spec/conflicts.json. The title bar height does not depend on the font.
- Icons: Ichor ships only .desktop names. Every inherited `<name>-*` icon is linked back to its parent's own path, so KDE's hyphen fallback never picks an Ichor tile. Symbolic icons will use the current-color-scheme stylesheet (Plan 04a).
- Alphas round half up, as browsers do, so 70% becomes 179. CheckMarkWidth is 1.1, the 2.2 stroke scaled from 24 units to 12 px.
- gtk-update-icon-cache is not run, so a reinstall stays idempotent.
- The session step:
  - Before applying the Ichor colour scheme, cursor and icons, it passes through Plasma's defaults (BreezeDark, breeze_cursors, breeze), so the tools that skip an already-set name still notify the session.
  - It calls reconfigureEffect after each effect load.
  - session_env imports DISPLAY and XAUTHORITY from the systemd user environment.
- The Bibata cursor lives per user in ~/.icons. That is the only place Plasma's cursor tool (hard-coded ~/.icons:/usr/share/icons…), KWin and libXcursor all search. Plan 05's login screen needs its own system copy.
- Ichor's font rules live in ~/.config/fontconfig/conf.d/90-ichor.conf. The user's fonts.conf is never touched.
- Darkly: ichor-controls.patch adds 46 [Style] keys and the scroll bar margins (3 px at the end, 6 px at the edges). FancyMargins is false. There is no MenuPressedColor, because the chart has no pressed row.
- A rerun does not fight a colour scheme the user picks later. The look stamp governs.
- VM test harness:
  - the gallery is driven by /tmp/ichor-gallery.cmd and reports Qt's own geometry
  - KWin geometry comes from getWindowInfo
  - shadows are fitted to the CSS Gaussian within 0.03
  - the tint is measured over a neutral swatch
  - the corner fit is within 1 px of 10
  - user state is seeded and an app is started before install
  - pc-setup `session` quiets the test session: no wallet, no dimming, no blanking, no autolock
- Deferred minors:
  - Plasma's applier refills the inactive Header group from Window
  - the look stamp hashes sizes, not contents (Plan 04a's R12 changes this to contents)
  - the hidden session tally
  - LOOK_WORK is left behind on a failure
  - the icontheme determinism test compares only the top level
  - there is no tooltip VM check
  - the agent's own calls stand: pressed secondary buttons keep Darkly's accent press, a disabled default button draws as a normal one, the focus ring shows on any focus, and the slider thumb has no hover state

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

Plans 05–07 decisions (made on the user's behalf):
- D9: login uses SDDM with an Ichor theme. Plasma Login Manager's greeter is compiled in. plasmalogin.service is disabled, sddm.service is enabled, and an /etc/sddm.conf.d drop-in selects the theme. The greeter gets system copies of the cursor and style.
- D10: the lock QML ships as a Plasma/Shell package. The plan prefers the mechanism that keeps plasmashell's shell id.
- D11: desktop.html's lock section (Strata) wins over wallpapers.html. This goes into spec/conflicts.json.
- D12: Herdr is pinned at herdr-ichor b00501b, the commit the chart draws.
- D13 (amended 2026-12-17: the user says claude-code-ichor is public; verified): fetched at f489d63 as a pinned archive (lock row claude-code-ichor, sha256 b3e402eb…9f42d) through fetch_pinned. Nothing is vendored, so the push question no longer involves it. Plan 06c is updated to match.
- D14: Neovim uses cmdheight=0.
- D15: the gnuplot rebuild stays for the braille block terminal. Where the chart's code and its labels disagree, the code wins (torus 0.44).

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
