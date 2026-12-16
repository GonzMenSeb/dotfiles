# Ichor rice for Fedora 45 KDE: design

Date: 2026-12-15. Status: reviewed by a builder check; ready for planning.

## Intent

This repo turns the **Ichor design chart v5** into a working desktop on Fedora 45 KDE Plasma 6.8, and nothing else. The chart is the claude.ai artifact "Ichor KDE design chart" (slug `7c6ecdc1-9495-47b4-8f15-cbf6261aed0e`), with Desktop, Terminal, Apps and Wallpapers tabs.

- The result must match the chart **exactly**.
- A difference is allowed only when the platform cannot do what the chart shows. Every such difference is listed under [Known differences](#known-differences), with evidence.
- Anyone with the same Fedora KDE install who runs this repo gets the same desktop.

Why: Sebastian's next machine runs Fedora 45 KDE. `pc-setup` installs it unattended with a kickstart and then runs Ansible, which applies this repo. The look was designed first, in the chart. It now has to ship as configuration code that installs reliably, survives updates and can be tested before it reaches the real machine.

## Goals

- Every surface in the chart matches its tokens, sizes, radii, fonts, layout and motion. The surfaces are:
  - **Desktop tab:** palette, type, shape, icons, bar, Kickoff/KRunner, menus, tray, notifications/OSD, windows, Overview, Alt+Tab, lock, login, splash, Dolphin, controls, multi-monitor.
  - **Terminal tab:** Ghostty, Starship, fastfetch, htop, btop, graphs, cava, Neovim, Claude Code.
  - **Apps tab:** Herdr, Spotify/Spicetify.
  - **Wallpapers tab:** the 19 wallpapers.
- One entry point that can be run repeatedly: a second run changes nothing.
- Reproducible:
  - pinned package versions, commits and checksums
  - no user, home or host values baked in
  - works without `pc-setup`, which only calls it
- Reliability and performance tests that start from a clean VM reset and pass before anything reaches the real machine.
- Code that explains itself. Comments only where the code cannot.

## Non-goals

- Installing apps the chart only draws icons for: Firefox, VS Code, Slack, Discord, Steam, Obsidian and so on. That is `pc-setup`'s Ansible. Their icons are in scope.
- System setup beyond the look: users, SSH, firewall, dev tools. Also `pc-setup`.
- Other distros, other desktops, or any Plasma/KWin version other than the locked one. The version guard refuses to run on those.
- Anything carried over from the Zorin OS work machine, including its `~/.config/ghostty`.

## Anti-goals

- A "close enough" setup that differs from the chart without saying so.
- A Fedora update that silently breaks the desktop: an effect unloading, or KWin held back without explanation.
- Patching or replacing core Plasma packages (KWin, plasma-desktop, plasma-workspace), or editing files under `/usr` that an RPM owns.
- Work that drives the host past the thermal guard.

## Constraints

- **Target:** Fedora 45 KDE Edition, with the package set from `pc-setup`'s kickstart.
  - Plasma/KWin 6.8.4-2.fc45, Qt 6.12.1, KF6 6.33, Wayland session.
  - Plasma Login Manager is the default display manager.
- **Test bench:** `pc-setup/vm/fedora-vm`, a QEMU/KVM guest with user `fedora`.
  - Default rendering is llvmpipe (OpenGL ES 3.2). KWin supports blur there but does not enable it by default.
  - `GL=1` gives a virgl GPU, but QEMU 6.2's `screendump` then captures a black frame.
- **Heat:** the host overheats under VM load and hard-froze once.
  - The VM runs with 2 CPUs on the power-saver profile.
  - A thermal guard pauses it at Tctl ≥ 97 °C and resumes at ≤ 87 °C. These limits were set by the user.
- **VM changes:** every change to the VM is made in the `pc-setup` repo, committed and pushed.
- **KWin add-ons** (Better Blur DX, Rounded Corners, Klassy) load only on the exact KWin version they were built against.

## Approaches considered

| | Approach | Outcome |
|---|---|---|
| A | Stock packages, settings only | Rejected. Klassy cannot set the chart's shadows (five fixed sizes), and Darkly has one global corner radius, so the result would not be exact. |
| **B** | **Stock packages plus a few pinned source builds with small Ichor patches, built on the machine and cached** | **Chosen.** Exact, self-contained, and needs no service to look after. Costs a few minutes of compiling on first install and a patch check on each Plasma update. |
| C | B, but with the patched builds published to a personal COPR | Rejected. It means a public package repo that has to be rebuilt on every KWin update. |

Where the patches live:
- **Chosen:** `packages/` in this repo.
- **Rejected:** separate `klassy-ichor` and `darkly-ichor` forks. That is three repos for a few lines of change each.

Ghostty blur misalignment (KDE bug 529559, fixed in KWin 6.8.5, due about 2027-01-05):
- **Chosen:** keep the chart's settings as they are.
- **Rejected:** rebuilding KWin with the fix, which means patching the compositor.
- **Rejected:** blurring Ghostty through Better Blur DX instead, which adds setup for no visible gain.
- Measured on the VM: the difference is an unfrosted band 24 px wide along the top and left of the terminal area. At 94% opacity it is about 2 of 255 grey levels, and the user does not notice it.

## Decided by the user

1. The target is Fedora 45 KDE only. Zorin-shaped state is discarded.
2. The repo and the VM mirror each other. VM changes go to `pc-setup`, committed and pushed.
3. Approach B, with the patches in `packages/`.
4. Ghostty keeps the chart's settings. The band goes away with KWin 6.8.5.
5. Tests for performance and reliability. Minimal comments.
6. Thermal guard limits are 97 °C to pause and 87 °C to resume.

## Calls made by the author (open to correction)

1. **Herdr and Claude Code follow their shipped repos** where they differ from the chart. This is the rule in the Ichor design-system doc: "the shipped repo file wins for its own surface". `herdr-ichor` and `claude-code-ichor` are installed at pinned commits. Neither contains anything specific to Zorin or GNOME. `claude-code-ichor/install.sh` honours `CLAUDE_CONFIG_DIR`.
2. **Window corners:**
   - Rounded Corners draws a circular 10 px arc: `Size=10`, `InactiveCornerRadius=10`, `UseSquircleShape=false`.
   - Klassy draws the 1 px outline. Rounded Corners' outlines are set to 0 so they are not drawn twice.
3. **Version lock:**
   - **Exact pins and versionlock** apply only to the KWin-coupled set: `kwin`, `kdecoration`, Better Blur DX, Rounded Corners, and the patched Klassy, Darkly and gnuplot built from `packages/`.
   - **Version-sensitive tools get a minimum version** rather than an exact pin: htop ≥ 3.5, cava 0.10.x, fastfetch ≥ 2.68, Ghostty 1.4.x, Neovim ≥ 0.11.
   - **Plain Fedora packages are unpinned**, because `fedora-updates` keeps only the newest build: zsh, btop, Papirus, Geist, SDDM.
   - **`lock/` records the KWin versions that passed the tests.** `install` proceeds only when the installed KWin is one of them. Otherwise it stops and says to run `upgrade` on the test bench. It never downgrades and keeps no cache of Fedora RPMs, so the kickstart needs no change.
   - **`upgrade` runs on the test bench**, wherever `pc-setup`'s VM runs:
     1. update the VM to current Fedora
     2. rebuild `packages/`
     3. check the COPR add-ons exist for the new KWin
     4. run all tests
     5. commit the new lock

     The real machine then runs `git pull && ./install`. Ansible clones `main`.
4. **Downloads are pinned by version and sha256:**
   - Monaspace Neon static v1.400
   - MonaspiceNe Nerd Font v3.5.1
   - Bibata Modern Classic v2.0.7
   - Starship v1.28.0, from the upstream musl tarball rather than the Terra repo, so no third-party repo can shadow Fedora packages
   - Herdr app 0.1.21 and its core
   - Spicetify v2.46.7
5. **Papirus comes from Fedora** (20250501). The Ichor icon theme inherits Papirus-Dark and has a real `Directories` entry; both KDE and GTK reject an icon theme without one.
6. **Login is SDDM with an Ichor theme** (`QtVersion=6`). Plasma Login Manager is disabled. Its greeter is compiled in and cannot be themed.
7. **Lock screen.** In Plasma 6.8 the lock screen is no longer part of the Global Theme. It is loaded from the Plasma *shell* package (`contents/lockscreen/LockScreen.qml`). Ichor ships its lock-screen QML through a mechanism that does not edit RPM-owned files. The builder chooses the mechanism by testing on the VM (see Left to the builder).
8. **Wallpapers.** The 19 wallpapers (about 38 MB) are committed to the repo, because the chart artifact is private. The per-monitor slices of the panorama are generated at apply time from the live `kscreen-doctor` layout.
9. **One machine-readable spec.** Every value in the chart's CSS and JS goes into `spec/`, extracted rather than copied from the visible text:
   - colour tokens, ANSI 16, sizes, radii, shadows, blur and tint percentages
   - per-app colour tables (Ghostty, Spicetify `color.ini`, btop, cava, htop, Neovim, Herdr)
   - mockup geometry

   Generators build the configs from the spec, and the tests check against it.
10. **Icons are exported, not redrawn.** The 60 symbolic glyphs, 15 app tiles and the mark come straight from the path data embedded in the chart (`const I`, `SET`, `AP` in `desktop.html`). The export script is committed with its output.
11. **gnuplot is rebuilt with `--with-bitmap-terminals`** in `packages/`, so the block/braille terminal the chart mentions exists. Fedora's build leaves it out.
12. **One entry point for everything.** It handles repos, packages and system files itself (with sudo), so the repo works on its own. `pc-setup`'s Ansible only clones it and runs it.
13. **Test VM logs in automatically.** The `pc-setup` test VM gets autologin for user `fedora`, because tests need a session after each reboot. The first login on the VM failed when the guard paused it during the greeter handover. This is VM-only; the dotfiles never set autologin.
14. **The chart's "kit" files are rebuilt from the chart's code.** These are `kit/ghostty`, `kit/fastfetch`, `kit/htop`, `kit/btop`, `kit/graphs`, `kit/nvim` and `GHOSTTY-CHROME.md`, made in the claude.ai project where the chart was built. They exist nowhere locally except the Ghostty part.
    - The chart's five pages are committed under `chart/` (sha256-checked against artifact version `1797364135-75b9`) as the input for `spec/` and for the reference renders.
    - `~/.config/ghostty/backups/ichor-proposed` on the Zorin machine holds the Ghostty kit as written. It is used only to cross-check values the chart already states, never copied as-is.
    - If the original kit files turn up, they go under `chart/kit/` as a second cross-check.
15. **Neovim gets a full, pinned config**, because the mockup shows lualine, bufferline, neo-tree, Telescope, gitsigns, indent guides and an LSP hover:
    - lazy.nvim with a committed lockfile, plus the `ichor` colour scheme.
    - Language servers are enabled when present but installed by `pc-setup`'s dev tools, not here.
    - The repo owns `~/.zshrc`, kept minimal: Starship, `ichor.zsh`, and `~/.zshrc.local` for personal additions.
16. **Custom Plasma widgets live in `plasmoids/`** in this repo, as QML packages with nothing to compile. The ones the chart needs and stock Plasma can't draw:
    - the pager: a red pill for the current desktop, dots for occupied desktops
    - the clock: the date in a dimmer grey
    - the vitals icon and its hover card
    - the launcher: stock Kickoff, configured, if it can match the mockup; otherwise an Ichor launcher forked from Kickoff's QML

    They are covered by the upgrade tests.
17. **Installing works with nobody logged in.** `install` runs as the desktop user and uses sudo for system steps.
    - **System part:** repos, packages, builds, downloads and files. It needs no session, so it can run straight after the kickstart.
    - **Session part:** panel script, effect loading, wallpaper slices from `kscreen-doctor`, plasmashell reload, Spicetify. It runs right away if a Plasma session exists, and otherwise at the next login through a user unit that runs at every login and does nothing when everything is already applied.
    - "A second run changes nothing" covers both parts.
18. **Surfaces behind a login are tested without real credentials.** No secrets go into the VM.
    - **Spotify:** check that `spicetify apply` succeeded and the theme loads, and screenshot the logged-out UI.
    - **Claude Code:** run `claude-code-ichor`'s own fixtures and time the status line. The Claude Code CLI itself is a dev tool for `pc-setup`.
    - **Herdr:** check that the layout and theme load.
    - The full visual pass on these three happens on the real machine, using a checklist in `tests/`.
    - The automated look gate is the pixel samples and geometry at spots where the content is fixed. Side-by-side images are for people to review, not a gate.
19. **Every Claude Code folder gets themed.** That means `$CLAUDE_CONFIG_DIR` when set, `~/.claude`, and every `~/.claude*` folder that already holds Claude Code settings. Re-running `install` after adding an account themes it too.
20. **The SDDM look is tested with a real reboot**, since SDDM has no autologin:
    1. Screenshot the greeter through QMP (the default renderer, without `GL=1`).
    2. Type the password through QMP, waiting for the greeter first, with one retry.
    3. Confirm the session started.

    `sddm-greeter-qt6 --test-mode` covers the details from inside a session. The VM's Plasma Login Manager autologin only serves the first login before `install`.
21. **Icon states the chart doesn't draw are derived, not borrowed from Papirus.** These are battery levels and charging, volume levels, mic muted, network offline and Bluetooth off.
    - They follow the chart's own rules: a 24 px grid, a 1.5 px stroke, the state colours, nothing filled except status dots.
    - Papirus' symbolic icons are filled, which would break the "one line" rule.
    - They are listed in `docs/` as extensions beyond the chart, with screenshots for review.
22. **The chart and wallpapers become public when pushed**, because the dotfiles repo is public on GitHub. Nothing is pushed without the user's go-ahead.

## How it works

### Repo layout (proposal; the builder may rename)

```
install              entry point: preflight, repos, packages, builds, downloads, generate, apply, reload
upgrade              moves the version lock forward after tests pass
chart/               pinned copy of the chart's pages, the source of spec/
spec/                every value from the chart, machine-readable
plasmoids/           Ichor pager, clock, vitals (and launcher if Kickoff can't match)
lock/                exact RPM versions, COPR names, downloads (url, version, sha256), pinned repo commits
packages/            klassy, darkly, gnuplot: pinned source, Ichor patch, RPM spec; built RPMs cached
generate/            spec → configs, icons, wallpaper slices
home/                files placed under $HOME (generated ones are not committed)
system/              files placed under /etc and /usr/share for things RPMs don't own (SDDM theme…)
wallpapers/          the 19 originals
tests/               reliability, performance, look
docs/
```

### Install flow

1. **Preflight.** Check for Fedora 45 and that the installed `kwin` is one of the tested versions in `lock/`. On a mismatch, stop with a clear message and change nothing.
2. **Repos:**
   - Enable the pinned COPRs: `infinality/kwin-effects-better-blur-dx`, `matinlotfali/KDE-Rounded-Corners`, `scottames/ghostty`.
   - Add Flathub. Klassy and Darkly are not taken from COPR; they are built from `packages/`.
3. **Packages:**
   - Install the KWin-coupled set at its exact versions from `lock/`.
   - Install the tools from the Fedora repos at their minimum or current versions (call 3): zsh, fastfetch, htop, btop, cava, neovim, Papirus, Geist, SDDM.
   - Build the `packages/` RPMs, or reuse cached ones whose inputs are unchanged.
   - Versionlock.
4. **Downloads.** Fetch by version and verify the sha256 into a cache. Install fonts, cursor, Starship, Herdr and Spicetify.
5. **Generate.** Configs from `spec/`, the icon theme, wallpaper slices for the current monitor layout.
Steps 1–5 (except the wallpaper slices) and the file-placing part of step 6 are the system part. The wallpaper slices, the session-bound steps of 6, and step 7 are the session part (call 17).

6. **Apply:**
   - files and `kwriteconfig6` keys
   - panel layout through Plasma scripting (`evaluateScript`)
   - Global Theme (colours, Plasma style, splash), Darkly, Klassy, effects
   - SDDM switch and theme, lock screen
   - Ghostty, zsh as login shell, Starship, tools
   - Herdr (`herdr-ichor`), Claude Code (`claude-code-ichor`), Spotify (Flathub, masked at the tested version) and Spicetify
7. **Reload:**
   - Reconfigure KWin and load newly installed effects with `loadEffect`, since `reconfigure` alone leaves them unloaded.
   - Restart plasmashell.
   - Report anything that needs a re-login.

### Version guard at runtime

A user-level check at login compares the running KWin with the lock and confirms the Ichor effects and decoration are loaded. If anything is off, it sends one notification saying what and how to fix it (`upgrade`). This replaces the silent failure where Better Blur DX unloads after a KWin update.

### Tests

All tests run against the `pc-setup` VM, starting from `reset`, with 2 CPUs and the thermal guard. Built RPMs and downloads are cached on the host and copied in, so a reset does not mean recompiling.

**Reliability**
- A fresh apply completes, and a second apply makes no file changes and no dnf transactions.
- Reboot, then check:
  - SDDM shows the Ichor theme and the session starts.
  - `better_blur_dx`, `kwin4_effect_shapecorners`, Sliding Popups and Overview are loaded.
  - The decoration is Klassy and the widget style is Darkly.
  - No core dumps (kwin_wayland, plasmashell, sddm-greeter, kscreenlocker_greet).
  - No QML errors from Ichor files in the journal.
- The lock screen locks and unlocks with the Ichor QML.
- The version guard: with a faked lock mismatch, `install` refuses and leaves the system untouched, and the login check notifies.
- `upgrade` dry run on a newer KWin from `updates-testing`, when one exists.

**Performance.** Compared with stock Breeze in the same VM run, so host throttling cancels out:
- KWin frame times with the glass bar, popups, menus, Overview and Alt+Tab open.
- plasmashell idle CPU and memory.
- Login-to-desktop time.

Fixed budgets measured inside the guest:
- zsh plus Starship first prompt
- fastfetch on a new tab
- the Claude Code status line, which the chart says takes 15–20 ms

The builder sets each threshold from a recorded baseline and writes it into the test.

**Look**
- In-guest screenshots of each surface the chart shows, next to the chart's mockup rendered at the same size.
- Automatic pixel samples of token colours at known positions, and geometry checks (bar 30 px, title bar 34 px, menu rows 28 px, radii) read from `spec/`.

### `pc-setup` VM changes (committed and pushed there)

- `CPUS=2` by default.
- A thermal guard built into `run` that pauses and resumes the VM through QMP, with limits 97/87 that can be overridden from the environment.
- Three virtual monitors laid out like the chart's multi-monitor section. Check that QEMU 6.2 multi-head works with the GTK display.
- An in-guest screenshot command that works with `GL=1`, through KWin's screenshot interface or Spectacle over SSH.
- Autologin for the test user.
- A command to copy a working tree into the guest and run `install` (rsync over the existing SSH key).
- Fedora's firmware paths (`/usr/share/edk2/ovmf/`) next to the Ubuntu and Arch ones, so the test bench can later move to a Fedora host. Harmless, and it widens where the bench runs.

## Known differences

Platform limits:
1. **Ghostty blur band** until KWin 6.8.5: 24 px unfrosted along the top and left of the terminal, about 2/255 at 94% opacity (measured).
2. **Already acknowledged by the chart:**
   - Move to Trash is a plain menu row.
   - Overview dims the wallpaper and doesn't blur it.
   - htop's selection is scheme 7's cyan, not clot.
   - Tray popups keep Plasma's own internal layout.
   - Spotify keeps its own layout, sizes and icons.
3. **The lock-screen file** is not inside the Global Theme, because Plasma 6.8 moved it. The look is unaffected.

Any new difference found while building goes here, with evidence, before the work counts as done.

## Risks

- **COPR drift.** Rounded Corners builds from master snapshots, and Better Blur DX dropped its KWin pin on 2026-12-09.
  - Exact versions are locked.
  - If a locked build disappears from its COPR, `install` stops with a clear message.
  - Whether to keep a local copy of those RPMs is left to the builder.
- **Rounded Corners requires `kwin = 6.8.4`**, so dnf holds KWin back until that COPR rebuilds. This is intended; `upgrade` handles it.
- **Spicetify** breaks when Flathub updates Spotify, so Spotify is masked at the tested version (1.2.95). Spicetify also needs Spotify to have run once, to write its prefs, before `backup apply`.
- **Ghostty's `global:` shortcut on KDE** is reported to stop working after a reboot. Test F12 after a reboot. If it fails, bind F12 to `ghostty +toggle-quick-terminal` as a Plasma custom shortcut.
- **Herdr** runs slowly on llvmpipe in the VM (software Vulkan). Use `GL=1` when its look is being checked.
- **Darkly and Klassy patches** must be re-checked on each Plasma update. The tests catch this.

## Left to the builder

- The spec format, and the language for the generators and tests. Prefer tools already in the Fedora KDE install or the locked package list.
- How to measure KWin frame times repeatably, and the performance thresholds (from a recorded baseline).
- The lock-screen mechanism, chosen by test. Candidates:
  - a complete user-local copy of the `org.kde.plasma.desktop` shell package, regenerated from the installed one on every run so it tracks updates
  - a custom `ShellPackage`

  Not acceptable: a partial copy, which plasmashell would also load, or editing `/usr/share/plasma/shells`.
- Klassy's title-bar margins to reach exactly 34 px. There is no direct setting; measure on the VM.
- The Klassy shadow patch: make the `s_shadowParams` values express the chart's `0 28 70 −14 #000 85%` (active) and `0 14 36 −14 #000 70%` (inactive).
- The Darkly patch: per-widget radii for the chart's ladder (4 checkboxes, chips and scrollbar thumbs; 6 buttons, inputs and menu rows; 10 menus). Also menu rows of 28 px, using `MenuItemHeight` padding or a patch.
- Which KWin, Plasma and Qt packages go under the versionlock, as long as KWin and every add-on built against it move together.
