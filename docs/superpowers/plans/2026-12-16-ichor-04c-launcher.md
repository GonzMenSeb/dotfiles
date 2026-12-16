# Ichor 04c: Kickoff and KRunner Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The mark opens an Ichor launcher (forked Kickoff) and Meta opens an Ichor KRunner (forked, built from Plasma 6.8.4's source). Both draw the chart's launcher section (desktop.html:383-669) and are measured on the VM against `spec/surfaces/launcher.json`.

**Architecture:**
- `generate/launcher.py` turns `launcher.json`, `bar.json` and `tokens.json` into:
  - a QML `Chart` singleton for each fork
  - baked SVG glyphs and tiles
  - the `krunnerrc` settings rows
  - the Qt key codes for the shortcuts
- **Kickoff fork:** a pure QML plasmoid package, `plasmoids/org.ichor.launcher`, with nothing to compile (design call 16). The system step stages it together with the generated files into `~/.local/share/plasma/plasmoids/org.ichor.launcher`.
- **KRunner fork:** the RPM `ichor-krunner`, made by `build_package` from the pinned plasma-workspace 6.8.4 tarball:
  - CMake configures only the tarball's `krunner/` directory, through an overlay `CMakeLists.txt`.
  - It installs `/usr/bin/ichor-krunner` and nothing else.
  - A patch to `RunCommand.qml`, plus overlay QML, draws the chart.
- **Activation:** a user D-Bus service file for `org.kde.krunner` and a user unit. The session step:
  1. reloads the bus
  2. retires a stock krunner that already holds the name
  3. moves Meta to KRunner over D-Bus

**Tech Stack:** Python 3 stdlib, bash, QML (Plasma 6.8.4 / KF6 6.33 / Qt 6.12), CMake + ECM, rpmbuild through `build_package`, busctl, PyQt6 (VM-only fixtures), ImageMagick on the host for pixel reads.

**Spec:** `docs/superpowers/specs/2026-12-15-ichor-rice-design.md`. It rests on calls 9, 10 and 16, the anti-goal against touching RPM-owned files, and Known differences.

**Research:**
- `.superpowers/research/04-launcher.md`, cited below as "L §n"
- `04-plasma-style-icons.md` §5.2
- `04-bar-monitors.md` §3.2
- `look.json`: the desktop IDs and Icon= values in the last item, section A

**Depends on:** these plans are executed first.
- **Plan 04a** (`2026-12-16-ichor-04a-plasma-style.md`):
  - the glass comes from its `translucent/dialogs/background.svg`
  - both forks read that SVG's margins at runtime, so they hold whatever margins 04a draws
  - `place_file` and `content_hash DIR` in `lib/common.sh`
  - `tests/vm/pixels.py` (`Picture`, moved out of `test_geometry.py`)
  - `tests/vm/probe.py`, a frameless maximised `ichor-probe` window filled with `BACKDROP` (110,110,110)
  - `vm.windows_where(condition)`
- **Plan 04b** (`2026-12-16-ichor-04b-bar.md`):
  - it places `org.ichor.launcher` through `LAUNCHERS = ("org.ichor.launcher", "org.kde.plasma.kickoff")`
  - it sets `panel.floatingApplets = true`, which gives the popup the chart's gap and rounded top corners (04-plasma-style-icons §5.2)
  - `build_package` copies every non-spec package file to `SOURCES`
  - `package_key` appends the EVRs of the names in `packages/<name>/abi.rpms`
  - `wait_for_shell` in `lib/plasmashell.sh`
  - 04b never touches `~/.local/share/plasma/plasmoids/org.ichor.launcher`
- **Plan 04d** specifies the pc-setup command `fedora-vm key down|up|tap QCODE...` and `vm.key(action, *qcodes)`.
  - This plan runs before 04d and needs keys, so Task 3 builds them exactly to 04d's interface (its Task 1 Steps 1-2: `vm/test/qmp_input.sh` with a fake `qmp`, then `cmd_key`).
  - 04d then finds them done and adds only `pointer`.

## Rulings

Binding decisions made on the user's behalf (D1-D8, given to this plan):
- **D1:** Plasma style `ichor` is generated into `plasma/desktoptheme/ichor`, selected by `plasmarc [Theme] name`. It belongs to 04a; this plan only consumes it.
- **D2:** the 30 px auto-hiding bar, with Ichor plasmoids for the pager, clock, vitals and tray wrappers. It belongs to 04b; this plan supplies the launcher plasmoid it places.
- **D3:** one wallpaper sliced per screen. Not this plan.
- **D4:** Kickoff is forked as an Ichor QML plasmoid (design call 16). Implemented here (Tasks 2-3).
- **D5:** KRunner is forked: Plasma 6.8.4's krunner, built from its pinned source as `ichor-krunner`, started through a user-level D-Bus service file for `org.kde.krunner`, with the chart's QML. Implemented here (Tasks 4-6).
  - **Source evidence that krunner builds standalone:**
    - `plasma-workspace/krunner/` compiles three units: `main.cpp`, `view.cpp` and the generated `appadaptor`.
    - It includes only its own `view.h` and `appadaptor.h`.
    - It links only to targets exported by installed CMake packages (`krunner/CMakeLists.txt:21-33`):
      - `Qt::Quick`, `Qt::Widgets`
      - `KF6::KIOGui`, `KF6::I18n`, `KF6::DBusAddons`, `KF6::Crash`, `KF6::Runner`
      - `Plasma::PlasmaQuick`, `Plasma::Activities`
      - `PW::KWorkspace` (exported as `LibKWorkspace`, `libkworkspace/CMakeLists.txt:103-106`; shipped in `plasma-workspace-devel` as `%{_libdir}/cmake/LibKWorkspace/`, Fedora `plasma-workspace.spec` `%files devel`)
      - `LayerShellQt::Interface`
    - No krunner source includes a kworkspace header. The only top-level inputs are `PROJECT_VERSION` and the ECM modules.
    - No Fedora patch touches `krunner/` (Patch106/107 and 6601/6615/6819 hit contextmenu, sddm, libnotificationmanager and libtaskmanager).
    - **Verdict:** builds standalone through an overlay `CMakeLists.txt` that replaces `krunner/CMakeLists.txt`. Not compiled yet; Task 4 proves it with `tests/bench/prebuild`.
  - **Fallback** if the standalone configure fails: configure the whole tarball and build only `--target krunner`. This needs plasma-workspace's full builddep, which is slow but faithful. Write it into the ledger if used.
  - **Source pin:**
    - `https://download.kde.org/stable/plasma/6.8.4/plasma-workspace-6.8.4.tar.xz`
    - sha256 `3e2038802b7317ffdd11d43282e92447dd8586bb564561b95e3273879d27f918`
    - Its sha512 `97c945fe…171524a` equals Fedora's `sources` file for plasma-workspace-6.8.4-2.
  - **Activation evidence:**
    - **The user file wins.** dbus-broker loads `$XDG_DATA_HOME/dbus-1/services` before `XDG_DATA_DIRS` and ignores a later duplicate name (`dbus-broker src/launch/launcher.c:735-760,889-920`).
    - **KWin trusts the renamed binary as it trusted stock.** KWin 6.8.4 restricts privileged Wayland interfaces only for sandboxed clients (`kwin src/wayland_server.cpp:132-165`), so no desktop file is needed for `/usr/bin/ichor-krunner`.
    - **The shortcut path reaches it.** KGlobalAccel's `_launch` runs `ApplicationLauncherJob` (`kserviceactioncomponent.cpp:58`). The stock `org.kde.krunner.desktop` is `DBusActivatable=True` (`org.kde.krunner.desktop.cmake:67`), so kio activates it over D-Bus (`kio kprocessrunner.cpp:110`, `dbusactivationrunner.cpp:24-37`) and the user file is honoured. No kglobalaccel desktop file is shipped.
