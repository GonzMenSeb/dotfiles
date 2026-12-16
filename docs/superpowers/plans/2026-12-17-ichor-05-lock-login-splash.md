# Ichor 05: Lock, Login and Splash Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** After `install` and a reboot, these match the chart's `#lock` section (`desktop.html:423-431`, mocks `:769-787`), and VM checks measure each against the chart's CSS:
- the login screen is SDDM with an Ichor theme
- the lock screen is Ichor QML
- the splash is the abyss, the mark and one arterial hairline, fading into the desktop in 300 ms

**Architecture:**
- **One shared QML kit** in `greeters/common/`, copied into each package together with a generated `Metrics.qml` singleton and baked assets:
  - the backdrop (the chart's `wallC` crop of the panorama, dimmed, with the grain tile and the overlay)
  - CSS-model text
  - the glass pill and the ghost buttons
  - glyph images
- **Generators turn `spec/surfaces/lock.json` into:**
  - the metrics
  - the glyph SVGs (04a's `symbolic.themed`)
  - the grain tile SVG
  - PNGs sampled from the chart's CSS shadows (04a's `shadow` and `png`)
  - the SDDM theme files and `/etc/sddm.conf.d` drop-in
  - the lock-screen `Plasma/Shell` package
  - the `Plasma/LookAndFeel` package with the splash
  - an `ichor_login` KWin effect that fades the splash window over the chart's 300 ms
- **Steps:**
  - `20-packages.sh` installs SDDM while Plasma is held, so the packages enter the versionlock on the first run.
  - `45-login.sh` switches the display manager at the next boot and places the theme, the drop-in, a system Bibata copy and a boot-time facts unit.
  - `46-lockscreen.sh` places the lock package and selects it by the mechanism Task 6 measures.
  - `47-splash.sh` places the Look-and-Feel package and the effect, and writes the `ksplashrc` and `kwinrc` keys.
- **The test bench logs in through the SDDM greeter over QMP** (pc-setup), because the VM's autologin belongs to Plasma Login Manager.

**Tech Stack:**
- bash steps; Python 3 stdlib generators and tests
- QML: Qt 6.12, `QtQuick.Effects`, and `Qt5Compat.GraphicalEffects` for the lock only
- SDDM 0.21 (`sddm-greeter-qt6`), kscreenlocker 6.8.4, ksplashqml 6.8.4, KWin scripted effects
- `rsvg-convert` (librsvg2-tools); QMP screendump, and ImageMagick on the host

**Spec:** `docs/superpowers/specs/2026-12-15-ichor-rice-design.md`. It binds the following:
- calls 6, 7, 9, 10, 13, 17, 20 and 21
- install flow steps 3 and 6
- Known differences 3
- "Left to the builder" (the lock-screen mechanism)

**Research:** `.superpowers/research/05-lock-login-splash.md`, cited "R §n". Upstream sources are at v6.8.4 (plasma-workspace, plasma-desktop, kscreenlocker, kwin, plasma-nm), SDDM v0.21.0, and Fedora f45 dist-git. The research names its clones.

**Chart:**
- `chart/desktop.html`:
  - `#lock` 423-431
  - `M.lockscr` 769-773, `M.sddm` 775-783, `M.splash` 785-787
  - `lkClock` 623
  - `wall`/`wallC` 547-549
  - `.grain` 122, `.glass` 124, `.btn` 179-185, `.lkd`/`.lks` 226-229
  - motion table 356
- `chart/wallpapers.html:83-100`

**Depends on** (check with `git grep` before starting; do not re-create any of these):
- **04a:**
  - `generate/shadow.py` (`parse`, `alpha`, `padding`) and `generate/png.py` (`encode`)
  - `generate/symbolic.py` (`themed`, `glyphs`, `derived`, `NAMES`)
  - `place_file` and `content_hash` in `lib/common.sh`
  - `KCONFIG_NOTIFY`
  - `tests/vm/pixels.py` (`Picture`, `channels`, `close_to`)
- **04b:**
  - `wallpapers/strata-pano.jpg`
  - `generate/panorama.py` (`Screen`, `canvas_rect`, `slice_svg`)
  - the `monitors.grain.*` entries
  - `kdeglobals AnimationDurationFactor=0.75`
- **04d:**
  - `fedora-vm key|pointer`, `vm.key`, `vm.pointer`, `vm.outputs`
  - `generate/qmlmetrics.py` (`singleton(name, values)`)
- **03b:** `fetch_pinned bibata-modern-classic` and `generate.look.settings()` rows for `kcminputrc Mouse cursorTheme/cursorSize`.

## Rulings

**Binding decisions from the brief:**

- **D9. Login is SDDM with a generated Ichor theme.**
  - `sddm`, `kde-settings-sddm` and `sddm-wayland-plasma` are installed explicitly. The last is pinned to plasma-workspace's installed EVR, because it only `Supplements:` (R §2.1).
  - `plasmalogin.service` is disabled before `sddm.service` is enabled. Both alias `display-manager.service`. Neither uses `--now`, so a running session is never stopped.
  - `/etc/sddm.conf.d/90-ichor.conf` selects `Current=ichor`.
  - The greeter gets a system copy of Bibata in `/usr/local/share/icons`, with `CursorTheme`/`CursorSize` in the drop-in.
  - **The "Ichor style it needs" is the theme's own:** the theme is QtQuick with baked glyphs and images. It loads no Plasma style, colour scheme or QQC2 style, because the `sddm` user has no `plasmarc` and its home is not ours to manage. Cost: none visible; the greeter draws only what the chart draws.
- **D10. The lock QML ships as a `Plasma/Shell` package.** Task 6 measures three ways of selecting it, in this order, and keeps the first that passes:
  - **K (scoped environment):** package `org.ichor.lockscreen`, holding only `metadata.json` and `contents/lockscreen/*`, with `X-Plasma-FallbackPackage` `org.kde.plasma.desktop`.
    - It lives in `/usr/local/share/plasma/shells/`.
    - It is selected only for the locker, by a user drop-in `plasma-kwin_wayland.service.d/ichor-lockscreen.conf` setting `Environment=PLASMA_DEFAULT_SHELL=org.ichor.lockscreen`.
    - kscreenlocker reads that variable (`ksl/settings/shell_integration.cpp:35-45`), and KWin hands the greeter its own startup environment (`kwin/src/wayland_server.cpp:618`).
    - plasmashell, its `plasma-org.kde.plasma.desktop-appletsrc` and the logout greeter keep `org.kde.plasma.desktop`.
    - It applies from the next login.
  - **C (complete copy):** `org.kde.plasma.desktop` is regenerated in full from `/usr/share/plasma/shells/org.kde.plasma.desktop` into `/usr/local/share/plasma/shells/` on every run, with `contents/lockscreen` replaced (spec "Left to the builder"). It keeps the id and the file names.
  - **A (new shell id):** `plasmashellrc [Shell] ShellPackage=org.ichor.lockscreen`. This is used only if K and C fail. Its consequences, which are handled in Task 6:
    - copy `plasma-org.kde.plasma.desktop-appletsrc` to the new name before the plasmashell restart
    - point 04b's reconcile and its tests at the name read from `plasmashellrc`

  The QML files are identical under all three, so Tasks 7-8 do not depend on the outcome.
- **D11.** `desktop.html`'s lock section (lock and login on Strata at 60 %) wins over `wallpapers.html`'s Eclipse/Monolith assignment. It is recorded in `spec/conflicts.json` with both sides cited.
- **D12-D15:** not in this plan (Herdr, Claude Code, Neovim, gnuplot).

**Settled by this plan** (the chart, then the spec, then the least surprising behaviour). Each has its cost if wrong:

- **R1. Sizes other than the chart's stage follow CSS at the real screen size.**
  - Rule: `top:` and `bottom:` stay in px from their edge, `left:50%` centres, and font sizes stay as drawn (124 px digits).
  - `wallC(w, h)` crops the panorama by the screen's aspect: centre x 2880, 1080 canvas units tall.
  - Cost: on tall screens, the lock, the login and the splash (top 130 px) sit high, not centred.
- **R2. Each screen shows its own `wallC` crop**, for both lock and login. This is the chart's helper for these surfaces, and it is the same on a single monitor as 04b's desktop slice.
  - Cost: secondary monitors do not continue the desktop panorama behind the lock.
- **R3. The grain is real**, on lock, login and splash.
  - It is a 160 px tile rendered from the chart's filter (`:122`), tiled from each screen's origin at 0.07.
  - It sits above the dimmed image and below the overlay, as the `.wall.grain::after` stacking draws it.
  - Cost: a 7 % noise the user might not want; one key in `Metrics`.
- **R4. The colon breathes from 100 to 45 % opacity, once a second** (`desktop.html:356`). That is one 1000 ms cycle, 500 ms down and 500 ms up, with `Easing.InOutSine`. The glow fades with the dots, because the CSS shadow belongs to the element.
  - Cost: if "once a second" meant each direction, the breath is twice as fast as intended.
- **R5. Minutes use the CSS gradient** `#a99ea2 → #6a6166` (`:227`), not the caption's "fog" (`:426`). The code wins, and this is recorded in `spec/conflicts.json`.
- **R6. Date formats** are Qt patterns that reproduce the chart's samples for Monday 2026-12-14 22:40:
  - lock: `dddd · d MMMM`, upper-cased by the font
  - login: `ddd d MMM · HH:mm`
  - Names follow the system locale; times are always 24 h.
  - Cost: in other locales the words change.
- **R7. Fingerprint wording.**
  - The lock hint is `<login name> · fingerprint or password` when kscreenlocker offers the fingerprint authenticator (`authenticator.authenticatorTypes & Fingerprint`), and `<login name> · password` otherwise.
  - The login name comes from `org.kde.coreaddons` `KUser.loginName`, lower-case as the chart writes "mendo".
  - Cost: machines without an enrolled reader differ from the chart's text. This goes under Known differences.
- **R8. Lock controls.**
  - `user` calls `SessionManagement.switchUser()`.
  - `moon` calls `suspend()`.
  - `power` opens a small glass menu above itself with "Restart" and "Shut down". Each row calls `requestReboot`/`requestShutdown` with `ConfirmationMode.Skip`, because the stock confirmation would sit under the locker.
  - Escape or a click outside closes the menu.
  - The menu uses the chart's menu (`menus.menu.*`, rows `menus.row.*`).
  - Cost: one click more than the chart implies.
- **R9. Keyboard and network on the lock.**
  - The keyboard layout always shows, as `shortName` upper-cased ("US"). With more than one layout, a click switches to the next.
  - The network glyph follows plasma-nm's `ConnectionIcon.connectionIcon` (`plasma-nm/libs/connectionicon.cpp:365-595`):
    - `network-wired-activated` gives `net`
    - `network-wireless-{80,100}` gives `wifi`; `{40,60}` gives `wifi2`; `{0,20}` gives `wifi1`
    - `network-mobile-*` gives `net`
    - anything else gives 04a's offline state, the `glyphs()` key whose `NAMES` holds `network-offline-symbolic`
  - The wired VM therefore shows `net` where the chart draws `wifi`.
  - If `org.kde.plasma.networkmanagement` cannot be imported in the greeter, a `Loader` leaves the slot empty, and the omission goes under Known differences.
- **R10. Login identity and actions.**
  - **Identity:**
    - The shown user is `userModel.lastUser`, or the first user if there is no last user.
    - The display name is `realName`, or `name` if that is empty.
    - The theme ships `faces/.face.icon`. When a user's `icon` equals that file's URL, the chart's drawn avatar shows; otherwise the user's photo shows inside the same rings.
  - **Other user** swaps the name line for a username field in the pill style, with placeholder "Username" (Breeze's word; the chart draws no such state).
  - **The session row:**
    - The label is the session `name`, plus " (Wayland)" when `type` is 2 (`WaylandSession`, `sddm/src/common/Session.h:33-37`) and the name has no parenthesis. This restores upstream's label, which Fedora strips (R §3.4).
    - The chevron opens a glass list of `sessionModel` in the menu style.
  - The power buttons call `sddm.suspend()`, `reboot()` and `powerOff()` without confirmation, as Breeze does.
- **R11. Bottom-left on the login screen is `<os-release ID> · <kernel major.minor>`.**
  - At every boot, a oneshot `ichor-greeter-facts.service`, ordered before `display-manager.service`, writes `/etc/ichor/greeter-facts.conf` (`[General] os=… kernel=…`).
  - The theme's `theme.conf.user` is a symlink to that file, so SDDM's `ThemeConfig` overlays it (`sddm/src/common/ThemeConfig.cpp:48`).
  - It is in `/etc`, not `/var`, so SELinux lets the greeter read it.
  - Cost: if "fedora" meant the host name, it still reads "fedora" on a default install, but not on a renamed host.
- **R12. Splash.**
  - The `Plasma/LookAndFeel` package `org.ichor.desktop` carries `contents/splash` and a `contents/defaults` mirroring the Ichor rows of 03b and 04a.
  - `install` writes only `ksplashrc [KSplash] Engine=KSplashQML, Theme=org.ichor.desktop`. It never applies the package's defaults, and it does not change `LookAndFeelPackage`.
  - The hairline fill is `160 × min(stage, 5) / 5`, tweened over `lock.splash.fade_duration`.
    - Windows exist before stages 1-3 (`ksplashqml/splashapp.cpp:67-74`).
    - Stage 6 is the last of `startPlasma`, `ksmserver` and `desktop` (`startplasma.cpp:698`, `ksmserver/server.cpp:626`, `shellcorona.cpp:1540`), and it quits at once (`splashapp.cpp:110-115`).
    - So the line visibly fills to 60, 80 and then 100 %, and leaves full.
  - The 300 ms fade is KWin's: an `ichor_login` scripted effect copies stock `login` (`kwin/src/plugins/login/package/contents/code/main.js`) with a raw `duration` taken from `lock.splash.fade_duration`. Raw durations are not scaled (`scriptedeffect.cpp:440-465`). Stock `login` would take `animationTime(500)` × 0.75 = 375 ms under 04b's factor.
  - `kwinrc [Plugins] loginEnabled=false, ichor_loginEnabled=true`.
  - Cost: the fill reflects Plasma's three visible steps, not continuous progress. This goes under Known differences.
- **R13. Multi-screen.**
  - **Lock:** every screen draws the backdrop and the clock. The pill, the hint and the corners show only on the screen under the pointer (kscreenlocker's `ActiveScreenMonitor`, as stock does).
  - **Login:** the UI is on `primaryScreen` only, and the others show the backdrop.
  - **Splash:** the same group on every screen.
- **R14. Unspecified states take the platform's behaviour in Ichor colours.**
  - A wrong password shakes the pill (8 px, 3 cycles, 300 ms) and clears it. The hint line shows the PAM or SDDM message in `alarm`.
  - The UI never idles away (the chart draws it shown). No caps-lock badge (not drawn).
  - Cost: the shake amplitude is invented.
- **R15. Drawing stays correct under the software scene graph.**
  - kscreenlocker forces `QT_QUICK_BACKEND=software` after a greeter crash (`ksldapp.cpp:198-206,408-410`).
  - Under `GraphicsInfo.api === GraphicsInfo.Software`, the digits draw flat in each gradient's middle colour and the pill draws its tint without backdrop blur.
  - Glows and shadows are PNGs in every backend.
- **R16. The lock's wallpaper plugin is `org.kde.color`** in abyss (`lock.wallpaper.floor_fill`), because the QML draws the backdrop. kscreenlocker's fallback theme then still shows on abyss.
- **R17. Test modules that reboot sort after `test_reliability`:** `test_screenlock.py`, `test_sddm.py`, `test_splash.py`. Modules before them keep their pre-reboot state (the probe in `/tmp`).

## Global Constraints

- **Values come from `spec/surfaces/*.json` entries through `load_surface`, or from `spec/tokens.json`.** Never from `derived`. Code holds only mappings and the platform constants it cites.
- **Fonts:** Geist from Fedora's `vercel-geist-fonts` (system-wide, so the `sddm` user sees it). Digits are Geist 200 (`Geist-ExtraLight.otf`) with `font.features: {"tnum": 1}`.
- **Text follows the CSS inline model:**
  - a line box of `font_size × line_height`, where the stage line height is `lock.stage.line_height` = 1.4 and the digits use `lock.clock.digits.line_height` = 0.9
  - the baseline at `(box − (ascent + descent)) / 2 + ascent`, with Geist's `FontMetrics`
- **Glyphs:** the chart's paths (`js_object("desktop.html", "I")`) on a 24 unit viewBox, round caps and joins. The stroke is 1.5 unless the chart says otherwise (avatar `user` 1.2, splash `mark` 1.1). They are baked to a fixed colour per use.
- **No RPM-owned file is edited.** Written paths:
  - `/usr/share/sddm/themes/ichor/`
  - `/etc/sddm.conf.d/90-ichor.conf`
  - `/etc/systemd/system/ichor-greeter-facts.service`
  - `/usr/local/libexec/ichor-greeter-facts`
  - `/etc/ichor/`
  - `/usr/local/share/icons/Bibata-Modern-Classic/`
  - `/usr/local/share/plasma/{shells,look-and-feel}/…`
  - `/usr/local/share/kwin/effects/ichor_login/`
  - user config through `kwriteconfig6`
  - `~/.config/systemd/user/plasma-kwin_wayland.service.d/`

  Every system path written is relabelled with `restorecon -R` when it changed.
- **A second `./install` changes nothing:** `system changed=0` and `session changed=0`, with no `dnf` transaction, no `systemctl enable/disable`, and no rewrite.
- **Bash:** `set -e` is ignored under `&&` and `||`. Steps and helpers run as plain statements and report through `ok`/`changed`. Messages that are not changes use `say`.
- **VM:**
  - Checks run only through `tests/run --vm`. One VM user at a time.
  - Everything the VM needs comes from this repo or pc-setup; pc-setup changes are committed and pushed there.
  - Lock and greeter pixels come from the QMP screendump (the default renderer, no `GL=1`).
- **Tolerances, stated in each test:**
  - flat fills within 3 per channel
  - blends over the backdrop within 4
  - the blurred glass within 6
  - box edges within 1 px
  - text boxes within 2 px
- **Comments only where essential.** Self-explanatory names.

## Review Focus

1. **`install` runs inside the session it is about to change:**
   - Plasma Login Manager keeps the running session. `plasmalogin.service` stays active until the reboot.
   - The lock change waits for the next login when the mechanism is K. This is reported with `ok`, not `changed`.
   - Pinned by `test_switch_never_stops_the_running_manager` (Task 4) and `test_session_step_reports_next_login_without_change` (Task 6).
2. **A user's own `/etc/sddm.conf` or a later drop-in selects another theme:**
   - Ichor does not fight it, and `install` says so once per run.
   - Pinned by `test_a_later_theme_choice_is_reported_not_overwritten` (Task 4).
3. **A kernel update after `install`:** the login corner shows the running kernel at the next boot. Pinned by `test_facts_follow_uname_and_os_release` (Task 4), and on the VM by `test_corner_names_the_running_kernel` (Task 5).
4. **A wrong password, then the right one, at both the lock and the greeter:**
   - It stays locked, or stays at the greeter.
   - The field clears and the message shows.
   - The right password then gets in.
   - Pinned by `test_4_wrong_password_keeps_the_greeter` (Task 5) and `test_27_wrong_password_keeps_it_locked` (Task 7).
5. **A click on the lock's power button:** a menu appears first, and nothing shuts down. Escape closes the menu, and "Restart" really restarts into the greeter. Pinned by `test_33_power_opens_a_menu_first` and `test_9_restart_from_the_lock_reaches_the_greeter` (Task 8).

---

## File Structure

- **Spec:**
  - `spec/surfaces/lock.json`: new entries
  - `spec/conflicts.json`: two entries
  - `generate/surfaces.py`: "once" and "twice" become 1 and 2
  - `spec/surfaces/geometry.json`: renormalised
- **`generate/greeter.py`:**
  - `crop(width: int, height: int) -> tuple[float, float, float, float]`
  - `reference_backdrop_svg(width: int, height: int, overlay: str) -> str`
  - `grain_svg() -> str`
  - `glyph(name: str, colour: str, stroke: float = 1.5) -> str`
  - `box_shadow_png(width: int, height: int, radius: float, css: str, fill: str | None = None) -> tuple[bytes, Margins]`
  - `network_glyph(connection_icon: str) -> str`
  - `QT_DATE_FORMATS: dict[str, str]`
  - `common_metrics() -> dict`, `lock_metrics() -> dict`, `login_metrics() -> dict`
  - `build_lockscreen(target: Path, shell_id: str) -> None`
  - `lock_settings() -> list[Setting]`
  - CLI `--lockscreen DIR --shell-id ID`, `--lock-settings`, `--reference-backdrop W H OVERLAY`, `--grain`
- **`generate/sddmtheme.py`:**
  - `THEME = "ichor"`
  - `build(target: Path) -> None`
  - `dropin() -> str`
  - `facts_unit() -> str`
  - CLI `--build DIR`, `--dropin`, `--facts-unit`
- **`generate/lookandfeel.py`:**
  - `PACKAGE_ID = "org.ichor.desktop"`
  - `splash_metrics() -> dict`
  - `defaults() -> str`
  - `build(target: Path) -> None`
  - `login_effect(target: Path) -> None`
  - `settings() -> list[Setting]`
  - CLI `--build DIR`, `--login-effect DIR`, `--settings`
- Modified:
  - `generate/symbolic.py`: `themed(inner, colour=None, stroke=None)`
  - `generate/panorama.py`: `slice_svg(..., dim: float = 1.0)`
- **QML:**
  - `greeters/common/`: `Backdrop.qml`, `CssText.qml`, `GlassPill.qml`, `GhostButton.qml`, `Glyph.qml`, `Shake.qml`, `GlassMenu.qml`
  - `greeters/lockscreen/`: `LockScreen.qml`, `LockClock.qml`, `LockCorners.qml`
  - `greeters/sddm/`: `Main.qml`, `Avatar.qml`, `SessionRow.qml`
  - `greeters/splash/Splash.qml`
  - `greeters/kwin-login/main.js` (template with `@FADE_MS@`)
- **systemd:** `systemd/ichor-greeter-facts` (script), `systemd/ichor-greeter-facts.service`
- **lib:**
  - `lib/common.sh`: `place_file_as_root SOURCE TARGET [MODE]`, `restore_labels PATH...`
  - `lib/display_manager.sh`: `switch_to_sddm`
  - `lib/greeters.sh`: `render_grain OUT_PNG`
- **Steps:**
  - `steps/system/20-packages.sh` (modified)
  - `steps/system/45-login.sh`
  - `steps/system/46-lockscreen.sh`, `steps/session/46-lockscreen.sh`
  - `steps/system/47-splash.sh`, `steps/session/47-splash.sh`
- **Unit tests:**
  - `tests/unit/test_lock_spec.py`
  - `test_greeter.py`
  - `test_sddmtheme.py`
  - `test_lookandfeel.py`
  - `test_display_manager.py`
  - `test_login_step.py`
  - `test_lockscreen_step.py`
  - `test_splash_step.py`
  - `test_greeter_facts.py`
- **VM tests:**
  - `tests/vm/vm.py`: `type_text`, `greeter`, `login`, `screendump`, `click`, `lock`, `is_locked`, `reboot(login=True)`
  - `tests/vm/greeters.py`: `reference_backdrop`, `blend`, `text_width`, `blurred_glass`
  - `tests/vm/test_sddm.py`, `test_screenlock.py`, `test_splash.py`
- **pc-setup:** `vm/fedora-vm` (`greeter`, `login`; `session` handles SDDM), `vm/test/login.sh`

---

### Task 1: Spec entries, grounding and conflicts

**Files:**
- Modify: `generate/surfaces.py`, `spec/surfaces/lock.json`, `spec/surfaces/geometry.json` (by `python3 -m generate.surfaces`), `spec/conflicts.json`
- Create: `tests/unit/test_lock_spec.py`

**Interfaces:**
- **Produces in `NUMBER_WORDS`:** `once: 1`, `twice: 2`.
  - After renormalising, `geometry.motion.lock_colon.period` (1, `desktop.html:356`) moves from `derived` to `entries`.
  - The colon's 100 and 45 % are already entries (`geometry.motion.lock_colon.opacity_from/to`).
- **Produces `lock.json` entries.** Each has `file`, `line` and the verbatim `snippet`:
  - `lock.clock.date.sample` = `"Monday · 14 December"` (`:623`)
  - `lock.login.date.sample` = `"Mon 14 Dec · 22:40"` (`:776`)
  - `lock.login.session_row.other_user` = `"Other user"` (`:781`)
  - `lock.login.corner_left.separator` = `" · "` (`:783`, `fedora · 6.12`)
  - `lock.login.background_key` = `"background="` (`wallpapers.html:84`). The theme.conf key is this value without its `=`.
- **Produces `spec/conflicts.json` entries** (`topic`, `sides[file,line,snippet,says]`, `ruling`):
  - `lock and login wallpaper`. Sides:
    - `desktop.html:429` "Lock and login sit on Strata darkened to 60%"
    - `desktop.html:769` `wallC(1280,720,.6)`
    - `wallpapers.html:92` `'lock screen'` (Eclipse)
    - `wallpapers.html:95` `'login'` (Monolith)

    Ruling: "D11: the Desktop tab's lock section governs; Strata for both".
  - `lock minutes colour`. Sides:
    - `desktop.html:426` "minutes fog"
    - `desktop.html:227` `linear-gradient(180deg,#a99ea2 0%,#6a6166 100%)`

    Ruling: "the code governs (R5)".

- [ ] **Step 1: Write the failing tests** in `tests/unit/test_lock_spec.py`:
  - `test_once_a_second_is_grounded`:
    - `load_surface("geometry")["geometry.motion.lock_colon.period"] == 1`
    - the key is absent from the `derived` list
  - `test_colon_fade_comes_from_the_motion_table`: from `load_surface("geometry")`, `geometry.motion.lock_colon.opacity_from` is 100, `opacity_to` is 45 and `period` is 1.
  - `test_qt_date_formats_reproduce_the_chart_samples`:
    - a test helper `qt_format(pattern, moment)` implements `dddd ddd d MMMM MMM HH mm` with English names
    - `qt_format(QT_DATE_FORMATS["lock"], datetime(2026, 12, 14, 22, 40)).upper() == sample.upper()`
    - the same holds for `"login"`, without upper-casing
  - `test_conflicts_d11_and_minutes_have_rulings`: both topics are present, each with at least 2 sides and a non-empty `ruling`.
  - `test_new_entries_are_grounded`: `value_grounded` is true for every key listed above.
- [ ] **Step 2: Run** `tests/run`. Expected: FAIL (keys missing, `QT_DATE_FORMATS` missing).
- [ ] **Step 3: Implement.**
  - Add the words, the entries and the conflicts.
  - Create `generate/greeter.py` with `QT_DATE_FORMATS = {"lock": "dddd · d MMMM", "login": "ddd d MMM · HH:mm"}` only.
  - Run `python3 -m generate.surfaces`.
- [ ] **Step 4: Run** `tests/run`. Expected: OK, including `test_spec.py::Surfaces::test_every_surface_entry_is_grounded`.
- [ ] **Step 5: Commit** "Lock spec: colon timing grounded, date samples, D11 and minutes conflicts".

### Task 2: The test bench logs in through the SDDM greeter

**Files:**
- Modify (pc-setup; commit and push there): `vm/fedora-vm`
- Create (pc-setup): `vm/test/login.sh`
- Modify: `tests/vm/vm.py`

**Interfaces:**
- **`fedora-vm greeter`:**
  - It waits up to 300 unpaused seconds for SSH and for `pgrep -x sddm-greeter-qt6`.
  - It then waits 3 more unpaused seconds.
  - It works under `GL=1`, because it does not read pixels.
- **`fedora-vm login`:**
  - runs `greeter`
  - types `$GUEST_PASSWORD` with Enter
  - waits up to 120 unpaused seconds for the user's `plasmashell`
  - on a miss, types once more and waits again
  - otherwise dies with "No Plasma session after the SDDM greeter"
- **`session`:** when `systemctl is-enabled sddm.service` prints `enabled` and there is no `plasmashell` for the user, it runs `login` before its existing wait. The PLM autologin script stays as it is.
- **`vm.py`:**
  - `type_text(text: str)`: Plan 06a's helper, with the same signature. Check `git grep -n 'def type_text' tests/vm/vm.py`, and create it here only if it is absent. It maps `a-z`, `0-9`, space, `.`, `-`, `/` and `\n` (`ret`) to qcodes sent with `vm.key("tap", …)`, and raises `ValueError` on anything else.
  - `greeter()`, `login()`
  - `screendump(path) -> Path` (the existing `screenshot` command)
  - `click(x, y)` (`fedora-vm pointer X Y click`, with no cursor read-back, so it works while locked)
  - `lock()`: `in_session("busctl --user call org.freedesktop.ScreenSaver /ScreenSaver org.freedesktop.ScreenSaver Lock")`, then it waits for `is_locked()` and `pgrep -x kscreenlocker_greet`, then 2 s
  - `is_locked() -> bool`: `GetActive` returns `b true`
  - `reboot(login=True)`: with `login=False`, it returns after `greeter()` and does not call `session()`

- [ ] **Step 1 (pc-setup): Write `vm/test/login.sh`.**
  - Fakes: `qmp` records the typed keys, and `guest` answers `pgrep` from a scripted sequence.
  - Cases:
    - one round types `fedora` and `ret` once when plasmashell appears after it
    - a missing session triggers exactly one retype
    - two misses exit non-zero with the message
    - `session` on an `enabled` sddm with no plasmashell calls `login`
    - `session` with plasmashell running types nothing
  - Run it. Expected: FAIL.
- [ ] **Step 2 (pc-setup): Implement, then run the test.** Expected: PASS. Commit "Log the test VM in through the SDDM greeter" and `git push`.
- [ ] **Step 3: Add the `vm.py` wrappers.** Run `tests/run --vm` from a reset. Expected: unchanged results, because PLM is still the display manager.
- [ ] **Step 4: Commit** "VM helpers: type, greeter, login, screendump, lock".

### Task 3: Shared greeter assets

**Files:**
- Modify: `generate/greeter.py`, `generate/symbolic.py`, `generate/panorama.py`, `tests/unit/test_symbolic.py`, `tests/unit/test_panorama.py`
- Create: `tests/unit/test_greeter.py`, `greeters/common/*.qml`

**Interfaces:**
- **`symbolic.themed(inner, colour=None, stroke=None)`:** a given `stroke` adds `stroke-width="<stroke>"` on the `<g>`. Every existing output is byte-identical.
- **`panorama.slice_svg(screen, primary, image, dim=1.0)`:** the image gets `opacity="<dim>"` when `dim != 1`. Output for the default is byte-identical.
- **`crop(width, height)`:**
  - It returns the image-pixel rectangle of `wallC(width, height)`:
    - `vw = slice_height × width / height`
    - `x = (centre − vw / 2) × s`, `y = 0`
    - `w = vw × s`, `h = slice_height × s`
  - `s` = the asset's width / `lock.wallpaper.image.width`.
  - Centre and slice height come from `lock.wallpaper.center_monitor_x_range` (the midpoint) and `lock.wallpaper.slice_height`.
- **`reference_backdrop_svg(width, height, overlay)`:** 04b's `slice_svg` for a lone screen at `dim = lock.lockscreen.wallpaper.opacity`, then an overlay `<rect>` filled with the `overlay` rgba. The VM checks render it.
- **`grain_svg()`:**
  - the chart's tile: `monitors.grain.tile_size`, `feTurbulence type=fractalNoise baseFrequency numOctaves stitchTiles=stitch`, `feColorMatrix values=monitors.grain.color_matrix`
  - full opacity; QML applies `lock.grain.opacity`
- **`glyph(name, colour, stroke)`:** `symbolic.themed(I[name], colour, stroke)` at 24 units.
- **`box_shadow_png(...)`:**
  - It renders a comma-separated CSS shadow list for a `width × height` box with `radius`, and an optional box `fill`, into an RGBA PNG with margins `shadow.padding`.
  - The first-listed shadow is drawn on top, as CSS paints it.
  - Each pixel's alpha is `shadow.alpha`.
  - Uses:
    - the colon dot: 7×7, r 3.5, fill art, `lock.clock.colon.dot_glow`
    - the glass pill's outer shadow: the `0 18px 44px -8px` part of `lock.glass.shadow`
    - the avatar's `0 20px 50px rgba(0,0,0,.7)`
- **`network_glyph(name)`:** R9's table.
- **`common_metrics()`:** `floor`, `grainOpacity`, `grainTile`, `cropCentre`, `cropSliceHeight`, `imageScale`, `glassFill`, `glassBorder`, `glassHighlight`, `glassBlur`, `glassSaturate`, `fontFamily`, `stageLineHeight`, and the ghost-button `width`, `height`, `radius` and `colour`.
- **`greeters/common`:**
  - `Backdrop.qml`: `property color overlay`. It draws the floor `Rectangle`, then the `Image` of the panorama with `sourceClipRect` from the crop formula (the same JS as `crop`), `opacity` and `smooth`, then a tiled grain `Image`, then the overlay.
  - `CssText.qml`: `cssSize`, `cssLineHeight`, `cssWeight`, `cssLetterSpacing`, `text`, `color`, with the baseline placed per Global Constraints.
  - `GlassPill.qml`:
    - `width`, `height`, `radius`, `fill`, `borderColor`, `ringWidth`, `ringColor`, `backdrop: Item`
    - the blur is a `ShaderEffectSource` of `backdrop` under the pill, then `MultiEffect { blurEnabled; blur; blurMax; saturation }`, masked to the pill
    - then the tint, the 1 px border, the 1 px top highlight, and the shadow PNG
    - R15 applies under the software backend
  - `GhostButton.qml`, `Glyph.qml` (`Image` of a baked SVG at `sourceSize`), `Shake.qml` (R14), `GlassMenu.qml` (R8 and R10 menus).

- [ ] **Step 1: Write the failing tests** in `tests/unit/test_greeter.py`, and the two additions:
  - `test_crop_of_a_1280x720_stage_is_wallC`: `crop(1280, 720)` == `(2880 − 960) × 0.75, 0, 1920 × 0.75, 810` for the 4320×1440 asset.
  - `test_crop_equals_04b_canvas_rect_for_a_lone_screen`: for 1920×1080, 2560×1080 and 1080×1920, `crop` equals `panorama.canvas_rect(Screen(0, 0, 0, w, h, 1), …)` × `s`.
  - `test_reference_backdrop_stacks_floor_image_grain_overlay`: in this order, with `opacity="0.6"` on the image and the overlay `rgba(6,5,6,.35)`.
  - `test_grain_tile_matches_the_chart_filter`: `baseFrequency="0.9"`, `numOctaves="2"`, `stitchTiles="stitch"`, the colour matrix string, and a size of 160.
  - `test_avatar_glyph_keeps_the_chart_stroke`: `glyph("user", "#d9cfcf", 1.2)` contains `stroke-width="1.2"` and `stroke="#d9cfcf"`.
  - `test_colon_glow_alpha_follows_the_css`: decode the PNG with `png.decode`. Then:
    - the alpha 7 px right of the dot's edge equals `round(255 × combined)` ±1, where `combined` comes from `shadow.alpha` of both shadows
    - the dot centre is `#d42a35` at 255
  - `test_network_glyph_table`: wired gives `net`; `network-wireless-100` gives `wifi`; `-60` gives `wifi2`; `-0` gives `wifi1`; `network-unavailable` gives the offline key.
  - `test_themed_stroke_is_optional`: `themed(x)` is unchanged; `themed(x, "#fff", 1.1)` has `stroke-width="1.1"`.
  - `test_slice_dim_defaults_to_the_04b_output`.
  - `test_metrics_read_only_entries`: every value in `common_metrics()` equals its `load_surface` entry.
- [ ] **Step 2: Run** `tests/run`. Expected: FAIL.
- [ ] **Step 3: Implement** the generators and the common QML.
- [ ] **Step 4: Run** `tests/run`. Expected: OK.
- [ ] **Step 5: Commit** "Greeter kit: backdrop crop, grain, glyphs and CSS-sampled shadows".

### Task 4: SDDM installed, selected and logging in

**Files:**
- Create:
  - `generate/sddmtheme.py`, `greeters/sddm/Main.qml`
  - `lib/display_manager.sh`, `lib/greeters.sh`
  - `steps/system/45-login.sh`
  - `systemd/ichor-greeter-facts`, `systemd/ichor-greeter-facts.service`
  - `tests/unit/test_sddmtheme.py`, `test_display_manager.py`, `test_login_step.py`, `test_greeter_facts.py`
  - `tests/vm/greeters.py`, `tests/vm/test_sddm.py`
- Modify: `steps/system/20-packages.sh`, `lib/common.sh`, `tests/unit/test_packages.py`

**Interfaces:**
- **`20-packages.sh`:** right after `hold_plasma_release`, call `ensure_rpms sddm kde-settings-sddm "sddm-wayland-plasma-$(rpm -q --qf '%{EVR}' plasma-workspace)"`. `apply_versionlock` then holds `sddm-wayland-plasma`, through `plasma_release`, from the first run.
- **`sddmtheme.build(target)`** writes:
  - `metadata.desktop`, `[SddmGreeterTheme]`: `Name=Ichor`, `Type=sddm-theme`, `MainScript=Main.qml`, `ConfigFile=theme.conf`, `Theme-Id=ichor`, `Theme-API=2.0`, `QtVersion=6`
  - `theme.conf`: `[General] background=strata-pano.jpg`
  - `theme.conf.user`: a symlink to `/etc/ichor/greeter-facts.conf`
  - `faces/.face.icon` (the `user` glyph, R10)
  - `strata-pano.jpg` (04b's asset)
  - `Main.qml`, the `common/` QML, `Metrics.qml` (`qmlmetrics.singleton("Metrics", login_metrics())`) and `qmldir`, `glyphs/*.svg`, `images/*.png`, `images/grain.svg`
- **`render_grain OUT_PNG`** (`lib/greeters.sh`): `ensure_rpms librsvg2-tools`, then `rsvg-convert` of `python3 -m generate.greeter --grain`. Every step that builds a greeter package calls it to put `images/grain.png` into the build before syncing. QtSvg cannot draw `feTurbulence`.
- **`place_file_as_root SOURCE TARGET [MODE]`:** `cmp`, then `as_root install -D -m MODE` (default 644), then `ok` or `changed`.
- **`restore_labels PATH...`:** `as_root restorecon -R PATH...` when `restorecon` exists.
- **`tests/vm/greeters.py`:**
  - `reference_backdrop(width, height, overlay) -> Picture`: renders `python3 -m generate.greeter --reference-backdrop W H OVERLAY` in the guest with `rsvg-convert` (and the grain), then pulls the PNG.
  - `blend(rgba: str, under: str) -> str`.
  - `text_width(text, size, weight) -> float`: an in-session PyQt6 `QFontMetricsF` probe for Geist.
  - Task 5 adds `blurred_glass`.
- **`dropin()`:** `[Theme]` with `Current=ichor`, `CursorTheme=` and `CursorSize=`. The cursor values come from `generate.look.settings()` rows `kcminputrc/Mouse`.
- **`facts_unit()`:** `[Unit] Description=Ichor login screen facts`, `Before=display-manager.service`; `[Service] Type=oneshot`, `ExecStart=/usr/local/libexec/ichor-greeter-facts`; `[Install] WantedBy=display-manager.service`.
- **`systemd/ichor-greeter-facts`:** it writes `[General]`, `os=<ID>` and `kernel=<major.minor of uname -r>` to `${ICHOR_FACTS:-/etc/ichor/greeter-facts.conf}`, reading `${ICHOR_OS_RELEASE:-/etc/os-release}`.
- **`switch_to_sddm`:**
  - If `systemctl is-enabled sddm.service` is `enabled` and `${ICHOR_DM_LINK:-/etc/systemd/system/display-manager.service}` resolves to `sddm.service`, it calls `ok "display manager: SDDM"`.
  - Otherwise it runs, as root, `systemctl disable plasmalogin.service` (only if enabled) and then `systemctl enable sddm.service`.
  - It checks the link and calls `changed "display manager: SDDM from the next boot"`, or errors naming the link target.
  - It never uses `--now`, `stop` or `start` for either manager.
- **`45-login.sh`:**
  - `sync_dir_as_root` the theme to `${ICHOR_SDDM_THEMES:-/usr/share/sddm/themes}/ichor`.
  - `place_file_as_root` the drop-in, the unit and the script (mode 755).
  - `sync_dir_as_root` Bibata from `fetch_pinned bibata-modern-classic` to `/usr/local/share/icons/Bibata-Modern-Classic`.
  - On a unit change: `daemon-reload`, `enable`, and `start` of `ichor-greeter-facts.service`.
  - `restore_labels` on what changed.
  - `switch_to_sddm`.
  - `say` a warning when `/etc/sddm.conf`, or a drop-in sorting after `90-ichor.conf`, sets `Current=` to another theme.
- **`Main.qml`** at this task: `Backdrop` with `lock.login.overlay.background`; the password `GlassPill` focused at load, wired to `sddm.login(user, password, sessionIndex)`; `Keys.onReturnPressed` submits.

- [ ] **Step 1: Write the failing unit tests:**
  - `test_sddm_packages_install_after_the_hold_and_before_the_lock`, in `test_packages.py`: in the fake-recorded `20-packages.sh`, the `dnf install` of `sddm-wayland-plasma-<EVR of plasma-workspace>` comes after the hold's versionlock write and before `apply_versionlock`.
  - `test_metadata_targets_qt6_and_main_qml`, `test_theme_conf_names_the_bundled_panorama`, `test_dropin_selects_ichor_and_the_03b_cursor`.
  - `test_facts_follow_uname_and_os_release`: a fake `uname` gives `6.17.7-300.fc45.x86_64` and the os-release fixture has `ID=fedora`, so the file reads `[General]\nos=fedora\nkernel=6.17\n`.
  - `test_switch_disables_then_enables_and_is_idempotent`: a fake `systemctl` keeps its state in JSON and logs calls.
    - First run: exactly `disable plasmalogin.service`, then `enable sddm.service`.
    - Second run: no calls besides `is-enabled`.
  - `test_switch_never_stops_the_running_manager`: no recorded call contains `--now`, `stop`, `start` or `restart` for a display manager.
  - `test_a_later_theme_choice_is_reported_not_overwritten`: a fixture `/etc/sddm.conf` with `Current=breeze` prints the warning and leaves the file's bytes alone.
  - `test_second_login_step_changes_nothing`: run the step twice with fakes (`sudo` runs its arguments; `restorecon`, `rsvg-convert` and `rpm` are fakes). The second run prints only `ok`.
- [ ] **Step 2: Run** `tests/run`. Expected: FAIL.
- [ ] **Step 3: Write the failing VM checks** in `tests/vm/test_sddm.py`, class `Sddm`, numbered:
  - `test_1_switched_for_the_next_boot`:
    - `systemctl is-enabled sddm.service` is `enabled` and `plasmalogin.service` is `disabled`
    - `plasmalogin.service` is still `active`, and its `ActiveEnterTimestamp` is earlier than the mtime of `/etc/sddm.conf.d/90-ichor.conf`
    - `dnf versionlock list` includes `sddm-wayland-plasma`
  - `test_2_reboot_shows_the_ichor_greeter`:
    - `vm.reboot(login=False)`, then `vm.screendump`
    - 24 points outside the UI boxes equal `greeters.reference_backdrop(1920, 1080, lock.login.overlay.background)` ±4
  - `test_3_greeter_uses_bibata_and_reads_its_facts`:
    - the `kwin_wayland` run by user `sddm` has `XCURSOR_THEME=Bibata-Modern-Classic` and `XCURSOR_SIZE=24` in `/proc/<pid>/environ`
    - `Bibata-Modern-Classic/cursors/left_ptr` exists under a directory of its `XDG_DATA_DIRS` (default `/usr/local/share:/usr/share`)
    - `/etc/ichor/greeter-facts.conf` matches `uname -r`
  - `test_5_password_logs_in`: `vm.login()` returns a session.
  - `test_6_no_denials`: `sudo ausearch -m avc -ts boot` finds nothing with `comm` `sddm*` or `kwin_wayland`.
- [ ] **Step 4: Run** `tests/run --vm`. Expected: FAIL.
- [ ] **Step 5: Implement**, then run both suites. Expected: OK.
  - If check 3 fails because the greeter compositor does not search `/usr/local/share`, place the system Bibata copy at `/usr/share/icons/Bibata-Modern-Classic` instead. No RPM owns that path. Record it in the ledger.
- [ ] **Step 6: Commit** "Login: SDDM with the Ichor theme, switched for the next boot".

### Task 5: The login screen as the chart draws it

**Files:** Create `greeters/sddm/Avatar.qml` and `SessionRow.qml`; modify `greeters/sddm/Main.qml`, `generate/greeter.py` (`login_metrics`), `tests/unit/test_greeter.py` and `tests/vm/test_sddm.py`.

**Interfaces:**
- **`login_metrics()`:** every `lock.login.*` value used below, as named keys: `dateTop`, `dateSize`, `columnTop`, `columnWidth`, `avatarSize`, `avatarRingInner`, `avatarRingInnerWidth`, `avatarRingOuter`, `avatarRingOuterWidth`, `nameSize`, `nameMarginTop`, `fieldMarginTop`, `fieldHeight`, `fieldRadius`, `fieldBorder`, `fieldRing`, `fieldRingWidth`, `placeholder`, `placeholderSize`, `submitSize`, `sessionRowMarginTop`, `sessionGap`, `sessionItemSize`, `cornerRight`, `cornerRightBottom`, `cornerLeft`, `cornerLeftBottom`, `cornerGap`, `otherUser`, `separator`.
- **The avatar** is a `Canvas`-free composition:
  - the CSS `radial-gradient(circle at 35% 30%, #3a0c12, #121014 70%)`, drawn as a `RadialGradient`. Its radius is 70 % of the farthest-corner distance from (35 %, 30 %).
  - the two spread rings, as `Rectangle` borders
  - the shadow PNG
  - the `user` glyph, 46 px at stroke 1.2
- **Layout** follows R1 from the column's `top`. **Date** uses `QT_DATE_FORMATS["login"]` and a `Timer` on the minute.
- **Bottom-left** is the `mark` glyph and `config.os + separator + config.kernel`. A missing value drops itself and its separator.
- **`greeters.blurred_glass(reference: Picture, box, fill) -> str`:**
  - It crops the reference backdrop around `box`, with a margin of 3 × `glassBlur`.
  - It applies ImageMagick `-gaussian-blur 0x<glassBlur>` on the host, then the CSS `saturate(<glassSaturate>)` matrix (Filter Effects 1, `feColorMatrix type=saturate`) in Python.
  - It returns `blend(fill, result)` at the box centre.

- [ ] **Step 1: Write the failing checks.**
  - Unit: `test_login_metrics_are_the_charts`: `fieldRing` is `rgba(212,42,53,.18)` and its width is 3; `columnTop` is 180; `avatarRingOuterWidth` is 7.
  - VM, in `test_sddm.py` (added before `test_5`; the reboot and screendump of `test_2` are kept as a class attribute). On 1920×1080, by R1, with the column centred at x 960:
    - `test_2a_avatar_rings`:
      - (960, 179), which is radius 57, is ox `#6e0f17` ±3
      - (960, 176), which is radius 60, is `blend(rgba(110,15,23,.25), backdrop under the avatar shadow)` ±4, where the shadow alpha comes from `shadow.alpha`
      - (930, 236), inside the disc and left of the glyph, is the radial gradient's CSS value there ±4
    - `test_2b_field_box_and_focus`:
      - the field's top edge is at 364.8 ±1 and its height is 44
      - the ring row 2 px above the top edge is `blend(rgba(212,42,53,.18), backdrop)` ±4
      - the submit circle's centre minus 10 px in x is blood `#a3121f` ±3
      - the interior at (field left + 60, centre) equals `greeters.blurred_glass(...)` ±6
    - `test_2c_name_and_session_row`: the ivory run of the name lies in the row band 312–343 ±2. Fog pixels exist in the session band, starting at 426.8 ±2, on both sides of x 960.
    - `test_2d_corners`:
      - three 34×30 ghost-button boxes end at x 1892 and bottom 1058, with ≥ 6 bone pixels each
      - the mark plus text box starts at x 28, its bottom at 1054 ±2
    - `test_corner_names_the_running_kernel`:
      - the fog run after the 16 px mark in the bottom-left box (saved from `test_2`) has the width of `text_width("fedora · " + <major.minor of uname -r>, 12, 400)`, ±3
      - an in-session `sddm-greeter-qt6 --test-mode --theme /usr/share/sddm/themes/ichor`, run for 5 s, prints no `qml` warning naming the theme
    - `test_4_wrong_password_keeps_the_greeter`:
      - `vm.type_text("wrong\n")`; after 4 s there is no plasmashell
      - the field's text region holds no bone pixels
      - the hint row shows alarm `#ff4545` pixels ±3
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `tests/run` and `tests/run --vm`. Expected: OK.
- [ ] **Step 5: Commit** "Login screen: avatar, name, focused field, sessions and corners as drawn".

### Task 6: Lock-screen mechanism, measured (D10)

**Files:**
- Create:
  - `greeters/lockscreen/LockScreen.qml` (backdrop and a working pill only)
  - `steps/system/46-lockscreen.sh`, `steps/session/46-lockscreen.sh`
  - `tests/unit/test_lockscreen_step.py`, `tests/vm/test_screenlock.py`
- Modify: `generate/greeter.py` (`build_lockscreen`, `lock_settings`, `lock_metrics` stub, CLI)

**Interfaces:**
- **`build_lockscreen(target, shell_id)`:**
  - `metadata.json`: `{"KPackageStructure": "Plasma/Shell", "KPlugin": {"Id": shell_id, "Name": "Ichor lock screen"}, "X-Plasma-APIVersion": "2", "X-Plasma-FallbackPackage": "org.kde.plasma.desktop"}`. This file is used for K and A.
  - `contents/lockscreen/`: `LockScreen.qml`, `common/`, `Metrics.qml`, `qmldir`, assets.
  - The QML honours kscreenlocker's contract:
    - root properties `viewVisible`, `notification`, `locked`
    - signals `clearPassword()` and `notificationRepeated()`
    - `authenticator.respond(text)` and `startAuthenticating()`
    - `Qt.quit()` on `authenticator.succeeded`
    - Read the contract from `plasma-desktop/desktoppackage/contents/lockscreen/LockScreenUi.qml` and `MainBlock.qml` at v6.8.4.
- **`lock_settings()`:** `kscreenlockerrc Greeter WallpaperPlugin=org.kde.color`, and `kscreenlockerrc Greeter/Wallpaper/org.kde.color/General Color=6,5,6` (R16, from `lock.wallpaper.floor_fill`).
- **K's system step:**
  - `sync_dir_as_root` to `/usr/local/share/plasma/shells/org.ichor.lockscreen`
  - `place_file` of the drop-in `~/.config/systemd/user/plasma-kwin_wayland.service.d/ichor-lockscreen.conf` (`[Service]`, `Environment=PLASMA_DEFAULT_SHELL=org.ichor.lockscreen`), then `systemctl --user daemon-reload` on a change
  - `apply_settings`
- **K's session step:**
  - If the running `kwin_wayland`'s environ has the variable: `ok "lock screen: Ichor"`.
  - Otherwise: `ok "lock screen: Ichor from the next login"`.
  - It never changes anything live.
- **C's system step:** copy `/usr/share/plasma/shells/org.kde.plasma.desktop` into a temp dir, replace `contents/lockscreen` with the build, and `sync_dir_as_root` it to `/usr/local/share/plasma/shells/org.kde.plasma.desktop`. No session step is needed.
- **A** (only if K and C fail): as in D10, with the appletsrc copy, the plasmashell restart in the session step (stamp-gated), and 04b's name lookup.

- [ ] **Step 1: Write the failing unit tests:**
  - `test_package_metadata_is_a_shell_with_the_desktop_fallback`.
  - `test_lockscreen_qml_keeps_the_kscreenlocker_contract`: a text check of `LockScreen.qml` for `viewVisible`, `clearPassword`, `notificationRepeated`, `authenticator.respond` and `Qt.quit()`.
  - `test_lock_settings_floor_is_abyss`.
  - `test_session_step_reports_next_login_without_change`: a fake `/proc` environ without the variable yields `ok … from the next login`, and the tally has no `changed`.
  - `test_second_lockscreen_step_changes_nothing`.
- [ ] **Step 2: Run** `tests/run`. Expected: FAIL. Then implement K and run again. Expected: OK.
- [ ] **Step 3: Write the VM checks** in `tests/vm/test_screenlock.py`.
  - The module has one class, `ScreenLock`, with numbered tests, so the order is fixed: `1x` for this task, `2x` for Task 7, `3x` and `9` for Task 8.
  - `setUpClass` runs `first_install()`, then moves the pointer to the primary's centre (`vm.pointer`), then `vm.reboot()`, because K applies from the next login.
  - `test_10_lock_loads_the_ichor_qml`:
    - `vm.lock()`, then `vm.screendump`
    - 24 points outside the UI boxes of Tasks 7 and 8 equal `reference_backdrop(…, lock.lockscreen.overlay.background)` ±4
    - `journalctl --user -b` has no `Failed to load lockscreen QML`
  - `test_11_password_unlocks`: `vm.type_text("fedora\n")`; within 10 s, `is_locked()` is false and `kscreenlocker_greet` is gone.
  - `test_12_plasmashell_keeps_its_shell`:
    - `plasmashellrc [Shell] ShellPackage` is empty or `org.kde.plasma.desktop`
    - plasmashell's environ has no `PLASMA_DEFAULT_SHELL`
    - `ls ~/.config/plasma-*-appletsrc` lists only `plasma-org.kde.plasma.desktop-appletsrc`
    - 04b's panel dump still holds one panel per screen
  - `test_13_second_install_changes_nothing`: `system changed=0` and `session changed=0`.
- [ ] **Step 4: Run** `tests/run --vm` with K. If any check fails:
  - Record the failing check and the evidence in the ledger.
  - Switch the step to C, and run again.
  - If C fails, switch to A with its consequences handled, and run again.
  - Keep the first mechanism that passes. Delete the other branches' code, and add the result to the Rulings section of this plan.
- [ ] **Step 5: Commit** "Lock screen: Ichor QML through a shell package, chosen by measurement".

### Task 7: The lock screen as the chart draws it

**Files:**
- Create: `greeters/lockscreen/LockClock.qml`
- Modify: `greeters/lockscreen/LockScreen.qml`, `generate/greeter.py` (`lock_metrics`), `tests/unit/test_greeter.py`, `tests/vm/test_screenlock.py`

**Interfaces:**
- **`lock_metrics()`:** `clockTop`, `dateSize`, `dateWeight`, `dateTracking` (0.34 × 12), `digitsGap`, `digitsMarginTop`, `digitSize`, `digitWeight`, `digitLineHeight`, `digitTracking` (−0.035 × 124), the hour stops (3) and minute stops (2), `colonGap`, `colonFrom` (1.0), `colonTo` (0.45), `colonPeriod` (ms, from `geometry.motion.lock_colon.period`), `hairlineWidth`, `hairlineMarginTop`, `hairlinePeak`, `pillTop`, `pillWidth`, `pillHeight`, `pillRadius`, `pillPaddingLeft`, `pillPaddingRight`, `pillGap`, `pillFill`, `maskSize`, `maskTracking`, `maskColour`, `submitSize`, `submitColour`, `hintMarginTop`, `hintSize`, `hintColour`, `alarm`.
- **`LockClock.qml`:**
  - the date line: `CssText`, upper-case, with left padding = `dateTracking`
  - a `Row` of hours, the colon column (two glow PNGs in a `Column`, spacing `colonGap`) and minutes
  - the digits filled by `Qt5Compat.GraphicalEffects.LinearGradient { source: digits }`, vertical, over the 111.6 px line box (R15 flat fallback)
  - the hairline as a `Rectangle` with a horizontal three-stop gradient
  - the colon `SequentialAnimation` (R4)
- **The pill:**
  - `TextInput` with `echoMode: TextInput.Password`, `passwordCharacter: lock.password.text.mask_glyph`, letter spacing and colour bone
  - the blood submit with the `chev` glyph
  - the hint (R7)
  - `Shake` on `authenticator.failed`
  - `notification` text in `alarm` replaces the hint while set

- [ ] **Step 1: Write the failing checks.**
  - Unit: `test_lock_metrics_are_the_charts`:
    - `digitTracking` == −4.34 ±0.001
    - `colonPeriod` == 1000
    - `hairlineWidth` == 170
    - `pillFill` == `rgba(18,16,20,.7)`
  - VM, in `ScreenLock`:
    - `test_20_lock` locks and keeps a screendump and `reference_backdrop` as class attributes. The checks up to `test_25` read them.
    - Positions follow R1 on the primary from `vm.outputs()`, with x centre = width / 2.
    - `test_21_colon_dots_sit_where_the_css_puts_them`:
      - the red-dominant blob centres are at (cx, 206.1) and (cx, 235.1) ±1
      - date line 16.8, row top 164.8, digit box 111.6
    - `test_22_colon_breathes`:
      - 8 screendumps over 2 s
      - the dot-centre red channel spans at least half of the difference between `blend(art, backdrop)` at opacity 1 and at 0.45
      - the maximum is within 6 of the opacity-1 value
    - `test_23_hours_follow_their_gradient`: in the hours box, for each row whose brightest pixel exceeds the backdrop by 40, that pixel is within 10 of the CSS gradient's value at that row.
    - `test_23_minutes_are_darker_than_hours`: the brightest pixel in the minutes box is ≤ `#a99ea2` + 6 per channel.
    - `test_24_hairline`: the redder of rows 300 and 301 (top 300.4) is `blend(rgba(212,42,53,.85), backdrop)` ±4 at cx, and is the backdrop ±4 at cx ± 90.
    - `test_25_pill_box_fill_and_submit`:
      - the top edge is at 430 and the height 44, ±1; the width is 320 ±1
      - the interior is `blurred_glass` ±6
      - the submit is blood ±3 at its centre − (10, 0)
    - `test_26_typing_shows_one_mask_dot_per_key`: `vm.type_text("abc")`, then a new screendump. It shows three bone runs on the pill's centre row, with starts `text_width("•", 15, 400) + 4` apart ±1. Then `vm.key("tap", "backspace")` three times.
    - `test_27_wrong_password_keeps_it_locked`: `vm.type_text("wrong\n")`; after 4 s `is_locked()` is true, the pill text region holds no bone, and alarm pixels show in the hint row.
    - `test_28_hint_names_the_login_user`: the hint box's fog run width equals `text_width("fedora · password", 11.5, 400)` ±3. The VM has no fingerprint reader.
    - `test_29_password_unlocks`, as in `test_11`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `tests/run` and `tests/run --vm`. Expected: OK.
- [ ] **Step 5: Commit** "Lock screen: the breathing clock, the hairline and the glass field as drawn".

### Task 8: Lock corners: keyboard, network and power

**Files:** Create `greeters/lockscreen/LockCorners.qml`; modify `LockScreen.qml`, `generate/greeter.py` (corner metrics, `network_glyph` table emitted into `Metrics`) and `tests/vm/test_screenlock.py`.

**Interfaces:**
- **Bottom-left** (left 28, bottom 24, gap 18, fog 12 px): the `kbd` glyph at 15, the layout label (R9), then the network glyph at 15, through a `Loader` of a component importing `org.kde.plasma.networkmanagement as PlasmaNM` (`PlasmaNM.NetworkStatus`, `PlasmaNM.ConnectionIcon`; read `plasma-nm/applet/contents/ui/main.qml` at v6.8.4). The keyboard comes from `org.kde.plasma.workspace.keyboardlayout` as stock uses it.
- **Bottom-right** (right 28, bottom 20, gap 6): three `GhostButton`s with `user`, `moon` and `power` at 16, from `org.kde.plasma.private.sessions` `SessionManagement` (R8). Each is visible only when its `can*` is true.
- **The power menu:** a `GlassMenu` anchored above the button, with rows `restart`/"Restart" and `power`/"Shut down".

- [ ] **Step 1: Write the failing VM checks** in `ScreenLock`. `test_30_lock` locks and takes a screendump, and `test_35_unlock` types the password:
  - `test_31_left_corner_shows_layout_and_wired_network`:
    - the `kbd` box at (28, H−24−15) has ≥ 8 fog pixels ±10
    - the text after it is ≥ 1 fog run
    - the network box compares to an in-guest `rsvg-convert` of `glyph("net", fog)` at 15 px over the backdrop, with mean abs diff ≤ 8
  - `test_32_right_corner_has_three_ghost_buttons`: three 34×30 boxes ending at x W−28 and bottom H−20, each with ≥ 6 bone pixels.
  - `test_33_power_opens_a_menu_first`:
    - `vm.click` on the power button's centre
    - after 1 s, `is_locked()` is still true and the VM is up
    - a glass menu with two rows shows above the button: two ivory or bone text runs 28 px apart ±1
    - `vm.key("tap", "esc")` closes it, and the area equals the pre-click screendump ±4
  - `test_9_restart_from_the_lock_reaches_the_greeter`:
    - `vm.lock()`, click power, then the "Restart" row
    - within 120 s SSH drops, then `vm.greeter()` succeeds
    - `vm.login()` returns a session
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.** If the network import fails in the greeter (the `Loader` reports an error in the journal), keep the slot empty. Change the test to assert that the slot is the backdrop, and record the omission under Known differences (R9).
- [ ] **Step 4: Run** `tests/run --vm`. Expected: OK.
- [ ] **Step 5: Commit** "Lock corners: layout, network and a power menu that asks first".

### Task 9: Splash, the Ichor Global Theme package and the 300 ms fade

**Files:**
- Create:
  - `generate/lookandfeel.py`, `greeters/splash/Splash.qml`, `greeters/kwin-login/main.js`
  - `steps/system/47-splash.sh`, `steps/session/47-splash.sh`
  - `tests/unit/test_lookandfeel.py`, `tests/unit/test_splash_step.py`, `tests/vm/test_splash.py`

**Interfaces:**
- **`splash_metrics()`:** `background`, `markSize`, `markTop`, `hairlineWidth`, `hairlineHeight`, `hairlineRadius`, `hairlineMarginTop`, `track`, `fill`, `fadeMs`, `grainOpacity`.
- **`build(target)`:**
  - `metadata.json`: `{"KPackageStructure": "Plasma/LookAndFeel", "KPlugin": {"Id": "org.ichor.desktop", "Name": "Ichor"}, "X-Plasma-APIVersion": "2"}`
  - `contents/defaults`
  - `contents/splash/Splash.qml`, `Metrics.qml`, `qmldir`, `images/mark.svg` (`glyph("mark", bone, 1.1)`, bead kept), `images/grain.svg`

  `Splash.qml` is a root `Rectangle` in abyss with `property int stage`. It holds the grain, and the mark at `top` (R1), centred. The hairline track and its fill are `width: hairlineWidth × Math.min(stage, 5) / 5`, with a `Behavior` of `fadeMs`.
- **`defaults()`:** the rows the stock Breeze `defaults` carries (`kdeglobals KDE widgetStyle`, `General ColorScheme`, `Icons Theme`, `plasmarc Theme name`, `kcminputrc Mouse cursorTheme`, `kwinrc org.kde.kdecoration2 library/theme`, `ksplashrc KSplash Theme`). The values are read from `generate.look.settings()` and `generate.plasmastyle.settings()`; none is typed here.
- **`login_effect(target)`:** `metadata.json` (`KWin/Effect`, `Id` `ichor_login`, `X-Plasma-API` `javascript`, `EnabledByDefault` false) and `contents/code/main.js`. The latter is the template with `@FADE_MS@` replaced by `lock.splash.fade_duration`. The template is upstream's `fadeOut` path for windows whose `windowClass === "ksplashqml ksplashqml"`, with `duration: @FADE_MS@`.
- **`settings()`:** `ksplashrc KSplash Engine=KSplashQML`, `ksplashrc KSplash Theme=org.ichor.desktop`, `kwinrc Plugins loginEnabled=false`, `kwinrc Plugins ichor_loginEnabled=true`.
- **The system step** syncs the package to `/usr/local/share/plasma/look-and-feel/org.ichor.desktop` and the effect to `/usr/local/share/kwin/effects/ichor_login`, applies `settings()`, and writes the stamp `splash.wanted` (`content_hash` of both).
- **The session step:**
  - It acts only when the stamp differs: `unloadEffect s login`, `loadEffect s ichor_login`, `reconfigureEffect s ichor_login`, then it copies the stamp.
  - Otherwise it calls `ok`.

- [ ] **Step 1: Write the failing unit tests:**
  - `test_fade_is_the_charts_300_ms_and_unscaled`: `main.js` contains `duration: 300` and no `animationTime(`.
  - `test_splash_fill_reaches_full_before_stage_six`: the QML text contains `Math.min(stage, 5) / 5`, and `splash_metrics()["hairlineWidth"] == 160`.
  - `test_defaults_mirror_the_other_plans_rows`: each `defaults()` value equals the corresponding `look`/`plasmastyle` row.
  - `test_settings_select_the_package_and_swap_the_effect`.
  - `test_second_splash_step_changes_nothing`, and `test_session_step_swaps_effects_once` (fake `busctl` records the calls).
- [ ] **Step 2: Run** `tests/run`. Expected: FAIL.
- [ ] **Step 3: Write the failing VM checks** in `tests/vm/test_splash.py`, class `Splash`:
  - `test_effects_swapped`: `isEffectLoaded ichor_login` is `b true` and `login` is `b false`.
  - `test_test_mode_fills_in_three_steps`:
    - start `ksplashqml --test org.ichor.desktop` in the session
    - `vm.shot` at 1, 3 and 5 s
    - in the hairline row at y = 130 + 64 + 34, the arterial run's length is 96, 128 and 160 ±2 (stages 3, 4 and 5). The 64 px inline-block mark fills its own line box, because its half-height exceeds the 13 px / 1.4 strut on both sides.
    - the track remainder is `#1a171b` ±3
  - `test_test_mode_draws_the_mark_on_grained_abyss`:
    - the 64 px box at (cx − 32, 130) compares to an in-guest render of `images/mark.svg` at 64 over the rendered grain-on-abyss, with mean abs diff ≤ 6
    - a 100×100 patch at (40, H − 140) has a mean equal to the grain-on-abyss render's mean ±2
  - `test_real_login_loads_the_ichor_splash`:
    - write a test-only drop-in `plasma-ksplash.service.d/zz-ichor-test.conf` with `Environment=QT_LOGGING_RULES=org.kde.plasma.ksplashqml.debug=true`, then `vm.reboot()`
    - the journal holds `Loading` with `org.ichor.desktop/contents/splash/Splash.qml` and five `Loading stage` lines
    - record the stage times in the test output
    - remove the drop-in
- [ ] **Step 4: Run** `tests/run --vm`. Expected: FAIL. Implement, then run both suites. Expected: OK.
- [ ] **Step 5: Commit** "Splash: abyss, mark and a filling hairline, fading out in the chart's 300 ms".

### Task 10: Reliability and the record

**Files:** Modify `tests/vm/test_splash.py` (a class `TrailingReliability`, which sorts after `Splash` and so runs last of the three rebooting modules), `docs/superpowers/specs/2026-12-15-ichor-rice-design.md` (Known differences) and `docs/superpowers/journal.md`.

- [ ] **Step 1: Write the failing checks:**
  - `test_no_cores_and_no_qml_errors`:
    - `coredumpctl list --since today` has no `sddm-greeter-qt6`, `kscreenlocker_greet` or `ksplashqml`
    - `journalctl -b` (system, for the greeter) and `journalctl --user -b` have no line naming `sddm/themes/ichor`, `org.ichor.lockscreen`, `org.ichor.desktop` or `plasma/shells/org.kde.plasma.desktop` (if C won) together with `Error`, `TypeError`, `ReferenceError` or `is not defined`
  - `test_no_denials_since_boot` for `sddm*`, `kwin_wayland`, `kscreenlocker_greet` and `ichor-greeter-facts`.
  - `test_full_second_install_is_silent`: `system changed=0`, `session changed=0`, unchanged `dnf history` length, and no `systemctl enable` in `journalctl -b _COMM=systemctl`.
- [ ] **Step 2: Run** `tests/run --vm` from a reset. Expected: OK.
- [ ] **Step 3: Record under Known differences:**
  - Replace item 3: the lock-screen file lives in the `Plasma/Shell` package `<id>`, selected by `<mechanism>`, not in the Global Theme. Plasma 6.8 has no lock slot in a look-and-feel package (`lookandfeel.cpp:20-50`).
  - Add:
    - the lock hint names fingerprint only where a reader is available (R7)
    - the splash fill follows Plasma's three visible steps (R12)
    - and, only if they happened: the network glyph omitted (R9), the Bibata path moved (Task 4), mechanism A's shell id (Task 6)
- [ ] **Step 4: Update the journal:**
  - checklist line 05 done
  - D9-D11 outcomes and R1-R17 under "Decisions made on the user's behalf"
  - the VM fact that reboots now log in through SDDM over QMP

  Then delete the ledger.
- [ ] **Step 5: Commit** "Lock, login and splash: reliability checks and the record".
