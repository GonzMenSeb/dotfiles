# Ichor 04a: Plasma Style and Glass Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** After `install`, every Plasma window looks like the chart's glass:
- tray and applet popups, toasts, the OSD, KRunner and Kickoff
- the bar, tooltips, and the Plasma controls inside popups

The symbolic icons draw the chart's 1.5 px glyphs, recoloured by the colour scheme. Notifications, the OSD and Night Color use the chart's settings. VM checks measure the glass on a popup, a toast and the OSD.

**Architecture:**
- **`generate/plasmastyle.py`** writes the `ichor` desktoptheme from `spec/surfaces` (the SVGs, `metadata.json` and the theme's own `plasmarc`), plus the settings rows.
  - The SVGs follow the Breeze file and element contract in the table below. Fills that the colour scheme expresses exactly use `ColorScheme-*` classes; everything else is a literal.
  - Shadows are exact per-pixel samples of the chart's CSS `box-shadow`, embedded as PNG data URIs. `generate/shadow.py` holds the CSS maths and `generate/png.py` writes the PNGs.
- **`generate/symbolic.py`** and **`generate/icontheme.py`** put the chart's symbolic glyphs, and the states derived from them (call 21), into the existing `Ichor` icon theme. The glyphs use the `current-color-scheme` stylesheet, and the theme sets `FollowsColorScheme=true`.
- **`steps/system/40-plasma-style.sh`** syncs the theme to `/usr/local/share/plasma/desktoptheme/ichor` and writes the keys. **`steps/session/40-plasma-style.sh`** restarts plasmashell and pushes the Night Color keys with `--notify`. It does this only when the content-hashed stamp changed.

**Tech Stack:**
- Python 3 standard library: `xml.etree`, `zlib`, `struct`, `math`
- bash, `kwriteconfig6`/`kreadconfig6`, `busctl`, `systemctl --user`, `kiconfinder6`
- VM tests only: PyQt6 including QtDBus, KWin scripting `callDBus`, and ImageMagick on the host

**Spec:** `docs/superpowers/specs/2026-12-15-ichor-rice-design.md`: calls 5, 9, 10, 17 and 21, "Known differences", and the Goals lines for the bar, tray, notifications/OSD and icons.

**Research** (cite it when in doubt):
- `.superpowers/research/04-plasma-style-icons.md`: parts A and B
- `.superpowers/research/04-tray-notify.md`: sections 1–6
- `.superpowers/research/04-bar-monitors.md`: sections 1.2 and 2, for the panel margins
- `.superpowers/research/04-launcher.md`: the power-action icon names
- `.superpowers/research/look.json`: Better Blur DX and Rounded Corners scope

**Source citations below** refer to upstream tags: libplasma, plasma-workspace, plasma-desktop and kwin `v6.8.4`; ksvg and kiconthemes `v6.33.0`; qtsvg `v6.12.1`.

**Prerequisite:** Plan 03b's final pass is closed: the journal entry is marked done and `tests/run --vm` is green.

**No native build.** Plan 04a ships SVG, JSON, INI and Python only. Nothing in it is coupled to the KWin or Plasma ABI, so `build_package`, `tests/bench/prebuild`, `lock/downloads.tsv` and `lock/abi.tested` are untouched. The existing versionlock still holds Plasma at 6.8.4, which is the version every element name and source line below was read from.

## Rulings

These are binding decisions made for the user. Each one is also recorded in the plan's ledger.

**From the orchestrator:**
- **D1. The `ichor` Plasma style.**
  - It is generated from `spec/surfaces` into `plasma/desktoptheme/ichor`. It is installed system-wide under `/usr/local/share`, like the Ichor icon theme, so Plan 05's SDDM theme can reuse it.
  - There is no `colors` file. The theme then follows kdeglobals (`libplasma/src/plasma/private/theme_p.cpp:376-395`).
  - The theme's own `plasmarc` holds only `[BlurBehindEffect] enabled=true`. It has no `[AdaptiveTransparency]`, so the panel is always translucent (`plasma-workspace/shell/panelview.cpp:477-483`), and no `[ContrastEffect]` (`theme_p.cpp:321-331`).
  - **Translucent variant:** the root files *are* the translucent look. No `translucent/` copy is shipped, because KSvg searches `ichor/translucent/` and then `ichor/` before it falls back to Breeze (`ksvg/src/ksvg/imageset.cpp:152-186`, `private/imageset_p.cpp:140-170`). A root file always wins.
  - **Solid variants:**
    - `solid/dialogs/background` is opaque crypt with a 1 px seam, following the chart's "Solid surfaces" rule (`desktop.html:333`).
    - `solid/widgets/tooltip` is hard-wired into the PC3 ToolTip, Menu and ComboBox (`plasmacomponents3/ToolTip.qml:105,116`, `Menu.qml:114,123`, `ComboBox.qml:281,288`).
  - The style is selected with `plasmarc [Theme] name=ichor`.
- **D2–D7.** Recorded here, owned by Plans 04b–04e:
  - D2: the bar, the pager, clock and vitals plasmoids, and the tray wrappers
  - D3: the wallpaper slices
  - D4: the Kickoff fork
  - D5: the KRunner fork
  - D6: the Overview fork
  - D7: the tabbox

  Plan 04a hands them the interfaces listed under Task 5 and Task 6 "Produces".
- **D8.** The chart's radius ladder (`desktop.html:327`) wins over the 24 px OSD pill mock. Every Plasma window gets one 14 px glass: the `dialogs/background` corner is `geometry.radius.osd`. The `osd radius` entry in `spec/conflicts.json` gets this ruling.

**Made by this plan:**
- **R1. Content margin is 8 px.** One set of `dialogs/background` `hint-*-margin` values serves every Plasma window. The value is `(notify.osd.height − 32) / 2`, where 32 is Kirigami's `iconSizes.medium` (`kirigami/src/platform/units.cpp:338-341`; `OsdItem.qml:42-43`). This gives the chart's 48 px OSD exactly.
  - The 16 px popup padding and the 14 px toast padding cannot both hold. The layout inside a popup is Plasma's own (`desktop.html:397`).
  - The insets are `geometry.lines.glass.border_width` (1), so collapsed representations stop at the ring.
- **R2. Shadows are sampled PNG tiles.** QtSvg 6.12 loads `data:` image URIs (`qtsvg/src/svg/qsvghandler.cpp:1924-1966`), so each `shadow-*` element holds the exact CSS alpha.
  - The corner tiles reach `radius` px into the window. Their alpha is 0 inside the rounded border box, because CSS clips outer shadows there.
  - Tiles are sampled for a box much larger than the blur. Tall popups and toasts are exact; the 48 px OSD gets the tall-box profile, which is a Known difference.
  - Plasma tooltip *windows* take their KWin shadow from `dialogs/background` (`libplasma/src/plasmaquick/dialog.cpp:1291`, `dialogshadows_p.h:20`), so they show the popup shadow. PC3 in-window tooltips draw the chart's `0 8 20 .6` from `solid/widgets/tooltip`'s `shadow-` frame.
- **R3. `bar_meter_horizontal` is the OSD level bar** (4 px, ivory fill, smoke track). The OSD is the only PC3 ProgressBar drawn on a chart surface (`plasma-workspace/shell/qml/OsdItem.qml:77`). The 3 px now-playing line has no Plasma counterpart (research tray-notify 4.1).
- **R4. `solid/widgets/tooltip` draws the chart tooltip** (ash at .96, gline, r6). PC3 Menu and ComboBox popups inherit that look, which is a Known difference.
- **R5. Button states:**
  - **Hover** is an ivory overlay inside the 1 px seam, at α = the mean over R, G and B of `(smoke − ash) / (ivory − ash)` = 0.0505. On a button this gives smoke within 1 level per channel. On a checked checkbox it only lightens the blood, because `ButtonHover` is drawn over `checkmarks` (`plasmacomponents3/CheckIndicator.qml`).
  - **Pressed** is smoke with a seam border. The chart has no pressed colour for the default button.
  - **`toolbutton-hover` and `toolbutton-pressed`** are smoke r6 with no border.
- **R6. View items:** `viewitem` hover is the menu-row hover (`widgets.menu_item.hover.background`, blood at .32), and selected is clot. Kickoff's .28 tile hover belongs to the D4 fork.
- **R7. Checkbox:** checked is exact. The `checkmarks` `checkbox` element is a blood r4 square with the ivory check. Unchecked stays the button `normal` frame, which is a Known difference.
- **R8. Switch:** `handle-hover` and `handle-pressed` are the fog knob (`SwitchIndicator.qml:90-95` picks them before `handle-active`). Hovering a switched-on toggle shows fog, which is a Known difference.
- **R9. Icon names.** The Ichor theme ships plain names only, never `*-symbolic` files.
  - KIconLoader resolves `X-symbolic` to `X` inside the same theme node before it moves on to Papirus (`kiconthemes/src/kiconloader.cpp:804-833`).
  - GTK's `-symbolic` lookups keep Papirus, whose symbolic files suit GTK's recolouring (research part B 8.4).
  - Every chart glyph and derived state also ships as `ichor-<glyph>`, for the Ichor plasmoids of Plans 04b–04d.
  - All glyphs live in one scalable directory, `symbolic`.
- **R10. Derived states (call 21)** follow the chart's own glyph data:
  - unreached arcs use the dim opacity of `I.wifi1` (`.3`)
  - "off" adds the `I.belloff` slash `M4 4l16 16` and is drawn in `icons.color.off`
  - battery levels scale the fill rect of `I.batt` across the body's inner width
  - charging is the chart's `bolt` (the chart's power tray glyph)
  - locked Wi-Fi shows the bare level glyph

  All of them are listed in `docs/icon-extensions.md`, with a rendered sheet.