- **D6:** forked Overview. Not this plan.
- **D7:** Alt+Tab switcher package. Not this plan.
- **D8:** one 14 px glass across the radius ladder. This plan uses `launcher.glass.radius` 14.

Rulings made by this plan:

1. **KRunner keeps its identity.** `KAboutData("krunner")` is unchanged. Only the executable is renamed. With `KDBusService`, that name yields the bus name `org.kde.krunner`, the app id `org.kde.krunner` (Better Blur DX treats it as a Plasma surface, look.json item 3), `krunnerrc` and the `krunner` i18n domain.
2. **Width and position follow the chart's text.** The text says "Center position, Plasma sets the width" (desktop.html:669), not the 620 px mock (`spec/conflicts.json` "krunner width", resolved by the same rule as "ui font size"). So:
   - `krunnerrc [General] FreeFloating=true`
   - the stock width of `gridUnit * 25`
   - the stock top offset of 1/3 of the available height (`view.cpp:100-108`)
   - the stock monitor, the active output
3. **KRunner shortcuts:**
   - `_launch` is exactly the chart's `Meta` and `Alt+Space` (`launcher.krunner.shortcut.*`). Stock Alt+F2 and Search are dropped.
   - plasmashell's `activate application launcher` loses every key KRunner now owns and keeps the rest (stock Alt+F1).
   - Both are set over D-Bus `setForeignShortcutKeys`.
   - The actionId has 4 fields (`kglobalacceld.cpp:89`). The friendly fields are empty so the names are not rewritten (`:375-379`).
4. **The KRunner field row has no buttons.** The chart draws no help, configure or pin button, so they are dropped. `?` still shows help, and the pinned state in `krunnerstaterc` keeps working. History stays, drawn with Ichor rows.
5. **KRunner groups are keyed by match id, so they don't depend on the language.**
   - `exec://` (services runner, `servicerunner.cpp:261`, unique ids) → `Applications`
   - `file://` (baloo, unique ids, `baloosearchrunner.cpp:146-157`) → `Files`, whichever of baloo's ten categories it came from
   - `krunner_systemsettings_` (`systemsettingsrunner.cpp:116`, mangled per `querymatch.cpp:52-65`) → `Settings`
   - Any other runner keeps its own category text as its header.
   - **Rows are ordered by group,** in the chart's order: Applications, Files, Settings, then the rest.
     - The stock model keeps only categories contiguous, ordered by each category's relevance (`krunner resultsmodel.cpp:55-70`). Baloo's Documents and Folders can therefore straddle the Settings block.
     - `ResultsList` uses one `KSortFilterProxyModel` (`org.kde.kitemmodels`) per group, with `filterRoleName: "matchId"` and the group's `filterRegularExpression`. The filter property exists in kitemmodels 6.33, `ksortfilterproxymodel.h:134-171`.
     - Each group has one header.
   - The runner set is stock.
6. **KRunner rows, from the chart's own rows:**
   - Applications: the current row is 48 px with a 30 px tile, a subtitle and the `Enter` kbd; other rows are 40 px with a 26 px tile.
   - Files: 36 px rows with the chart glyph by type (`folder` for directories, `image` for `image/*`, else `doc`) and the folder path (the match subtext) as kbd.
   - Settings: 36 px rows with the runner's theme icon at 16 px and the kbd `System Settings`.
   - Footer hints: `↑↓ move`, `Enter open`, `Tab next group`, then `KRunner` on the right. Tab moves to the next group.
7. **Tiles are drawn by the forks, with no bead.** The icon theme bakes a bead into every app tile (`generate/icons.py:63`). The chart puts it only on the selected pinned tile (desktop.html:653) and never in KRunner (661).
   - **Runner results** (KRunner, and Kickoff search): the `decoration` role is the icon-name string whenever the runner sets one (`runnerresultsmodel.cpp:261-264`, kicker `runnermatchesmodel.cpp:86-89`). It is looked up in `Chart.glyphByIcon`, built from `icontheme.APP_TILES`.
   - **All apps and pinned:** kicker's `AppsModel` returns a `QIcon` (`appsmodel.cpp:144-145`), so these key on the desktop ID from `favoriteId`, without any `applications:` prefix. The lookup is `Chart.glyphByDesktopId`, built from the candidates in ruling 8.
   - A hit draws the generated bead-less tile. A miss draws the theme icon.
   - Kickoff adds the bead on its current pinned cell only.
8. **Pinned apps are the chart's 12, in chart order.** Each slot is a `Kicker.SimpleFavoritesModel` with `maxFavorites: 1` over candidate desktop IDs. `refresh()` keeps the first valid ID (`simplefavoritesmodel.cpp:278-310`) and follows KSycoca, so apps installed later appear without a reinstall.
   - A slot whose app is not installed is not drawn; the grid closes up.
   - The pinned set is not user-editable (the chart draws no pin menu).
   - Candidate IDs, with evidence:

     | Chart app | Candidate desktop IDs | Evidence |
     |---|---|---|
     | Firefox | `org.mozilla.firefox.desktop` | Fedora 45 metadata `application(org.mozilla.firefox.desktop)`; Flathub uses the same ID |
     | Ghostty | `com.mitchellh.ghostty.desktop` | COPR spec, look.json A1 |
     | Dolphin | `org.kde.dolphin.desktop` | Fedora 45 metadata |
     | Code | `com.microsoft.VSCode.desktop`, `com.visualstudio.code.desktop` | Microsoft RPM 1.151 and Flathub, look.json A4 |
     | Slack | `com.slack.Slack.desktop`, `slack.desktop` | Flathub and Slack RPM, A5 |
     | Discord | `com.discordapp.Discord.desktop`, `discord.desktop` | Flathub and tarball, A6 |
     | Spotify | `com.spotify.Client.desktop` | Flathub, A7 |
     | Steam | `steam.desktop`, `com.valvesoftware.Steam.desktop` | Valve launcher; Flathub ID by convention, A8 |
     | Obsidian | `md.obsidian.Obsidian.desktop` | Flathub, A9 |
     | Kate | `org.kde.kate.desktop` | Fedora 45 metadata |
     | Monitor | `org.kde.plasma-systemmonitor.desktop` | Fedora 45 metadata |
     | Settings | `systemsettings.desktop` | Fedora 45 metadata |

