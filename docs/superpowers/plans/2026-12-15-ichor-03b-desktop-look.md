# Ichor 03b: Desktop Look Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** After `install`, a Plasma session draws windows, menus, controls, colours, fonts, cursor, icons and blur as the chart does. Everything is written from `spec/`, and VM tests measure the result.

**Architecture:**
- `generate/look.py` turns `spec/` into one table of KConfig settings: `file`, `group path`, `key`, `value` for kdeglobals, kwinrc, klassyrc, darklyrc and kcminputrc. It also writes `Ichor.colors` and `fonts.conf`.
- `lib/kconfig.sh` applies the table idempotently with `kreadconfig6`/`kwriteconfig6`. The table's hash is a stamp.
- The system part writes files and keys.
- The session part applies them to a running Plasma when the stamp differs from the last one applied:
  - colour scheme, cursor, icons
  - the KWin effects: unload stock blur, load Better Blur DX and Rounded Corners
  - KWin reconfigure, font refresh
- `generate/icontheme.py` builds the `Ichor` icon theme. It contains the app tiles and the folder tile, inherits Papirus-Dark, and makes sure no shipped name captures another icon through KDE's hyphen fallback.
- Darkly gets one more patch, for the chart's controls.

**Tech Stack:** Python 3 stdlib, bash, kwriteconfig6/kreadconfig6, busctl, Plasma apply tools, PyQt6 (test-only gallery app inside the VM), ImageMagick on the host for pixel checks.

**Spec:** `docs/superpowers/specs/2026-12-15-ichor-rice-design.md` (calls 2, 5, 9, 10, 21; Known differences).

Research: `.superpowers/research/look.json` (Better Blur DX, Rounded Corners, Bibata, fonts, colour scheme, icon names) and `.superpowers/research/packages.json` (Klassy and Darkly keys).

## Global Constraints

- **Values come from `spec/`** (`load_surface`, `spec/tokens.json`). Code holds only the mapping: which spec key feeds which config key.
- **Better Blur DX:** `kwinrc [Plugins] blurEnabled=false`, `better_blur_dxEnabled=true`. `[Effect-better-blur-dx]` gets BlurStrength = `geometry.glass.better_blur_dx.strength` (4), NoiseStrength = `.noise` (3), Saturation = `menus.menu.saturate` (125). BlurStrength must stay within 1..15.
- **Rounded Corners:** `kwinrc [Plugins] kwin4_effect_shapecornersEnabled=true`. `[Round-Corners]`:
  - Size = InactiveCornerRadius = `windows.frame.corner_radius` (10)
  - UseSquircleShape=false
  - every outline thickness 0 (Outline, InactiveOutline, SecondOutline, InactiveSecondOutline, OuterOutline, InactiveOuterOutline)
  - UseNativeDecorationShadows=true
  - AnimationDuration=0
- **Fonts:** follow the chart's KDE font table (`type.kde_fonts.*`), with strings in Qt 6.12's `QFont::toString` form:
  - `Geist,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1,,0,0`
  - the title font is weight 500 with style name `Medium`
  - XftAntialias=true, XftHintStyle=hintslight, XftSubPixel=none
- **Cursor:** Bibata Modern Classic v2.0.7, 24 px.
  - Source: `https://github.com/ful1e5/Bibata_Cursor/releases/download/v2.0.7/Bibata-Modern-Classic.tar.xz`, sha256 `7d3495864e5bbef02f5e77de760b2905903b63c71495a78ef6306d19a3b556d8`.
  - Installed to `/usr/local/share/icons/Bibata-Modern-Classic`.
- **Icons:** `papirus-icon-theme` and `papirus-icon-theme-dark` (Fedora), and `Ichor` in `/usr/local/share/icons/Ichor`. Ichor's `Inherits` line is Papirus-Dark then hicolor.
- **Colour scheme:** `~/.local/share/color-schemes/Ichor.colors`. kdeglobals gets no `AccentColor`.
- **No edits to RPM-owned files.**
- **A second run changes nothing.** That covers the session part too: it acts only when the stamp changed.