- **R11. Applying.**
  - The system step writes `plasmarc` (`[Theme] name`, `[OSD]`) and `plasmanotifyrc`.
  - The session step restarts `plasma-plasmashell.service` only when the style stamp changed. A restart reloads the theme, KSvg's per-process cache and the notification settings.
  - The Night Color keys are written only by the session step, with `--notify`. KWin's night light reacts only to `KConfigWatcher` (`kwin/src/plugins/nightlight/nightlightmanager.cpp:68-69`).
- **R12. Stamps hash file contents.** The 03b look stamp hashed `%P %l %s`, so a recoloured glyph of the same size would not reapply. It now hashes contents too.

**Not decided here:** what `notification-active` looks like, meaning the bell with an alarm dot.
- The chart's badge cannot fit the 24 px icon grid. It is a 6 px dot at −1 px with a 2 px crypt ring (`tray.bar.bell_badge.*`).
- D2's notifications wrapper draws the dot itself. Until then the stock name keeps Papirus's icon.

## Global Constraints

- **Every value comes from `spec/surfaces/*.json` entries through `load_surface`, or from `spec/tokens.json`.** Code holds only the mapping and the platform constants it cites.
  - Platform constants: Kirigami `iconSizes.medium` = 32, and the `ColorScheme-*` class names.
  - Never read `derived`.
- **`ColorScheme-*` classes are allowed only where the scheme resolves exactly to the chart colour:**

  | Class | Scheme value | Colour |
  |---|---|---|
  | `ColorScheme-Background` | Window BackgroundNormal | crypt |
  | `ColorScheme-ViewBackground` | View BackgroundNormal | void |
  | `ColorScheme-TooltipBackground` | Tooltip BackgroundNormal | ash |
  | `ColorScheme-Text` | Window ForegroundNormal | bone, icons only |

  `ColorScheme-Highlight` (clot) and `ColorScheme-Frame` (58,54,57) are banned.
- **Every SVG element follows one form:**
  - It is a `<g id="…">` whose first child is `<rect x y width height fill="none"/>` spanning the element, followed by painted shapes with no transforms.
  - Paint is written Breeze's way: `class="ColorScheme-X" style="fill:currentColor;fill-opacity:A"`, or `style="fill:#rrggbb;fill-opacity:A"`.
  - Rings and arcs are filled shapes, not strokes, so element bounds stay integral.
- Every `hint-*` element is a square `<rect>` whose side is the hinted value.
  - Each file opens with `<defs><style type="text/css" id="current-color-scheme">` listing the classes it uses, with the Ichor colours as defaults.
- **Theme directory:** `/usr/local/share/plasma/desktoptheme/ichor`, id `ichor`, `X-Plasma-API` `5.0`.
- **No edits to RPM-owned files, and a second `./install` changes nothing.** This includes not restarting plasmashell.
- **The VM is shared.** VM checks run through `tests/run --vm` only. Probe and test helpers are installed by the tests, never by hand.
- **Comments only where the code cannot speak.** Names explain themselves.

## Review Focus

1. **A Plasma session already running on Breeze when `install` runs.** The style, notification, OSD and Night Color settings apply live without a relogin, and a second run leaves plasmashell's PID unchanged. Covered by Task 5, `test_second_install_keeps_plasmashell`.
2. **A Plasma or Qt request for `audio-volume-high-symbolic` or `start-here-kde-symbolic`** gets the Ichor glyph, not Papirus's filled icon. Covered by Task 3's resolver test, and by `kiconfinder6` on the VM in Task 5.
3. **Names the chart does not draw** (`system-suspend-hibernate`, `network-wireless-signal-good-symbolic`, `preferences-system-network`) still resolve to Papirus through the capture guard. Covered by Task 3 and Task 5.
4. **The generator changes after a first install** (a recoloured SVG of the same byte size). The next `install` reapplies once and then settles. Covered by Task 5, `test_changed_style_is_reapplied_once`.
5. **A popup that opens against the panel** has its panel-facing border removed by Plasma (`libplasma/src/plasmaquick/popupplasmawindow.cpp:195-249`). The glass checks measure the far corners and sides, and say so on failure. Covered by Task 6, `Popup`.

---

## File Structure

- `generate/png.py`: `encode(width, height, rgba: bytes) -> bytes`, `decode(data) -> (width, height, rgba)`
- `generate/shadow.py`:
  - `BoxShadow`, `Margins`
  - `parse(css) -> BoxShadow`
  - `padding(shadow) -> Margins`
  - `alpha(shadow, box, radius, x, y) -> float`
  - `tiles(shadow, radius) -> dict[str, Tile]`
- `generate/plasmastyle.py`:
  - `THEME = "ichor"`
  - `files() -> dict[str, str]`
  - `build(target: Path) -> None`
  - `settings() -> list[Setting]`
  - `night_color() -> list[Setting]`
  - CLI: `--build DIR`, `--settings`, `--night-color`
- `generate/symbolic.py`: `themed(inner, colour=None) -> str`, `glyphs() -> dict[str, tuple[str, str | None]]`, `NAMES: dict[str, tuple[str, ...]]`, `derived() -> dict[str, tuple[str, str | None]]`
- `generate/icontheme.py`: modified (symbolic directory, names, `FollowsColorScheme`, a suffix-aware `captured`)
- `lib/common.sh`: `place_file` moves here from `steps/system/30-look.sh`, and gains `content_hash DIR`
- `lib/kconfig.sh`: `KCONFIG_NOTIFY=1` passes `--notify`
- `steps/system/40-plasma-style.sh`, `steps/session/40-plasma-style.sh`; `steps/system/30-look.sh`: content-hashed stamp
- `spec/conflicts.json`: the D8 ruling
- `docs/icon-extensions.md`, `docs/icon-extensions.png`
- The spec's "Known differences" section: new entries
- Tests:
  - unit: `tests/unit/test_shadow.py`, `tests/unit/test_plasmastyle.py`, `tests/unit/test_symbolic.py`, `tests/unit/test_icontheme.py`, `tests/unit/test_kconfig.py`
  - VM: `tests/vm/pixels.py` (moved out of `test_geometry.py`), `tests/vm/probe.py`, `tests/vm/iconsheet.py`, `tests/vm/vm.py` (`windows_where`), `tests/vm/test_style.py`, `tests/vm/test_glass.py`

## Plasma style contract

Notation:
- `FRAME(p)` = the nine parts `topleft top topright left center right bottomleft bottom bottomright`, named `p-part` (or `part` when p is empty).
- `MASK(p)` = `mask-` + FRAME(p).
- `HINTS(p)` = `p-hint-{top,right,bottom,left}-margin`.
- `INSETS(p)` = `p-hint-{…}-inset`.
- `r` = the corner radius. Corner and edge thickness is `max(r, border)`.

The art is drawn CSS-style. The fill runs under the ring, so an edge pixel is the ring over the fill, and the 4% top highlight sits in the row inside the ring and follows the inner arc.

