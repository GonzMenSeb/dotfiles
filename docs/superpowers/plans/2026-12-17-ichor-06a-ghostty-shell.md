# Ichor 06a: Ghostty, shell and fastfetch Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** After `install`, Ghostty 1.4.0 opens with the chart's header, tab bar, colours, cells, splits, tab overview and F12 quick terminal. zsh with Starship draws the chart's prompt, and a new tab prints the chart's fastfetch panel in the layout the chart picks. Terminal output is checked cell by cell in a pty against rows computed from the chart's own code, and the Ghostty window is checked by pixels against the chart's CSS.

**Architecture:**
- **Ghostty** is the COPR build `ghostty-1.4.0-2.fc45`, pinned as a file in `lock/downloads.tsv` and served through the Ichor local repo, like Better Blur DX. `gtk4-layer-shell` comes from Fedora 45 itself (Ruling R2).
- **`generate/ghostty.py`** writes three Ichor-owned files: `ichor/config.ghostty`, `ichor/ichor.css` and `themes/Ichor`.
  - The user's own `~/.config/ghostty/config.ghostty` gets exactly one line, an optional `config-file` include.
  - The CSS embeds the chart's own glyph SVGs as `data:` URIs, because Ghostty loads custom CSS from bytes, with no base path.
- **F12** is an Ichor desktop entry with `X-KDE-Shortcuts=F12` that runs `ghostty +toggle-quick-terminal`. kglobalaccel registers it by itself. The `global:` portal keybind is not used.
- **The shell:**
  - **Files:** `generate/shell.py` writes `ichor.zsh` (tool colours, the title hook, the fastfetch picker, Starship init) and `starship.toml`. `generate/fastfetch.py` writes the three fastfetch layouts, the braille marks and the mark PNGs, rendered by a pure-Python rasterizer over `generate/png.py`.
  - **Placement:** everything goes into the Ichor-owned `~/.config/ichor/shell/`. `~/.zshrc` belongs to Ichor (spec call 15) and only sources it.
  - **Packages:** zsh and fastfetch come from Fedora. Starship is the pinned upstream musl tarball, installed at `/usr/local/bin/starship`.
- **The chart's terminal rows are data.** `generate/shellchart.py` runs the chart's own prompt and panel code in node, with the cell constructors swapped for a cell model. It commits `spec/shell/chart-data.json`, and the pty checks compare against that file.
- **Verification:**
  - Host unit tests use fakes.
  - VM checks run through `tests/run --vm`:
    - a pty harness (`tests/vm/ptyscreen.py`, Fedora's `python3-pyte`) reads the prompt and fastfetch cells, with colours resolved through the Ichor palette
    - pixel checks of real Ghostty windows use `vm.windows_where`, `vm.shot`, `vm.key` and `vm.pointer`

**Tech Stack:** bash steps, Python 3 stdlib generators and tests, node (generator only, never at install), zsh 5.9, Starship 1.28.0, fastfetch ≥ 2.68 (Fedora 2.68.1), Ghostty 1.4.0 GTK (libadwaita 1.10, GTK 4.24.2), KDE kglobalaccel, `python3-pyte` and PyQt6 in the guest for tests only.

**Spec:** `docs/superpowers/specs/2026-12-15-ichor-rice-design.md`: calls 3, 4, 9, 14, 15, 17; Install flow steps 3, 4 and 6; Risks ("Ghostty's `global:` shortcut"); Known differences 1 (blur band); Tests (zsh plus Starship first prompt, fastfetch on a new tab).

**Research:** `.superpowers/research/06-ghostty.md` (cited "G §n") and `.superpowers/research/06-shell-fetch.md` (cited "S §n"). Chart: `chart/terminal.html`:
- `#ghostty` 311-317, `#gh-splits` 319-329, `#gh-chrome` 332-339
- chrome CSS 142-182 and 270-301, mock script 348-537
- `#ffterm` 611-624, `#fffetch` 626-642, script 643-935

Values: `spec/surfaces/ghostty.json`, `gh-splits.json`, `gh-chrome.json`, `ffterm.json`, `fffetch.json`, `spec/tokens.json`.

**Depends on:**
- **Plan 03** (`fetch_pinned`, `publish_local_repo`, `install_local_rpms`, `steps/system/20-packages.sh`).
- **Plan 03b** (`10-fonts.sh` installs MonaspiceNe Nerd Font; `lib/kconfig.sh` `apply_settings`).
- **Plan 04a:**
  - Task 1: `generate/png.py` `encode`/`decode`, `generate/shadow.py` `parse`/`alpha`.
  - Task 5: `place_file` and `content_hash DIR` in `lib/common.sh`.
  - Task 6: `Picture`, `channels`, `luminance`, `close_to` in `tests/vm/pixels.py` (04d Task 1 may have moved them to `tests/vm/pictures.py`; import from whichever exists); `tests/vm/probe.py` with its `BACKDROP` grey; `vm.windows_where`.
- **Plan 04d Task 1** (`vm.key`, `vm.pointer`, `vm.cursor`).

If `grep -n 'place_file\|content_hash' lib/common.sh` or `grep -n 'def windows_where\|def key\|def pointer' tests/vm/vm.py` finds nothing, run those tasks first; do not re-create them here.

## Global Constraints

- **Values come from `spec/` and the chart through generators.** No hex colour, size or glyph is typed in shell, CSS, TOML, JSON or tests. Generators hold only mappings (which spec key feeds which output, which Nerd glyph stands for which chart icon). Tests read `load_surface(...)`, `spec/tokens.json` or `spec/shell/chart-data.json`.
- **Version floors (spec call 3):** Ghostty 1.4.x, fastfetch ≥ 2.68. zsh is unpinned. Starship is v1.28.0 from the upstream musl tarball (spec call 4).
- **Downloads** are `url + sha256` rows in `lock/downloads.tsv`, fetched by `fetch_pinned`, cached, never `curl | sh`.
- **User-owned files are never overwritten whole:**
  - `~/.config/ghostty/config.ghostty` (or the legacy `config`) gets one include line.
  - `~/.config/starship.toml`, `~/.config/fastfetch/config.jsonc` and `~/.gitconfig` are never written.
  - `~/.zshrc` is Ichor's by spec call 15. A foreign one is moved aside and still sourced (R20).
- **Ichor-owned paths:**
  - `~/.config/ghostty/ichor/`, `~/.config/ghostty/themes/Ichor`
  - `~/.config/ichor/shell/`
  - `~/.local/share/applications/ichor-quick-terminal.desktop`
  - `/usr/local/bin/starship`
  - `${XDG_STATE_HOME:-~/.local/state}/ichor/ghostty.{wanted,applied}`
- **Idempotence:** a second `./install` prints `changed=0` for both parts. It runs no dnf transaction, no `usermod` and no `kbuildsycoca6`, and rewrites no file.
- **Bash:** `set -e` is ignored under `&&` and `||`. Steps and helpers run as plain statements and report through `ok` and `changed`.
- **No RPM-owned file is edited.** Nothing under `/usr` is written except `/usr/local/bin/starship`.
- **The VM is shared.** Every VM check runs through `tests/run --vm`, one VM user at a time. Everything the VM needs comes from this repo or `pc-setup`.
- **Tolerances:**
  - Opaque fills: within 2 per channel. Alpha blends: within 3.
  - Geometry: within 1 px. Cell grid: exact.
  - Pty cells: exact characters and exact resolved colours.
  - Shadows: within 0.03 of `generate.shadow.alpha`.
- Code comments only where essential.

## Rulings

Binding decisions from the brief, as they apply here:
- **D15:** where the chart's code and its caption or label disagree, the code wins. It is applied to the window-title rule (R6) and the dirty mark (R17), and recorded in `spec/conflicts.json` in Task 1.
- **D12:** Herdr is pinned at herdr-ichor `b00501b`. It touches this plan only through fastfetch's layout picker. Herdr sets `TERM_PROGRAM=herdr`, so a Herdr pane gets the text layout (R23).
- **D9, D10, D11, D13, D14** do not touch this plan.

Made by this plan, each with its cost if wrong:

1. **R1. Ghostty is a pinned COPR file in the local repo.**
   - `ghostty-rpm` is `1.4.0-2.fc45`, from COPR build 11285703. Its sha256 `f1a9667939c7aa0ed15bb109e7ad227be0ec4c6367312396e6c17ed3946810ef` was checked against the downloaded file and the repo's `primary.xml` on 2026-12-16.
   - It joins the RPM list in `20-packages.sh`, which owns `publish_local_repo` and would delete any RPM it was not given.
   - It is **not** passed to `apply_versionlock`: spec call 3 gives Ghostty a minimum version, not a lock.
   - Cost: COPR `auto_prune` may remove the build. A fresh install without the cache then stops with `fetch_pinned`'s "pruned upstream: run ./upgrade" message.
2. **R2. `gtk4-layer-shell` comes from Fedora 45, not COPR.** The brief assumed Fedora lacks it, but Fedora 45's release repo has `gtk4-layer-shell-1.3.0-3.fc45` (`rel-primary.xml`, 2026-12-16). COPR has only `1.3.0-1`. Pinning the older COPR file would make each `./install` downgrade what `dnf upgrade` installs.
   - The step takes it with `ensure_rpms gtk4-layer-shell`, which also meets Ghostty's `Requires: libgtk4-layer-shell.so.0`.
   - Cost: none visible. The quick terminal needs only the soname.
3. **R3. Ghostty config by include.**
   - The user's `config.ghostty` gets `config-file = ?ichor/config.ghostty`. If only the legacy `~/.config/ghostty/config` exists, the line goes there instead. A missing file is created holding just that line.
   - `ichor/config.ghostty` ends with `config-file = ?../local.ghostty`.
   - Ghostty loads includes after the including file (`Config.zig:2590-2604`), so for single-value keys Ichor's value wins over the user's own `config.ghostty`, and `local.ghostty` wins over Ichor.
   - Two kinds of key need more than load order:
     - **`font-family` appends a fallback** instead of replacing, so a user's own `font-family` would stay primary. Ichor emits `font-family = ""` first, the documented reset (`Config.zig:164-171`), then its value. fastfetch's Ghostty parser honours the same reset (`terminalfont.c`, `parseGhosttyConfig`), so its `ghostty` row shows the Ichor font.
     - **A theme is the lowest layer** (`Config.zig:587`), so a user's `background =` or `palette =` would beat `themes/Ichor`. `ichor/config.ghostty` therefore repeats the theme's colour lines right after `theme = Ichor`, generated from the same function. `themes/Ichor` stays because the chart names it.
   - Cost: a user who set `font-size` or colours in their own file must move them to `local.ghostty`. The step prints that path when it first adds the line.
4. **R4. Ghostty keys: the chart's 14 rows (`terminal.html:524-537`) plus exactly two lines the platform needs.**
   - `window-theme = ghostty`: without it `window-titlebar-background` does nothing (`Config.zig:2343`).
   - `keybind = ctrl+shift+a=toggle_tab_overview`: there is no default binding. The value comes from `gh-splits.shortcut.tab-overview`.
   - `bold-is-bright = true` is written in its canonical 1.4 form, `bold-color = bright`, with the same effect (`Config.zig:88, 5095-5111`).
   - Nothing else: no `font-feature` and no `font-thicken`, which is macOS-only. The other shortcuts are Ghostty defaults (G §3.7), and a VM check proves it.
5. **R5. `shell-integration-features = no-cursor,sudo,no-title,ssh-terminfo`.**
   - The chart's row has `title`, but Ghostty's zsh integration keeps `_ghostty_precmd` last in `precmd_functions` (`ghostty-integration:127,192`). Its `%(4~|…/%3~|%~)` title would overwrite the chart's titles every prompt.
   - The title comes from Ichor's hook (R6), which is what the row's own words, "tab titles from the shell", describe.
   - Recorded as the conflict "terminal title source".
   - Cost: none beyond the conflict entry.
6. **R6. Title format.**
   - At a prompt: the basename of `$PWD`, or `~` at home. Examples: `edge`, `~`, `dotfiles` (`terminal.html:754, 816, 846`).
   - While a command runs: `<dir> : <first line of the command>`. Examples: `infra : terraform plan` (`:399`), `~ : htop` (`:1260`).
   - Ghostty draws one computed title for both the header and the tab (`window.blp:44` binds the header to the tab's title; `tab.zig:476-531`). The chart's code appends ` — Ghostty` to the header only (`:754`).
   - Ichor emits no suffix, so the tabs match the chart and the header lacks ` — Ghostty`.
   - Recorded as a Known difference.
   - Cost if wrong: one constant, `TITLE_SUFFIX`, in `generate/shell.py`.
7. **R7. F12 is a KDE service shortcut, not `keybind = global:f12`.**
   - The design spec names the portal route's reboot risk, and the portal can ask the user to confirm the binding, which no test can answer.
   - `ichor-quick-terminal.desktop` (`NoDisplay=true`, `Exec=ghostty +toggle-quick-terminal`, `X-KDE-Shortcuts=F12`) is picked up by `GlobalShortcutsRegistry::detectAppsWithShortcuts` (kglobalacceld v6.8.4 `globalshortcutsregistry.cpp:789-816`) after `kbuildsycoca6`.
   - D-Bus activation starts Ghostty when it is not running (`toggle_quick_terminal.zig` doc; `dist/linux/dbus.service.in`).
   - Both mechanisms together would toggle twice, so only this one is used.
   - `kwinrc [Plugins] slidingpopupsEnabled=true` is written explicitly, so the slide never depends on a stock default.
   - Cost: none visible.
8. **R8. Quick terminal differences (Known differences).**
   - Ghostty sizes `42%` of the full output height (`winproto/wayland.zig:426-445`), anchors it at y = 0 with no margin option, and KWin places layer-shell surfaces itself (`layershellv1integration.cpp:66-205`). It is not 30 px down under the bar.
   - No CSS class singles it out, so it gets the four 10 px window corners, not `0 0 12 12`, and no separate 8% hairline.
   - The caption versus `QH=Math.round((H-30)*.42)` disagreement is recorded as the conflict "quick terminal height". Ghostty can follow only the caption.
9. **R9. The window frame is the chart's CSS, verbatim.**
   - `window.csd` gets `ghostty.chrome.win.shadow` (focused) and `.unfocused.shadow` (`:backdrop`), with `outline: none`, and `:root { --window-radius: 10px }`.
   - GTK's box-shadow parser takes `inset` in any position (`gtkcssshadowvalue.c:388-480`).
   - The chart's inset hairline is hidden under the opaque header in the chart too, because children paint over an inset shadow in both engines.
   - Cost: the CSD margin grows to the shadow's extents, and bug 529559 shifts the blur region by that margin until KWin 6.8.5. Task 6 measures the band and records it beside spec Known difference 1.
10. **R10. Header and tab glyphs are the chart's own SVGs as `data:` URIs.**
    - Sources: the `url("data:image/svg+xml,...")` values in the `[data-page=term] .tb::before`, `.tb .wb::before` and `.tabs>div.on::before` rules (`terminal.html:156, 157, 176`), and the `WB` ring glyphs (`:355`), recoloured per state from the spec.
    - They are set as a `background-image` on the button, positioned and sized as the chart's own `background` shorthand places them, and the stock `image` child gets `opacity: 0`. This is the chart's construction, and the one the research found working.
    - `-gtk-icon-source` is not used: in GTK 4.24.2 only built-in icons read it (`gtkrendericon.c:54`, called from `gtkbuiltinicon.c`, `gtkpanedhandle.c` and `gtktexthandle.c`). A `GtkImage` with an icon name ignores it.
    - GTK decodes `data:` URLs through `gdk_texture_new_from_bytes` (`gtkcssimageurl.c:186-212`). Relative `url()` cannot work, because Ghostty loads the CSS with `loadFromBytes` (`application.zig:1108-1164`).
    - Cost if GTK's SVG loader is absent: the icons are blank. Task 6 checks for them. The fix is `ensure_rpms` on the package that owns `libpixbufloader-svg.so` (`rpm -qf` on the VM).
11. **R11. The active-tab line** is a `linear-gradient` with hard stops at 10 px and `calc(100% - 10px)`, 2 px high, at the top. GTK 4.24 has `calc()` (`gtkcsscalcvalue.c`). The `0 0 2px 2px` rounding of a 2 px line is not reproduced. Task 6 measures colour, height and inset, and the ends' antialiasing is a Known difference.
12. **R12. The split menu has only Ghostty's four rows.** `split_menu` is compiled into the binary (`ui/1.4/window.blp`), so the `New Tab` row, the separator and the 14 px row icons are a Known difference. The glass (90% crypt, radius 10, 28 px rows, rose hover, mute accelerators turning fog on hover) is CSS. `backdrop-filter: blur()` on `popover > contents` is tried, and the VM decides whether it shows blur.
13. **R13. Tab overview: libadwaita's live thumbnails, restyled.** Known differences:
    - The search field shows only after its toggle (`GtkSearchBar`), with the clamp at 400, not 340.
    - The column count follows the width (`AdwTabGrid`).
    - Cards, ring, titles, background and the New Tab pill are exact CSS.
14. **R14. The zoom mark is Ghostty's `🔍 ` title prefix** (`tab.zig:525-528`), a colour emoji, not the 12 px fog line icon. This is a Known difference. `bell-features` keeps Ghostty's default: the chart never draws a bell.
15. **R15. One terminal padding.** The settings row (`window-padding-x, -y = 11, 9`, `:529`) wins over the mocks' per-surface paddings: `.term` `12px 16px` (`:161`), panes `10px 14px` (`:279`), quick terminal `14px 18px` (`:485`). Recorded as the conflict "terminal padding". Ghostty has one padding for all surfaces.
16. **R16. Starship config by environment.** `ichor.zsh` sets `STARSHIP_CONFIG=~/.config/ichor/shell/starship.toml` only when `STARSHIP_CONFIG` is unset. Starship reads it on every prompt, so a later override in `~/.zshrc.local` still works.
17. **R17. The dirty mark is the spec's glyph** `ghostty.prompt.dirty.glyph` (`•`, `:348`, also in the chart's in-font list `ffterm.glyph.ascii-allowed`).
    - Two places disagree: the anatomy mock draws a 2.6 px vector dot (`:700`), and the research suggested `●`. This is recorded as the conflict "prompt dirty mark". The text glyph is the only character the chart names.
    - One mark for any dirty state uses the research's `( … )` group with `U+200B` placeholders (S §4.3). That keeps one Starship process per prompt.
    - Cost: a mouse copy of the prompt carries zero-width characters. The exact alternative is a `[custom.dirty]` module, at one more git process per prompt.
18. **R18. Prompt choices the chart leaves open:**
    - The Kubernetes chip shows when the current directory has a `.yaml` or `.yml` file.
    - "Production" is the context regex `(.*[-_.])?prod(uction)?([-_.].*)?`, so `prod-co` matches and `product-x` does not.
    - `behind` and `diverged` are shown in mute as extensions (`⇣N`, `⇕⇡N⇣M`).
    - Nerd glyphs per S §6: branch U+F418; the chart's `helm` stand-in is U+F10FE (`md-kubernetes`, Starship's preset); `tf` is U+E69A.
    - `read_only` is empty.
    - Cost: a manifest folder without `.yaml` files shows no chip.