9. **Kickoff body:**
   - **Height** is its content. Pinned (two rows), Recent (`launcher.kickoff.recent.count` rows) and the footer never scroll.
   - **All apps** (the header link) and **search results** replace the Pinned and Recent body at the same height and scroll inside it.
   - **All apps** is one alphabetical list in KRunner's 40 px app row style. `Pinned ‹` returns.
   - **Search** uses `Kicker.RunnerModel` (`mergeResults: true`) drawn with the KRunner row rules (ruling 6).
   - **Placeholder:** `launcher.kickoff.search.placeholder`.
10. **Recent rows:**
    - **Source:** `Kicker.RecentUsageModel`, `shownItems: OnlyDocs`, newest first.
    - **Path:** from `url`, with `$HOME` replaced by `~` (`StandardPaths.writableLocation(StandardPaths.HomeLocation)`). The model's `description` would give `Home/…` (`recentusagemodel.cpp:337-355`).
    - **Age** is the file's modification time, read through `Qt.labs.folderlistmodel` `fileModified`. `contents/ui/age.js` `relativeAge(modified, now)` formats it as `N min ago` / `N h ago` / `N d ago`, after the chart's examples (desktop.html:655).
    - This is a Known difference: the KActivities last-use time is not exposed to QML.
      - Scope of the evidence: no role of kicker's `RecentUsageModel` carries it (`recentusagemodel.cpp:184-372`), and plasma-activities-stats 6.8.4 has no QML module (no `ecm_add_qml_module` in its `src/`).
      - A compiled helper would break design call 16.
11. **Footer:**
    - The avatar is drawn in QML from the chart (gradient, ox ring, `user` glyph). `~/.face.icon` is never written.
    - The name is `KUser.fullName`, or `loginName` when that is empty. The chart's "mendo" is the user's own account, never baked in.
    - Power buttons are a `SimpleFavoritesModel` over `lock-screen, suspend, reboot, shutdown` (`systementry.cpp:39-53`; the moon is Suspend, labelled "Sleep"), with stock confirmations.
12. **Type:**
    - Text the mock draws at the page default 12.5 px uses the KDE default font (the `spec/conflicts.json` "ui font size" ruling).
    - Sizes the launcher sets explicitly are used in px: 16 field, 14 search, 11.5 labels, 11 kbd and hints.
13. **Selection follows the mock pixels:**
    - Pinned cell: blood at .28, radius 10.
    - Rows: blood at .32, radius 6, ivory text.
    - The palette's "Clot fill" rule stays Qt's Highlight (03b ruling).
14. **The mark** is drawn by the plasmoid from `bar.icon.mark.svg`:
    - bone stroke, art bead, at `bar.mark.size` 17
    - the `bar.hot.*` frame while expanded
    - Using `isMask` would recolour the bead.
15. **Plugin id:** `org.ichor.launcher`, with `X-Plasma-Provides: ["org.kde.plasma.launchermenu"]`, so Alt+F1 and `activateLauncherMenu` find it (`shellcorona.cpp:2956-2985`).

## Global Constraints

- **Values come from `spec/`** (`load_surface("launcher")`, `load_surface("bar")`, `spec/tokens.json`).
  - Hand-written QML under `plasmoids/org.ichor.launcher` and `packages/ichor-krunner/overlay`, and the lines the patch adds, hold no hex colour and no px number; they read the generated `Chart` singleton.
  - The only literals allowed are 0, 1, 2 and -1.
  - Exemption: `age.js`, whose time units are not chart values.
  - The generated `Chart.qml` and SVGs carry colours by design.
  - Derived values are never read: ground them first (Task 1).
- **No file owned by an RPM is edited or replaced.** `ichor-krunner` installs only `/usr/bin/ichor-krunner`. The D-Bus service file and the unit live under the user's home.
- **ABI coupling:**
  - `ichor-krunner` is built at Plasma 6.8.4-2.
  - `lock/abi.tested` gains the -devel set it builds against (Bodhi `FEDORA-2026-bb3ce9dc04`):
    - `plasma-workspace-devel-6.8.4-2.fc45`
    - `libplasma-devel-6.8.4-2.fc45`
    - `layer-shell-qt-devel-6.8.4-2.fc45`
    - `kf6-krunner-devel-6.33.0-1.fc45`
  - The runtime set (VERSION 6.8.4) is already held by `plasma_release` (`lib/lock.sh`).
- **The Kickoff fork imports private modules:** `org.kde.plasma.private.kicker`, which is plasma-workspace 6.8.4. The upgrade tests cover it.
- **A second `./install` changes nothing:** no file, no dnf transaction, no plasmashell restart, no D-Bus write.
- **Bash rule:** steps run helpers as plain statements and report through flags (journal, "Bash rules learned").
- **VM work:** only through `tests/run --vm`. pc-setup changes are committed and pushed there.

## Review Focus

1. **Stock krunner already holds `org.kde.krunner` when install runs.** This happens whenever the user opened KRunner before installing. After `install`, Meta must open `ichor-krunner`, and stock must not come back at the next activation. Covered in Task 5 by `test_session_step_retires_a_stock_owner` (fakes) and the VM check `test_a_running_stock_krunner_is_replaced`.
2. **A pinned app that is not installed** (the VM has no Slack, Steam or Discord). The grid shows only installed apps, with no holes and no QML warnings, and an app installed later appears without a reinstall. Covered in Task 2 by `test_pinned_slots_match_installed_apps`.
3. **A non-English session.** Baloo's categories are translated, so a `Dokumente` match still lands under the one Files header. Covered in Task 6: the fixture runner returns `Dokumente`, and `test_files_share_one_header`.
4. **A Plasma update moves `libkworkspace6`, `libplasma` or `kf6-krunner`.** The build cache key changes, and the old cached RPM is not reused. Covered in Task 4 by `test_abi_list_feeds_the_key_and_leaves_other_packages_alone`.
5. **No session at install (the first install over SSH).** The first login runs the session step through `ichor-session.service` (`After=plasma-plasmashell.service`), possibly before plasmashell has registered its launcher action, and `setForeignShortcutKeys` silently ignores an unknown action (`kglobalacceld.cpp:561-564`). The step must wait for the action, and if it is still missing, leave the stamp so that the next login retries. Covered in Task 5 by `test_shortcuts_wait_and_keep_the_stamp_when_plasmashell_is_absent`.

---

## File Structure

- `generate/launcher.py`
  - `kickoff_values() -> dict`, `krunner_values() -> dict`
  - `chart_qml(values: dict) -> str`
  - `images(kind: str) -> dict[str, str]`
  - `pinned() -> list[dict]`, `PINNED_DESKTOP_IDS`, `app_glyphs() -> dict[str, str]`
  - `settings() -> list[Setting]`
  - `key_code(text: str) -> int`, `krunner_keys() -> list[int]`
  - `busctl_keys(codes: list[int]) -> str`, `without_keys(current: list[list[int]], removed: list[int]) -> list[int]`
  - CLI: `--kickoff DIR`, `--krunner-overlay DIR`, `--settings`, `--krunner-keys`, `--launcher-keys-without-krunner`