| File | Elements | Look (spec key) |
|---|---|---|
| `dialogs/background` | FRAME, MASK, HINTS 8, INSETS 1, `shadow-{top,topright,right,bottomright,bottom,bottomleft,left,topleft}`, `shadow-hint-*-margin` | fill `ColorScheme-Background` at `geometry.glass.tint.popup`/100. Ring: 1 px `geometry.lines.glass.border_color`. Highlight: `geometry.lines.glass.top_highlight_css`. r = `geometry.radius.osd` (D8). Shadow: `tray.popup.shadow`, margins 18/36/54/36 |
| `solid/dialogs/background` | same | fill `ColorScheme-Background` at opacity 1, 1 px `geometry.lines.solid_surface.seam_color`, no highlight, same shadow |
| `widgets/panel-background` | FRAME, MASK, HINTS (0,0,`bar.border-bottom.width`,0), `thick-center`, `thick-hint-*-margin` (same values), no `shadow-*` | fill `ColorScheme-ViewBackground` at `bar.tint`/100. The `bottom`, `bottomleft` and `bottomright` elements carry the hairline `bar.border-bottom.colour`. r = 0, edges 1 px |
| `widgets/tabbar` | FRAME and HINTS (all 0) for `north-active-tab`, `south-active-tab`, `east-active-tab`, `west-active-tab` | `bar.hot.background`, r = `bar.hot.radius` |
| `widgets/tooltip` | FRAME, MASK, HINTS from `widgets.tooltip.padding` (6,10,6,10) | fill `ColorScheme-TooltipBackground` at the alpha of `widgets.tooltip.background`, 1 px of the colour in `widgets.tooltip.border`, r = `widgets.tooltip.radius` |
| `solid/widgets/tooltip` | the same plus FRAME(`shadow`) and `shadow-hint-*-margin` | the same, plus a shadow frame from `widgets.tooltip.shadow` (margins 12/20/28/20) |
| `widgets/button` | FRAME and HINTS for `normal hover pressed focus toolbutton-hover toolbutton-pressed toolbutton-focus shadow`; MASK(`normal`) | **normal:** `widgets.button.background.ash`, 1 px of `widgets.button.border`, r = `widgets.button.radius`. **hover:** R5. **pressed:** `widgets.button_secondary.hover.background.smoke` plus seam. **focus and toolbutton-focus:** a ring of width `ring_outer_width − gap_ring_width` in `widgets.button.focus.ring_outer.art`, outside a `gap_ring_width` gap of `…gap_ring.void`, with focus margins = `ring_outer_width`. **toolbutton-hover and toolbutton-pressed:** smoke r6, no border. **shadow:** transparent. **Margins** for normal, hover and pressed: left and right from `widgets.button.padding`; top and bottom `(widgets.button.height − round(widgets.button.font_size × widgets.stage.line_height)) / 2` = 6 |
| `widgets/lineedit` | FRAME and HINTS for `base hover focus focusframe`; `hint-focus-over-base` | **base and hover:** `widgets.input.background.ash` with 1 px of `widgets.input.border`, r6. **focus:** 1 px `widgets.input.focus.border_color.art`. **focusframe:** a `widgets.input.focus.ring_width` ring of `widgets.input.focus.ring` outside the frame. **Margins:** left and right from `widgets.input.padding`; top and bottom `(32 − round(12.5 × 1.4)) / 2` = 7 |
| `widgets/scrollbar` | FRAME for `background-vertical background-horizontal slider mouseover-slider`; INSETS per prefix; `hint-scrollbar-size` (`widgets.scrollbar.width` square) | **background:** transparent. **slider:** `widgets.scrollbar.thumb.background`, r = `thumb.radius`, insets across = `thumb.inset_x`. **mouseover-slider:** `thumb_hover.background`, inset `thumb_hover.inset_x` |
| `widgets/slider` | FRAME for `groove groove-highlight`; `{horizontal,vertical}-slider-{handle,shadow,hover,focus}`; `hint-handle-size` | **groove:** `widgets.slider.track.background.smoke`, height `track.height`, r = `track.radius`. **groove-highlight:** `fill.background.bone`. **handle and hover:** an ivory circle of `thumb.size`. **shadow:** a PNG of `thumb.shadow` on a canvas centred on the handle, with the `y` offset baked in. **focus:** `geometry.focus.desktop_control.*` (2 px art ring, plus 3 px art at 22%) |
| `widgets/switch` | `inactive-{left,center,right}`, `active-{…}`, `handle handle-active handle-hover handle-pressed handle-shadow handle-focus`, `hint-bar-size`, `hint-stretch-borders` | `hint-bar-size` = `widgets.toggle.width` × `height`. **inactive:** `off.background.smoke` with `off.border`, r = `toggle.radius`. **active:** `on.background.blood` with `on.border_color.blood`. **handle:** a height × height square with a `knob.size` circle of `knob.off.background.fog` at border + `knob.off.left`. **handle-active:** the same in `knob.on.background.ivory`. **hover and pressed:** = handle (R8). **shadow:** transparent. **focus:** the desktop-control ring, clipped to the square |
| `widgets/bar_meter_horizontal` | FRAME for `bar-inactive bar-active`; `hint-bar-size` (4 × `notify.osd.level_bar.height`) | **inactive:** `notify.osd.level_bar.track_smoke`. **active:** `fill_ivory`. r = min(`widgets.meter.radius`, height / 2) = 2 (R3) |
| `widgets/viewitem` | FRAME for `normal hover selected selected+hover` | **normal:** transparent. **hover:** `widgets.menu_item.hover.background`. **selected and selected+hover:** `widgets.list.row.selected.background.clot`. All r = `widgets.menu_item.radius` (R6) |
| `widgets/listitem` | FRAME and HINTS for `normal hover pressed section` | **normal and section:** transparent. **hover:** `widgets.list.row.hover.background.smoke`. **pressed:** clot. r6. Margins from `widgets.menu_item.padding` (0,10,0,10) |
| `widgets/line` | `horizontal-line` (16×1), `vertical-line` (1×16) | `menus.separator.color` |
| `widgets/radiobutton` | `normal checked hover focus shadow symbol hint-size` | `hint-size` = `widgets.radio.size`. **normal and hover:** a `widgets.radio.border` ring. **checked:** a `radio.on.border_color.art` ring plus a dot of diameter size − 2 × border − 2 × `on.dot_inset` (= 7). **focus:** the desktop-control ring on a centred canvas. **shadow and symbol:** transparent |
| `widgets/checkmarks` | `checkbox`, `radiobutton` (16×16) | **checkbox:** `widgets.checkbox.on.background.blood` with r = `checkbox.radius`, plus the chart `check` glyph scaled to `check.size`, stroke `check.stroke × check.size / widgets.icon.viewbox` (1.1), colour `check.color` (R7). **radiobutton:** the art dot |
| `widgets/plasmoidheading` | FRAME for `header footer`; `hint-*-margin` 0; `hint-stretch-borders` | transparent; the chart's popup headers are the same glass |
| `metadata.json` | — | `{"KPlugin": {"Id": "ichor", "Name": "Ichor", "Description": "Ichor Plasma style", "Authors": [{"Name": "Ichor"}], "License": "LGPL", "Version": "1.0", "EnabledByDefault": true}, "X-Plasma-API": "5.0"}` |
| `plasmarc` (in the theme) | — | `[BlurBehindEffect]` `enabled=true` only |

Every other Breeze file falls back to Breeze, recoloured by the Ichor scheme (research part A, section 6).

## Icon names

Each glyph ships as `symbolic/ichor-<glyph>.svg`, plus every freedesktop name on its row. Requested names are cited in research tray-notify 5, launcher (`systementry.cpp:159-180`), `BatteryIcon.qml:29-73`, bluedevil `applet/qml/main.qml:44-49`, plasma-nm, and `osd.cpp`.