## Rulings this plan rests on (also in its ledger)

- **Selection is clot** (`palette.token.clot.role` "Selection and current-place fills"; pair ivory on clot), because Qt has one Highlight role. Checked checkboxes, radios, toggles and progress fills take blood (`widgets.checkbox.on.background.blood`) from new Darkly keys in Task 6. The View background is void (role "Window, terminal and sheet background"). Window and Header are crypt (the chart's own `ichor.colors` fragment). Inputs are ash, from a Darkly key.
- **Roles the chart leaves open** follow the palette roles:
  - Link: dusk
  - Visited: plum
  - Negative: alarm
  - Neutral: copper
  - Positive: lichen
  - Active: art
  - Inactive: fog
  - no zebra rows, so View BackgroundAlternate = void
  - `[ColorEffects:Inactive] Enable=false`
  - These are listed as extensions next to call 21.
- **Font size:** the chart's KDE font table (10 pt = 13.33 px at 96 dpi) wins over the browser mocks' 12.5 px. `spec/conflicts.json` gains this pair, and the title bar height does not depend on it (`TitleBarHeightFromButtons`).
- **Icon names:** Ichor ships only the names an app's `.desktop` file asks for, and never `utilities-terminal`.
  - For each shipped name, every name in the inherited themes that starts with `<name>-` is linked back to its inherited file at every size the parent provides. KDE's hyphen fallback then cannot turn tray icons or System Settings pages into app tiles.
  - The symbolic set waits for Plan 04, which knows which names the shell asks for.

## Review Focus

1. **A session already running when `install` runs** (the user ran it from Konsole): the look applies live without a relogin, and a second run does not reapply.
2. **No session at all** (first install over SSH): every file is in place, and the next login shows the look with no manual step. The login unit applies the session part.
3. **Better Blur DX loaded while stock blur is still loaded:** they must never run together, or windows get blurred twice.
4. **An app's tray icon** (`spotify-indicator`, `discord-tray`) or a System Settings page icon (`preferences-system-network`) still resolves to Papirus, not to an Ichor app tile.
5. **The user's own settings in the same files** (other kdeglobals or kwinrc keys) are left alone. Only the keys in the table are written.

---

## File Structure

- `generate/look.py`: `settings() -> list[Setting]`, `colors() -> str`, `fonts_conf() -> str`, CLI `--settings` (TSV), `--colors`, `--fonts-conf`
- `generate/icontheme.py`: `build(target: Path, inherited: list[Path]) -> None`
- `lib/kconfig.sh`: `ensure_kconfig FILE KEY VALUE GROUP...`, `apply_settings TSV`
- `steps/system/30-look.sh`, `steps/session/30-look.sh`
- `packages/darkly/ichor-controls.patch`
- `lock/downloads.tsv`: `bibata-modern-classic`
- `tests/unit/test_look.py`, `tests/unit/test_kconfig.py`, `tests/unit/test_icontheme.py`
- `tests/vm/gallery.py`: a PyQt6 window with a menu bar, a menu, buttons, an input, checkboxes, a toggle, a list and a progress bar
- `tests/vm/test_look.py`

---

### Task 1: KConfig writer

**Files:** Create `lib/kconfig.sh` and `tests/unit/test_kconfig.py`.

**Interfaces:**
- `ensure_kconfig FILE KEY VALUE GROUP...`: reads with `kreadconfig6 --file FILE --group G1 [--group G2] --key KEY` and writes with `kwriteconfig6` only when the value differs. It sets the global `KCONFIG_CHANGED=1` on a write.
- `apply_settings TSV_FILE`:
  - each row is `file<TAB>group[/subgroup]<TAB>key<TAB>value`
  - one `changed`/`ok` line per file
  - `KCONFIG_CHANGED` set if anything was written

- [ ] **Step 1: Write the failing tests.** Use fake `kreadconfig6` and `kwriteconfig6` that keep a JSON store:
  - `test_writes_only_differing_keys`
  - `test_nested_group_path_reaches_two_groups` (`Colors:Header/Inactive`)
  - `test_second_apply_writes_nothing`
  - `test_bool_values_are_written_as_text`
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `tests/run`. Expected: OK.
- [ ] **Step 5:** Commit "KConfig writer that touches only the keys it owns".

### Task 2: Settings and colour scheme from the spec

**Files:**
- Create: `generate/look.py`, `tests/unit/test_look.py`
- Modify: `spec/conflicts.json` (the font-size pair)

**Interfaces:**
- `Setting(file, group, key, value)`.
- `settings()` covers:
  - **kdeglobals:**
    - fonts and Xft keys
    - `[KDE] widgetStyle=Darkly`
    - `[Icons] Theme=Ichor`
    - `[General] ColorScheme=Ichor`
  - **kwinrc:**
    - `[org.kde.kdecoration2]`: library=org.kde.klassy, theme=Klassy, BorderSize=None, BorderSizeAuto=false, and ButtonsOnRight/Left as the chart's title bar shows
    - the plugins and effect groups (Global Constraints)
  - **klassyrc** (`~/.config/klassy/klassyrc`):
    - `[Global] MigratedPre674=true`
    - `[Windeco]` ButtonShape=SmallCircle, IconSize=Small, ButtonOutlineWidth from `windows.buttons.ring_width`, WindowCornerRadius from `windows.frame.corner_radius`, BoldTitle=false, DrawTitleBarSeparator=false, AnimationsEnabled=false
    - `[TitleBarSpacing]` TitleBarHeightFromButtons=true, margins = (`windows.titlebar.height` − 16) / 2, side margins from `windows.titlebar.padding`
    - `[ButtonSizing]` spacing from `windows.buttons.gap`
    - `[ShadowStyle]` ShadowCss=true with offset, blur and spread from `geometry.shadow.window_active.*` and `.window_inactive.*`. ShadowStrength = round(opacity × 2.55). Spread comes from `windows.frame.shadow.*`.
    - `[WindowOutlineStyle]` 1 px custom black at 70/60
    - `[ButtonColors]`/`[ButtonBehaviour]` from `windows.buttons.*`:
      - ring fog at rest, seam when inactive
      - hover fill smoke with an ivory glyph
      - close hover blood
      - pressed ox
      - glyph hidden at rest
      - The override-colour JSON format comes from Klassy's `decorationbuttoncolors.cpp`, which the implementer reads before writing it.
  - **darklyrc:**
    - `[Common]` CornerRadius = `menus.menu.radius`, ControlRadius = `widgets.button.radius`, CheckBoxRadius = `widgets.checkbox.radius`, MenuItemHeight=4, ShadowCss=true with the offset, blur and spread from `menus.menu.shadow`, ShadowStrength=179, ShadowColor=0,0,0
    - `[Style]` MenuOpacity = `menus.menu.tint`; MenuBackgroundColor crypt; MenuOutlineColor and MenuSeparatorColor gline; MenuInsetHighlightColor from `menus.menu.highlight_inset`; MenuHoverColor from `menus.row_hover.background`; MenuHoverInset=false; MenuFramePadding = padding + 1; MenuSeparatorMargin 5 and inset 4 (`menus.separator.margin`); MenuItemSidePadding 10; MenuIconSize 15; MenuIconTextGap 10; MenuIconColor fog; MenuShortcutColor mute; MenuShortcutHoverColor fog; MenuShortcutPixelSize 11
  - **kcminputrc:** `[Mouse] cursorTheme=Bibata-Modern-Classic`, `cursorSize=24`
- `colors()`: the full `Ichor.colors`, mapped by the rulings. The mapping table lives in code; every colour comes from `spec/tokens.json`.
- `fonts_conf()`: the four `<match>` edits from the research.

- [ ] **Step 1: Write the failing tests:**
  - `test_shadow_matches_the_chart`: klassyrc ShadowCssBlurActive=70, ShadowCssOffsetYActive=28, ShadowCssSpreadActive=−14, ShadowStrengthActive=217, the inactive set 14/36/−14/179; darklyrc ShadowCssBlur=44, OffsetY=18, Spread=−8.
  - `test_title_bar_is_34`: (16 + 2 × margin) == `windows.titlebar.height`.
  - `test_menu_colours_are_rgba_from_spec`: MenuHoverColor == `163,18,31,82`.
  - `test_fonts_follow_the_kde_font_table`
  - `test_blur_strength_is_in_range`
  - `test_colors_has_every_group_and_no_accent`
  - `test_colors_selection_is_clot_and_text_ivory`
  - `test_no_derived_value_is_used`: every spec key the generator reads is in `load_surface(...)`, i.e. in entries.
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement. Add the font-size pair to `spec/conflicts.json` with both sides cited.
- [ ] **Step 4:** Run `tests/run`. Expected: OK.
- [ ] **Step 5:** Commit "Desktop settings and the Ichor colour scheme, generated from the spec".

### Task 3: Ichor icon theme

**Files:** Create `generate/icontheme.py` and `tests/unit/test_icontheme.py`.

**Interfaces:**
- `build(target, inherited)` writes:
  - `index.theme`
  - `apps/scalable/<name>.svg` for every alias in the research's app table, except `utilities-terminal`
  - `places/scalable/<folder names>.svg`
  - capture-guard symlinks: for each shipped name N, every name M = `N-*` found under any inherited theme dir gets a link in a mirrored directory (same relative dir as the parent's) pointing to the parent's file
  - `index.theme`'s `Directories` lists every directory used
- `build` is deterministic: the same inputs give the same tree.

- [ ] **Step 1: Write the failing tests** (a fake inherited theme in a temp dir):
  - `test_app_tiles_are_installed_under_desktop_icon_names`
  - `test_tray_icon_names_resolve_to_the_parent`: a parent with `spotify-indicator` at 22 and 48 gets two links in Ichor, in the mirrored dirs, both listed in `Directories`
  - `test_index_theme_inherits_papirus_dark`
  - `test_build_is_deterministic`
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `tests/run`. Expected: OK.
- [ ] **Step 5:** Commit "Ichor icon theme: chart tiles for apps, nothing captured from Papirus".

### Task 4: System and session steps

**Files:**
- Create: `steps/system/30-look.sh`, `steps/session/30-look.sh`
- Modify: `lock/downloads.tsv`

**Interfaces:**
- **System step:**
  1. `ensure_rpms papirus-icon-theme papirus-icon-theme-dark`.
  2. Write `Ichor.colors` to `~/.local/share/color-schemes/` and `fonts.conf` to `~/.config/fontconfig/`.
  3. `apply_settings`.
  4. Install Bibata to `/usr/local/share/icons` with `sync_dir_as_root`.
  5. Build the icon theme into a temp dir and sync it as root to `/usr/local/share/icons/Ichor`, then run `gtk-update-icon-cache -f -q` on a change.
  6. Write the stamp `~/.local/state/ichor/look.wanted` (sha256 of the settings, colours, fonts.conf, icon theme and cursor dir).
- **Session step:** when `look.wanted` differs from `look.applied`:
  1. `plasma-apply-colorscheme` (via BreezeDark first if the name is already Ichor)
  2. restore `[Colors:Header][Inactive] ForegroundNormal`
  3. `plasma-apply-cursortheme Bibata-Modern-Classic`
  4. `/usr/libexec/plasma-changeicons Ichor`
  5. `unloadEffect blur`, `loadEffect better_blur_dx`, `loadEffect kwin4_effect_shapecorners`
  6. `org.kde.KWin reconfigure`
  7. the `refreshFonts` signal
  8. copy wanted to applied and call `changed`

  Otherwise it calls `ok`.

- [ ] **Step 1:** Add `bibata-modern-classic` to `lock/downloads.tsv`.
- [ ] **Step 2:** Write the VM checks in `tests/vm/test_look.py`, which runs after the reliability class with the same boot, as a separate class that installs once:
  - `test_effects_loaded`: `isEffectLoaded` better_blur_dx and kwin4_effect_shapecorners are true, blur is false
  - `test_decoration_is_klassy`: KWin `supportInformation` names `org.kde.klassy`
  - `test_widget_style_and_theme`: kdeglobals values, `kiconfinder6 org.kde.dolphin` → the Ichor path, `kiconfinder6 preferences-system-network` → not Ichor
  - `test_second_install_reapplies_nothing`: the session line says `changed=0`
- [ ] **Step 3:** Run `tests/run --vm`. Expected: the new checks FAIL.
- [ ] **Step 4:** Implement both steps.
- [ ] **Step 5:** Run `tests/run --vm`. Expected: OK.
- [ ] **Step 6:** Commit "Apply the Ichor look: colours, fonts, decoration, effects, cursor, icons".

### Task 5: Measured geometry

**Files:** Create `tests/vm/gallery.py`; modify `tests/vm/test_look.py`.

**Interfaces:**
- `gallery.py` opens a fixed 800×600 window titled `ichor-gallery` at a known spot. It shows the controls listed under File Structure. Its menu opens programmatically after 1 s.
- The tests install `python3-pyqt6` in the test VM only.
- `vm.shot()` takes the in-guest screenshots, and the pixel reads use ImageMagick on the host.

- [ ] **Step 1: Write the failing checks:**
  - `test_title_bar_is_34_px`: a KWin script returns frameGeometry and clientGeometry for `ichor-gallery`, and their top difference must be 34
  - `test_title_bar_is_crypt`: the pixel at (x+100, y+17) is #121014
  - `test_button_ring_is_14_px_fog`: scanning a row through the close button's centre finds the ring's outer edges 14 px apart, at colour #8f8589 ±8
  - `test_active_shadow_profile`: the alpha at 28 px below the bottom edge (centre x) is within 0.05 of the chart's CSS value, computed in the test from the spec numbers
  - `test_menu_rows_are_28_px`: in the open menu, two consecutive hover-free rows' text baselines are 28 px apart, and the separator band is 11 px
  - `test_menu_background_tint`: over the solid test wallpaper, the menu pixel equals crypt over the wallpaper at 90% ±4
- [ ] **Step 2:** Run `tests/run --vm`. Expected: report any failure, then fix through the settings (Task 2) or a patch, ledgering each cause.
- [ ] **Step 3:** Commit "Measure the decoration, shadow and menus on the VM".

### Task 6: Darkly controls

**Files:**
- Create: `packages/darkly/ichor-controls.patch`
- Modify: `packages/darkly/darkly.spec` (Patch2, Release `1.ichor2`), `generate/look.py`, `tests/vm/test_look.py`

**Interfaces:**
- New darklyrc keys. Every default keeps stock behaviour.
  - CheckedFillColor: checked checkbox, radio, toggle and progress fill
  - InputBackgroundColor and InputBorderColor
  - InputFocusColor with a focus ring width
  - ButtonBackgroundColor and ButtonBorderColor
  - ScrollBarThumbRadius
  - ToolTipRadius
- Values come from `widgets.*`.

- [ ] **Step 1: Write the failing gallery checks:**
  - `test_checked_checkbox_is_blood`
  - `test_input_is_ash_with_seam_border`
  - `test_button_radius_is_6` (corner pixel scan)
  - `test_scrollbar_thumb_radius`
- [ ] **Step 2:** Run them on the VM. Expected: FAIL.
- [ ] **Step 3:** Write the patch, `tests/bench/prebuild darkly`, then the settings.
- [ ] **Step 4:** Run `tests/run` and `tests/run --vm`. Expected: OK.
- [ ] **Step 5:** Commit "Darkly controls in the chart's colours and radii".