- `generate/icons.py`: `tile(..., size=TILE)`
- `plasmoids/org.ichor.launcher/`
  - `metadata.json`
  - `contents/config/main.xml`
  - `contents/ui/`: `qmldir`, `age.js`, `main.qml`, `MarkButton.qml`, `LauncherPanel.qml`, `SearchField.qml`, `PinnedGrid.qml`, `PinnedCell.qml`, `RecentList.qml`, `AppList.qml`, `Row.qml`, `SessionFooter.qml`, `Avatar.qml`
  - generated at install: `contents/ui/Chart.qml`, `contents/images/*.svg`
- `lib/plasmoids.sh`: `install_plasmoid ID STAGED_DIR`, which sets `PLASMOID_CHANGED=1` on a change
- `steps/system/60-launcher.sh`, `steps/session/60-launcher.sh`
- `dbus/org.kde.krunner.service`, `systemd/ichor-krunner.service`
- `packages/ichor-krunner/`
  - `ichor-krunner.spec`, `abi.rpms`, `ichor-runcommand.patch`
  - `overlay/CMakeLists.txt`
  - `overlay/qml/`: `ResultsList.qml`, `ResultRow.qml`, `GroupHeader.qml`, `HintFooter.qml`, `Chart.qml` (generated, committed), `images/*.svg` (generated, committed)