| `ichor-` glyph | Freedesktop names |
|---|---|
| `mark` | `start-here-kde`, `start-here` |
| `power`, `restart`, `moon`, `lock`, `logout` | `system-shutdown`, `system-reboot`, `system-suspend`, `system-lock-screen`, `system-log-out` |
| `vol` | `audio-volume-high`, `audio-volume-high-warning`, `audio-volume-high-danger` |
| `vol-medium`, `vol-low`, `mute` | `audio-volume-medium`, `audio-volume-low`, `audio-volume-muted` |
| `mic` | `audio-input-microphone`, `microphone-sensitivity-high`, `microphone-sensitivity-medium`, `microphone-sensitivity-low` |
| `mic-off` | `microphone-sensitivity-muted`, `audio-input-microphone-muted` |
| `sun` | `video-display-brightness` |
| `kbd` | `keyboard-layout`, `input-keyboard-brightness` |
| `bell`, `belloff` | `notifications` and `notification-inactive`; `notifications-disabled` |
| `bt`, `bt-off` | `network-bluetooth` and `network-bluetooth-activated`; `network-bluetooth-inactive` |
| `wifi`, `wifi2`, `wifi1`, `wifi0` | `network-wireless`, plus `network-wireless-{L}`, `network-wireless-{L}-locked` and `network-wireless-connected-{LL}`. L is 100 for `wifi`, 80 and 60 for `wifi2`, 40 and 20 for `wifi1`, 0 for `wifi0`; LL is L zero-padded to two digits |
| `wifi-off` | `network-wireless-disconnected`, `network-wireless-off`, `network-offline`, `network-disconnect` |
| `net`, `net-off` | `network-wired` and `network-wired-activated`; `network-wired-disconnected` |
| `batt-NNN` (000…100, step 10), `bolt`, `batt-off` | `battery-NNN` (`batt-100` also serves `battery-full`); `battery-NNN-charging`; `battery-missing` |

---

### Task 1: Glass frames and exact shadows

**Files:**
- Create: `generate/png.py`, `generate/shadow.py`, `generate/plasmastyle.py` (frame builder, `dialogs/background`, `solid/dialogs/background`, `metadata.json`, theme `plasmarc`)
- Create: `tests/unit/test_shadow.py`, `tests/unit/test_plasmastyle.py`
- Modify: `spec/conflicts.json` (the `osd radius` entry gains `"ruling"`)

**Interfaces:**
- Consumes: `generate.look.css_shadow`, `channels`, `byte`, `px`, `colors()`, `Setting`; `generate.chart.load_surface`.
- Produces:
  - `BoxShadow(y: int, blur: int, spread: int, alpha: float, colour: tuple[int, int, int])`, `Margins(top, right, bottom, left)`.
  - `parse(css: str) -> BoxShadow`.
  - `padding(s) -> Margins`, equal to (max(0, blur + spread − y), blur + spread, blur + spread + y, blur + spread).
  - `alpha(s, box: tuple[left, top, right, bottom], radius: float, x: float, y: float) -> float`. It returns 0 inside the rounded box; `math.inf` is allowed in `box`.
  - `Tile(width: int, height: int, rgba: bytes)`.
  - `tiles(s, radius) -> dict[str, Tile]`, keyed `shadow-topleft` … `shadow-left`. Corner tiles are (pad_x + r) × (pad_y + r). Edge tiles are 1 px long and pad + r deep. Every pixel is premultiplied-free RGBA in `s.colour`.
  - `plasmastyle.files() -> dict[str, str]` and `plasmastyle.build(target: Path)`. `build` writes `files()` plus `metadata.json` and `plasmarc`, and removes `target` first.

- [ ] **Step 1: Write the failing tests.**

```python
# tests/unit/test_shadow.py
POPUP = shadow.parse(load_surface("tray")["tray.popup.shadow"])
SIGMA = POPUP.blur / 2

def test_popup_shadow_padding(self):
    self.assertEqual(shadow.padding(POPUP), shadow.Margins(18, 36, 54, 36))
    self.assertEqual(shadow.padding(shadow.parse(load_surface("widgets")["widgets.tooltip.shadow"])), shadow.Margins(12, 20, 28, 20))

def test_alpha_below_a_tall_box_is_the_css_gaussian(self):
    for d in (1, 10, 30, 50):
        expected = 0.7 * 0.5 * (1 + math.erf((10 - d) / (SIGMA * math.sqrt(2))))
        got = shadow.alpha(POPUP, (0, -math.inf, 2000, 0), 14, 1000, d)
        self.assertAlmostEqual(got, expected, delta=1e-3)

def test_alpha_is_zero_inside_the_rounded_box(self):
    self.assertEqual(shadow.alpha(POPUP, (0, 0, 400, 300), 14, 200, 150), 0)
    self.assertEqual(shadow.alpha(POPUP, (0, 0, 400, 300), 14, 5, 5), 0)
    self.assertGreater(shadow.alpha(POPUP, (0, 0, 400, 300), 14, 1, 1), 0)

def test_tiles_form_a_consistent_frame(self):
    t = shadow.tiles(POPUP, 14)
    self.assertEqual((t["shadow-topleft"].width, t["shadow-topleft"].height), (50, 32))
    self.assertEqual((t["shadow-bottomright"].width, t["shadow-bottomright"].height), (50, 68))
    self.assertEqual((t["shadow-top"].width, t["shadow-top"].height), (1, 32))
    self.assertEqual(alpha_at(t["shadow-topleft"], 49, 31), 0)

def test_png_round_trip(self):
    self.assertEqual(png.decode(png.encode(2, 1, bytes(range(8)))), (2, 1, bytes(range(8))))
```

```python
# tests/unit/test_plasmastyle.py (Task 1 part)
def test_metadata_names_the_directory_and_api(self): ...
    # KPlugin.Id == "ichor" == plasmastyle.THEME, X-Plasma-API == "5.0"
def test_theme_plasmarc_has_no_adaptive_transparency_or_contrast(self): ...
    # sections == ["BlurBehindEffect"], enabled == "true"; no "colors" file in build()
def test_spec_glass_keys_agree(self):
    # the duplicates the generator could have read must not disagree
    same(tray["tray.popup.background"], notify["notify.toast.background"], launcher["launcher.glass.background.gpop"],
         geometry["geometry.glass.tint.popup.color"])
    same(tray["tray.popup.radius"], notify["notify.toast.radius"], launcher["launcher.glass.radius"],
         geometry["geometry.radius.popup"], geometry["geometry.radius.osd"], notify["notify.osd.radius_rule"])
    same(tray["tray.popup.shadow"], notify["notify.toast.shadow"], geometry["geometry.glass.mock.shadow"])
def test_dialog_glass_follows_the_chart(self):
    svg = style("dialogs/background")
    self.assertEqual(svg.paint("center"), ("ColorScheme-Background", 0.8))
    self.assertEqual(svg.box("topleft"), (14, 14))
    self.assertIn(("#f2ebe9", 0.08), svg.paints("top"))
    self.assertIn(("#ffffff", 0.04), svg.paints("top"))
    self.assertNotIn(("#ffffff", 0.04), svg.paints("bottom"))
    self.assertEqual([svg.box(f"hint-{side}-margin") for side in SIDES], [(8, 8)] * 4)
    self.assertEqual([svg.box(f"hint-{side}-inset") for side in SIDES], [(1, 1)] * 4)
    self.assertTrue(set(MASK("")) <= svg.ids())
def test_dialog_shadow_tiles_are_the_sampled_css(self):
    # shadow-hint margins 18/36/54/36; each shadow-* holds one <image> data URI whose png.decode equals
    # shadow.tiles(parse(tray.popup.shadow), 14)[name]
def test_solid_dialog_is_opaque_with_a_seam(self):
    # center ("ColorScheme-Background", 1.0); ("#2e292f", 1.0) in paints("top"); no ("#ffffff", 0.04) anywhere
def test_scheme_classes_resolve_to_the_chart_colour(self):
    # for every class used in any file: look.colors() group value == rgb of the spec colour
    # (Window BackgroundNormal "18,16,20", View "11,10,12", Tooltip "26,23,27"); no ColorScheme-Highlight/Frame
def test_build_is_deterministic(self): ...
def test_osd_radius_conflict_is_ruled(self):
    # spec/conflicts.json "osd radius" has a "ruling" naming the radius ladder (D8)
```

Put the test helpers in the test file:
- `style(path)` parses `plasmastyle.files()[path + ".svg"]` with `xml.etree`.
- `.box(id)` returns the first `<rect>` or `<image>` child's width and height.
- `.paints(id)` returns the `(class-or-#hex, fill-opacity)` pairs read from each painted child's `style`.
- `.paint(id)` returns the first of those pairs.
- `.ids()` returns every id in the file.
- `alpha_at(tile, x, y)` reads byte `4 * (y * width + x) + 3` and divides by 255.