19. **R19. Prompt shape:** one line, `add_newline = false`, `ZLE_RPROMPT_INDENT=0` (the right prompt ends on the last column, `ROW()` at `:703`), no transient prompt, emacs keymap.
20. **R20. `~/.zshrc`.**
    - The generated `.zshrc` sources `ichor.zsh`, then `~/.zshrc.pre-ichor` and `~/.zshrc.local` when they are readable.
    - A foreign `~/.zshrc` (any content other than the generated one, Fedora's `/etc/skel/.zshrc` included) is moved to `~/.zshrc.pre-ichor`, so it keeps running.
    - If `~/.zshrc.pre-ichor` already exists, the foreign file goes to `~/.zshrc.pre-ichor.<n>`, the first free `n`. That file is not sourced, and the step says so.
    - `ichor.zsh` returns early when sourced twice.
    - `ichor.zsh` runs `compinit`, because Fedora's default user `.zshrc` does and Tab completion is the least surprising behaviour.
    - Cost: about 20 ms more to the first prompt, measured in Task 12.
21. **R21. Login shell:** `as_root usermod --shell /usr/bin/zsh "$(id -un)"`, only when `getent passwd` shows a different shell.
22. **R22. Tool colours live in `ichor.zsh`** (chart `:623`: "`ichor.zsh` for tool colours"):
    - **ls:** `LS_COLORS` gets `di=34:ln=36:ex=92:so=95` and the image extensions at `95` appended after Fedora's `colorls.sh`.
    - **grep:** `GREP_COLORS=mt=93`.
    - **rg:** `RIPGREP_CONFIG_PATH`, when unset, points at `ripgreprc` (`--colors=match:fg:11`, `--colors=match:style:nobold`).
    - **git:** colours are appended through `GIT_CONFIG_COUNT`/`GIT_CONFIG_KEY_n`/`GIT_CONFIG_VALUE_n`, after any the user already set: `color.status.changed=yellow`, `color.status.untracked=brightblack`, `color.decorate.HEAD=brightcyan`, `color.decorate.branch=brightgreen`, `color.decorate.remoteBranch=brightred`.
    - The slot numbers come from the chart's ANSI roles and its log mock (`:863-864`, `:912-929`).
    - GNU `ls` cannot give bold directory names their own slot, so "bold directory names = bright blue" is a Known difference.
23. **R23. fastfetch.**
    - Fedora's package, at least 2.68, checked with `fastfetch --version`.
    - The layouts live in `~/.config/ichor/shell/fastfetch/` and are called with `-c`. A plain `fastfetch` keeps the user's own config.
    - **Picker** (S §3.3):
      - It runs only in an interactive shell with a tty whose parent is not a shell.
      - Images only when `TERM_PROGRAM=ghostty` and none of `SSH_CONNECTION SSH_TTY SSH_CLIENT TMUX STY HERDR_PANE_ID` is set.
      - At 100 columns or more: `config.jsonc` (image) or `text.jsonc` (braille). Narrower: `compact.jsonc`, with `--file-raw` on the small braille when images are off.
    - **Rows:** `/data`, podman and tailnet rows vanish when absent. The CPU name is capped at 17 characters and the GPU name at 26, so the right border never moves.
    - **Known difference:** the `terminal` row of the text layout prints what fastfetch detects (tmux, herdr, sshd), not `Ghostty 1.4.0`.
24. **R24. The mark PNGs are rasterized in pure Python at install time** (`generate/fetchmark.py` over `generate/png.py`).
    - Sizes: 480×600 for `MK.full`, 224×280 for `MK.small` (2×, the chart's ratio).
    - Strokes are distance-field antialiased polylines with round joins and caps, each path's width × 2 and its opacity. The core is a filled circle.
    - No package is added and no binary is committed. Unit tests pin colours at the core and on a stroke, and the alpha at a known empty point.
    - Cost: edges differ from a browser's antialiasing by at most one pixel's coverage.
25. **R25. The window buttons come from kde-gtk-config's `gtk-decoration-layout`**, written from the Klassy button order. Ichor does not write `~/.config/gtk-4.0/settings.ini`, which kde-gtk-config owns. Task 6 checks for three rings, and a failure is fixed in the Klassy button order.
26. **R26. The test bench.** Pty checks run in the guest on Fedora's own zsh, Starship and fastfetch. The test module installs `python3-pyte`, test-only, as 03b's tests install PyQt6. Host unit tests use fakes and never need pyte, fastfetch or Ghostty.
27. **R27. Budgets** for "zsh plus Starship first prompt" and "fastfetch on a new tab" are recorded from the first VM measurement and written into the test (spec Tests; 06c R13 convention).

## Review Focus

1. **The user already has `~/.zshrc`** (their own, or Fedora's skel copy), and maybe `~/.zshrc.local`. Nothing is lost: the old file keeps running from `~/.zshrc.pre-ichor`, a second run moves nothing, and a third file is never overwritten. Task 10.
2. **The user already has a Ghostty config** (`config.ghostty`, or only the legacy `config`, with their own `theme`, `font-family`, `background` and `font-size`). One include line is added once, the file is otherwise byte-identical, Ichor's font and colours are what Ghostty uses, and `local.ghostty` overrides Ichor. Tasks 3 and 5.
3. **Ghostty is running when `install` runs.** Open windows reload the new config and CSS over D-Bus without a restart, and a second run sends no reload. Task 5.
4. **fastfetch in places the chart does not draw:** a nested `zsh`, `zsh -c`, a script, a 99-column split, tmux, ssh (with Ghostty's propagated `TERM_PROGRAM`), Herdr. It prints at most once, picks the right layout, and the first prompt shows no `✕`. Task 11.
5. **A machine unlike the chart's:** no `/data`, no podman, no tailscale, one display, a 40-character GPU name. Rows disappear without error output, and the right border stays on column 95 (91 in the text layout). Task 11.

---

## File Structure

- `spec/surfaces/ghostty.json` (2 entries), `spec/surfaces/fffetch.json` (3 entries), `spec/conflicts.json` (4 entries)
- `generate/shellchart.py`: `chart_data() -> dict`, CLI `--write`. `spec/shell/chart-data.json` is the committed output.
- `generate/ghostty.py`: `config() -> str`, `theme() -> str`, `css() -> str`, `glyphs() -> dict[str, str]`, `desktop_entry() -> str`, `settings() -> list[Setting]`, `INCLUDE_LINE`, CLI `--write DIR`
- `generate/shell.py`: `starship_toml() -> str`, `ichor_zsh() -> str`, `zshrc() -> str`, `ripgreprc() -> str`, `git_colours() -> list[tuple[str, str]]`, `TITLE_SUFFIX`, CLI `--write DIR`, `--zshrc`
- `generate/fastfetch.py`: `layouts() -> dict[str, dict]` (`config`, `compact`, `text`), `braille(grid) -> str`, CLI `--write DIR`
- `generate/fetchmark.py`: `render(mark: dict, scale: int) -> tuple[int, int, bytes]`, `png(mark, scale) -> bytes`
- `lib/common.sh`: `ensure_line FILE LINE`
- `lib/shell.sh`: `place_zshrc SOURCE`, `ensure_login_shell SHELL`, `install_starship ARCHIVE`
- `steps/system/20-packages.sh` (modified), `steps/system/61-ghostty.sh`, `steps/session/61-ghostty.sh`, `steps/system/62-shell.sh`
- `lock/downloads.tsv`: `ghostty-rpm` and `starship` rows
- `tests/unit/test_shell_spec.py`, `test_shellchart.py`, `test_ghostty.py`, `test_ghostty_css.py`, `test_ghostty_steps.py`, `test_shell.py`, `test_shell_hooks.py`, `test_fastfetch.py`, `test_fetchmark.py`, `test_shell_steps.py`
- `tests/vm/vm.py` (`type_text`), `tests/vm/ghostty.py` (window helpers), `tests/vm/backdrop.py`, `tests/vm/ptyscreen.py`, `tests/vm/test_ghostty.py`, `tests/vm/test_ghostty_panes.py`, `tests/vm/test_shell.py`, `tests/vm/test_shell_look.py`
- `tests/real-machine/06a-ghostty-shell.md`

---

### Task 1: Spec gaps and four chart conflicts

**Files:**
- Modify: `spec/surfaces/ghostty.json`, `spec/surfaces/fffetch.json`, `spec/conflicts.json`
- Test: `tests/unit/test_shell_spec.py`

**Interfaces:**
- Produces two entries, each with `file`, `line`, `snippet` and `unit`, grounded the way `tests/unit/test_surfaces.py` checks:
  - `ghostty.chrome.buttons.pressed.background.ox` = `"#6e0f17"`, `terminal.html:154`, snippet `.wb i.pr{background:var(--ox)`.
  - `ghostty.chrome.buttons.glyph.maximize` = `'<rect x="6.5" y="6.5" width="11" height="11" rx="2"/>'`, `terminal.html:355`, unit `text`.
- Produces three fastfetch logo-offset entries, grounded by `expression` against the chart's constants (`CW=8`, `RH=20`, `terminal.html:648`):
  - `fffetch.mark.newtab.position.y_px` = 100, expression `5*RH`, `terminal.html:847` (`fetchWin(rows,markSvg(MK.full,240,300),2*CW,5*RH)`)
  - `fffetch.mark.text.position.y_px` = 120, expression `6*RH`, `terminal.html:881` (`fetchWin(rows,brailleSvg(MK.braille),2*CW,6*RH)`)
  - `fffetch.mark.split.position.y_px` = 20, expression `RH`, `terminal.html:875` (`fetchWin(right,markSvg(MK.small,112,140),CW,RH)`)
- Produces four `spec/conflicts.json` entries, each with `topic` and `sides[{file, line, snippet, says}]`, with the ruling in the `says` text of a third side or a `ruling` field, as earlier plans did:
  - **`terminal title source`:**
    - `terminal.html:531`, snippet `'no-cursor, sudo, title, ssh-terminfo'`: Ghostty's title feature names the tabs.
    - `terminal.html:754`, snippet `const tt=(m?m[1]:'')+' — Ghostty'`: the header is the active tab's text plus ` — Ghostty`.
    - Ruling: R5 and R6.
  - **`prompt dirty mark`:**
    - `terminal.html:348`, snippet `C('gh-art','•')`: the mark is the `•` glyph.
    - `terminal.html:700`, snippet `radial-gradient(circle at 50% 52%,${c} 0 2.6px`: the mark is a drawn 2.6 px dot.
    - Ruling: R17.
  - **`terminal padding`:**
    - `terminal.html:529`, snippet `['window-padding-x, -y, -balance','11, 9, true'`.
    - `:279`, snippet `.gh-pane .term{background:transparent;padding:10px 14px}`.
    - `:485`, snippet `14px 18px`. Use the line's exact text; confirm it with `generate.chart.line_of`.
    - Ruling: R15.
  - **`quick terminal height`:**
    - `terminal.html:326`, snippet `42% of the screen height`.
    - `:469`, snippet `QH=Math.round((H-30)*.42)`.
    - Ruling: R8. The code wins in principle, but the platform can follow only the full-height percentage.

- [ ] **Step 1: Write the failing tests** in `tests/unit/test_shell_spec.py`:
  - `test_pressed_ring_is_oxblood`: `load_surface("ghostty")["ghostty.chrome.buttons.pressed.background.ox"] == json.loads(Path("spec/tokens.json").read_text())["palette"]["ox"]`
  - `test_maximize_glyph_is_the_charts_rect`: the value occurs verbatim on `chart/terminal.html` line 355.
  - `test_logo_offsets`: the three `y_px` values above, and each with its `x_px` sibling (16, 16, 8) divides exactly by `fffetch.cell.width`/`fffetch.cell.height`.
  - `test_four_conflicts_are_recorded`: the four topics exist, each with at least two sides, and every side's `snippet` occurs on its `line`.
- [ ] **Step 2: Run** `python3 -m unittest tests.unit.test_shell_spec tests.unit.test_surfaces -v`. Expected: FAIL (`KeyError`, missing topics).
- [ ] **Step 3: Add the entries and conflicts.** Run `python3 -m generate.surfaces` if the surfaces test requires normalised files.
- [ ] **Step 4: Run** `tests/run`. Expected: OK.
- [ ] **Step 5: Commit** "Spec: Ghostty pressed ring and maximize glyph; title, dirty mark, padding and quick-terminal conflicts".

### Task 2: The chart's terminal rows, extracted by running the chart

**Files:**
- Create: `generate/shellchart.py`, `spec/shell/chart-data.json`, `tests/unit/test_shellchart.py`

**Interfaces:**
- **`chart_data() -> dict`** runs the chart's script in node (`node -e`, the script text on stdin). The script is `terminal.html` from `const MK=` (line 645) through the end of `M.text`. Before the mocks run, the cell constructors are redefined to return a cell model instead of HTML: `T SP IC IC2 DOT CHIP BAR BX HL SW CUR ROW`, plus `WIN` and `fetchWin`, which return their inputs. The chart's tokenizer and data are not reimplemented in Python.
- **Cell model:** a row is a list of `[char, fg, bg, bold]`, with `fg`/`bg` as `"#rrggbb"` or `null`.
  - `T(t, c, cls)`: one cell per code point. `bold` when `cls` is `ff-b`.
  - `SP(n)`: `n` spaces with no colours.
  - `IC(k, c)`: one cell `["{icon:k}", c, null, false]`. `IC2(k, c)`: that cell, then a space.
  - `DOT(c)`: `["{dot}", c, null, false]`.
  - `CHIP(parts, bg)`: `["{cap-left}", bg, null]`, then the parts with `bg` set on every cell, then `["{cap-right}", bg, null]`.
  - `BAR(p, w, hot)`: `round(p/100*w)` cells of `"━"` in `fog`, or `art` when `hot`, then `w - fill` cells of `"─"` in `seam`.
  - `BX(ch, c)`: one cell of `ch` in `c`. `HL(n, c)`: `n` cells of `"─"`.
  - `SW(top, bot)`: three cells `["▀", top, bot, false]`.
  - `CUR`: `["{cursor}", "#d42a35", null, false]`, with the colour read from the chart's `C.art`, not typed.
  - `ROW(L, R, cols)`: `L`, then `max(1, cols - |L| - |R|)` spaces, then `R`. With no `R`, just `L`. This is the chart's own padding rule.
- **Keys:**
  - `anatomy`: the three `prompt()` calls of `M.anatomy`, each `{"cols": 79, "left": row, "right": row}`.
  - `session`: every `P(...)` row of `M.session` in order, each `{"cols": 156, "left": row, "right": row, "cmd": "<text>"}`. `left` excludes the typed command.
  - `newtab`: the `panelRows(STATE.calm)` rows (25) and the final prompt.
  - `compact`: the nine `info` rows of `M.split`.
  - `text`: `panelRows(STATE.calm, 'terminal')`.
  - `groups`: for each group, `[[icon, key], ...]` in chart order.
  - `marks`: `MK.full`, `MK.small`, `MK.braille`, `MK.braille_small`, as written.
  - `tabs_and_titles`: for each `WIN(...)` call, `{"tab": <active tab>, "title": <tt>}`.
- **Placeholders:** `{icon:k}` names a chart stand-in. `generate/shell.py` and `generate/fastfetch.py` map it to a Nerd code point through one table, `NERD = {"fedora": "", ...}`, the 17 rows of S §6, with `helm` mapped to `"\U000f10fe"` (R18). The table lives in `generate/shellchart.py`. `{dot}` maps to `ghostty.prompt.dirty.glyph`, `{cap-left}`/`{cap-right}` to `U+E0B6`/`U+E0B4`, and `{cursor}` to the cursor cell.
- **CLI:** `python3 -m generate.shellchart --write` writes `spec/shell/chart-data.json` (sorted keys, two-space indent). Node is a generator dependency only.

- [ ] **Step 1: Write the failing tests** in `tests/unit/test_shellchart.py`. They read the committed fixture, so node is not needed.
  - `test_anatomy_first_prompt_reads_like_the_chart`:
    - the left text (placeholders kept) is `~/w/platform/k8s {icon:branch} main {dot} ⇡1 ❯ `
    - the right text is `14s {cap-left}{icon:helm} staging · proxies{cap-right}`
    - `14s` is mute
    - the chip body cells have `bg` ash
  - `test_production_chip_text_is_ansi_9`: in anatomy row 3, every chip text cell's `fg` equals `ffterm.ansi.9.bright-red.hex`.
  - `test_failure_prompt_has_the_code_in_arterial`: anatomy row 2 contains `✕ 3` in `art`.
  - `test_session_rows_count_and_widths`: 11 prompt rows; `cols == 156`; the first `cmd` is `cd ~/dotfiles`; the last has `✕ 3`.
  - `test_newtab_panel_is_25_rows_and_60_wide`:
    - 25 rows
    - every framed row is exactly `fffetch.panel.width` cells, starting with `│` and ending with `│`
    - the rule rows start with `╭─ system`, `├─ hardware`, `├─ desktop` and `├─ work`
    - the closing rule starts with `╰`
  - `test_palette_row_is_eight_half_blocks`: the last panel row holds 8 runs of three `▀` cells. Swatch `i` has `fg == ansi[i]` and `bg == ansi[i+8]`.
  - `test_groups_follow_the_chart`: `groups["system"] == [["fedora","os"],["tux","kernel"],["clock","uptime"],["box","packages"]]` and `groups["work"][2] == ["vpn","tailnet"]`.
  - `test_titles_follow_the_tab`: every `tabs_and_titles` entry has `title == tab + " — Ghostty"`.
  - `test_every_placeholder_icon_has_a_nerd_glyph`: every `{icon:k}` in the fixture has a `NERD` entry.
  - `test_committed_fixture_matches_the_chart`: `skipUnless(shutil.which("node"))`; `chart_data() == json.loads(fixture)`.
- [ ] **Step 2: Run** `python3 -m unittest tests.unit.test_shellchart -v`. Expected: FAIL (module and fixture missing).
- [ ] **Step 3: Implement `chart_data()`.** Write the fixture with `--write`.
- [ ] **Step 4: Run** `tests/run`. Expected: OK.
- [ ] **Step 5: Commit** "Chart terminal rows extracted by running the chart's own prompt and panel code".

### Task 3: Ghostty config, theme and F12 entry from the spec

**Files:**
- Create: `generate/ghostty.py` (config, theme, desktop entry and settings here; CSS in Task 4), `tests/unit/test_ghostty.py`

**Interfaces:**
- **`config() -> str`:** one `key = value` per line, in this order, every value read from `load_surface("gh-chrome")` or `gh-splits`:
  - `theme` ← `gh-chrome.setting.theme`
  - the lines of `theme()`, repeated (R3)
  - `font-family = ""`, then `font-family` ← `.font-family` (R3)
  - `font-size` ← `.font-size`
  - `adjust-cell-height` ← `.adjust-cell-height`
  - `bold-color = bright` when `.bold-is-bright` (R4)
  - `background-opacity` ← `.background-opacity`
  - `background-blur` ← `.background-blur` as `true`/`false`
  - `window-padding-x`, `-y`, `-balance`
  - `cursor-style`, `cursor-style-blink`
  - `shell-integration-features` ← `.shell-integration-features` with spaces removed and `title` replaced by `no-title` (R5)
  - `window-decoration`, `gtk-toolbar-style`
  - `window-show-tab-bar`, `gtk-wide-tabs`
  - `window-theme = ghostty`
  - `window-titlebar-background` ← `.window-titlebar-background.crypt`
  - `gtk-custom-css` ← `.gtk-custom-css`
  - `unfocused-split-opacity`, `split-divider-color` ← `.split-divider-color.seam`
  - `quick-terminal-position`
  - `quick-terminal-size` ← `f"{value}%"`
  - `keybind = ctrl+shift+a=toggle_tab_overview`, from `gh-splits.shortcut.tab-overview` through `keybind_trigger("Ctrl+Shift+A") == "ctrl+shift+a"`
  - last, `config-file = ?../local.ghostty`
- **`theme() -> str`:**
  - `palette = N=#hex` for N in 0..15 ← `ghostty.ansi.N.*`
  - `background` ← `ghostty.chrome.win.background.void`
  - `foreground` ← `ghostty.chrome.term.color`
  - `cursor-color` ← `ghostty.chrome.cursor.background.art`
  - `cursor-text` ← `ghostty.chrome.cursor.text-color.void`
  - `selection-background` ← `ghostty.chrome.selection.background.clot`
  - `selection-foreground` ← `ghostty.chrome.selection.text-color.ivory`
- **`INCLUDE_LINE = "config-file = ?ichor/config.ghostty"`.**
- **`desktop_entry() -> str`:** `[Desktop Entry]`, `Type=Application`, `Name=Ichor quick terminal`, `Exec=ghostty +toggle-quick-terminal`, `NoDisplay=true`, `X-KDE-Shortcuts=F12`. The key comes from `gh-splits.shortcut.quick-terminal`.
- **`settings() -> list[Setting]`** (the `generate.look.Setting` type, rendered as TSV by the CLI): `kwinrc` `Plugins` `slidingpopupsEnabled` `true` (R7).
- **CLI:** `python3 -m generate.ghostty --write DIR` writes `DIR/ichor/config.ghostty`, `DIR/ichor/ichor.css` (Task 4; until then an empty file), `DIR/themes/Ichor`, `DIR/applications/ichor-quick-terminal.desktop` and `DIR/kwin.tsv`.

- [ ] **Step 1: Write the failing tests** in `tests/unit/test_ghostty.py`. Parse `config()` into a multimap with `parse(text) -> list[tuple[str, str]]`.
  - `test_every_chart_row_is_present`: `font-family == "MonaspiceNe Nerd Font"`, `font-size == "10"`, `adjust-cell-height == "4"`, `background-opacity == "0.94"`, `background-blur == "true"`, `window-padding-x == "11"`, `window-padding-y == "9"`, `window-padding-balance == "true"`, `cursor-style == "block"`, `cursor-style-blink == "false"`, `window-decoration == "client"`, `gtk-toolbar-style == "flat"`, `window-show-tab-bar == "auto"`, `gtk-wide-tabs == "false"`, `window-titlebar-background == "#121014"`, `gtk-custom-css == "ichor.css"`, `unfocused-split-opacity == "0.84"`, `split-divider-color == "#2e292f"`, `quick-terminal-position == "top"`, `quick-terminal-size == "42%"`. The expected values come from `load_surface`, not literals.
  - `test_bold_is_bright_uses_the_canonical_key`: `bold-color == "bright"`, and no `bold-is-bright` key.
  - `test_platform_lines`: `window-theme == "ghostty"`, exactly one `keybind` equal to `ctrl+shift+a=toggle_tab_overview`, and no key containing `global:`.
  - `test_title_feature_is_off_and_the_rest_kept`: `shell-integration-features == "no-cursor,sudo,no-title,ssh-terminfo"`.
  - `test_only_known_keys`: the key set is exactly the 25 keys listed above, the seven colour keys of `theme()`, and `config-file`. `config-file` is the last line.
  - `test_font_family_resets_then_sets`: the first `font-family` value is `""` and the second is `gh-chrome.setting.font-family`. No other `font-family` line exists.
  - `test_colour_lines_repeat_the_theme`: every line of `theme()` appears in `config()`, after `theme` and before `font-family`.
  - `test_theme_palette_and_colours`: 16 `palette` lines in index order, equal to `spec/tokens.json` `ansi`; background, foreground, cursor and selection as listed.
  - `test_desktop_entry_binds_f12_without_showing_in_menus`.
  - `test_slidingpopups_setting`.
  - `test_cli_writes_the_tree`: run the CLI into a temp dir and check the five paths.
- [ ] **Step 2: Run** `python3 -m unittest tests.unit.test_ghostty -v`. Expected: FAIL.
- [ ] **Step 3: Implement** the functions above.
- [ ] **Step 4: Run** `tests/run`. Expected: OK.
- [ ] **Step 5: Commit** "Ghostty config, theme and F12 entry generated from the spec".

### Task 4: `ichor.css` from the spec and the chart's glyphs

**Files:**
- Modify: `generate/ghostty.py` (`css()`, `glyphs()`)
- Create: `tests/unit/test_ghostty_css.py`

**Interfaces:**
- **`glyphs() -> dict[str, str]`**, name → `data:image/svg+xml,` URI. The sources are taken by regex from `generate.chart.source("terminal.html")`; nothing is retyped.
  - From the first `url("data:…")` in the `[data-page=term] .tb::before` rule (`:156`): `new-tab`. The third url gives `split-arrow`.
  - From the `.tb .wb::before` rule (`:157`): `overview` and `menu`.
  - From `.tabs>div.on::before` (`:176`): `tab-close`.
  - From `WB` (`:355`), the paths `ghostty.chrome.buttons.glyph.minimize`, `.maximize` and `.close`, wrapped as the chart's `ico()` wraps them: size `ghostty.chrome.buttons.glyph.size`, stroke width `.glyph.stroke`, round caps and joins. There is one URI per state colour: `ring-<name>-ivory` (hover, pressed).
- **`css() -> str`:** a deterministic rule list built from `RULES`, a list of `(selector, {property: spec key or glyph})`. The values below are spec keys; `g:` marks a glyph. `ghostty.` is abbreviated `gc.` (= `ghostty.chrome.`), and `gs.` is `gh-splits.`.

| Selector | Properties |
|---|---|
| `:root` | `--window-radius` ← `gc.win.radius` px |
| `window.csd` | `box-shadow` ← `gc.win.shadow`; `outline: none` |
| `window.csd:backdrop` | `box-shadow` ← `gc.win.unfocused.shadow` |
| `toolbarview > .top-bar headerbar` | `min-height` ← `gc.header.height`; `padding` ← `gc.header.padding`; `background` ← `gc.header.background.crypt`; `box-shadow: none` |
| `headerbar > windowhandle > box` | `padding: 0`; `min-height` ← `gc.header.height` |
| `headerbar .title` | `font` ← `gc.title.font-weight`, `gc.title.font-size` px, `gc.font.ui`; `color` ← `gc.title.color.bone` |
| `window:backdrop headerbar .title` | `color` ← `gc.title.unfocused.color.mute` |
| `windowcontrols` | `border-spacing` ← `gc.buttons.gap` |
| `windowcontrols > button` | `min-width`, `min-height` ← `gc.buttons.ring.size`; `padding: 0`; `margin: 0`; `border-radius: 50%`; `border` ← `gc.buttons.ring.border` px solid `gc.buttons.ring.color.fog`; `background: none`; `box-shadow: none` |
| `windowcontrols > button > image` | `opacity: 0` |
| `windowcontrols > button:hover`, `:active` | `background-color` and `border-color` ← `gc.buttons.hover.background.smoke`, `:active` ← `gc.buttons.pressed.background.ox`; `background-image` ← `g:ring-<name>-ivory` per button class `.minimize`, `.maximize`, `.close`, centred, `background-size` ← `gc.buttons.glyph.size`, no repeat |
| `windowcontrols > button.close:hover` | `background` and `border-color` ← `gc.buttons.close-hover.background.blood` |
| `window:backdrop windowcontrols > button` | `border-color` ← `gc.buttons.unfocused.ring.seam` |
| `headerbar splitbutton` | `min-width` ← `gc.newtab-button.width`; `min-height` ← `.height`; `border-radius` ← `.radius` |
| `headerbar splitbutton > button` | `background-image` ← `g:new-tab`, at `6px 50%`, size `gc.newtab-button.plus.size`, no repeat (the chart's `:156` placement) |
| `headerbar splitbutton image` | `opacity: 0` |
| `headerbar splitbutton > separator` | `min-width: 1px`; `min-height` ← the 12 px of the chart's `linear-gradient(#2e292f,#2e292f) 27px 50%/1px 12px` (parsed from `:156`); `background` ← `gc.newtab-button.divider.color` |
| `headerbar splitbutton > menubutton > button` | `background-image` ← `g:split-arrow`, centred, size `gc.newtab-button.arrow.size`, no repeat |
| `headerbar .end button`, `headerbar .end menubutton > button` (overview, menu) | `min-height` ← `gc.right-buttons.height`; `min-width` ← `gc.right-buttons.width / 2`; `background-image` ← `g:overview` and `g:menu`, centred, size `gc.right-buttons.overview.size`, no repeat; their `image` gets `opacity: 0` |
| `headerbar button:hover`, `splitbutton:hover` | `background` ← `gs.button-hover.background`; `border-radius` ← `gs.button-hover.radius` |
| `window:backdrop headerbar splitbutton`, `window:backdrop headerbar .end` | `opacity` ← `gc.unfocused.header-buttons.opacity` |
| `toolbarview > .top-bar:backdrop > windowhandle` | `filter: none` |
| `tabbar .box` | `min-height` ← `gc.tabbar.height`; `padding` ← `gc.tabbar.padding`; `background` ← `gc.tabbar.background.crypt`; `box-shadow` ← `gc.tabbar.bottom-line` |
| `tabbar tab` | `min-width` ← `gc.tab.min-width`; `padding` ← `gc.tab.padding`; `font` ← `gc.tab.font.weight`, `gc.tab.font.size` px, `gc.font.ui`; `color` ← `gc.tab.color.fog`; `border-radius` ← `gc.tab.radius`; `background: none` |
| `tabbar tab:hover` | `background-color` ← `gc.tab.hover.background.ash`; `color` ← `.hover.color.bone`; `border-radius` ← `.hover.radius` |
| `tabbar tab:selected` | `background-color` ← `gc.tab.active.background.void`; `color` ← `.active.color.ivory`; `font-weight` ← `.active.font-weight`; `background-image: linear-gradient(to right, transparent <left>px, <art> <left>px, <art> calc(100% - <right>px), transparent calc(100% - <right>px))`; `background-size: 100% <height>px`; `background-position: top`; `background-repeat: no-repeat` ← `gc.tab.active.line.*` (R11) |
| `window:backdrop tabbar tab:selected` | `color` ← `gc.tab.unfocused.active-color.bone`; the same gradient in `gc.tab.unfocused.active-line.mute` |
| `tabbox > separator` | `min-width: 1px`; `min-height: 14px` from `.tabs>div…::before{…height:14px` (`:172`, parsed); `margin-top` ← `gc.tab.separator.top`; `background` ← `gc.tab.separator.color.seam` |
| `tab button.tab-close-button` | `min-width`, `min-height` ← `gc.tab.close.size`; `margin-right` ← `gc.tab.close.right`; `border-radius: 50%`; `background-image` ← `g:tab-close`, centred, size `gc.tab.close.glyph.size`, no repeat; its `image` gets `opacity: 0` |
| `popover.menu > contents` | `background` ← `gs.menu.background.gmenu`; `border-radius` ← `gs.menu.radius`; `padding` ← `gs.menu.padding`; `border` ← `gs.menu.border`; `box-shadow` ← `gs.menu.shadow`; `backdrop-filter: blur(<gs.menu.blur>px) saturate(<gs.menu.saturate>%)`; `min-width` ← `gs.menu.width - 2 × gs.menu.padding` |
| `popover.menu modelbutton` | `min-height` ← `gs.menu.item.height`; `padding` ← `gs.menu.item.padding`; `border-radius` ← `gs.menu.item.radius`; `font-size` ← `gs.menu.item.font-size`; `font-family` ← `gs.menu.item.font-family`; `color` ← `gs.menu.item.color.bone` |
| `popover.menu modelbutton:hover` | `background` ← `gs.menu.item.hover.background`; `color` ← `gs.menu.item.hover.color.ivory` |
| `popover.menu modelbutton accelerator` | `color` ← `gs.menu.shortcut.color.mute`; `font-size` ← `gs.menu.shortcut.font.size`; on `:hover` ← `gs.menu.item.hover.shortcut.color.fog` |
| `taboverview` | `background` ← `gs.overview.background` |
| `taboverview searchbar entry` | `background` ← `gs.overview.search.background.ash`; `border` 1px ← `.search.border.seam`; `border-radius` ← `.search.radius`; `min-height` ← `.search.height`; `color` ← `.search.color.mute`; `font-size` ← `.search.font-size` |
| `taboverview tabthumbnail .card` | `border-radius` ← `gs.overview.card.thumb.radius`; `background` ← `.thumb.background`; `box-shadow` ← `.thumb.shadow` |
| `taboverview tabthumbnail:selected .card` | `box-shadow: 0 0 0 2px <gs.overview.card.selected.ring.gap-color>, 0 0 0 4px <….ring.color.art>`, plus the thumb shadow's last layer |
| `taboverview tabthumbnail .tab-title` | `font-size` ← `gs.overview.card.title.font-size`; `color` ← `.title.color.fog` |
| `taboverview tabthumbnail:selected .tab-title` | `color` ← `.selected.title.color.ivory`; `font-weight` ← `.selected.title.font-weight` |
| `taboverview .new-tab-button` | `min-height` ← `gs.overview.new-tab.height`; `padding` ← `.padding`; `border-radius` ← `.radius`; `background` ← `.background.blood`; `color` ← `.color.ivory`; `font` ← `.font.weight`, `.font.size` px; `box-shadow` ← `.shadow`; `margin-bottom` ← `.bottom` |

  Selectors follow the node names audited in G §5. Task 6 changes a selector only when a VM measurement proves it does not match. Each such change is recorded in the ledger with the measured cause.

- [ ] **Step 1: Write the failing tests** in `tests/unit/test_ghostty_css.py`. Parse `css()` with a small `rules(text) -> dict[selector, dict[property, value]]`.
  - `test_window_frame_is_the_charts_css`: `window.csd` `box-shadow` is the chart's string with whitespace normalised; `:root --window-radius` is `10px`.
  - `test_header_is_34_px_crypt_with_the_chart_padding`.
  - `test_rings`: size, border, colours and gap, all from the spec.
  - `test_tab_states`: min-width 120, padding, fog, hover ash/bone, selected void/ivory/500; the gradient holds `#d42a35` at `10px` and `calc(100% - 10px)`; the backdrop gradient uses mute.
  - `test_menu_and_overview_values`: every property in the table for these selectors equals its spec value.
  - `test_no_icon_source_property`: `-gtk-icon-source` appears nowhere (R10), and every selector that sets a glyph `background-image` has a matching `image { opacity: 0 }` rule.
  - `test_glyphs_are_the_charts_svgs`: `unquote(glyphs()["new-tab"])` contains `M12 5v14M5 12h14` and `stroke='#8f8589'`; `split-arrow` contains `M6 9l6 6 6-6` and `#5c5459`; `tab-close` contains `stroke-width='2.6'`; `ring-close-ivory` contains `#f2ebe9` and the close path.
  - `test_no_literal_colour_in_the_generator`: no `#[0-9a-f]{6}` in `generate/ghostty.py`'s source.
  - `test_css_is_deterministic`: two calls return equal text.
- [ ] **Step 2: Run** `python3 -m unittest tests.unit.test_ghostty_css -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `glyphs()`, `RULES` and `css()`. The CLI's `ichor/ichor.css` is now real.
- [ ] **Step 4: Run** `tests/run`. Expected: OK.
- [ ] **Step 5: Commit** "ichor.css generated from the spec, with the chart's own glyph SVGs".

### Task 5: Install and apply Ghostty

**Files:**
- Modify: `lock/downloads.tsv`, `steps/system/20-packages.sh`, `lib/common.sh` (`ensure_line`), `tests/unit/test_packages.py`
- Create: `steps/system/61-ghostty.sh`, `steps/session/61-ghostty.sh`, `tests/unit/test_ghostty_steps.py`

**Interfaces:**
- **Lock row:** `ghostty-rpm	1.4.0-2.fc45	https://download.copr.fedorainfracloud.org/results/scottames/ghostty/fedora-45-x86_64/11285703-ghostty/ghostty-1.4.0-2.fc45.x86_64.rpm	f1a9667939c7aa0ed15bb109e7ad227be0ec4c6367312396e6c17ed3946810ef`
- **`20-packages.sh`:** `ghostty-rpm` joins the `fetch_pinned` loop, so it is published and installed with the rest. `apply_versionlock` receives the list without it (R1). Add the name to the list as it stands when this task runs, because 04b, 04c and 04d also extend it. Before `install_local_rpms`, run `ensure_rpms gtk4-layer-shell` (R2).
- **`ensure_line FILE LINE`:**
  - If `FILE` holds a line exactly equal to `LINE`: `ok`.
  - Otherwise it creates the parent directories and appends `LINE`, first adding a newline when the file does not end in one, and keeps the file's mode: `changed`.
  - It never rewrites other bytes.
- **System step `61-ghostty.sh`, in order:**
  1. `rpm -q ghostty` must succeed (20-packages ran). Check `ghostty --version` reports 1.4.x, else `error` and return 1.
  2. `python3 -m generate.ghostty --write "$work"`.
  3. `sync_dir "$work/ichor" ~/.config/ghostty/ichor "Ghostty Ichor config"`.
  4. `place_file "$work/themes/Ichor" ~/.config/ghostty/themes/Ichor`.
  5. Target is `~/.config/ghostty/config.ghostty`, or the legacy `~/.config/ghostty/config` when only that exists. Run `ensure_line target "$INCLUDE_LINE"`. When it reports `changed`, also `say` that personal overrides belong in `~/.config/ghostty/local.ghostty`.
  6. `place_file` the desktop entry into `${XDG_DATA_HOME:-~/.local/share}/applications/`. When it changed, run `kbuildsycoca6 >/dev/null 2>&1` as a plain statement and ignore its status. kbuildsycoca6 needs no session.
  7. `apply_settings "$work/kwin.tsv"`.
  8. Write the stamp: `content_hash "$work"` into `ghostty.wanted` through `place_file`.
- **Session step `61-ghostty.sh`, when `ghostty.wanted` differs from `ghostty.applied`:**
  1. If `busctl --user status com.mitchellh.ghostty` succeeds, call `busctl --user call com.mitchellh.ghostty /com/mitchellh/ghostty org.gtk.Actions Activate sava{sv} reload-config 0 0`.
  2. If `busctl --user call org.kde.KWin /Effects org.kde.kwin.Effects isEffectLoaded s slidingpopups` says false, `loadEffect s slidingpopups`.
  3. Poll for up to `${ICHOR_SHORTCUT_WAIT:-20}` s: `busctl --user -j call org.kde.kglobalaccel /kglobalaccel org.kde.KGlobalAccel shortcutKeys as 4 ichor-quick-terminal.desktop _launch "" ""` must contain `16777275` (`Qt::Key_F12`). After the first empty answer, run `kbuildsycoca6` once.
  4. If F12 is registered: copy wanted to applied and call `changed "Ghostty reloaded, F12 quick terminal"`. Otherwise call `ok "F12 waits for the next login"` and leave the stamp.

- [ ] **Step 1: Write the failing unit tests** in `tests/unit/test_ghostty_steps.py`. Follow `test_session_look.py`: fake `rpm`, `ghostty`, `kbuildsycoca6`, `busctl` and `kreadconfig6`/`kwriteconfig6` on `PATH`, each logging argv to `$FAKES/calls`, with a temp `HOME`, `XDG_*` and `ICHOR_REPO`.
  - `test_include_line_is_added_once_and_nothing_else_changes`: a `config.ghostty` holding `theme = Other\nfont-size = 12` (no final newline) becomes those bytes plus `\nconfig-file = ?ichor/config.ghostty\n`. A second run leaves the bytes and the mtime alone and reports `ok`.
  - `test_missing_config_is_created_with_only_the_include`.
  - `test_legacy_config_gets_the_line_when_it_is_the_only_file`.
  - `test_second_system_run_is_all_ok`: the tally shows `changed=0`, and `kbuildsycoca6` is called only on the first run.
  - `test_session_reloads_running_ghostty_once`: with `busctl status` succeeding, the first run logs one `Activate … reload-config`. The second run logs none.
  - `test_session_keeps_the_stamp_when_f12_is_not_registered`: with `ICHOR_SHORTCUT_WAIT=0` and `shortcutKeys` answering `{"type":"a(ai)","data":[[]]}`, the result is `ghostty.applied` absent, `kbuildsycoca6` called once, and the message `F12 waits for the next login`.
  - `test_packages_step_publishes_ghostty_without_locking_it` (in `test_packages.py`): with the existing fakes, `publish_local_repo` receives the Ghostty RPM path, and the `apply_versionlock` arguments do not include it.
- [ ] **Step 2: Write the failing VM checks** in `tests/vm/test_ghostty.py`, class `Install` (module `setUpModule` calls `first_install()`):
  - `test_ghostty_is_the_pinned_build`: `rpm -q ghostty` prints `ghostty-1.4.0-2.fc45.x86_64`, and `rpm -q gtk4-layer-shell` prints a `.fc45` NEVR from Fedora (`dnf5 repoquery --installed --qf '%{from_repo}'` is not `ichor-local`).
  - `test_config_validates`: `ghostty +validate-config` exits 0 with empty output.
  - `test_shown_config_is_ichors`: `ghostty +show-config` contains `window-theme = ghostty`, `bold-color = bright` and `quick-terminal-size = 42%`.
  - `test_ichor_wins_over_the_users_own_keys`: save `~/.config/ghostty/config.ghostty`, write `font-family = DejaVu Sans Mono`, `background = #ffffff` and `font-size = 14` above the include line, run `ghostty +show-config`, then restore the file. The first `font-family` shown is `MonaspiceNe Nerd Font`, `background` is `#0b0a0c`, and `font-size` is `10`.
  - `test_chart_shortcuts_are_ghostty_defaults`: `ghostty +list-keybinds` maps `ctrl+shift+o` to `new_split:right`, `ctrl+shift+e` to `new_split:down`, `ctrl+shift+enter` to `toggle_split_zoom`, `ctrl+shift+t` to `new_tab`, and `ctrl+shift+a` to `toggle_tab_overview`.
  - `test_second_install_changes_nothing`: `bench.run_install()` again prints `system changed=0` and `session changed=0`.
- [ ] **Step 3: Run** `tests/run`. Expected: FAIL. Run `tests/run --vm`. Expected: FAIL.
- [ ] **Step 4: Implement** the lock row, `ensure_line`, the `20-packages.sh` change and both steps.
- [ ] **Step 5: Run** `tests/run` and `tests/run --vm`. Expected: OK.
- [ ] **Step 6: Commit** "Install Ghostty from the pinned COPR build and apply the Ichor config".

### Task 6: The Ghostty window measured against the chart

**Files:**
- Create: `tests/vm/ghostty.py`, `tests/vm/backdrop.py`
- Modify: `tests/vm/test_ghostty.py` (Task 5's module; add the classes below), `tests/vm/vm.py` (`chord`)
- Modify: `generate/ghostty.py` (only where a measurement proves a selector or value wrong), the spec's "Known differences"

**Interfaces:**
- **`tests/vm/ghostty.py`:**
  - `open_window(caption: str, size: tuple[int, int], tabs: int = 1, cwd: str | None = None, command: str | None = None) -> dict`
    - It starts `systemd-run --user --collect ghostty --gtk-single-instance=false --title=<caption> [--working-directory=…] [-e …]` and waits for `vm.windows_where(f'w.caption == "{caption}"')`. `systemd-run` gives Ghostty the session's environment: anything started from the ssh shell would inherit `SSH_CONNECTION`, and the fastfetch picker would then choose braille. `caption=None` omits `--title`, so the hook's titles show (Task 12).
    - It sets `frameGeometry` to `(80, 60, *size)` through `vm.kwin_script` and activates the window.
    - It presses `vm.chord("ctrl", "shift", "t")` `tabs - 1` times.
    - It returns the frame `{x, y, width, height}`. KWin's frame for a CSD window excludes the shadow margin.
  - `close_all()`: `pkill -x ghostty` in the session.
- **`vm.chord(*qcodes)`** in `tests/vm/vm.py`: `vm.key("down", *qcodes[:-1])`, `vm.key("tap", qcodes[-1])`, `vm.key("up", *reversed(qcodes[:-1]))`. It uses only the down, tap and up semantics 04d defines, the way 04d holds Alt across Tab. Use QMP qcode names: `ctrl`, `shift`, `ret`, `grave_accent`, `f12`.
  - `content_origin(frame, tabs) -> tuple[int, int]`: `(frame.x, frame.y + header + (tabbar if tabs > 1 else 0))`, with the heights from the spec. The terminal grid starts at this point plus the measured padding.
- **`tests/vm/backdrop.py`:**
  - A frameless PyQt6 window captioned `ichor-backdrop`. Its left half is `#000000` and its right half `#ffffff`, split at a column given on the command line.
  - It is kept below normal windows (`Qt.WindowStaysOnBottomHint`) and maximised.
- **Fixture text:** `printf` lines run with `-e sh -c '…; exec sleep 600'`:
  - a row of 20 `█` in `\e[97m` (ANSI 15)
  - a row `\e[1;31mB\e[0m` for bold-is-bright
  - a row in each of `\e[30m` … `\e[37m`, as `█`

- [ ] **Step 1: Write the failing VM checks.**
  - **Class `Chrome`** (one window captioned `ic1`, short so every tab sits at its 120 px minimum, size `(ffterm.session.window.width, ffterm.session.window.height)` = 1280×822, four tabs, over `probe.py`'s grey):
    - `test_header_is_34_crypt`: the rows from `frame.y` while the pixel at `x + 200` is within 2 of crypt number `ghostty.chrome.header.height`.
    - `test_tab_bar_is_32_on_the_same_crypt_with_an_ash_bottom_line`: the next 31 rows are crypt, except inside tabs. Row 32 at the bar's right empty area is within 2 of `#1a171b`.
    - `test_title_is_bone_centred`: the bounding box of pixels lighter than crypt by more than 40 in the header is centred within 2 px of the frame centre. Its brightest pixel is within 6 of bone, since antialiased text never reaches the full colour.
    - `test_three_rings_14_px_9_apart_fog`: the same run method as `test_geometry.test_buttons_are_rings_of_the_chart_size_gap_and_inset`, at the header's mid-row. Expect 3 rings × 2 edges, diameter `ghostty.chrome.buttons.ring.size`, gaps `ghostty.chrome.buttons.gap`, right inset 12.
    - `test_header_buttons_show_the_chart_glyphs`: inside the split button's left 22 px, at least 10 pixels within 8 of fog. In the arrow's 10 px box, at least 4 pixels within 8 of mute. In the right buttons, at least 10 fog pixels each.
    - `test_active_tab_is_void_with_an_inset_arterial_line`: the active tab's fill, 10 px below its top, is within 2 of `ghostty.chrome.tab.active.background.void` (the tab bar is opaque). Its top `ghostty.chrome.tab.active.line.height` rows hold art from `left + 10` to `right - 10` within 1 px. The columns `left + 2` and `right - 2` on those rows are not art.
    - `test_tabs_take_their_natural_width_from_120`: four short titles. Each tab's void or crypt span is `ghostty.chrome.tab.min-width` ± 1.
    - `test_unfocused_window_goes_grey`: after activating the probe, the title's brightest pixel is within 6 of mute, the ring edge pixel is within 2 of seam, and the line is mute.
    - `test_hover_fills_the_close_ring_blood`: `vm.pointer` over the close ring; its centre is within 2 of blood and its glyph pixels are within 8 of ivory.
  - **Class `Cells`** (same window):
    - `test_cells_are_8_by_20`: the `█` run of 20 cells is `20 * ffterm.session.cell.width` px wide (± 0), and its height is `ffterm.session.cell.height`.
    - `test_grid_is_156_by_36`: `-e sh -c 'stty size > /tmp/ichor-size; exec sleep 600'` writes `36 156`, read back over ssh (`ffterm.session.grid.rows/cols`).
    - `test_padding_balances_about_14_and_12`: the left and right paddings differ by ≤ 1 and each is in `[14, 14 + 8)`. The top and bottom differ by ≤ 1 and each is in `[12, 12 + 20)`.
    - `test_ansi_rows_use_the_ichor_palette`: each `\e[3Nm█` cell centre is within 2 of `ghostty.ansi.N.*`.
    - `test_bold_red_is_bright_red`: the brightest pixel of the bold `B` is within 8 of `ghostty.ansi.9.bright-red`.
    - `test_cursor_is_an_arterial_block`: the cursor cell after the prompt is within 2 of `ghostty.chrome.cursor.background.art` over 80% of its area.
    - `test_background_is_void_at_94`: an empty cell area is within 3 of `blend(void, 0.94, BACKDROP)`.
  - **Class `Frame`:**
    - `test_corners_are_10`: the rounded-corner fit used in `test_glass` gives ±1 of `ghostty.chrome.win.radius`.
    - `test_shadow_follows_the_chart_css`: as `Geometry.assert_shadow`, with `generate.shadow.alpha(parse(ghostty.chrome.win.shadow), box, radius, x, y)` at 4, 16, 32 and 48 px below the frame and at 4, 16 and 32 px left of it, delta 0.03.
  - **Class `Blur`** (window over `backdrop.py` with the split at the window's `x + width * 3 / 4`):
    - `test_backdrop_edge_is_blurred_behind_the_terminal`: along a row in the lower third, the backdrop's 6% contribution changes over more than 4 px around the split. Without blur it changes in 1 px.
    - `test_blur_band_is_measured`: the width of the unblurred band along the left edge is measured, printed and asserted ≤ the CSD margin derived from the shadow (R9). Its value goes into the Known difference.
- [ ] **Step 2: Run** `tests/run --vm`. Expected: FAIL (helpers missing).
- [ ] **Step 3: Implement** `ghostty.py`, `backdrop.py` and the checks.
- [ ] **Step 4: Run** `tests/run --vm`. Every check passes, or fails with a measured cause:
  - When the platform can do what the chart shows, fix the cause in `generate/ghostty.py` (selector or property).
  - Otherwise record a Known difference with the measurement, the platform reason and the source line, and make the test assert what the platform does, citing that entry.
  - Ledger each cause.
- [ ] **Step 5: Record the Known differences** in the design spec's "Known differences", each with its evidence:
  - the header title without ` — Ghostty` (R6)
  - the blur band at its measured width (R9)
  - the active line's ends (R11), if measured
  - any selector the measurement could not reach
- [ ] **Step 6: Run** `tests/run` and `tests/run --vm`. Expected: OK.
- [ ] **Step 7: Commit** "Measure the Ghostty window, cells, frame and blur against the chart".

### Task 7: Splits, split menu, tab overview and quick terminal on the VM

**Files:**
- Create: `tests/vm/test_ghostty_panes.py`, `tests/vm/test_zz_quick_terminal_reboot.py`
- Modify: `generate/ghostty.py` (measured fixes only), the spec's "Known differences"

**Interfaces:**
- Consumes `tests/vm/ghostty.py` (Task 6), `vm.key`, `vm.pointer`, `vm.windows_where`, `vm.shot`, `vm.reboot`.

- [ ] **Step 1: Write the failing VM checks:**
  - **Class `Splits`** (1180×708, one tab; `vm.chord("ctrl","shift","o")`, then `vm.chord("ctrl","shift","e")` gives three panes; then click the left pane with `vm.pointer`):
    - `test_divider_is_one_px_seam`: across the vertical divider there is exactly one column within 2 of `gh-splits.divider.color.seam`.
    - `test_unfocused_pane_dims_to_84`: an empty area of an unfocused pane is within 3 of `blend(void, 1 - 0.84, blend(void, 0.94, BACKDROP))`. That is Ghostty's runtime CSS overlay at `1 - unfocused-split-opacity` (G §3.7), computed from `gh-splits.unfocused-pane.opacity.css`.
    - `test_unfocused_cursor_is_hollow`: the unfocused pane's cursor cell has an art 1 px ring and a void interior.
    - `test_zoom_mark_prefixes_the_tab_title`: after `vm.chord("ctrl","shift","ret")`, `vm.windows_where` shows a caption starting with `🔍 `. This passes as the documented Known difference (R14).
  - **Class `SplitMenu`:**
    - `test_menu_lists_the_four_splits`: `vm.pointer` click on the arrow at `frame.x + 10 + 31 + 5` and the header mid-row (`gh-splits.button-hover.*`, `ghostty.chrome.newtab-button.arrow.x`). A popup appears in `vm.windows_where("w.popupWindow")`, and its height is `4 * gh-splits.menu.item.height + 2 * gh-splits.menu.padding` ± 2.
    - `test_menu_glass_and_hover`: the popup's fill over the probe is within 3 of `blend(crypt, 0.90, BACKDROP)` (`gh-splits.menu.background.gmenu`). With the pointer on row 4, that row's centre is within 3 of `blend(blood, 0.32, glass)`, and the radius fit is 10 ± 1.
  - **Class `Overview`** (four tabs, `vm.chord("ctrl","shift","a")`):
    - `test_overview_background`: an empty area is within 2 of `gh-splits.overview.background`.
    - `test_selected_card_is_ringed_in_arterial`: around the selected card there is a 2 px gap colour, then 2 px of art (± 1 px).
    - `test_new_tab_pill_is_blood`: a 36 ± 1 px tall run of blood is centred horizontally (± 2), its bottom 24 ± 2 px above the window's bottom.
  - **Class `QuickTerminal`:**
    - `test_f12_is_registered`: `shortcutKeys … ichor-quick-terminal.desktop _launch` contains 16777275.
    - `test_f12_drops_the_quick_terminal`: `vm.key("tap","f12")` gives a window that is in `vm.windows_where("true")` after the press and not before. Its width equals the output width, its height is `round(0.42 * output height)` ± 1, and y == 0 (R8). A second F12 removes it from the list.
    - `test_quick_terminal_slides`: `isEffectLoaded s slidingpopups` is true.
  - **Module `tests/vm/test_zz_quick_terminal_reboot.py`** (named so `unittest discover` runs it after every other VM module, because it reboots the shared VM):
    - `test_f12_survives_a_reboot`: `vm.reboot()`, then `test_f12_drops_the_quick_terminal`'s assertions again, through a shared helper in `tests/vm/ghostty.py`. This is the spec Risk.
- [ ] **Step 2: Run** `tests/run --vm`. Expected: FAIL.
- [ ] **Step 3: Implement the checks.** Fix causes as in Task 6 Step 4.
- [ ] **Step 4: Record the Known differences**, each with its evidence and measurement:
  - **split menu:** four rows only (R12); whether the backdrop blur shows
  - **tab overview:** the search field after its toggle and the column count (R13)
  - **zoom mark:** the emoji (R14)
  - **quick terminal:** y = 0, 42% of the full output, four 10 px corners, no 8% hairline (R8)
  - **panes:** one padding (R15)
- [ ] **Step 5: Run** `tests/run --vm`. Expected: OK.
- [ ] **Step 6: Commit** "Measure Ghostty splits, menu, overview and the F12 quick terminal".

### Task 8: Starship, the title hook and tool colours

**Files:**
- Create: `generate/shell.py`, `tests/unit/test_shell.py`, `tests/unit/test_shell_hooks.py`

**Interfaces:**
- **`starship_toml() -> str`** (S §4.1, with these changes):
  - The palette `ichor` holds bone, fog, mute, ash and art from `ffterm.palette.*`.
  - `[git_status]` puts `ghostty.prompt.dirty.glyph` inside the group, styled `art`. The seven state symbols are `"​"`.
  - `[status].symbol` ← `ghostty.prompt.error.glyph`. `[character]` uses `ghostty.prompt.arrow.glyph`, in fog for both success and error.
  - `[cmd_duration].min_time` ← `ffterm.prompt.duration.threshold × 1000`.
  - The k8s and terraform chips use `NERD["helm"]`, `NERD["tf"]` and `NERD["branch"]` from `generate.shellchart`.
  - The production regex is from R18, styled `fg:bright-red bg:ash`.
  - `detect_extensions = ["yaml", "yml"]`.
  - The chip caps are `""` and `""`, each chip format starting with one space.
  - `read_only = ""`, `add_newline = false`, the explicit `format` and `right_format` of S §4.1.
- **`ichor_zsh() -> str`**, sourced from `.zshrc`, in order:
  1. Return when `ICHOR_ZSH_LOADED` is set; then set it.
  2. `autoload -Uz compinit && compinit` (R20).
  3. `ZLE_RPROMPT_INDENT=0`.
  4. Export `STARSHIP_CONFIG` when unset (R16).
  5. Tool colours (R22). The git pairs come from `git_colours()`, appended at index `${GIT_CONFIG_COUNT:-0}`.
  6. The title hook (R6): `_ichor_title_precmd` prints `\e]2;<dir>\a` and `_ichor_title_preexec` prints `\e]2;<dir> : <cmd>\a`, where `<dir>` is `${${PWD/#$HOME/\~}:t}` with `~` kept whole and `<cmd>` is `${1%%$'\n'*}` with control characters removed. Both are added through `add-zsh-hook`. `TITLE_SUFFIX = ""` is appended to both.
  7. `_ichor_fastfetch` as in S §3.3, with the config directory `${XDG_CONFIG_HOME:-$HOME/.config}/ichor/shell/fastfetch`, then `unfunction`.
  8. `eval "$(starship init zsh)"`.
- **`zshrc() -> str`:** two statements. `source "${XDG_CONFIG_HOME:-$HOME/.config}/ichor/shell/ichor.zsh"`, then a loop sourcing `~/.zshrc.pre-ichor` and `~/.zshrc.local` when readable.
- **`ripgreprc() -> str`:** two lines. `--colors=match:fg:11`, where the index is `ffterm.ansi.11.*` chosen by the role "grep and rg matches"; then `--colors=match:style:nobold`.
- **`git_colours() -> list[tuple[str, str]]`:** the five pairs of R22.
- **CLI:** `python3 -m generate.shell --write DIR` writes `DIR/ichor.zsh`, `DIR/starship.toml` and `DIR/ripgreprc`. `--zshrc` prints `zshrc()`.

- [ ] **Step 1: Write the failing tests** in `tests/unit/test_shell.py`:
  - `test_starship_palette_is_the_chart_tokens`: `tomllib.loads(starship_toml())["palettes"]["ichor"]` equals bone, fog, mute, ash and art from the spec.
  - `test_one_dirty_mark_for_any_state`: the `git_status.format` contains the spec glyph exactly once, inside `( … )`, and all seven state symbols are `"​"`.
  - `test_glyphs_come_from_the_spec`: the status symbol is `✕`, both character symbols contain `❯`, and `min_time == 2000`.
  - `test_chips`: kubernetes `detect_extensions == ["yaml", "yml"]`; the context pattern matches `prod-co`, `production`, `eu-prod` and not `product-x`; terraform `detect_folders == [".terraform"]`; both formats start with `" "` and contain both caps.
  - `test_directory_rule`: `truncation_length == 2`, `fish_style_pwd_dir_length == 1`, `truncate_to_repo is False`.
  - `test_ichor_zsh_order`: in the text, `compinit` < `STARSHIP_CONFIG` < `_ichor_fastfetch` < `starship init zsh`.
  - `test_ichor_zsh_colours`: it contains `GREP_COLORS=mt=93`, the `LS_COLORS` append, and each git pair.
  - `test_zshrc_sources_ichor_then_old_then_local`.
- [ ] **Step 2: Write the failing hook tests** in `tests/unit/test_shell_hooks.py`. Run `zsh -f` on the host with the title-hook part of `ichor_zsh()` and a stub `print` that captures output. Use `skipUnless(shutil.which("zsh"))`; Task 11 repeats these checks in the VM with Fedora's zsh.
  - `test_prompt_title_is_the_directory_basename`: with `HOME=/h` and `PWD=/h/work/edge`, the title is `edge`. At `PWD=/h` it is `~`.
  - `test_running_title_is_dir_colon_command`: preexec with `terraform plan -out tf.plan` at `/h/infra` prints `\e]2;infra : terraform plan -out tf.plan\a`.
  - `test_multiline_command_uses_its_first_line`.
  - `test_control_characters_never_reach_the_title`.
  - `test_chart_titles_follow_the_rule`: for every `tabs_and_titles` entry of the fixture whose tab is a plain directory name (`dotfiles`, `k8s`, `edge`, `~`), the prompt title equals the tab text.
- [ ] **Step 3: Run** `python3 -m unittest tests.unit.test_shell tests.unit.test_shell_hooks -v`. Expected: FAIL.
- [ ] **Step 4: Implement** `generate/shell.py`.
- [ ] **Step 5: Run** `tests/run`. Expected: OK.
- [ ] **Step 6: Commit** "Starship prompt, title hook and tool colours generated from the spec".

### Task 9: fastfetch layouts, braille marks and the mark PNGs

**Files:**
- Create: `generate/fastfetch.py`, `generate/fetchmark.py`, `tests/unit/test_fastfetch.py`, `tests/unit/test_fetchmark.py`

**Interfaces:**
- **`layouts() -> dict[str, dict]`** builds `config`, `compact` and `text` from the fixture's `groups` and the spec (S §5.1-5.4).
  - **Geometry:**
    - The panel width is `fffetch.panel.width` (60) and the key width `fffetch.panel.key.width` (9).
    - The panel starts at column `fffetch.newtab.panel.indent` (36) for `config` and `fffetch.text.panel.indent` (32) for `text`. `compact` uses `fffetch.split.right.indent` (18).
    - `display.key.width` = icon indent + icon + gap + key width + key gap + 1 = 17.
    - The border is `\u001b[<indent + width>G│`: column 96 in `config`, 92 in `text`.
  - **Logo:**
    - `config`: `kitty-direct`, source `~/.config/ichor/shell/fastfetch/ichor-mark.png`, `width` `fffetch.mark.box.cols`, `height` `.rows`, padding top 5, left 2, right `indent - width - left` (4).
    - `text`: `file-raw` `ichor-mark.braille`, top 6.
    - `compact`: small mark 14×7, padding top 1, left 1, right 3.
    - Every offset is `fffetch.mark.<layout>.position.{x_px,y_px}` divided by `fffetch.cell.width`/`.height` (Task 1). Nothing is parsed from the mock code or typed.
  - **Colours:** keys fog, title bone with a fog `@`, values bone, units fog, separators ` · ` and ` / ` mute, frame seam. Each comes from its `fffetch.panel.*` key.
  - **Bars and thresholds:**
    - Bar width `fffetch.bar.width.full` (12), or `.compact` (10).
    - `percent.type` is `num`, `num-color`, `bar`, `bar-monochrome`, and `percent.width` is 3.
    - `percent.color.green` is fog; `yellow` and `red` are art.
    - Each memory and disk module gets `percent: {green: 85, yellow: 85}` from `fffetch.alert.threshold.memory_or_disk`.
    - Bar characters: `━` over `─`, the track in seam.
  - **Rows** follow the fixture's `groups`:
    - Each module and format is from S §5.4.
    - Icons are `NERD[icon]`. Keys are the chart's (`os`, `kernel`, …), with `display` keyed `{name}`.
    - CPU is `{name:-17}` and GPU `{vendor} {name:-26}`.
    - The `command` rows for podman and tailnet print nothing when the tool is absent.
    - `text` replaces `terminalfont` with `terminal`.
  - **Palette row:** `\u001b[38;5;<i>;48;5;<i+8>m▀▀▀\u001b[0m` × 8, single-space separated, indent 3.
  - `display.brightColor` is false and `display.separator` is `""`.
- **`braille(grid) -> str`:** for each row of `[bits, colour]`, `chr(0x2800 + bits)` with `\e[38;2;r;g;bm` when the colour changes (1 mute, 2 fog, 3 art, from `fffetch.braille.color.N`), a space for empty cells, and `\e[0m` at each line end.
- **`fetchmark.render(mark, scale) -> (width, height, rgba)`** on a transparent canvas of `mark.w × scale` by `mark.h × scale`:
  - Each path is parsed from `M`/`L`/`Z` commands. Any other command raises `ValueError`.
  - It is stroked at `width × scale` with coverage `clamp(width × scale / 2 − distance + 0.5, 0, 1) × opacity`. Joins and caps are round.
  - Paths are composited in order with source-over. Then the core circle is filled with `mark.core.fill` (or the chart's core colour, `fffetch.mark.core.fill`).
  - `png(mark, scale)` returns `generate.png.encode(...)` of the result.
- **CLI:** `python3 -m generate.fastfetch --write DIR` writes `DIR/{config,compact,text}.jsonc`, `DIR/ichor-mark.braille`, `DIR/ichor-mark-small.braille`, `DIR/ichor-mark.png` (480×600) and `DIR/ichor-mark-small.png` (224×280).

- [ ] **Step 1: Write the failing tests:**
  - **In `test_fastfetch.py`:**
    - `test_full_layout_geometry`: logo padding `{top 5, left 2, right 4}`, size 30×15, `key.width == 17`, and every non-title module's `format` ends with `\u001b[96G` plus the seam-coloured `│`.
    - `test_text_layout_is_the_same_panel_four_columns_left`: border at 92, `file-raw` logo, top 6, and the `terminal` module in place of `terminalfont`.
    - `test_compact_layout_has_the_nine_chart_rows`: the modules, in order, are `title os uptime packages memory disk disk break custom`. No frame character appears.
    - `test_rule_rows_are_60_cells`: each `custom` rule format, with `{##rrggbb}` removed, is 60 characters wide and starts with `╭─ system`, `├─ hardware`, `├─ desktop`, `├─ work` or `╰`.
    - `test_threshold_and_colours`: memory and both disks have green and yellow at 85; green fog; red art.
    - `test_icons_are_the_nerd_table`: the os key holds `` and the uptime key holds `\U000f0150`.
    - `test_absent_tools_print_nothing`: each `command` text starts with `command -v <tool> >/dev/null || exit 0`.
    - `test_long_names_are_capped`: the cpu format holds `{name:-17}` and the gpu format `{name:-26}`, so a 40-character GPU name cannot push the border (Review Focus 5).
    - `test_no_literal_colour_in_the_generator`.
    - `test_braille_rows_match_the_chart_grid`: `braille(MK.braille)` has 13 lines of 26 visible cells, and the arterial cells are exactly those with colour 3.
  - **In `test_fetchmark.py`:**
    - `test_size_and_transparency`: 480×600, and pixel (0, 0) has alpha 0.
    - `test_core_is_arterial`: the pixel at `(core.cx × 2, core.cy × 2)` is `#d42a35` with alpha 255.
    - `test_outer_stroke_is_fog`: at the first vertex of path 0 × 2, the RGB is within 2 of `#8f8589` and the alpha ≥ 200.
    - `test_faint_stroke_has_its_opacity`: at a vertex of path 5, the alpha is within 30 of `0.5 × 255`.
    - `test_unknown_path_command_raises`.
    - `test_png_round_trips`: `png.decode(png(mark, 2))[:2] == (480, 600)`.
- [ ] **Step 2: Run** `python3 -m unittest tests.unit.test_fastfetch tests.unit.test_fetchmark -v`. Expected: FAIL.
- [ ] **Step 3: Implement** both modules. Keep `render` to a per-segment bounding box so a mark renders in a few seconds.
- [ ] **Step 4: Run** `tests/run`. Expected: OK.
- [ ] **Step 5: Commit** "fastfetch layouts, braille marks and mark PNGs generated from the chart".

### Task 10: Install the shell

**Files:**
- Modify: `lock/downloads.tsv`
- Modify (pc-setup repo, commit and push there): `vm/fedora-vm` (`guest`, `cmd_ssh`), and its test under `vm/test/`
- Create: `lib/shell.sh`, `steps/system/62-shell.sh`, `tests/unit/test_shell_steps.py`

**Interfaces:**
- **Lock row:** `starship	v1.28.0	https://github.com/starship/starship/releases/download/v1.28.0/starship-x86_64-unknown-linux-musl.tar.gz	fbb1a6b10f148b0cc7a174601430d0f29b80df2a115f2ab2cfc3b1c744df0e04`
- **`install_starship ARCHIVE`:** extracts `starship` into a temp dir. When `cmp` against `/usr/local/bin/starship` differs, it runs `as_root install -m 755 … /usr/local/bin/starship` and reports `changed`; otherwise `ok`.
- **`place_zshrc SOURCE`** (R20):
  - When `~/.zshrc` equals `SOURCE`: `ok`.
  - When `~/.zshrc` is absent: install it, `changed`.
  - When `~/.zshrc` exists and differs: move it to `~/.zshrc.pre-ichor`, or to `~/.zshrc.pre-ichor.<n>` (first free `n ≥ 1`) when that name is taken, and in that case `say` that the moved file is not sourced. Then install `SOURCE` with mode 644 and report `changed`.
  - A symlinked `~/.zshrc` is treated as foreign: the link itself is moved, never its target.
- **`ensure_login_shell SHELL`:** `getent passwd "$(id -un)" | cut -d: -f7`. If it equals `SHELL`: `ok`. Otherwise `as_root usermod --shell SHELL "$(id -un)"` and `changed`.
- **pc-setup, `fedora-vm`:** once the test user's login shell is zsh, every command sent over ssh is parsed by zsh. In zsh a glob that matches nothing is an error, and unquoted variables are not split into words, which would break the commands of every other plan's VM checks and of `fedora-vm session`. So `guest()`, and `cmd_ssh` when it is given a command, send `bash -c <printf %q of the command>`. An interactive `fedora-vm ssh` with no command keeps the login shell.
- **`62-shell.sh step_main`, in order:**
  1. `ensure_rpms zsh fastfetch`.
  2. The fastfetch floor: `fastfetch --version` must be ≥ 2.68, else `error` and return 1.
  3. `install_starship "$(fetch_pinned starship)"`.
  4. `python3 -m generate.shell --write "$work/shell"` and `python3 -m generate.fastfetch --write "$work/shell/fastfetch"`.
  5. `sync_dir "$work/shell" "${XDG_CONFIG_HOME:-$HOME/.config}/ichor/shell" "Ichor shell files"`.
  6. `place_zshrc` with the output of `generate.shell --zshrc`.
  7. `ensure_login_shell /usr/bin/zsh`.

- [ ] **Step 1: Write the failing tests** in `tests/unit/test_shell_steps.py`. Fake `rpm`, `fastfetch` (`--version` prints `fastfetch 2.68.1 (x86_64)`), `getent`, `sudo`, `usermod` and `curl`, with a temp `HOME` and `ICHOR_CACHE`. The cache is pre-seeded with a tiny tarball, and `ICHOR_DOWNLOADS_LOCK` points at a temp lock row holding that tarball's sha256.
  - `test_foreign_zshrc_moves_to_pre_ichor_and_still_runs`: the old bytes are in `.zshrc.pre-ichor`, and `.zshrc` sources it.
  - `test_existing_pre_ichor_is_never_overwritten`: an existing `.zshrc.pre-ichor` keeps its bytes, the foreign file goes to `.zshrc.pre-ichor.1`, and the message names it.
  - `test_zshrc_local_is_untouched`.
  - `test_symlinked_zshrc_moves_the_link_not_the_target`.
  - `test_login_shell_changes_once`: `usermod --shell /usr/bin/zsh` is called on the first run and not on the second, when `getent` reports zsh.
  - `test_old_fastfetch_stops_the_step`: version 2.67.0 gives exit 1 and a message naming 2.68.
  - `test_second_run_is_all_ok`: `changed=0`, and neither `install` nor `usermod` runs.
  - `test_starship_row_is_pinned`: the `starship` lock row is `v1.28.0` with a 64-hex sha.
- [ ] **Step 2: Write the failing pc-setup test:** with a fake `ssh` that records its argv, `fedora-vm ssh 'ls /nonexistent/*'` sends one argument starting `bash -c `, and `guest` does the same. Run it: FAIL.
- [ ] **Step 3: Run** `python3 -m unittest tests.unit.test_shell_steps -v`. Expected: FAIL.
- [ ] **Step 4: Implement** the pc-setup change (commit "Run guest commands under bash whatever the login shell is" and `git push` there), the lock row, `lib/shell.sh` and the step.
- [ ] **Step 5: Run** `tests/run`. Expected: OK. Run the whole `tests/run --vm`: every module of the earlier plans still passes on the VM whose login shell is now zsh.
- [ ] **Step 6: Commit** "Install zsh, Starship and fastfetch, and own ~/.zshrc without losing the old one".

### Task 11: Prompt and fastfetch cells in a pty on the VM

**Files:**
- Create: `tests/vm/ptyscreen.py`, `tests/vm/test_shell.py`

**Interfaces:**
- **`tests/vm/ptyscreen.py`** runs in the guest as `python3 ~/dotfiles/tests/vm/ptyscreen.py` with a JSON script on stdin:
  - The script holds `cols`, `rows`, `argv`, `env` and `cwd`. The child's environment is built from scratch and never inherited: `PATH=/usr/local/bin:/usr/bin`, `USER`, `LOGNAME`, `TERM=xterm-ghostty`, `COLORTERM=truecolor`, `LANG=C.UTF-8`, `XDG_RUNTIME_DIR`, then the script's `env`. The ssh session's `SSH_CONNECTION`, `SSH_CLIENT` and `SSH_TTY` must never reach the shell, or the picker chooses braille.
  - It also holds `steps`, a list of `{"send": "text\r", "expect": "regex on the screen text", "timeout": s, "before": "shell command run outside the pty first"}`.
  - It forks `argv` on a pty of that size and feeds the bytes to a `pyte.Screen` subclass. The subclass records 16-colour SGR (30-37, 90-97, 40-47, 100-107, 38;5;n and 48;5;n with n < 16) as `("ansi", n)`, truecolor as hex and default as `"default"`. Before feeding, it removes APC sequences `\e_ … \e\\` and records them.
  - It prints JSON: `{"screens": [<grid after each step>], "apc": [...], "titles": [...]}`. A grid is a list of rows of `[char, fg, bg, bold]`. Zero-width `U+200B` is removed from cell data and counted in `zero_width`.
  - `resolve(colour, role) -> "#rrggbb"`: `("ansi", n)` → `spec/tokens.json` `ansi[n]`; a default fg → `ghostty.chrome.term.color`; a default bg → `None`. It is pure, and the test module imports it to resolve on the host side.
- **Fixtures**, made by `setUpModule` over ssh and never by hand: a fixture home `/tmp/ichor-pty/home` holding the chart's paths.
  - `~/work/platform/k8s`: a git repo on `main` with one pushed commit, a bare remote, one local commit ahead, and a `deploy.yaml`.
  - `~/work/platform/terraform/edge`: same repo, with `.terraform/environment` = `staging`.
  - `~/.kube/config`: contexts `staging` and `prod-co`, namespace `proxies`.
  - `~/dotfiles`: a git repo with two modified tracked files and one untracked file.
- **Environment for the pty:** `HOME` is the fixture home; `ZDOTDIR` and `XDG_CONFIG_HOME` point at the real user's home and `~/.config`, so the installed `.zshrc` and `~/.config/ichor/shell` are used.

- **Comparison rule:** whole rows are compared. Characters and backgrounds must match on every cell. Foregrounds must match on every non-space cell: the chart's `SP` spaces carry no colour, while a space inside a Starship style carries one. Comparison helpers live in the test module.

- [ ] **Step 1: Write the failing VM checks** in `tests/vm/test_shell.py`. `setUpModule` runs `first_install()`, `rpm -q python3-pyte || sudo dnf install -y -q python3-pyte`, and builds the fixtures.
  - **Class `Prompt`:**
    - `test_anatomy_rows_match_the_chart`: three runs at 79 columns, each compared with `chart-data.json` `anatomy[i]`, with placeholders mapped through `NERD` and the spec glyphs. Characters and resolved colours must be exact, on both the left and the right.
      - Row 1 is in `~/work/platform/k8s` after `sleep 14`, with the repo dirty and ahead.
      - Row 2 is in the terraform folder after `(exit 3)`.
      - Row 3 has the `prod-co` context.
      - Row 1's right side ends on column 79.
    - `test_session_prompts_match_the_chart`: the `M.session` sequence at 156 columns.
      - The typed commands are replaced with state changes made in `before` (`cd`, `git commit`, `kubectl` context edits through `sed` on the kubeconfig) and a harmless `true`, so no `✕` appears where the chart has none.
      - Each prompt row's left and right cells equal the fixture's. The `✕ 3` and `14s` rows are made with `(exit 3)` and `sleep 14`.
    - `test_one_mark_for_three_dirty_states`: in `~/dotfiles`, the mark appears once, and `zero_width` is 7 at most on that row.
    - `test_right_prompt_is_flush_and_vanishes_when_empty`: in `/tmp` there is no right text and no trailing coloured cell.
    - `test_titles_from_the_hook`: the titles pyte records through `set_title` are `k8s` at the prompt and `k8s : sleep 1` while running. `ptyscreen.py` adds `titles` to its output for this.
  - **Class `Fetch`:**
    - `test_new_tab_prints_the_full_panel_once`: `argv ["zsh", "-i"]`, `env TERM_PROGRAM=ghostty`, 156×36.
      - The APC list holds one `a=T,f=100,t=f,c=30,r=15` command.
      - Every framed row has `│` at columns 36 and 95 (0-based), its key at column 42 and its value at column 52.
      - Each rule row equals the fixture's rule row with the same group name (characters and colours), and the title row's colours equal the fixture's.
      - The palette row equals the fixture's palette row.
      - The VM has one output and no `/data`, podman or tailnet, so the panel is shorter than the chart's 25 rows. The prompt starts on the row after both the palette row and the mark's 20 rows (fastfetch adds one blank row when the panel is not taller than the mark, S §3.3), and no `✕` shows.
    - `test_narrow_split_prints_the_compact_layout`: 99 columns. No frame character, info at column 18, 9 rows.
    - `test_tmux_ssh_and_herdr_get_braille`: in turn `TERM_PROGRAM=ghostty TMUX=/tmp/x`, `TERM_PROGRAM=ghostty SSH_CONNECTION=1` (Ghostty's `ssh-env` propagation), and `TERM_PROGRAM=herdr`, each at 156 columns. No APC; the braille mark's first row equals `braille(MK.braille)` row 0; the border is at column 91 (0-based).
    - `test_nested_shell_and_scripts_print_nothing`: inside the session, `zsh -i` prints no `╭`, and `zsh -c true` prints nothing.
    - `test_missing_rows_leave_the_frame_intact`: the guest has no `/data`, podman or tailscale. Those rows are absent, stderr is empty, and every framed row still ends at column 95.
    - `test_ghostty_row_reads_the_ichor_font`: the `ghostty` row's value is `MonaspiceNe Nerd Font · 10 pt`, read through the include line.
  - **Class `Budgets`** (R27):
    - `test_first_prompt_budget`: the median of 15 runs, from fork to the first `❯` on the screen of `zsh -i` with `TERM_PROGRAM=` unset (no fastfetch), is ≤ `FIRST_PROMPT_MS`.
    - `test_fastfetch_new_tab_budget`: the median of 15 runs of `fastfetch -c …/config.jsonc` is ≤ `FASTFETCH_MS`. Both constants are written from the first measurement with 50% headroom, and the measured values go in the commit message.
- [ ] **Step 2: Run** `tests/run --vm`. Expected: FAIL.
- [ ] **Step 3: Implement** `ptyscreen.py` and the checks. When a row differs, fix the generator (Task 8 or Task 9) where the platform can do what the chart shows; otherwise record a Known difference with the evidence. Ledger each cause.
- [ ] **Step 4: Run** `tests/run --vm`. Expected: OK.
- [ ] **Step 5: Commit** "Prompt and fastfetch cells checked in a pty against the chart's rows".

### Task 12: The shell inside Ghostty, Known differences and the real-machine list

**Files:**
- Modify: `tests/vm/vm.py` (`type_text`), the spec's "Known differences"
- Create: `tests/vm/test_shell_look.py`, `tests/real-machine/06a-ghostty-shell.md`

**Interfaces:**
- **`vm.type_text(text: str)`:** maps `a-z`, `0-9`, space (`spc`), `.` (`dot`), `-` (`minus`), `/` (`slash`), `\n` (`ret`) to QMP qcodes sent with `vm.key("tap", …)`, and `~` to `vm.chord("shift", "grave_accent")`. Any other character raises `ValueError`.

- [ ] **Step 1: Write the failing VM checks** in `tests/vm/test_shell_look.py`. Windows have no `--title`, so the hook's titles show. The default shell is zsh, from `getent`.
  - `test_login_shell_is_zsh`: `getent passwd fedora` ends with `/usr/bin/zsh`.
  - `test_window_caption_is_the_directory_then_the_command`:
    - Open Ghostty with `--working-directory=/tmp/ichor-title/edge`. The caption becomes `edge`.
    - `vm.type_text("sleep 30\n")`. The caption becomes `edge : sleep 30`.
    - After `vm.chord("ctrl","c")`, it is `edge` again.
  - `test_new_tab_shows_the_mark_where_the_chart_puts_it`:
    - A fresh 1280×822 Ghostty window in `~` with four tabs, the last active.
    - The core's red centre is within 2 px of `content_origin(frame, 4)` + the measured padding + `(2 × 8 + 120, 5 × 20 + 203)`, from `fffetch.mark.full.core.cx/cy` and the logo padding in cells.
    - Its colour is within 3 of art.
  - `test_dirty_mark_leaves_the_arrow_where_the_chart_draws_it`: in the fixture's dirty `~/dotfiles`, the arrow `❯` (fog pixels) starts at the cell column the fixture gives for `{char}`. This proves Ghostty draws `U+200B` with zero width.
  - `test_chip_caps_are_ash_semidiscs`: on the k8s prompt, the cap cells hold ash pixels touching the chip body (an exact cell count), and their measured width is recorded for the Known difference.
- [ ] **Step 2: Run** `tests/run --vm`. Expected: FAIL (`type_text` missing).
- [ ] **Step 3: Implement** `type_text` and the checks.
- [ ] **Step 4: Run** `tests/run --vm`. Every check passes, or fails with a measured cause, handled as in Task 6 Step 4.
- [ ] **Step 5: Record the Known differences** in the design spec, each with its evidence:
  - the bar fill is 2 px (Ghostty's heavy line), not 3 (S §5.7)
  - chip caps are 8 px semi-discs, not 6.4 px half-ellipses (S §4.5; the measured width)
  - `⇡`/`⇣` come from a fallback font
  - row icons are Nerd glyphs, not the chart's stand-ins
  - braille dots are font dots
  - the `terminal` row in tmux, Herdr or ssh (R23)
  - `ls` bold directories (R22)
  - the header title suffix (R6), if Task 6 has not already recorded it
- [ ] **Step 6: Write `tests/real-machine/06a-ghostty-shell.md`.** One checkbox line each:
  - F12 after a cold boot on the real outputs
  - the quick terminal over the revealed bar (stacking order, G §3.11)
  - the blur band under a real GPU
  - window buttons after a Klassy layout change
  - mark sharpness at the real scale factor
  - `ssh-terminfo` to a real host
  - Tailscale up and down colours
  - `/data` past 85%
- [ ] **Step 7: Run** `tests/run` and `tests/run --vm`. Expected: OK.
- [ ] **Step 8: Commit** "Shell inside Ghostty measured; Ghostty and shell Known differences recorded".