- `lib/packages.sh`: only if 04b's copy flattens subdirectories, the copy keeps relative paths (Task 4, Step 1)
- `lock/downloads.tsv` (`ichor-krunner-source`), `lock/abi.tested`, `steps/system/20-packages.sh`
- Tests:
  - `tests/unit/`: `test_launcher.py`, `test_launcher_package.py`, `test_launcher_steps.py`, `test_packages.py`
  - `tests/vm/`: `fixture_runner.py`, `test_launcher.py`, `vm.py` (`key`)
  - pc-setup `vm/fedora-vm`: `key`, and `vm/test/qmp_input.sh` (04d's interface)

---

### Task 1: Ground the launcher values and generate both forks' chart

**Files:**
- Modify: `spec/surfaces/launcher.json`, `generate/icons.py`
- Create: `generate/launcher.py`, `tests/unit/test_launcher.py`

**Interfaces:**
- Produces:
  - `kickoff_values()`, `krunner_values()`: camelCase property name → value.
  - `chart_qml(values)`:
    - `pragma Singleton`, `import QtQuick`, then `QtObject` with one `readonly property` per key
    - types: `int` for whole numbers, `real` for fractions, `color` for `#rrggbb` and `rgba()` (emitted as `Qt.rgba(r/255, g/255, b/255, a)`), `string` for text, `var` for lists
    - keys sorted, so the output is deterministic
  - `images("kickoff" | "krunner")`, filename → SVG text:
    - `glyph-<name>-<token>.svg`: `icons.symbolic` paths with the stroke baked to that token
    - `tile-<glyph>-<size>.svg` and `tile-<glyph>-<size>-bead.svg`
    - `mark.svg`
  - `pinned()`: `[{"name", "glyph", "candidates"}]` in chart order.
  - `app_glyphs()`: every `APP_TILES` alias → its glyph.
  - `key_code("Meta")` == 16777250, `key_code("Alt+Space")` == 134217760, `key_code("Alt+F1")` == 150994992 (`Qt::Key_Meta`, `AltModifier|Key_Space`, `AltModifier|Key_F1`; plasmashell registers `QKeySequence(Qt::Key_Meta)` at `shellcorona.cpp:193`).
  - `busctl_keys([a, b])` == `"2 4 a 0 0 0 4 b 0 0 0"` (`a(ai)`, 4 ints per sequence as kglobalaccel marshals them, `kglobalshortcutinfo_dbus.cpp:10-20`).
  - `without_keys(current, removed)`: the first code of each sequence, minus `removed`.

- [ ] **Step 1: Write the failing tests:**
  - `test_launcher_values_are_grounded`: each key below is in `load_surface("launcher")`.
    - `launcher.krunner.group.applications` ("Applications", line 660)
    - `launcher.krunner.group.files` ("Files", 663)
    - `launcher.krunner.group.settings` ("Settings", 666)
    - `launcher.krunner.footer.hint.01`..`.04` ("↑↓ move", "Enter open", "Tab next group", "KRunner", 668)
    - `launcher.kickoff.footer.gap` (10, `.row` line 203)
    - `launcher.kickoff.user.avatar.ring.width` (1.5, 656)
    - `launcher.kickoff.power.01.icon`..`.04` (656)
    - `launcher.kickoff.recent.count` (3, `counted` on line 655)
    - `launcher.tile.icon.size` (22, `bindings {"s": 44}`)
    - `launcher.tile.bead.offset` (7.04, `bindings {"s": 44}`)
  - `test_kickoff_values_match_the_chart`: width 540, padding 16, searchHeight 38, columns 6, rowGap 6, columnGap 4, tileSize 44, cellRadius 10, recentRowHeight 44, avatarSize 30, powerButtonWidth 32, markSize 17, cellSelected == `Qt.rgba` of (163,18,31,.28), placeholder == "Search apps, files, settings…", `pinned` == `pinned()`, `glyphByIcon` == `app_glyphs()`, and `glyphByDesktopId` maps every candidate ID to its slot's glyph. `krunner_values()` carries `glyphByIcon` and `groups` == `[["Applications", "^exec://"], ["Files", "^file://"], ["Settings", "^krunner_systemsettings_"]]`.
  - `test_krunner_values_match_the_chart`: padding 10, inputHeight 44, inputFontSize 16, caretWidth 1.5, caretHeight 18, caretColor `#d42a35`, dividerMargins [6, 0, 8], appRowHeight 48, appTile 30, actionRowHeight 40, actionTile 26, fileRowHeight 36, footerFontSize 11, footerGap 16, the groups and hints above.
  - `test_chart_qml_types_and_order`: `{"b": 1.5, "a": "#d42a35", "c": 3}` → `readonly property color a`, `real b`, `int c`, in that order.
  - `test_kickoff_tiles_have_a_bead_only_in_the_bead_variant`: `tile-globe-44.svg` has no `#d42a35`; `tile-globe-44-bead.svg` has a circle of r 2 at cx = 44 − 7.04 − 2.
  - `test_tile_size_keeps_the_committed_icons`: `icons.build()` output is unchanged byte for byte (TILE 48).
  - `test_pinned_follows_the_chart_and_every_app_has_candidates`: 12 names in chart order, and each has at least one candidate ending in `.desktop`.
  - `test_shortcut_codes`: the three `key_code` values above; `busctl_keys`; `without_keys([[16777250,0,0,0],[150994992,0,0,0]], [16777250, 134217760]) == [150994992]`.
  - `test_settings_center_krunner`: a `Setting("krunnerrc", "General", "FreeFloating", "true")`.
  - `test_no_derived_value_is_used`: every spec key `generate/launcher.py` reads is in `load_surface(...)` (same check as `test_look.py`).
- [ ] **Step 2:** Run `tests/run`. Expected: FAIL (no `generate.launcher`, keys missing).
- [ ] **Step 3:** Add the entries, with snippet, line and `counted` or `bindings`. Run `python3 -m generate.surfaces` and check that the new keys land in `entries`.
- [ ] **Step 4:** Add `size` to `icons.tile`. Glyph size, bead size and inset follow it with the existing formulas. The default of 48 keeps current output.
- [ ] **Step 5:** Implement `generate/launcher.py`. `Setting` is imported from `generate.look`.
- [ ] **Step 6:** Run `tests/run`. Expected: OK.
- [ ] **Step 7:** Commit "Launcher values grounded and generated for both forks".

### Task 2: The Ichor launcher plasmoid

**Files:**
- Create:
  - `plasmoids/org.ichor.launcher/**`
  - `lib/plasmoids.sh`
  - `steps/system/60-launcher.sh` (Kickoff part)
  - `steps/session/60-launcher.sh` (plasmashell part)
  - `tests/unit/test_launcher_package.py`, `tests/unit/test_launcher_steps.py`
  - `tests/vm/test_launcher.py` (`Kickoff` class)

**Interfaces:**
- Consumes: `python3 -m generate.launcher --kickoff DIR`, which writes `DIR/contents/ui/Chart.qml` and `DIR/contents/images/*.svg`.
- Produces:
  - **metadata.json:**
    - `KPlugin.Id` `org.ichor.launcher`
    - `KPackageStructure` `Plasma/Applet`
    - `X-Plasma-API-Minimum-Version` `6.0`
    - `X-Plasma-Provides` `["org.kde.plasma.launchermenu"]`
  - **`main.qml`:** `PlasmoidItem` with `preferredRepresentation: compactRepresentation`.
    - `compactRepresentation`: `MarkButton` toggles `expanded`.
    - `fullRepresentation`: `LauncherPanel`.
  - **`LauncherPanel`:**
    - `Layout.preferredWidth` / `minimumWidth` / `maximumWidth` = `Chart.width − metrics.leftPadding − metrics.rightPadding`, where `metrics` is a hidden `KSvg.FrameSvgItem` on `dialogs/background` (stock Kickoff's method, `main.qml:154-163`)
    - inner margins = `Chart.padding − metrics.*Padding`, clamped at 0
  - **Column:** `SearchField`, then the Pinned header (title, `All apps ›` link), then `PinnedGrid`, then the Recent title, then `RecentList`, then `SessionFooter`. `AppList` or the search results swap in for Pinned and Recent.
  - **`install_plasmoid ID STAGED_DIR`:**
    - syncs to `${XDG_DATA_HOME:-$HOME/.local/share}/plasma/plasmoids/ID`
    - prints `changed` or `ok`
    - sets `PLASMOID_CHANGED=1`
  - **Stamps:** `~/.local/state/ichor/launcher.wanted` holds one line per part, `plasmoid <sha256>` and (from Task 5) `krunner <sha256>`. `launcher.applied` is a copy of the last applied version.
  - **System step:**
    1. stage `plasmoids/org.ichor.launcher` plus the generated files into a temp dir
    2. `install_plasmoid`
    3. write the `plasmoid` line from `content_hash` of the staged tree (04a), placed with `place_file`
  - **Session step:** for each line of `launcher.wanted` that differs from `launcher.applied`, apply that part:
    - `plasmoid` → `systemctl --user restart plasma-plasmashell.service`
    - then copy wanted to applied and call `changed`
    - otherwise call `ok`

- [ ] **Step 1: Write the failing unit tests:**
  - `test_metadata_provides_the_launcher_menu`
  - `test_qml_has_no_hand_typed_values`: a regex over `plasmoids/org.ichor.launcher/**/*.qml` and `*.js` (except `age.js`) finds no `#[0-9a-f]{3,8}`, no `rgba(`, and no number other than 0, 1, 2 and -1 outside `import` lines.
  - `test_age_formats_like_the_chart`: run `age.js` `relativeAge` under `node` if it is on PATH, otherwise skip. 2 min → "2 min ago", 30 min → "30 min ago", 61 min → "1 h ago", 49 h → "2 d ago". In the VM the test is never skipped: `test_no_qml_warnings` loads `age.js`, and Task 3 seeds files aged 2 min, 30 min and 1 h.
  - `test_every_chart_property_used_exists`: each `Chart.<name>` in the QML is a key of `kickoff_values()`.
  - `test_every_image_used_is_generated`: each `images/<file>` in the QML is in `images("kickoff")`.
  - `test_install_is_idempotent`: run the system step twice with `HOME` in a temp dir. The first run says `changed`; the second says `ichor: system changed=0`, and `launcher.wanted` is unchanged.
  - `test_session_restarts_plasmashell_only_when_the_plasmoid_changed`:
    - setup: a helper `run_session_step(home, fakes)` that runs `bash -c 'source lib/common.sh; source steps/session/60-launcher.sh; ICHOR_TALLY=$(mktemp); step_main'`, with the fakes first on PATH and `HOME`/`XDG_*` in a temp dir. No real session is needed. Task 5 reuses this helper.
    - a fake `systemctl` that logs its argv
    - a differing `plasmoid` line → one `restart plasma-plasmashell.service`
    - a second run → no call
- [ ] **Step 2: Write the failing VM checks** (`Kickoff` class, after `first_install()`):
  - `test_plasmoid_is_in_the_bar`: an `evaluateScript` returning `panels().flatMap(p => p.widgets("org.ichor.launcher")).length` is ≥ 1 (placed by 04b).
  - `test_opens_from_activate_launcher_menu`: `busctl --user call org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell activateLauncherMenu` (`org.kde.PlasmaShell.xml:34`), then a glass rectangle appears in `vm.shot`.
  - `test_pinned_slots_match_installed_apps`: the number of 44 px tiles found in the screenshot equals the number of `pinned()` slots with at least one candidate present. A candidate counts as present when `test -e` finds it in `/usr/share/applications`, `/var/lib/flatpak/exports/share/applications` or `~/.local/share/flatpak/exports/share/applications`.
  - `test_no_qml_warnings`: `journalctl --user -b | grep org.ichor.launcher` shows no `qml` warnings.
- [ ] **Step 3:** Run `tests/run` and `tests/run --vm`. Expected: the new checks FAIL.
- [ ] **Step 4: Implement the package.** Models follow stock Kickoff (`pd main.qml:51-116`): `Kicker.RootModel` (all apps, flat, sorted), `Kicker.RunnerModel`, `Kicker.RecentUsageModel`.
  - **Pinned:** a `Repeater` over `Chart.pinned`, each slot holding its own `Kicker.SimpleFavoritesModel { favorites: modelData.candidates; maxFavorites: 1 }` and shown only when `count === 1`.
  - **Keyboard:**
    - Down from the field enters the grid; arrows move the current cell; Enter triggers `trigger(0, "", null)`.
    - Tab cycles field → grid → recent → footer.
    - Escape closes.
  - **Hover** sets the current cell.
- [ ] **Step 5:** Implement `lib/plasmoids.sh` and both steps.
- [ ] **Step 6:** Run `tests/run` and `tests/run --vm`. Expected: OK.
- [ ] **Step 7:** Commit "Ichor launcher plasmoid forked from Kickoff".

### Task 3: Kickoff measured against the chart

**Files:**
- Modify:
  - `tests/vm/vm.py`: add `key(action, *qcodes)`
  - `tests/vm/test_launcher.py`
  - pc-setup `vm/fedora-vm`
  - create pc-setup `vm/test/qmp_input.sh`

**Interfaces:**
- Consumes from 04a:
  - `tests/vm/pixels.py` `Picture`
  - `tests/vm/probe.py`: its `BACKDROP` (110,110,110) window sits under the popup, so the frosted glass has a predictable colour
  - `vm.windows_where("w.appletPopup")`, for the popup's frame
- pc-setup, exactly as Plan 04d specifies:
  - `fedora-vm key down|up|tap QCODE...`: QMP `input-send-event` key events, where `tap` = down then up
  - `vm.key(action, *qcodes)` calls it, then sleeps 0.3 s
  - If it already exists when this task runs, skip Step 1.
- Tolerances:
  - geometry ±1 px
  - colours ±6 per channel (the Better Blur DX noise is 3)
  - the expected glass colour is crypt at 80% over `BACKDROP`

- [ ] **Step 1 (pc-setup):**
  1. Write `vm/test/qmp_input.sh` with a fake `qmp` that records JSON: `key tap ret` yields a down event and an up event for `ret`, and `key down alt` then `key tap tab` keeps alt down.
  2. Run it. Expected: FAIL.
  3. Implement `cmd_key` next to `type_text`.
  4. Run it. Expected: PASS.
  5. Commit "Send keys to the VM" and `git push`.
  6. Add `vm.key`.
- [ ] **Step 2: Write the failing checks.** Start the probe and open the launcher, then `vm.key("tap", "down")` and `vm.key("tap", "right")` so the second pinned cell is current, as the chart draws it.
  - `test_glass_is_540_wide_under_the_mark`: outer edges at x = 10, y = 38 under the 30 px bar, width 540 (`launcher.kickoff.*`).
  - `test_search_field_is_focused_ash_38`:
    - height 38
    - 1 px art border
    - a 3 px ring at the chart's 22% art over the glass
    - its left edge at padding 16 inside the glass
  - `test_grid_is_six_columns_of_44_px_tiles`:
    - tile edges measured on a row through the tile centres: 44 px
    - centre pitch = (inner width + columnGap) / 6, where inner width = 540 − 2 × 16
  - `test_selected_cell_is_blood_28_radius_10_with_the_only_bead`:
    - the second cell's fill is blood .28 over the glass
    - its corner pixel at (1,1) inside the cell's radius is glass-coloured
    - art pixels appear in the second tile's top-right inset and in no other tile
  - `test_recent_rows_are_44_px`. The test first seeds three documents:
    - `RegisterResourceEvent` (`org.kde.ActivityManager /ActivityManager/Resources`, signature `susu`, event 0 = Accessed; `plasma-activities resourceinstance.cpp:31-34`)
    - on fixture files touched 2 min, 30 min and 1 h back
    - The three rows' text blocks are 44 px apart.
  - `test_footer_rule_avatar_and_four_buttons`:
    - a gline row 12 px below the last recent row
    - a 30 px avatar circle with an ox ring
    - four 32 px button slots spaced 4 apart, right-aligned
  - `test_mark_is_17_px_with_the_hot_frame_while_open`:
    - bone and art pixels inside a 17 px box
    - ivory at 7% over the bar inside the `bar.hot` frame (inset 5/6, radius 7)
- [ ] **Step 3:** Run `tests/run --vm`. Expected: report failures. Fix them in the QML or the generator, and ledger each cause. A position failure caused by the bar's popup margin goes to the 04b ledger.
- [ ] **Step 4:** Run `tests/run --vm`. Expected: OK.
- [ ] **Step 5:** Commit "Kickoff measured against the chart" (and the pc-setup commit is already pushed).

### Task 4: The `ichor-krunner` package builds standalone

**Files:**
- Create:
  - `packages/ichor-krunner/ichor-krunner.spec`
  - `packages/ichor-krunner/abi.rpms` (04b's format): `libkworkspace6`, `libplasma`, `layer-shell-qt`, `kf6-krunner`. These are runtime names installed both on the VM and, as -devel dependencies, in the prebuild container, so the key matches in both places.
  - `packages/ichor-krunner/overlay/CMakeLists.txt`
- Modify:
  - `lib/packages.sh`: only if Step 1's first test fails
  - `lock/downloads.tsv`
  - `lock/abi.tested`
  - `steps/system/20-packages.sh`: add `ichor-krunner` to the build loop
  - `tests/unit/test_packages.py`

**Interfaces:**
- Consumes from 04b:
  - `build_package` copies every non-spec package file to `SOURCES`
  - `package_key` appends the EVRs of the names in `abi.rpms`
- This plan needs the copy to keep relative paths (`overlay/qml/…`).
- `lock/downloads.tsv` row:
  `ichor-krunner-source	6.8.4	https://download.kde.org/stable/plasma/6.8.4/plasma-workspace-6.8.4.tar.xz	3e2038802b7317ffdd11d43282e92447dd8586bb564561b95e3273879d27f918`
- **Spec:**
  - `Name: ichor-krunner`, `Version: 6.8.4`, `Release: 1.ichor1%{?ichor_key:.%{ichor_key}}%{?dist}`
  - `Source: https://download.kde.org/stable/plasma/%{version}/plasma-workspace-%{version}.tar.xz`
  - `Requires: plasma-workspace = %{version}`
  - BuildRequires:
    - `cmake`, `gcc-c++`, `extra-cmake-modules`, `kf6-rpm-macros`
    - `cmake(Qt6Quick)`, `cmake(Qt6Widgets)`, `cmake(Qt6DBus)`
    - `cmake(KF6KIO)`, `cmake(KF6I18n)`, `cmake(KF6DBusAddons)`, `cmake(KF6Crash)`, `cmake(KF6Runner)`, `cmake(KF6Config)`, `cmake(KF6WindowSystem)`, `cmake(KF6Service)`
    - `cmake(Plasma)`, `cmake(PlasmaQuick)`, `cmake(PlasmaActivities)`, `cmake(LibKWorkspace)`, `cmake(LayerShellQt)`
  - `%prep`: `%autosetup -n plasma-workspace-%{version} -p1`, then `cp -r %{_sourcedir}/overlay/. krunner/`
  - `%build`: CMake on `krunner/` only (set `_vpath_srcdir` to `krunner`)
  - `%files`: `%{_kf6_bindir}/ichor-krunner` and the license
- **`overlay/CMakeLists.txt`:**
  - `project(ichor-krunner VERSION 6.8.4)`
  - the ECM includes the original relies on: KDEInstallDirs, KDECMakeSettings, KDECompilerSettings, ECMQmlModule
  - `find_package` for the targets listed in D5's evidence
  - `qt_add_dbus_adaptor` over `dbus/org.kde.krunner.App.xml`
  - `add_executable(ichor-krunner main.cpp view.cpp …)`
  - `ecm_add_qml_module(ichor-krunner URI "org.kde.krunner.private.view" QML_FILES qml/RunCommand.qml DEPENDENCIES org.kde.plasma.core)`
  - the same `target_link_libraries`
  - `PROJECT_VERSION`
  - one `install(TARGETS ichor-krunner …)` and no other install rule

- [ ] **Step 1: Write the unit tests** in `test_packages.py`:
  - `test_build_keeps_nested_package_files_in_sources`: a demo package with `overlay/a/b.txt` ends with `SOURCES/overlay/a/b.txt` in the rpmbuild topdir. The fake rpmbuild appends `find $topdir/SOURCES` to its log.
    - If 04b's copy flattens the tree, this test fails. Change the copy to `cp -r` of the package directory minus the spec and `abi.rpms`.
  - `test_abi_list_feeds_the_key_and_leaves_other_packages_alone`:
    - with `abi.rpms` holding `libplasma`, the key changes when the fake `evr-libplasma` changes
    - a package without `abi.rpms` keeps its key
    - This is a regression guard if 04b already covers it.
- [ ] **Step 2: Write the failing package tests** (`test_launcher_package.py`):
  - `test_krunner_overlay_installs_only_the_binary`: `overlay/CMakeLists.txt` has exactly one `install(` and it names `ichor-krunner`; the spec's `%files` lists only `ichor-krunner` and the license.
  - `test_krunner_source_is_pinned`: the downloads row above, and the spec's `Version` equals its version column.
  - `test_abi_tested_holds_the_krunner_devel_set`
- [ ] **Step 3:** Run `tests/run`. Expected: FAIL.
- [ ] **Step 4:** Run `tests/bench/prebuild ichor-krunner`. Expected: FAIL (no package yet). This is the RED for the build.
- [ ] **Step 5:** Implement the `lib/packages.sh` changes, the lock rows, the spec and the overlay `CMakeLists.txt`. At this point the stock `RunCommand.qml` is compiled in.
- [ ] **Step 6:** Run `tests/bench/prebuild ichor-krunner`. Expected: `prebuild: ichor-krunner -> rpms/ichor-krunner-<key>`.
  - If `ecm_add_qml_module` or the configure step fails, record the error in the ledger, then apply the D5 fallback.
- [ ] **Step 7:** Run `tests/run`. Expected: OK.
- [ ] **Step 8: Write and run the VM checks** (`KRunnerPackage` class, after `first_install()`):
  - `test_package_owns_only_its_binary`: `rpm -ql ichor-krunner` lists `/usr/bin/ichor-krunner` and license files only.
  - `test_plasma_workspace_is_untouched`: `rpm -V plasma-workspace` prints nothing.
  - `test_fork_lists_the_stock_runners`: `vm.in_session("ichor-krunner --list")` exits 0 and contains `krunner_services`.
  - Run `tests/run --vm`. Expected: OK.
- [ ] **Step 9:** Commit "ichor-krunner: Plasma 6.8.4's krunner built standalone from the pinned source".

### Task 5: Activation, Meta and the stock owner

**Files:**
- Create: `dbus/org.kde.krunner.service`, `systemd/ichor-krunner.service`
- Modify:
  - `steps/system/60-launcher.sh`
  - `steps/session/60-launcher.sh`
  - `tests/unit/test_launcher_steps.py`
  - `tests/vm/test_launcher.py` (`KRunnerActivation` class)

**Interfaces:**
- **`org.kde.krunner.service`:** `[D-BUS Service]`, `Name=org.kde.krunner`, `Exec=/usr/bin/ichor-krunner --daemon`, `SystemdService=ichor-krunner.service`.
- **`ichor-krunner.service`:** mirrors `plasma-krunner.service.in`:
  - `PartOf=graphical-session.target`
  - `ExecStart=/usr/bin/ichor-krunner --daemon`
  - `Type=dbus`, `BusName=org.kde.krunner`
  - `TimeoutSec=5sec`, `Slice=background.slice`, `Restart=no`
- **System step:**
  - places both files under `${XDG_DATA_HOME}/dbus-1/services/` and `${XDG_CONFIG_HOME}/systemd/user/`
  - `apply_settings` on `generate.launcher --settings`
  - writes the `krunner` line of `launcher.wanted`, a hash of both files, the settings TSV and the `--krunner-keys` output
- **Session step**, when the `krunner` line differs:
  1. `systemctl --user daemon-reload`
  2. `busctl --user call org.freedesktop.DBus /org/freedesktop/DBus org.freedesktop.DBus ReloadConfig`
  3. If `busctl --user status org.kde.krunner` shows an `Exe=` that is not `/usr/bin/ichor-krunner`: `systemctl --user stop plasma-krunner.service`, then `kill` the PID if the name is still held.
  4. Wait until plasmashell's action has keys: poll `busctl -j … shortcutKeys as 4 plasmashell "activate application launcher" "" ""` every 0.5 s, for up to `${ICHOR_SHORTCUT_WAIT:-20}` s.
  5. Strip first: pipe the read through `generate.launcher --launcher-keys-without-krunner` and `setForeignShortcutKeys` the result on plasmashell's action. `GlobalShortcut::setKeys` doesn't refuse a key that is already taken (`globalshortcut.cpp:131-156`), but stripping first means Meta is never held twice.
  6. Then `setForeignShortcutKeys asa(ai) 4 org.kde.krunner.desktop _launch "" "" $(generate.launcher --krunner-keys)`.
  7. Read both actions back:
     - If they match, copy the `krunner` line to `launcher.applied` and call `changed`.
     - Otherwise, call `ok "shortcuts wait for plasmashell (retried at next login)"` and leave the stamp.
  - A changed `plasmoid` line alone does not touch KRunner, and a changed `krunner` line alone does not restart plasmashell.

- [ ] **Step 1: Write the failing unit tests.** Use `run_session_step` (Task 2) with fake `busctl` and `systemctl`. They log their argv; `busctl` answers `status` from a fixture file and `-j … shortcutKeys` with `{"type":"a(ai)","data":[[[16777250,0,0,0],[150994992,0,0,0]]]}`.
  - `test_service_file_points_at_the_fork_and_its_own_unit`: no `plasma-krunner.service` appears in it.
  - `test_session_step_retires_a_stock_owner`: with `Exe=/usr/bin/krunner`, the step stops `plasma-krunner.service`.
  - `test_session_step_sets_the_chart_shortcuts`: the exact argv for both actions, with plasmashell's call before krunner's. plasmashell's call keeps 150994992 only.
  - `test_shortcuts_wait_and_keep_the_stamp_when_plasmashell_is_absent`: with `ICHOR_SHORTCUT_WAIT=0` and `shortcutKeys` answering `{"type":"a(ai)","data":[[]]}`, no `setForeignShortcutKeys` is called and `launcher.applied` keeps no `krunner` line.
  - `test_second_session_run_makes_no_calls`
- [ ] **Step 2: Write the failing VM checks:**
  - `test_krunner_owner_is_the_fork`: open with `busctl --user call org.kde.krunner /App org.kde.krunner.App display`, then `busctl --user status org.kde.krunner` shows `Exe=/usr/bin/ichor-krunner`.
  - `test_shortcuts_follow_the_chart`: read `shortcutKeys` back for both actions.
  - `test_meta_opens_krunner`: `vm.key("tap", "meta_l")`, then the glass appears centred on the output (±1), with its top at one third of the available height (±2).
  - `test_a_running_stock_krunner_is_replaced`:
    1. `systemctl --user start plasma-krunner.service`
    2. remove `launcher.applied`
    3. `install --session`
    4. the owner is the fork
  - `test_second_install_changes_nothing`: `ichor: system changed=0` and `ichor: session changed=0`, and plasmashell's PID is unchanged.
- [ ] **Step 3:** Run both suites. Expected: FAIL.
- [ ] **Step 4:** Implement.
- [ ] **Step 5:** Run both suites. Expected: OK.
- [ ] **Step 6:** Commit "KRunner fork activated for org.kde.krunner; Meta and Alt+Space open it".

### Task 6: KRunner's chart QML, measured

**Files:**
- Create:
  - `packages/ichor-krunner/ichor-runcommand.patch`
  - `packages/ichor-krunner/overlay/qml/{ResultsList,ResultRow,GroupHeader,HintFooter}.qml`
  - generated and committed: `overlay/qml/Chart.qml` and `overlay/qml/images/*.svg`
  - `tests/vm/fixture_runner.py`
- Modify:
  - `packages/ichor-krunner/overlay/CMakeLists.txt`: QML_FILES, `Chart.qml` as `QT_QML_SINGLETON_TYPE`, the images as RESOURCES
  - `packages/ichor-krunner/ichor-krunner.spec`: Release `1.ichor2`
  - `tests/unit/test_launcher_package.py`
  - `tests/vm/test_launcher.py` (`KRunnerLook` class)
  - spec Known differences

**Interfaces:**
- **The patch changes `RunCommand.qml` only:**
  - the field row loses the three ToolButtons
  - `PlasmaExtras.SearchField` becomes a `PlasmaComponents3.TextField`:
    - `background: null`
    - a leading 18 px `glyph-search-fog.svg`
    - `font.pixelSize: Chart.inputFontSize`, `implicitHeight: Chart.inputHeight`
    - `cursorDelegate`: a `Chart.caretWidth` × `Chart.caretHeight` rectangle in `Chart.caretColor`, blinking with `cursorVisible`
  - the stock width `gridUnit * 25` stays
  - a divider follows, then `ResultsList` replaces `Milou.ResultsView`, then `HintFooter`
  - the root's margins are `Chart.padding` minus the `dialogs/background` margins
- **`ResultsList`:**
  - one `Milou.ResultsModel`, `limit: 15` as stock
  - `Chart.groups`: `[[label, pattern], …]`, in chart order. The labels come from `launcher.krunner.group.*`; the patterns are the mapping code `^exec://`, `^file://` and `^krunner_systemsettings_`.
  - one `KItemModels.KSortFilterProxyModel` per group (`filterRoleName: "matchId"`), then a last proxy for everything else, whose `filterRowCallback` rejects the three patterns
  - Each non-empty proxy draws a `GroupHeader`. The last proxy draws one header per category text.
  - Each group's rows are a non-interactive `ListView` (height = `contentHeight`) inside one `ScrollView`.
  - The current position is a (group, row) pair:
    - Up and Down cross groups.
    - `Tab` jumps to row 0 of the next non-empty group.
    - Enter runs `model.run(proxy.mapToSource(proxy.index(row, 0)))`, and Shift+Enter its first action, as stock does.
- **`ResultRow`:**
  - sizes and icons per ruling 6
  - the current row is filled with `Chart.rowHover` at `Chart.rowRadius`, text ivory, kbd fog
  - other rows: text bone, kbd mute
- **`tests/vm/fixture_runner.py`:** a PyQt6 `QtDBus` service `org.kde.ichor.fixture` at `/runner` implementing `org.kde.krunner1` `Match(s) → a(sssida{sv})`, `Actions`, `Run` and `Teardown`. Its desktop file goes to `~/.local/share/krunner/dbusplugins/ichor-fixture.desktop` with `X-Plasma-API=DBus` and `X-Plasma-Runner-Unique-Results=true`. For the query `ichorfix` it returns these matches (id, text, category, categoryRelevance). The relevances make stock order straddle Settings between the two Files categories:
  - `exec://firefox` "Firefox", icon `firefox`, subtext "Web browser", "Applications", 100
  - `exec://firefox --private-window` "Firefox — New private window", icon `firefox`, "Applications", 100
  - `file:///home/fedora/notes/firewall-rules.md`, "Dokumente", subtext "~/notes", 70
  - `krunner_systemsettings_kcm_firewall` "Firewall", icon `security-high`, "System Settings", 50
  - `file:///home/fedora/.mozilla/firefox-profile`, "Folders", subtext "~/.mozilla", 30

- [ ] **Step 1: Write the failing unit tests:**
  - `test_krunner_overlay_is_the_generator_output`: the committed `Chart.qml` and `images/` equal `--krunner-overlay` output.
  - `test_krunner_qml_has_no_hand_typed_values`: the same lint as Task 2, over the overlay QML and the patch's added lines.
  - `test_krunner_chart_properties_exist`
- [ ] **Step 2: Write the failing VM checks.** Run them over the 04a probe (`BACKDROP`), with the fixture runner running, after `org.kde.krunner.App.query "ichorfix"`. Positions are relative to the glass's outer top-left.
  - `test_field_is_44_px_borderless_with_the_divider`:
    - no ash and no seam inside the field
    - a 1 px gline row at y = padding + 44 + 6
  - `test_caret_is_art`: within three shots 400 ms apart, one has a column of art pixels 18 ± 1 tall in the field.
  - `test_first_application_is_current_48_px_with_a_beadless_tile`:
    - a blood .32 band 48 ± 1 tall
    - a 30 px tile inside it with no art pixel
    - fog text pixels in its right 60 px (the `Enter` kbd)
  - `test_row_heights_follow_the_chart`: after `vm.key("tap", "down")` the band is 40 ± 1; after a second down, 36 ± 1.
  - `test_files_share_one_header`:
    - exactly three header text bands appear between the divider and the footer
    - pressing Down from the first row 3 times visits rows whose bands are 40, 36, 36 tall before the Settings header: the action, then both files
    - The stock order would put Settings between the files.
  - `test_tab_moves_to_the_next_group`: after `vm.key("tap", "tab")` from the first row, the band starts below the Files header.
  - `test_footer_hints_are_mute`: mute text pixels in an 11 px band, padding 10/10/4 from the glass's bottom.
- [ ] **Step 3:** Run both suites. Expected: FAIL.
- [ ] **Step 4:** Write the overlay QML and the patch. Regenerate the overlay with `python3 -m generate.launcher --krunner-overlay packages/ichor-krunner/overlay/qml`. Run `tests/bench/prebuild ichor-krunner`.
- [ ] **Step 5:** Run `tests/run` and `tests/run --vm`. Expected: OK.
- [ ] **Step 6:** Add the Recent-age difference (ruling 10, with its evidence) to the spec's Known differences.
- [ ] **Step 7:** Commit "KRunner draws the chart: field, caret, groups, Enter hint, footer hints".