- [ ] **Step 2: Run the tests.** Run `tests/run`. Expected: FAIL, because `generate.shadow` does not exist.
- [ ] **Step 3: Implement `png`, `shadow`, and the frame part of `plasmastyle`.**
  - **`png.encode`:** colour type 6, bit depth 8, filter 0 on every row, `zlib.compress(…, 9)`.
  - **`shadow.alpha`:**
    1. The shadow shape is `box` offset by `(0, y)` and grown by `spread`, with corner radius `max(0, radius + spread)`.
    2. P = the separable erf product for the rectangle, with σ = blur / 2. From it, subtract each corner's cut-out integral (the r′ × r′ square outside the quarter disc), summed by the midpoint rule on a 0.25 px grid. Only corners within 3σ of the point count.
    3. The result is `alpha × P` outside the rounded `box`, and 0 inside it.
  - **`tiles`:** sample at pixel centres against a box 10 × (blur + |y| + |spread| + r) large, placed at the matching corner or edge.
  - **The frame builder:** use one helper `frame(prefix, width, height, radius, fill, ring, highlight, margins, insets)` that returns the element strings. Its masks are the same shapes, opaque.
  - **`spec/conflicts.json`:** the `osd radius` entry gains `"ruling": "the radius ladder wins (desktop.html:327): one 14 px glass for every Plasma window (Plan 04a D8)"`.
- [ ] **Step 4: Run the tests.** Run `tests/run`. Expected: OK.
- [ ] **Step 5: Commit.** Message: "Ichor Plasma style: one 14 px glass with the chart's exact shadow".

### Task 2: Widget SVGs

**Files:**
- Modify: `generate/plasmastyle.py`, `tests/unit/test_plasmastyle.py`

**Interfaces:**
- Consumes: Task 1's `frame(...)`, `shadow.tiles`, `png.encode`.
- Produces:
  - The rest of the contract table in `files()`.
  - For 04b: `panel-background` margins (0, 0, 1, 0), so the drawn minimum is 2 px and well under 30 (`panelview.cpp:395-403`), and the `tabbar` `*-active-tab` pill.

- [ ] **Step 1: Write the failing tests.**

```python
REQUIRED = {
    "widgets/panel-background": FRAME("") | MASK("") | HINTS("") | {"thick-center"} | HINTS("thick"),
    "widgets/tabbar": set().union(*(FRAME(f"{d}-active-tab") | HINTS(f"{d}-active-tab") for d in ("north", "south", "east", "west"))),
    "widgets/tooltip": FRAME("") | MASK("") | HINTS(""),
    "solid/widgets/tooltip": FRAME("") | MASK("") | HINTS("") | FRAME("shadow") | {f"shadow-hint-{s}-margin" for s in SIDES},
    "widgets/button": set().union(*(FRAME(p) | HINTS(p) for p in ("normal", "hover", "pressed", "focus", "toolbutton-hover",
                                    "toolbutton-pressed", "toolbutton-focus", "shadow"))) | MASK("normal"),
    "widgets/lineedit": set().union(*(FRAME(p) | HINTS(p) for p in ("base", "hover", "focus", "focusframe"))) | {"hint-focus-over-base"},
    "widgets/scrollbar": set().union(*(FRAME(p) | INSETS(p) for p in ("background-vertical", "background-horizontal", "slider",
                                       "mouseover-slider"))) | {"hint-scrollbar-size"},
    "widgets/slider": FRAME("groove") | FRAME("groove-highlight") | {"hint-handle-size"}
                      | {f"{o}-slider-{e}" for o in ("horizontal", "vertical") for e in ("handle", "shadow", "hover", "focus")},
    "widgets/switch": {f"{s}-{p}" for s in ("inactive", "active") for p in ("left", "center", "right")}
                      | {"handle", "handle-active", "handle-hover", "handle-pressed", "handle-shadow", "handle-focus",
                         "hint-bar-size", "hint-stretch-borders"},
    "widgets/bar_meter_horizontal": FRAME("bar-inactive") | FRAME("bar-active") | {"hint-bar-size"},
    "widgets/viewitem": FRAME("normal") | FRAME("hover") | FRAME("selected") | FRAME("selected+hover"),
    "widgets/listitem": set().union(*(FRAME(p) | HINTS(p) for p in ("normal", "hover", "pressed", "section"))),
    "widgets/line": {"horizontal-line", "vertical-line"},
    "widgets/radiobutton": {"normal", "checked", "hover", "focus", "shadow", "symbol", "hint-size"},
    "widgets/checkmarks": {"checkbox", "radiobutton"},
    "widgets/plasmoidheading": FRAME("header") | FRAME("footer") | HINTS("") | {"hint-stretch-borders"},
}

def test_every_file_has_every_element_its_consumers_use(self):
    for path, required in REQUIRED.items():
        self.assertEqual(required - style(path).ids(), set(), path)

def test_panel_is_void_glass_with_a_hairline(self):
    # center ("ColorScheme-ViewBackground", 0.55); ("#f2ebe9", 0.06) in paints("bottom"); box("bottom")[1] == 1;
    # margins (0, 0, 1, 0); no id starting "shadow-"
def test_hot_pill_is_ivory_at_7_percent(self):
    # tabbar north-active-tab-topleft box (7, 7), paint ("#f2ebe9", 0.07)
def test_tooltips_are_ash_glass(self):
    # both files: center ("ColorScheme-TooltipBackground", 0.96), topleft (6, 6), margins top/bottom 6, left/right 10;
    # solid/ has shadow-hint margins 12/20/28/20; widgets/tooltip has no "shadow-" ids
def test_button_states(self):
    # normal-center ("#1a171b", 1.0); ("#2e292f", 1.0) in paints("normal-top"); normal-topleft (6, 6);
    # hover-center colour "#f2ebe9" at α with abs(blend(ivory, α, ash) - smoke) <= 1 per channel;
    # pressed-center ("#252126", 1.0); focus-hint-top-margin (4, 4); normal-hint-left-margin (14, 14), normal-hint-top-margin (6, 6)
def test_lineedit_focus_is_arterial_with_a_halo(self):
    # base ash/seam r6; ("#d42a35", 1.0) in paints("focus-top"); ("#d42a35", 0.22) in paints("focusframe-top");
    # base-hint margins left 10 top 7
def test_scrollbar_thumb(self):
    # hint-scrollbar-size (6, 6); slider-center ("#f2ebe9", 0.18); mouseover-slider-center ("#f2ebe9", 0.38);
    # slider-hint-left-inset (1, 1); mouseover-slider-hint-left-inset (0, 0); background-vertical-center transparent
def test_slider_is_bone_on_smoke_with_an_ivory_thumb(self):
    # hint-handle-size (14, 14); box("groove-top")[1] + box("groove-bottom")[1] == 4; groove-center ("#252126", 1.0);
    # groove-highlight-center ("#d9cfcf", 1.0); horizontal-slider-handle paint ("#f2ebe9", 1.0);
    # the shadow PNG is 0 inside the thumb circle, and its alpha 1 px below the circle exceeds the alpha 1 px above it (y = 1)
def test_switch_geometry_matches_the_toggle(self):
    # hint-bar-size (34, 18); inactive-center ("#252126", 1.0) with ("#2e292f", 1.0) in paints("inactive-left");
    # active-center ("#a3121f", 1.0); box("handle") == (18, 18) with a 12 px fog circle centred at (9, 9);
    # handle-active ivory; paints("handle-hover") == paints("handle")
def test_bar_meter_is_the_osd_level_bar(self):
    # hint-bar-size height 4; bar-inactive-center ("#252126", 1.0); bar-active-center ("#f2ebe9", 1.0); bar-active-topleft (2, 2)
def test_list_highlights(self):
    # viewitem hover-center ("#a3121f", 0.32), selected-center ("#3d0c12", 1.0), normal-center transparent, hover-topleft (6, 6);
    # listitem hover-center ("#252126", 1.0)
def test_lines_radio_and_checkbox(self):
    # line horizontal-line ("#f2ebe9", 0.08) box (16, 1); radiobutton hint-size (16, 16), checked dot diameter 7 in "#d42a35";
    # checkmarks checkbox: box (16, 16); ("#a3121f", 1.0) rounded square rx 4; a nested <svg width="12" height="12"
    # viewBox="0 0 24 24" stroke="#f2ebe9" stroke-width="2.2"> centred at (2, 2) holding I["check"] (1.1 px rendered)
def test_plasmoidheading_is_transparent(self): ...
```

- [ ] **Step 2: Run the tests.** Run `tests/run`. Expected: FAIL, because the widget files are missing.
- [ ] **Step 3: Implement each row of the contract table.** Derive every number from the spec keys named there. The only exception is the check glyph: take its path data from `js_object("desktop.html", "I")["check"]` and scale it with a `viewBox` on a nested `<svg>`, not with a transform.
- [ ] **Step 4: Run the tests.** Run `tests/run`. Expected: OK.
- [ ] **Step 5: Commit.** Message: "Ichor Plasma style: the chart's bar, tooltips and controls".

### Task 3: Symbolic glyphs in the Ichor icon theme

**Files:**
- Create: `generate/symbolic.py`, `tests/unit/test_symbolic.py`
- Modify: `generate/icontheme.py`, `tests/unit/test_icontheme.py`

**Interfaces:**
- Consumes: `js_object("desktop.html", "I")`; `load_surface("icons")` (`icons.color.rest`, `icons.color.off`).
- Produces:
  - **`themed(inner: str, colour: str | None = None) -> str`.** It returns the root attributes of the existing exports, then `<defs><style type="text/css" id="current-color-scheme">.ColorScheme-Text{color:#d9cfcf;}</style></defs>`, then either `<g class="ColorScheme-Text" fill="none" stroke="currentColor">inner</g>`, or `<g fill="none" stroke="C" color="C">inner</g>` when a colour is given.
  - **`glyphs()`** maps `ichor-<glyph>` to `(inner, None)` for every glyph in `I`. Task 4 extends it.
  - **`NAMES`** maps each `ichor-<glyph>` to its freedesktop names, following the Icon names table.
  - **`icontheme.build(target, icons, base, roots)`.** The signature is unchanged. It adds:
    - a `symbolic/<name>.svg` for every `ichor-*` key and every mapped name
    - `[symbolic] Size=16 MinSize=8 MaxSize=512 Type=Scalable`
    - `FollowsColorScheme=true` under `[Icon Theme]`
  - **`captured(name, shipped)`** becomes false for `f"{n}-symbolic"` when `n` is shipped. All other names keep the prefix rule.

- [ ] **Step 1: Write the failing tests.**

```python
# tests/unit/test_symbolic.py
def test_glyph_is_recoloured_by_the_scheme(self):
    svg = symbolic.themed(GLYPHS["bell"])
    self.assertIn('<defs><style type="text/css" id="current-color-scheme">.ColorScheme-Text{color:#d9cfcf;}</style></defs>', svg)
    self.assertIn(f'<g class="ColorScheme-Text" fill="none" stroke="currentColor">{GLYPHS["bell"]}</g>', svg)
    self.assertLess(svg.index("current-color-scheme"), svg.index("<g "))

def test_state_variant_is_drawn_in(self):
    self.assertIn(f'<g fill="none" stroke="#8f8589" color="#8f8589">{GLYPHS["mic"]}</g>', symbolic.themed(GLYPHS["mic"], "#8f8589"))

def test_every_chart_glyph_has_an_ichor_name(self):
    self.assertLessEqual({f"ichor-{name}" for name in GLYPHS}, set(symbolic.glyphs()))

def test_the_mark_keeps_its_arterial_bead(self):
    self.assertIn('fill="#d42a35"', symbolic.glyphs()["ichor-mark"][0])
```

```python
# tests/unit/test_icontheme.py additions. setUp adds to the fake Papirus 22x22 dir:
# audio-volume-high-symbolic.svg, network-wireless-signal-good-symbolic.svg, system-suspend-hibernate.svg,
# start-here-kde-fedora.svg
def resolve(self, name):
    """Mirror of KIconLoaderPrivate::findMatchingIcon (kiconloader.cpp:804-845) over Ichor, Papirus-Dark, Papirus, hicolor."""

def test_power_actions_and_mark_ship_under_the_names_plasma_asks_for(self):
    self.build()
    for name, glyph in (("system-shutdown", "power"), ("system-reboot", "restart"), ("system-suspend", "moon"),
                        ("system-lock-screen", "lock"), ("system-log-out", "logout"), ("start-here-kde", "mark"),
                        ("keyboard-layout", "kbd"), ("video-display-brightness", "sun")):
        self.assertEqual((self.out / "symbolic" / f"{name}.svg").read_text(), symbolic.themed(GLYPHS[glyph]), name)

def test_index_theme_follows_the_colour_scheme(self):
    index = index_of(self.out)
    self.assertEqual(index["Icon Theme"]["FollowsColorScheme"], "true")
    self.assertEqual(dict(index["symbolic"]), {"Size": "16", "MinSize": "8", "MaxSize": "512", "Type": "Scalable"})

def test_no_symbolic_suffix_is_shipped(self):
    self.assertEqual([p for p in self.out.rglob("*-symbolic.svg") if "inherited" not in p.parts], [])

def test_symbolic_requests_reach_the_ichor_glyph(self):
    self.assertEqual(self.resolve("start-here-kde-symbolic"), self.out / "symbolic" / "start-here-kde.svg")
    self.assertEqual(self.resolve("audio-volume-high-symbolic"), self.out / "symbolic" / "audio-volume-high.svg")

def test_uncharted_names_still_reach_papirus(self):
    for name in ("system-suspend-hibernate", "network-wireless-signal-good-symbolic", "start-here-kde-fedora", "spotify-indicator"):
        self.assertIn("Papirus", self.resolve(name).resolve().parts, name)
```

- [ ] **Step 2: Run the tests.** Run `tests/run`. Expected: FAIL, because `generate.symbolic` does not exist.
- [ ] **Step 3: Implement `symbolic.py` and the `icontheme` changes.** The existing exports in `icons/ichor/symbolic/` stay untouched, since `test_icons.py` pins them.
- [ ] **Step 4: Run the tests.** Run `tests/run`. Expected: OK, including the four existing `IconTheme` tests.
- [ ] **Step 5: Commit.** Message: "Ichor icons: chart glyphs recoloured by the scheme, under the names Plasma asks for".

### Task 4: Derived states (call 21)

**Files:**
- Modify: `generate/symbolic.py`, `tests/unit/test_symbolic.py`
- Create: `docs/icon-extensions.md`

**Interfaces:**
- Consumes: `I.vol`, `I.wifi`, `I.wifi1`, `I.belloff`, `I.batt`, `I.mic`, `I.bt`, `I.net`, `I.bolt`.
- Produces:
  - **`derived() -> dict[str, tuple[str, str | None]]`** with these keys:
    - `ichor-vol-low`, `ichor-vol-medium`
    - `ichor-wifi0`, `ichor-wifi-off`
    - `ichor-net-off`, `ichor-mic-off`, `ichor-bt-off`
    - `ichor-batt-000` … `ichor-batt-100`, `ichor-batt-off`
  - `glyphs()` includes `derived()`, and `NAMES` gains the derived rows of the Icon names table.

- [ ] **Step 1: Write the failing tests.**

```python
DIM = re.search(r'opacity="([^"]+)"', GLYPHS["wifi1"]).group(1)

def test_volume_levels_dim_the_unreached_arcs(self):
    low, medium = symbolic.derived()["ichor-vol-low"][0], symbolic.derived()["ichor-vol-medium"][0]
    self.assertIn(f'<path d="M15.5 9.5a3.5 3.5 0 0 1 0 5" opacity="{DIM}"/>', low)
    self.assertIn(f'<path d="M18 7a7 7 0 0 1 0 10" opacity="{DIM}"/>', low)
    self.assertIn('<path d="M15.5 9.5a3.5 3.5 0 0 1 0 5"/>', medium)
    self.assertIn(f'<path d="M18 7a7 7 0 0 1 0 10" opacity="{DIM}"/>', medium)

def test_off_states_are_fog_with_the_chart_slash(self):
    for name in ("ichor-mic-off", "ichor-bt-off", "ichor-net-off", "ichor-wifi-off", "ichor-batt-off"):
        inner, colour = symbolic.derived()[name]
        self.assertEqual(colour, "#8f8589", name)
        self.assertIn('<path d="M4 4l16 16"/>', inner, name)

def test_battery_levels_fill_the_chart_body(self):
    self.assertIn('<rect x="5.5" y="9.5" width="5.5" height="5" rx="1" fill="currentColor" stroke="none"/>',
                  symbolic.derived()["ichor-batt-050"][0])
    self.assertIn('width="11"', symbolic.derived()["ichor-batt-100"][0])
    self.assertNotIn('fill="currentColor"', symbolic.derived()["ichor-batt-000"][0])

def test_osd_and_tray_names_map_to_derived_states(self):
    names = {name: glyph for glyph, names in symbolic.NAMES.items() for name in names}
    self.assertEqual((names["audio-volume-low"], names["audio-volume-medium"], names["microphone-sensitivity-muted"],
                      names["battery-070-charging"], names["network-wireless-0-locked"], names["network-bluetooth-inactive"]),
                     ("ichor-vol-low", "ichor-vol-medium", "ichor-mic-off", "ichor-bolt", "ichor-wifi0", "ichor-bt-off"))

def test_extension_doc_lists_every_derived_state(self):
    doc = (REPO / "docs" / "icon-extensions.md").read_text()
    for name in symbolic.derived():
        self.assertIn(f"`{name}`", doc)
```

- [ ] **Step 2: Run the tests.** Run `tests/run`. Expected: FAIL.
- [ ] **Step 3: Implement `derived()` by the R10 rules.**
  - Extract the parts from the chart strings: the subpaths of `I.vol`'s second `<path>`, the `M4 4…` subpath of `I.belloff`, the dim opacity of `I.wifi1`, and the two rects of `I.batt`.
  - Assert each part is found; never retype one.
  - The batt fill width is `(body.width − 2 × (fill.x − body.x)) × level / 100`, formatted like the chart, with no fill rect at level 0.
  - Write `docs/icon-extensions.md`. It has one table row per derived name: its source glyph, its rule, and the freedesktop names it serves. It links `docs/icon-extensions.png`, which Task 5 renders.
- [ ] **Step 4: Run the tests.** Run `tests/run`. Expected: OK.
- [ ] **Step 5: Commit.** Message: "Ichor icons: state icons derived by the chart's own rules (call 21)".

### Task 5: Install, select and apply

**Files:**
- Create: `steps/system/40-plasma-style.sh`, `steps/session/40-plasma-style.sh`, `tests/vm/test_style.py`, `tests/vm/iconsheet.py`, `docs/icon-extensions.png`
- Modify:
  - `generate/plasmastyle.py`: `settings`, `night_color`, CLI
  - `lib/common.sh`: `place_file` moves here; add `content_hash`
  - `lib/kconfig.sh`
  - `steps/system/30-look.sh`: use `place_file` from `lib/common.sh`; the stamp hashes contents
  - `tests/unit/test_plasmastyle.py`, `tests/unit/test_kconfig.py`

**Interfaces:**
- Consumes: `apply_settings`, `sync_dir_as_root`, `ok`/`changed`; `notify.toast.timeout`, `notify.toast.right_margin`, `notify.toast.first_top`, `tray.power.night_light.temperature`, `tray.power.night_light.state_default`.
- Produces:
  - **`settings() -> list[Setting]`:**
    - `plasmarc Theme name=ichor`
    - `plasmarc OSD Enabled=true`, `plasmarc OSD kbdLayoutChangedEnabled=true`
    - `plasmanotifyrc Notifications PopupPosition=TopRight`. TopRight is derived because the toast is placed by `right_margin` and `first_top`.
    - `plasmanotifyrc Notifications PopupTimeout` = `notify.toast.timeout` × 1000 (6000)
    - `plasmanotifyrc Notifications ShowPopupTimeout=false`. The chart draws no countdown bar (`DelegatePopup.qml:56-83`).
  - **`night_color() -> list[Setting]`:** `kwinrc NightColor Active` = (`state_default` == "on"), `Mode=DarkLight` (the kcfg's sunset schedule), and `NightTemperature` = 3400.
  - **`content_hash DIR`** prints the sha256 of the sorted `relative-path sha256` lines of every regular file and the target of every link.
  - **`KCONFIG_NOTIFY=1`** makes `ensure_kconfig` pass `--notify`.
  - **State files:** `~/.local/state/ichor/style.wanted` and `style.applied`.
  - **For the D4 fork and later plans:** the glass check opens the launcher through `org.kde.PlasmaShell.activateLauncherMenu` (`shell/dbus/org.kde.PlasmaShell.xml:34`). A fork must keep `X-Plasma-Provides: org.kde.plasma.launchermenu` (`shellcorona.cpp:2960`).
  - **`tests/vm/iconsheet.py`:** `--text #RRGGBB --report OUT.json [--sheet OUT.png] NAME...`.
    - It runs inside the session with the KDE platform theme and sets the application palette's WindowText.
    - It renders each `QIcon.fromTheme(name)` at 48 px and reports `{name: [[r, g, b, count], …]}` for pixels with alpha ≥ 200, most common first.
    - `--sheet` lays the icons out in a labelled grid.

- [ ] **Step 1: Write the failing unit tests.**
  - `test_style_settings_follow_the_chart`: the exact `settings()` rows above, including `("plasmanotifyrc", "Notifications", "PopupTimeout", "6000")`.
  - `test_night_color_follows_the_power_popup`: `("kwinrc", "NightColor", "NightTemperature", "3400")`, `Active` `true`, `Mode` `DarkLight`.
  - `test_notify_flag_is_passed_when_asked`, in `test_kconfig.py`. The fake records ` notify` after the slot when `--notify` is given. A write under `KCONFIG_NOTIFY=1` is recorded with it; a write without it is not.
- [ ] **Step 2: Run the unit tests.** Run `tests/run`. Expected: FAIL.
- [ ] **Step 3: Write the failing VM checks** in `tests/vm/test_style.py`, class `Style`, using `first_install()`:
  - `test_plasma_style_is_ichor_system_wide`:
    - `kreadconfig6 --file plasmarc --group Theme --key name` → `ichor`
    - `/usr/local/share/plasma/desktoptheme/ichor/metadata.json` exists
    - `plasma-apply-desktoptheme --list-themes` contains `* ichor`
  - `test_notification_and_osd_keys`: the three `plasmanotifyrc` keys and the two `[OSD]` keys read back as written.
  - `test_night_color_is_on_at_3400`:
    - the three `kwinrc` keys read back as written
    - `busctl --user get-property org.kde.KWin /org/kde/KWin/NightLight org.kde.KWin.NightLight enabled` → `b true`
    - Do not assert `running` or the temperature; llvmpipe may report night light unavailable.
  - `test_power_actions_mark_and_osd_icons_are_ichor`: `kiconfinder6` of each of these starts with `/usr/local/share/icons/Ichor/symbolic/`:
    - `start-here-kde-symbolic`
    - `system-shutdown`, `system-reboot`, `system-suspend`, `system-lock-screen`, `system-log-out`
    - `audio-volume-low`, `audio-volume-high-symbolic`
    - `keyboard-layout`, `video-display-brightness`
  - `test_uncharted_icons_stay_papirus`: `kiconfinder6` of `system-suspend-hibernate`, `preferences-system-network` and `network-wireless-signal-good-symbolic` is non-empty and not under `Ichor/symbolic/`.
  - `test_glyphs_follow_the_palette`: `iconsheet.py --text #00ff00` reports the top colour of `ichor-bell` within 8 of (0, 255, 0). This proves the stylesheet rewrite, because the baked default is bone.
  - `test_state_colours_are_drawn_in`: in the same run, the top colour of `ichor-mic-off` is within 8 of fog (143, 133, 137), and `start-here-kde` has pixels within 10 of art (212, 42, 53).
  - `test_app_tiles_still_render_through_the_recolouring_path`: `com.spotify.Client` has pixels within 10 of art (the bead).
  - `test_second_install_keeps_plasmashell`:
    1. Record `pgrep -x plasmashell`.
    2. Run `run_install()`.
    3. The output contains `plasma style already applied to this session` and `ichor: session changed=0`, and the PID is the same.
  - `test_changed_style_is_reapplied_once`:
    1. `rm ~/.local/state/ichor/style.applied`, then `run_install()`. The output contains `plasma style applied to this session`. Plasmashell is back on D-Bus within 30 s (`busctl --user call org.kde.plasmashell /PlasmaShell org.freedesktop.DBus.Peer Ping`). The theme is still `ichor`.
    2. Run `run_install()` again. `session changed=0`.
- [ ] **Step 4: Run the VM checks.** Run `tests/run --vm`. Expected: the new `Style` checks FAIL.
- [ ] **Step 5: Implement the steps.**
  - **System step:**
    1. `python3 -m generate.plasmastyle --build "$work/ichor"`.
    2. `sync_dir_as_root "$work/ichor" /usr/local/share/plasma/desktoptheme/ichor "Ichor Plasma style"`.
    3. `apply_settings` on `--settings`.
    4. Write the stamp: `content_hash "$work/ichor"` together with the `--settings` and `--night-color` output, placed with `place_file` into `style.wanted`.
  - **30-look:** its stamp uses `content_hash` for `Ichor` and `cursor`.
  - **Session step.** It follows the 03b shape: `if` blocks only, never `&&` or `||` around step code (journal bash rules).
    - If the stamp is unchanged: call `ok "plasma style already applied to this session"`.
    - Otherwise:
      1. `KCONFIG_NOTIFY=1 apply_settings` on `--night-color`.
      2. `systemctl --user restart plasma-plasmashell.service`.
      3. Wait up to 30 s for `/PlasmaShell` to answer `Ping`; fail the step otherwise.
      4. Copy the stamp and call `changed "plasma style applied to this session"`.
- [ ] **Step 6: Run the tests.** Run `tests/run` and `tests/run --vm`. Expected: OK.
- [ ] **Step 7: Render the extensions sheet.**
  1. Inside the session on the test VM, run `iconsheet.py --sheet /tmp/icon-extensions.png` with the session palette over every `ichor-*` derived name.
  2. Fetch the file with a `vm.fetch(remote, local)` helper. Model it on `pull_cache`'s `ssh … cat`.
  3. Save it as `docs/icon-extensions.png`.
- [ ] **Step 8: Commit.** Message: "Install and apply the Ichor Plasma style, notifications, OSD and Night Color".

### Task 6: The glass measured on the VM

**Files:**
- Create: `tests/vm/pixels.py`, `tests/vm/probe.py`, `tests/vm/test_glass.py`
- Modify:
  - `tests/vm/vm.py`: add `windows_where`
  - `tests/vm/test_geometry.py`: import `Picture`, `channels`, `luminance` and `close_to` from `pixels`
  - The spec's "Known differences" section

**Interfaces:**
- Consumes: `generate.shadow.parse`/`alpha` (the tested CSS maths), `vm.kwin_script`, `vm.in_session`, `vm.shot`, `first_install`.
- Produces:
  - **`tests/vm/probe.py`:**
    - A frameless, maximised window titled `ichor-probe`, filled with `BACKDROP = QColor(110, 110, 110)`.
    - On the session bus it serves `org.ichor.Probe` at `/` with interface `org.ichor.Probe` and method `Report(s json)`. The method writes `{"seq": n, "windows": json}` to `/tmp/ichor-probe.json`.
  - **`vm.windows_where(condition: str) -> list[dict]`:**
    - It loads a KWin script that calls `callDBus("org.ichor.Probe", "/", "org.ichor.Probe", "Report", JSON.stringify(workspace.windowList().filter(w => CONDITION).map(w => ({id: String(w.internalId), caption: w.caption, x: w.x, y: w.y, width: w.width, height: w.height}))))`.
    - It waits for a new `seq` and returns the windows.
    - Plans 04b–04e reuse it for docks, the KRunner fork, Overview and the tabbox.

- [ ] **Step 1: Write the failing checks** in `tests/vm/test_glass.py`.
  - **Module setup:** `setUpModule` installs `python3-pyqt6` if missing, as 03b does, and starts the probe. `tearDownModule` stops it and closes the test notification.
  - **Shared checks:** a mixin `GlassChecks` with expected values computed from the spec:
    - glass = blend(crypt, 0.80, BACKDROP)
    - ring = blend(ivory, 0.08, glass)
    - highlight = blend(#ffffff, 0.04, glass)
    - `r` = `geometry.radius.osd`
    - shadow = `shadow.parse(tray.popup.shadow)`

    Each subclass sets `self.frame` (from `windows_where`), `self.edge` (`"top"` or `"bottom"`, whichever is away from the panel) and `self.picture` in `setUpClass`.

```python
def test_fill_is_crypt_glass_over_the_backdrop(self):
    # mean of a 40x2 patch centred on the frame, 4 px inside self.edge: every channel within 4 of glass
def test_ring_and_top_highlight(self):
    # the 40 px mean of the edge row is within 4 of ring; for edge "top" the next row is within 4 of highlight
def test_corners_are_the_ladder_radius(self):
    # for both corners on self.edge, rows k = 0..r-1 from the edge: the first column from the side whose luminance is
    # below the midpoint of ring and the pixel 1 px outside the frame is within 1 px of round(r - sqrt(r*r - (r - k - 0.5)**2))
def test_shadow_follows_the_chart_css(self):
    # seen = 1 - L(pixel) / L(BACKDROP) at 4, 12, 16 px beyond self.edge (centre x) and 4, 16, 32 px left of the frame
    # (centre y); expected = shadow.alpha(css, box, r, x, y) with the real frame box; delta 0.03

class Popup(GlassChecks, unittest.TestCase):    # activateLauncherMenu; condition "w.appletPopup"
class Toast(GlassChecks, unittest.TestCase):    # Notify with expire_timeout 0 (persistent, no critical strip);
                                                # condition "w.notification"; the new id is the one absent before
class Osd(GlassChecks, unittest.TestCase):      # showText ss keyboard-layout "English (US)" re-sent every 0.5 s while measuring;
                                                # condition "w.onScreenDisplay"
    def expected_shadow_box(self, side): ...    # tall-box profile (R2): the frame box stretched 10000 px away from the sampled
                                                # side, e.g. (x, y - 10000, x + w, y + h) for samples below
    def test_text_osd_is_48_high(self):         # frame height == notify.osd.height
    def test_level_bar_is_4_px_ivory_on_smoke(self):
        # after volumeChanged i 64: in the OSD frame, the band of rows whose mean is within 3 of ivory is exactly
        # notify.osd.level_bar.height rows; the pixel right of the fill, on the same rows, is within 3 of smoke
```

  - **Commands:**
    - Toast: `busctl --user call org.freedesktop.Notifications /org/freedesktop/Notifications org.freedesktop.Notifications Notify susssasa{sv}i ichor 0 "" Ichor glass 0 0 0`.
    - OSD: `busctl --user call org.kde.plasmashell /org/kde/osdService org.kde.osdService showText ss …` and `… volumeChanged i 64` (`plasma-workspace/shell/osd.h:33,46`).
    - Launcher: `busctl --user call org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell activateLauncherMenu`.
  - **Failure messages** name the surface, edge and point, so a panel-facing edge (Review Focus 5) shows up at once.
- [ ] **Step 2: Run the checks.** Run `tests/run --vm`. Expected: FAIL, because the probe and `windows_where` do not exist yet.
- [ ] **Step 3: Implement** `pixels.py` (moved, unchanged behaviour), `probe.py` and `windows_where`.
- [ ] **Step 4: Run the checks.** Run `tests/run --vm`. Expected: every check passes, or fails with a measured cause.
  - Fix a cause in the generator (Tasks 1–2) when the platform can do what the chart shows.
  - Otherwise record it as a Known difference with the measurement, the platform reason and the source line. The test then asserts what the platform does, citing that entry.
  - Ledger each cause.
- [ ] **Step 5: Record the Known differences in the spec**, each with its evidence:
  - **Toasts:** they are 340 px wide (Kirigami gridUnit 18 × 18 + the 2 × 8 margin), not 380. They sit 36 px from the screen edge, not 24/20, and the spacing between them is Plasma's (`notifications/global/Globals.qml:185-189`). There is no now-playing toast with a progress line.
  - **OSD:**
    - It is at least 286 px wide (`Osd.qml:25`).
    - Its icon is 32 px.
    - The value shows "64%" as a centred level-3 heading (`OsdItem.qml:33-35,105`).
    - With more than one display it shows a brightness text list instead of a bar (`osd.cpp:66-73`).
    - Its shadow is the tall-box profile; give the measured difference below it.
  - **Tooltip windows** carry the popup shadow, not `0 8 20 .6` (R2).
  - **PC3 menus and combo boxes** use the tooltip look (R4).
  - **The unchecked Plasma checkbox** is the button frame (R7).
  - **Hovering a switched-on Plasma toggle** shows the fog knob (R8).
  - **Every PC3 progress bar** is the 4 px ivory OSD bar (R3).
  - **The glass blur is global** (Better Blur DX strength 4 and noise 3, `desktop.html:343`). The per-surface 16 px and 18 px CSS blurs cannot differ.
  - **Popup contents** use the single 8 px margin (R1).
- [ ] **Step 6: Run everything.** Run `tests/run` and `tests/run --vm`. Expected: OK.
- [ ] **Step 7: Commit.** Message: "Measure the Plasma glass on a popup, a toast and the OSD".
