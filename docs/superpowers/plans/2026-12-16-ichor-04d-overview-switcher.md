# Ichor 04d: Overview and Alt+Tab Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** After `install`, Meta+W or the top-left corner opens an Ichor Overview fork that draws the chart's Overview, and Alt+Tab opens an Ichor thumbnail switcher that draws the chart's Alt+Tab. VM checks measure both against the chart's values.

**Architecture:**
- **Overview.** A new package `packages/ichor-overview` builds a second effect plugin, `ichor_overview`, out of tree against `kwin-devel`, the same model as Better Blur DX. The sources are KWin 6.8.4's `plugins/overview` and the private effects QML, pinned in `lock/downloads.tsv`. Ichor's changes are patches plus a few new files, and every spec-derived number reaches the QML through one generated singleton, `IchorMetrics.qml`. The stock overview is switched off and the fork takes its place, shortcut and hot corner.
- **Alt+Tab.** No compile. `generate/switcher.py` writes a KWin `WindowSwitcher` package to `~/.local/share/kwin/tabbox/<Id>/`. `Id` is `ichor-<8 hex of a content hash>`, because KWin caches a loaded switcher per layout name for the life of the process.
- **Settings** come from the same generators as 03b: a TSV table applied with `apply_settings` and stamped.

**Tech Stack:** C++/Qt 6.12/CMake against `kwin-devel` 6.8.4, QML (Kirigami, `org.kde.kwin`, `org.kde.kwin.private.effects`), Python 3 generators, bash steps, PyQt6 test panes, ImageMagick, QMP input through `pc-setup`.

**Spec:** `docs/superpowers/specs/2026-12-15-ichor-rice-design.md` (calls 3, 9, 16, 17; Known differences "Overview dims the wallpaper and doesn't blur it").

Research: `.superpowers/research/04-overview-switcher.md` (section numbers below point into it), `look.json` (Better Blur DX). Chart: `chart/desktop.html` #overview 413-415, `M.overview` 752-762, #switcher 418-420, `M.alttab` 766-767. Values: `spec/surfaces/overview.json`, `switcher.json`, `windows.json`, `geometry.json`.

**Depends on:** Plan 04a (the `ichor` Plasma style supplies `dialogs/background`, the glass under the switcher, and the symbolic icons `edit-find-symbolic` and `list-add-symbolic`), Plan 04b (per-screen wallpaper slices, the bar, and `OUTPUTS=3` in the bench; this plan adds the parameter only if absent). Where a check would rest on those plans, it compares a before and an after screenshot instead.

## Global Constraints

- **Values come from `spec/`** through `generate/overview.py` and `generate/switcher.py` (`load_surface`). No number is typed into QML, C++, shell or tests; tests read the spec too.
- **Source pin:** `ichor-overview-source`, version `6.8.4`, `https://download.kde.org/stable/plasma/6.8.4/kwin-6.8.4.tar.xz`, sha256 `f5aab060c861f0961b747585da631d7bd781052d5096335af2afbec535daad2b` (checked: a valid xz with `kwin-6.8.4/src/plugins/overview`).
- **ABI:** the RPM is built against the installed `kwin-devel`, `Requires: kwin = <build EVR>`, enters the versionlock through `20-packages.sh` like Klassy and Darkly, and its cache key already hashes the kwin, kdecoration, Qt and kconfig EVRs (`package_key`). `lock/abi.tested` needs no new entry: the build deps are the ones Darkly already pulls.
- **Builds** go through `build_package` and are prebuilt with `tests/bench/prebuild ichor-overview` (guarded `fedora:45` container, 2 CPUs). The plan's own unit tests never run docker.
- **Class names differ from the stock effect.** The plugin is loaded next to KWin's built-in `OverviewEffect` and `OverviewConfig`; same-named symbols would collide. Everything is renamed `IchorOverview*`, the effect id is `ichor_overview`, the config group `Effect-ichor_overview`, the QML module `org.kde.ichor.overview`.
- **No RPM-owned file is edited**, and nothing under `/usr/share/kwin/tabbox/` is written.
- **A second `./install` changes nothing:** no rebuild, no `kwinrc` write, session `changed=0`.
- **The VM is shared:** every check runs through `tests/run --vm`. Never run two VM users at once.
- Code comments only where essential.

## Rulings

Binding decisions from the brief, as they apply here:
- **D6** Overview is forked from KWin 6.8.4's overview effect as an out-of-tree plugin (the Better Blur DX model, built against `kwin-devel` at the tested ABI), with the chart's full-bleed dimmed wallpaper, 3 px blood hover ring, label row, desktop strip and search on the main monitor only. The stock overview is disabled and its shortcut and corner go to the fork. Tasks 3-7.
- **D7** Alt+Tab is an Ichor KWin tabbox switcher package with the chart's thumbnail grid and backdrop dim. Tasks 8-9.
- **D8** The chart's radius ladder wins over the 24 px OSD pill mock: the switcher glass is the one 14 px glass (`switcher.glass.radius`), supplied by the Plasma style.
- **D1** (Plasma style `ichor`) supplies the switcher glass and **D3** (per-screen wallpaper slices) supplies what Overview draws on each output; both are consumed, not built here. D2, D4 and D5 are outside this plan.

Added by this plan:

1. **D6, "desktop strip and search on the main monitor only".** Read against the chart: the strip is drawn on all three monitors (`overview.screen.*.strip.*`), and only the search field is on the main monitor (callout 761, "search lives here, filters all screens"). So: strip on every monitor, search on the main monitor only. Main monitor = `Workspace.screenOrder[0]` (KWin priority, the same primary the bar plan uses).
2. **Chrome sizes are literal px**, not the mock monitors' 0.28-0.40 scale (research fact 6): strip thumbs 64x38, search 260x30, label icon 18, label font 12. On a portrait output the strip takes `overview.screen.right.strip.scale` (0.8).
3. **Placement from spec offsets.** The strip is centred horizontally at `overview.screen.main.strip.y` from the top. The search is centred under the strip at `search.y - (strip.y + thumb.height)` below it. Windows start `main.window1.y - (search.y + search.height)` below the search, or on monitors without a search `left.window1.y - (left.strip.y + thumb.height)` below the strip. The generator derives these gaps.
4. **Window layout is KWin's** (`ExpoLayout`); the mocks' hand-placed rectangles are not reproducible.
5. **The hover ring is 3 px blood around the live window**, radius = `windows.frame.corner_radius` + 3 (the window's own corners are 10 px; the chart's 8 px card is an illustration). The ring also shows for the keyboard-selected window, as stock.
6. **No fake 14/16 px title bar and no card background**: the live thumbnail shows the real Klassy title bar. The card shadow `overview.window.shadow` is drawn behind each thumbnail.
7. **The close button is removed** from Overview thumbnails (the chart draws none). Middle-click still closes.
8. **No KRunner results in Overview.** The fork drops `KF6::Runner` and Milou; typing only filters windows. The stock "No matching windows" placeholder stays. The fork keeps the stock action names (`Overview`, `Grid View`, `Cycle Overview`, `Cycle Overview Opposite`), so kglobalaccel hands Meta+W and Meta+G to the fork with no rebinding, and the hot corner stays `BorderActivate=7`.
9. **Wallpaper.** Full-bleed `DesktopBackground` at `overview.wallpaper.opacity.*` over `geometry.wallpaper.backing_fill` (abyss), then `overview.shade.color`. No blur layer, no inset, no 0.7 underlay. Grain is the wallpaper step's concern, not re-applied here.
10. **Alt+Tab selected card is blood at 22%** (`switcher.card.selected.background` entry); the callout's "clot fill" is a paraphrase. A `spec/conflicts.json` entry already records the pair.
11. **Card width is the fixed `switcher.card.width` (200).** The mock's `flex:1` in a 1080 border-box glass yields 194.8, so the chart disagrees with itself. The glass grows with the card count: `n*200 + (n-1)*16 + 2*20 + 2` (1106 for five cards, not 1080). Added to `spec/conflicts.json` in Task 9.
12. **`HighlightWindows=false`**, otherwise KWin fades the other windows and the backdrop would not match the chart's dimmed desktop.
13. **Backdrop** (new window under the grid, on the active monitor only): abyss at alpha `1 - switcher.wallpaper.dim`.
14. **Stock Alt+Tab selects the second window on open** (`tabbox.cpp:826-831`); the chart selects the first card. Known difference, no key changes it.
15. **Grid View** stays as in the stock QML, reachable by Meta+G.
16. **If source evidence proves one of these infeasible**, the executor keeps the plan buildable with the closest faithful alternative and records it under Known differences in Task 10.

## Review Focus

1. **The old stock overview still loaded** next to the fork: two effects fight for Meta+W and the corner. Task 4 asserts only the fork owns them.
2. **Typing on a monitor without a search field** must still filter every screen. Task 7.
3. **Screen hot-plug while Overview is open** (output removed mid-effect): no crash, no core dump. Task 10.
4. **Alt+Tab with one window, and with enough windows to wrap** past 90% of the screen width: the glass never overflows and a single card still centres. Task 9.
5. **A KWin update with the fork unrebuilt:** dnf must refuse (the `Requires`), not load a stale plugin. Task 3.

## File Structure

- `packages/ichor-overview/ichor-overview.spec`, `ichor-effect.patch`, `ichor-qml.patch` (both apply to the pristine kwin tree, before the rename)
- `packages/ichor-overview/files/`: `CMakeLists.txt`, `metadata.json`, `qml/IchorMetrics.qml` (generated, committed, drift-tested)
- `generate/qmlmetrics.py`: `singleton(name: str, values: dict) -> str`
- `generate/overview.py`: `metrics() -> dict`, `metrics_qml() -> str`, `settings() -> list[Setting]`, CLI `--metrics`, `--settings`
- `generate/switcher.py`: `metrics() -> dict`, `package_id() -> str`, `build(target: Path) -> None`, `settings() -> list[Setting]`, CLI `--build DIR`, `--settings`, `--id`
- `lib/packages.sh` (stage `files/`), `steps/system/20-packages.sh`, `steps/system/40-overview.sh`, `steps/session/40-overview.sh`, `steps/system/41-switcher.sh`
- `tests/unit/test_overview.py`, `test_switcher.py`, `test_overview_package.py`, `test_packages.py`
- `tests/vm/pictures.py` (shared pixel helpers), `tests/vm/panes.py`, `tests/vm/test_overview.py`, `tests/vm/test_switcher.py`
- pc-setup: `vm/fedora-vm` commands `key` and `pointer`, `vm/test/qmp_input.sh`

---

### Task 1: Input and screenshot plumbing for the VM checks

**Files:**
- Modify (pc-setup repo, commit and push there): `vm/fedora-vm`; create `vm/test/qmp_input.sh`
- Modify: `tests/vm/vm.py`, `tests/vm/bench.py`, `tests/vm/test_geometry.py`
- Create: `tests/vm/pictures.py`, `tests/vm/panes.py`

**Interfaces:**
- `fedora-vm key down|up|tap QCODE...`: QMP `input-send-event` key events (`tap` = down then up). Alt must stay held while Tab is tapped, or KWin closes the switcher before a screenshot.
- `fedora-vm pointer X Y [click]`: QMP absolute pointer events on the usb-tablet. X and Y are workspace pixels; the command scales them over the combined output rectangle (0..32767). The `head` argument question is settled by `vm.pointer` reading the cursor back.
- `vm.key(action, *qcodes)`, `vm.pointer(x, y, click=False)` (waits until `vm.cursor()` equals the target), `vm.cursor() -> (x, y)` (KWin script reading `workspace.cursorPos`), `vm.outputs() -> list[dict(name,x,y,width,height,primary)]` (`kscreen-doctor -j`), `vm.make_primary(name)`, `vm.invoke_shortcut(name)` (`busctl --user call org.kde.kglobalaccel /component/kwin org.kde.kglobalaccel.Component invokeShortcut s NAME`), `vm.owner_of(keys) -> str` (the action name kglobalaccel reports for a key sequence, read from `allShortcutInfos` on `/component/kwin`; the implementer confirms the method on the VM).
- `bench.first_install(outputs=1)`: one shared boot; the multi-monitor modules pass `outputs=3`. Check `git grep -n outputs tests/vm/bench.py` first, because Plan 04b may have added it; add only if absent.
- `pictures.py`: `Picture`, `channels`, `luminance`, `close_to`, `css_shadow`, `css_alpha`, `shot`, `settle`, moved out of `test_geometry.py` without change, plus `runs(picture, points, predicate) -> list[(start, length)]`.
- `panes.py TITLE COLOUR`: a PyQt6 window of fixed 640x400 content in one solid colour, so a thumbnail's content is recognisable and measurable.

- [ ] **Step 1 (pc-setup): write `vm/test/qmp_input.sh`** with a fake `qmp` that records JSON: `key tap ret` yields a down and an up event for `ret`; `key down alt` then `key tap tab` keeps alt down; `pointer 100 50` yields abs x and y scaled against the output rectangle read from a stubbed `kscreen-doctor -j`. Run it: FAIL.
- [ ] **Step 2 (pc-setup): implement `cmd_key` and `cmd_pointer`** next to `type_text`, then run the test: PASS. Commit "Send keys and pointer moves to the VM" and `git push`.
- [ ] **Step 3: write `test_input_reaches_the_guest`** in `tests/vm/test_overview.py` (own class, `outputs=3`): `vm.pointer(1000, 300)` then `vm.cursor() == (1000, 300)`; `vm.key("tap", "shift")` leaves no stuck key (a second `vm.cursor()` read still works). Run it: FAIL (`vm.pointer` is missing).
- [ ] **Step 4: implement** the `vm.py` wrappers and `bench.first_install(outputs=...)`, and move the helpers from `test_geometry.py` into `pictures.py`. Run the geometry module under `tests/run --vm`: its 8 checks are unchanged. Run the new check: PASS.
- [ ] **Step 5: commit** "VM checks can type, point and read the cursor".

### Task 2: Metrics and settings from the spec

**Files:** Create `generate/qmlmetrics.py`, `generate/overview.py`, `generate/switcher.py`, `tests/unit/test_overview.py`, `tests/unit/test_switcher.py`, `packages/ichor-overview/files/qml/IchorMetrics.qml`.

**Interfaces:**
- `singleton(name, values)`: a QML file `pragma Singleton`, `QtObject { readonly property <type> key: value }`; hex strings become `color`, ints `int`, floats `real`, `rgba(r,g,b,a)` strings `color` through `Qt.rgba`.
- `overview.metrics()` returns, from `load_surface("overview")`, `load_surface("windows")` and `geometry.wallpaper.backing_fill`: `floor`, `wallpaperOpacity` (equal for the three monitors, asserted), `shade`, `ringWidth`, `ringColor`, `ringRadius` (corner radius + ring width), `stripThumbWidth/Height/Radius/Gap`, `stripActiveRingWidth/Color`, `stripInactiveRingWidth/Color`, `stripAddSize`, `stripTop`, `portraitStripScale`, `searchWidth/Height/Radius/Background/Border/IconSize/Gap/Padding/PlaceholderColor/FontSize`, `searchGapBelowStrip`, `heapGapBelowSearch`, `heapGapBelowStrip`, `labelIconSize`, `labelFontSize`, `labelMarginTop`, `labelGap`, `labelColorHover`, `labelColorRest`, `shadowOutline`, `shadowOffsetY`, `shadowBlur`, `shadowSpread`, `shadowAlpha`.
- `overview.settings()` rows: `kwinrc` `Plugins` `overviewEnabled=false`, `ichor_overviewEnabled=true`; `Effect-ichor_overview` `BorderActivate=7`, `FilterWindows=true`, `IgnoreMinimized=false`, `OrganizedGrid=true`.
- `switcher.metrics()` from `load_surface("switcher")`: `glassPadding/Gap/Border/Radius`, `cardWidth/Padding/Radius`, `selectedBackground`, `selectedRingWidth/Color`, `thumbHeight/Radius/Background/Outline`, `labelMarginTop/Gap/FontSize/IconSize/ColorSelected/ColorRest`, `backdropColor` (abyss), `backdropAlpha` (`1 - wallpaper.dim`), `maxWidthShare` 0.9.
- `switcher.package_id()`: `ichor-` + first 8 hex of the sha256 of the built tree's `(path, bytes)` pairs. `switcher.build(target)` writes `target/metadata.json` (`KPackageStructure` `KWin/WindowSwitcher`, `X-Plasma-API` `declarativeappletscript`, `KPlugin.Id` = id, `Name` "Ichor"), `contents/ui/main.qml`, `contents/ui/Metrics.qml`, `contents/ui/qmldir` (singleton). `switcher.settings()`: `kwinrc` `TabBox` `LayoutName=<id>`, `DesktopMode=1`, `MultiScreenMode=0`, `ShowScreenMode=0`, `HighlightWindows=false`.

- [ ] **Step 1: write the failing tests** in `test_overview.py`:
  - `test_metrics_come_from_the_overview_spec`: `ringWidth == 3`, `ringColor == "#a3121f"`, `ringRadius == 13`, `wallpaperOpacity == 0.8`, `floor == "#060506"`, `(stripThumbWidth, stripThumbHeight, stripGap) == (64, 38, 8)`, `stripActiveRingColor == "#d42a35"`, `(searchWidth, searchHeight) == (260, 30)`, `(searchGapBelowStrip, heapGapBelowSearch, heapGapBelowStrip) == (14, 26, 40)`, `(labelIconSize, labelFontSize, labelMarginTop, labelGap) == (18, 12, 10, 6)`.
  - `test_generator_reads_only_entries`: every key in `overview.SPEC_KEYS` is in `load_surface("overview")` or `load_surface("windows")` (the `derived` paraphrases are never read).
  - `test_committed_metrics_file_matches_the_generator`: `packages/ichor-overview/files/qml/IchorMetrics.qml == overview.metrics_qml()`.
  - `test_the_fork_replaces_the_stock_overview_in_kwinrc`: the four rows above.
  - `test_singleton_text_is_typed`: `singleton("M", {"a": 3, "b": 0.8, "c": "#a3121f"})` contains `pragma Singleton`, `readonly property int a: 3`, `readonly property real b: 0.8`, `readonly property color c: "#a3121f"`.
- [ ] **Step 2: write `test_switcher.py`:**
  - `test_metrics`: `(cardWidth, cardPadding, cardRadius) == (200, 8, 12)`, `selectedBackground` is `rgba(163,18,31,.22)`, `selectedRingColor == "#d42a35"`, `thumbHeight == 130`, `labelIconSize == 20`, `backdropAlpha == 0.3`.
  - `test_package_tree_is_a_kwin_window_switcher`: metadata structure and file list above; `Id` equals the directory name used by `settings()`.
  - `test_id_is_deterministic_and_follows_the_spec`: two builds give one id; changing a metric in a monkeypatched spec changes it.
  - `test_settings`: the five rows above.
- [ ] **Step 3: run** `tests/run`. Expected: FAIL (modules missing).
- [ ] **Step 4: implement** the three modules. Reuse `generate.look` helpers (`Setting`, `channels`, `css_shadow`, `px`, `palette`). `main.qml` is written in Task 8; here `build` writes a minimal valid `main.qml` that the Task 8 test replaces.
- [ ] **Step 5: write** `packages/ichor-overview/files/qml/IchorMetrics.qml` from `python3 -m generate.overview --metrics`. Run `tests/run`: PASS.
- [ ] **Step 6: commit** "Overview and switcher metrics generated from the spec".

### Task 3: The fork builds, installs, and loads unchanged

**Files:**
- Create: `packages/ichor-overview/ichor-overview.spec`, `ichor-effect.patch`, `ichor-qml.patch`, `packages/ichor-overview/files/CMakeLists.txt`, `files/metadata.json`
- Modify: `lib/packages.sh`, `lock/downloads.tsv`, `steps/system/20-packages.sh`, `tests/unit/test_packages.py`
- Create: `tests/unit/test_overview_package.py`

**Interfaces:**
- `build_package` stages `packages/<name>/files/` (when present) into `SOURCES/files`; the spec `%prep` copies it.
- Produces the RPM `ichor-overview` with `qt6/plugins/kwin/effects/plugins/ichor_overview.so`. Effect id `ichor_overview`; QML module `org.kde.ichor.overview` embedded in the plugin; `loadFromModule("org.kde.ichor.overview", "Main")`.
- Spec: `Release: 1.ichor1%{?ichor_key:.%{ichor_key}}%{?dist}`, `%global kwin_evr %(rpm -q --qf '%%{EVR}' kwin-devel)`, `Requires: kwin = %{kwin_evr}`, `BuildRequires: cmake(KWin) cmake(KF6Config) cmake(KF6GlobalAccel) cmake(KF6I18n) cmake(KF6CoreAddons) cmake(Qt6Quick) cmake(Qt6Qml) extra-cmake-modules kwin-devel`, `%prep` is `%autosetup -n kwin-%{version} -p1` (the patches see KWin's own names), then copies `src/plugins/overview/*` and `src/plugins/private/qml/WindowHeap*.qml` into one build directory with `%{_sourcedir}/files`, and a `sed` there renames `OverviewEffect`, `OverviewConfig`, `overviewconfig`, `org.kde.kwin.overview` and `metadata.json.stripped` to `IchorOverviewEffect`, `IchorOverviewConfig`, `ichor_overviewconfig`, `org.kde.ichor.overview` and `metadata.json`.
- `files/CMakeLists.txt`: the model is Better Blur DX's `src/CMakeLists.txt`. `add_library(ichor_overview MODULE ...)` from the kwin tree's `src/plugins/overview/{main.cpp,overvieweffect.cpp}` and the kcfg, `KWin::kwin`, `KF6::ConfigGui KF6::GlobalAccel KF6::I18n Qt::Quick`, installed to `${KDE_INSTALL_PLUGINDIR}/kwin/effects/plugins`. Set `qt_policy(SET QTP0001 NEW)` so the module resources sit under `/qt/qml`. `qt6_add_qml_module(ichor_overview NO_PLUGIN URI org.kde.ichor.overview ...)` lists `Main.qml DesktopBar.qml DesktopView.qml WindowHeap.qml WindowHeapDelegate.qml`, and `IchorMetrics.qml` with `QT_QML_SINGLETON_TYPE TRUE`. `main.cpp` ends up with `"metadata.json"` (Better Blur DX's `main.cpp` is the model).
- QML imports the private module qualified: `import org.kde.kwin.private.effects as Expo`, with `Expo.ExpoCell`, `Expo.ExpoLayout`, `Expo.ExpoArea`, so the fork's own `WindowHeap` and `WindowHeapDelegate` do not collide with the private module's.

- [ ] **Step 1: write the failing unit tests** in `test_overview_package.py`:
  - `test_source_pin_is_the_checked_kwin_tarball`: the `ichor-overview-source` row has version `6.8.4` and the sha256 from Global Constraints.
  - `test_spec_ties_the_plugin_to_the_kwin_it_was_built_against`: `Requires: kwin = %{kwin_evr}`, `BuildRequires: cmake(KWin)`, the Release carries `ichor_key` (the existing all-specs test covers the macro).
  - `test_every_patch_in_the_package_is_applied`: each `*.patch` file is referenced by a `PatchN:` line.
  - `test_system_step_builds_ichor_overview_with_the_other_packages`: `20-packages.sh` loops over `klassy darkly ichor-overview`.
  - `test_plugin_metadata_is_the_fork_not_the_stock_effect`: `files/metadata.json` has `Id`/name `Ichor Overview`, `EnabledByDefault` false, and no `X-KDE-ConfigModule`.
- [ ] **Step 2: add to `test_packages.py`** `test_files_directory_is_staged_into_sources`: a demo package with `files/qml/a.qml` shows `files/qml/a.qml` under the fake rpmbuild's SOURCES (extend the fake to list `$topdir/SOURCES`), and `test_key_changes_when_a_staged_file_changes`. Run `tests/run`: all new tests FAIL.
- [ ] **Step 3: implement.** `lib/packages.sh` copies `$package/files` to `$PACKAGE_WORK/SOURCES/files`. Add the lock row. Write the spec, `CMakeLists.txt` and `metadata.json`. The two patches start minimal, so the first build is the stock overview under new names: `ichor-effect.patch` removes `KRunner/RunnerManager.h`, `m_manager` and the manager property (ruling 8); `ichor-qml.patch` switches the private imports to the `Expo` qualifier and removes the `org.kde.milou` result view. Everything visual is added in later tasks as further hunks of the same two patches. Add the package to the loop in `20-packages.sh`. Run `tests/run`: PASS.
- [ ] **Step 4: prebuild** `tests/bench/prebuild ichor-overview` (host, guarded container). Expected: `prebuild: ichor-overview -> rpms/ichor-overview-<key>`, and `rpm -qlp` shows `ichor_overview.so`. A build error here is the real test of the patches; fix them until it builds.
- [ ] **Step 5: write the failing VM check** `Overview.test_fork_is_installed_loaded_and_the_stock_effect_is_not` in `tests/vm/test_overview.py` (`outputs=3`): `isEffectLoaded ichor_overview` is `b true`, `rpm -q ichor-overview` succeeds, `dnf versionlock list` shows it, the journal (`journalctl --user -b -t kwin_wayland`) has no `Failed to load overview`. Run `tests/run --vm`: FAIL (the step that enables it is Task 4).
- [ ] **Step 6: commit** "ichor-overview: KWin's overview as an out-of-tree plugin, built from the pinned source".

### Task 4: Enable the fork, hand over Meta+W and the corner

**Files:** Create `steps/system/40-overview.sh`, `steps/session/40-overview.sh`; modify `tests/vm/test_overview.py`, `tests/unit/test_overview.py`.

**Interfaces:**
- System step: `apply_settings` of `overview.settings()`, then the stamp `~/.local/state/ichor/overview.wanted` (sha256 of the settings and of the installed `ichor-overview` NEVRA).
- Session step, when `overview.wanted` differs from `overview.applied`: `unloadEffect overview`, `loadEffect ichor_overview`, KWin `reconfigure`, copy the stamp, `changed`. Otherwise `ok`. Unload happens before load so both never hold the `Overview` action together.
- The fork's actions keep the stock names (ruling 8), so no kglobalaccel write is needed; the VM check proves it.

- [ ] **Step 1: unit test** `test_overview_steps_are_stamped` (fakes for `kwriteconfig6`, `kreadconfig6`, `busctl` as in `test_kconfig.py`): first run writes the four keys and calls `unloadEffect` before `loadEffect`; second run writes nothing and calls no busctl. FAIL.
- [ ] **Step 2: VM checks** (same class):
  - `test_only_the_fork_is_loaded`: `isEffectLoaded overview` is `b false`, `ichor_overview` `b true`.
  - `test_meta_w_belongs_to_the_fork`: `vm.owner_of("Meta+W")` is `Overview` in component `kwin`, and `vm.invoke_shortcut("Overview")` changes the primary output's centre pixel by more than 8 grey levels against the pre-screenshot (the overview opened); a second invoke restores it.
  - `test_top_left_corner_opens_the_overview`: `vm.pointer(1, 1)` opens it (spectacle screenshot differs from the pre-screenshot at the monitor centre by more than 8 grey levels); `vm.key("tap","esc")` closes it.
  - `test_second_install_changes_nothing`: `run_install()` exits 0 and prints `ichor: session changed=0`.
- [ ] **Step 3: run** `tests/run --vm`: FAIL. **Step 4: implement** both steps. **Step 5: run** unit and VM: PASS.
- [ ] **Step 6: commit** "Meta+W and the top-left corner open the Ichor overview".

### Task 5: Overview wallpaper: full-bleed and dimmed, as the chart

**Files:** Modify `packages/ichor-overview/ichor-qml.patch`, `tests/vm/test_overview.py`. Research section 2, rows "Wallpaper blur", "Dim", "Wallpaper shown full-bleed".

**Interfaces:** in `Main.qml` the `FastBlur` block, the `underlay` rectangle and the `backgroundArea` shrink are replaced by, bottom to top: a `Rectangle { color: IchorMetrics.floor }`, a full-size `DesktopBackground` at `IchorMetrics.wallpaperOpacity`, a `Rectangle { color: IchorMetrics.shade }`; all three fade with `overviewVal`. The window heap fills the screen below the top inset (Task 7), not an inset of the shrunken wallpaper. The shadowed rounded texture and the grid-mode border stay for Grid View only.

- [ ] **Step 1: write the failing VM checks.** Setup: three panes (Task 1) on the primary, one on each other output; baseline screenshot with the overview closed, then open it with `vm.invoke_shortcut("Overview")`, wait for the animation (`settle` on a stable pixel), screenshot.
  - `test_every_monitor_is_dimmed_to_the_chart_formula`: at four points per output (10 px in from the bottom-left, bottom-right corners and two mid-bottom points), the mean of a 12x12 patch equals `shade_a*abyss + (1-shade_a)*(op*base + (1-op)*abyss)` per channel within 4 grey levels, with `base` the baseline patch. The points sit clear of windows and of the auto-hidden bar.
  - `test_the_wallpaper_runs_to_every_edge`: the pixel 2 px from each output's left, right and bottom edge passes the same formula (stock leaves a lighter frame and a 5 px radius inset).
  - `test_the_wallpaper_is_not_blurred`: the 12x12 patch's standard deviation in the overview is within 15% of the baseline's, scaled by 0.45 (a blur would flatten it).
- [ ] **Step 2: run:** FAIL. **Step 3:** edit the QML in the patch; `tests/bench/prebuild ichor-overview`, push, `install`. **Step 4: run:** PASS. **Step 5: commit** "Overview: the wallpaper full-bleed, dimmed as the chart".

### Task 6: Overview windows: ring, shadow, label row

**Files:** Modify `ichor-qml.patch`, `tests/vm/test_overview.py`. Research rows "Hover ring", "Window card", "Label under window".

**Interfaces:** in `WindowHeapDelegate.qml`: the ring `Rectangle` takes `IchorMetrics.ringWidth`, `ringColor`, `ringRadius`, margins `-ringWidth`; the close-button `Loader` is removed; the icon becomes `IchorMetrics.labelIconSize` square, left of the caption in a `Row` of spacing `labelGap`, centred under the thumbnail at `labelMarginTop`, caption `font.pixelSize: IchorMetrics.labelFontSize`, `color: hovered || selected ? labelColorHover : labelColorRest`, no `background` pill; `bottomMargin` is recomputed from those. A rounded rectangle behind the thumbnail draws `IchorMetrics.shadow*` (Qt5Compat `DropShadow`, `radius` tuned to `shadowBlur`).

- [ ] **Step 1: VM checks** (panes of known colour `#4a8f5b`; hover via `vm.pointer` over a thumbnail; the pane's swatch bounds give the thumbnail scale `s = swatch_width / 640`):
  - `test_hover_ring_is_3px_blood`: scanning up from the thumbnail's frame top (swatch top minus `34*s` title bar), the run of pixels within 6 per channel of `#a3121f` is `ringWidth` long ±1, on all four sides; at the top-left corner the ring's outer edge passes through the radius-13 arc within 1.5 px.
  - `test_unhovered_windows_have_no_ring`: the same scan on the second pane finds no run of that colour.
  - `test_label_colours`: the brightest pixel of the hovered caption row is within 12 per channel of `#f2ebe9`, the unhovered one of `#8f8589` (rest), the row sampled `labelMarginTop` below the frame bottom.
  - `test_label_row_geometry`: the caption's left edge sits `labelIconSize + labelGap` ±2 right of the icon's left edge, and the icon's height is 18 ±1 (measured on the icon tile's non-background bounding box).
  - `test_card_shadow_follows_the_chart_css`: below the unhovered thumbnail at 4, 16 and 28 px, `1 - luminance(seen)/luminance(expected_without_shadow)` is within 0.05 of `css_alpha(css_shadow(overview.window.shadow), size, point)`, where `expected_without_shadow` is Task 5's dim formula applied to the baseline pixel.
  - `test_there_is_no_close_button`: hovering a thumbnail adds no light pixels in its top-right corner (max luminance there stays below the ring colour's).
- [ ] **Step 2: run:** FAIL. **Step 3:** edit the QML in the patch, prebuild, push, install. **Step 4: run:** PASS; where the shadow is off by more than 0.05, tune `DropShadow` radius and samples until it passes, and record the final numbers as metrics in the generator, not in QML. **Step 5: commit** "Overview: blood ring, label row and card shadow as the chart".

### Task 7: Overview strip and search, per monitor

**Files:** Modify `ichor-qml.patch`, `tests/vm/test_overview.py`. Research rows "Search field", "Desktop strip", "Search only on the main monitor", "Typing filters all screens".

**Interfaces:**
- `DesktopBar.qml` is rewritten to the chart's strip: `IchorMetrics.stripThumb*` thumbnails with `stripGap`, a `stripActiveRingWidth` ring in `stripActiveRingColor` on the current desktop and `stripInactive*` on the others, a dashed add tile `stripAddSize` square with `list-add-symbolic` at 14 px, centred horizontally at `stripTop`. On a portrait output the whole strip is scaled by `portraitStripScale`. The desktop-delete button on hover stays.
- `Main.qml`: the search field is a `Rectangle` with `TextInput`, `edit-find-symbolic` icon and the placeholder "Type to filter windows" (`searchWidth` x `searchHeight`, radius, background, border, padding, gap, placeholder colour), visible only when `targetScreen` is `KWinComponents.Workspace.screenOrder[0]`, placed `searchGapBelowStrip` under the strip. On the other views `Keys.onPressed` appends printable `event.text` to `effect.searchText` and handles Backspace, so typing filters every screen from any monitor.
- The heap's top inset is `stripTop + thumb height + heapGapBelowStrip` (no search) or `... + searchGapBelowStrip + searchHeight + heapGapBelowSearch` (main).

- [ ] **Step 1: VM checks** (`outputs=3`, the middle output made primary with `vm.make_primary`, 4 desktops from the bar plan's setup or `kwriteconfig6` through the VM check's own setUp):
  - `test_the_strip_is_on_every_monitor`: on each output, scanning the row `stripTop + 19` finds 4 thumbnails; the active one's ring is exactly the `#d42a35` run of width 2 (±0) and the others show 1 px runs of the inactive colour; thumbnail widths measured between rings are 64 (±1) landscape and `round(64*0.8)` on the portrait output (`vm.outputs()` decides which).
  - `test_the_strip_is_centred_and_spaced`: the left and right margins around the strip differ by at most 2 px; the gap between thumbnails is 8 ±1.
  - `test_the_add_tile_is_38_with_a_dashed_border`: a 38x38 box right of the last thumbnail, its border row alternating between the border colour and the background along the top edge.
  - `test_search_is_only_on_the_main_monitor`: on the primary a 260x30 (±1) box with a 1 px border near `rgba(242,235,233,.08)` over its fill exists under the strip, centred; the same region on the other two outputs equals the plain dimmed background.
  - `test_search_box_uses_the_chart_background`: the box interior is the `rgba(26,23,27,.85)` blend over the dimmed wallpaper within 4.
  - `test_typing_on_another_monitor_filters_every_screen`: pointer on the right monitor, `vm.key("tap", ...)` for the first letters of one pane's title; only the panes whose title matches keep a thumbnail on every output (pixel presence of each pane's swatch colour), and the search text shows in the main field.
- [ ] **Step 2: run:** FAIL. **Step 3:** implement in the patch, prebuild, push, install. **Step 4: run:** PASS. **Step 5: commit** "Overview: the chart's strip on every monitor, search on the main one".

### Task 8: The Ichor Alt+Tab switcher package

**Files:** Modify `generate/switcher.py` (real `main.qml`); create `steps/system/41-switcher.sh`; modify `tests/unit/test_switcher.py`, `tests/vm/test_switcher.py` (new). Research section 5.

**Interfaces:**
- `steps/system/41-switcher.sh`: builds the tree with `python3 -m generate.switcher --build DIR`, syncs it to `${XDG_DATA_HOME:-~/.local/share}/kwin/tabbox/<Id>` (replace, never merge), removes older `kwin/tabbox/ichor-*` directories, applies `switcher.settings()`. `kwinrc` changes make the existing session step's KWin `reconfigure` load it; the session part adds `steps/session/41-switcher.sh`, stamp-driven like Task 4, that runs `reconfigure` once when `[TabBox] LayoutName` differs from the applied stamp.
- `main.qml`: root `KWin.TabBoxSwitcher`; an `Instantiator` (active: `tabBox.visible`) creating a `PlasmaCore.Dialog` with the stock flags (`Qt.ToolTip | Qt.X11BypassWindowManagerHint`), centred on `tabBox.screenGeometry`. Content: a `GridView` of fixed-width cards, `cellWidth = cardWidth + glassGap`, columns `min(count, floor((0.9*screenWidth - 2*glassPadding + glassGap) / cellWidth))`, wrapping rows. Each card: padding `cardPadding`, radius `cardRadius`; selected card `selectedBackground` fill plus an inset `selectedRingWidth` ring in `selectedRingColor`; a `thumbHeight` box (radius `thumbRadius`, `thumbBackground`, `thumbOutline` 1 px) holding a fit-and-centred `KWin.WindowThumbnail`; below it at `labelMarginTop` a `Row` of a `labelIconSize` `Kirigami.Icon` (`model.icon`) and a caption (`labelFontSize`, elided, colour by selection, `labelGap`). No close button. The glass is the Plasma style's dialog background (Plan 04a).

- [ ] **Step 1: unit tests** (extend `test_switcher.py`): `test_main_qml_uses_only_metrics_for_numbers` (no numeric literal other than 0, 1, 0.5, 2 in `main.qml`, which are structural), `test_no_close_button_in_the_switcher`, `test_step_syncs_one_package_and_prunes_old_ones` (fake `$XDG_DATA_HOME` with a stale `ichor-deadbeef`; after the step only the current Id exists; a second run changes nothing).
- [ ] **Step 2: run:** FAIL. **Step 3: implement.** **Step 4: run:** PASS.
- [ ] **Step 5: VM check** `test_switcher.py::Selection.test_layout_is_the_ichor_package_and_scope_follows_the_chart`: `kreadconfig6 --file kwinrc --group TabBox` returns the `ichor-*` LayoutName, `DesktopMode 1`, `MultiScreenMode 0`, `ShowScreenMode 0`; KWin's journal has no `brokentabbox` and no fallback warning. Run `tests/run --vm`: PASS after install.
- [ ] **Step 6: commit** "Ichor Alt+Tab: the chart's thumbnail grid as a KWin window switcher package".

### Task 9: Alt+Tab measured against the chart, with the backdrop

**Files:** Modify `generate/switcher.py` (`main.qml` backdrop), `tests/vm/test_switcher.py`, `spec/conflicts.json`.

**Interfaces:** a second `PlasmaCore.Dialog` in the same `Instantiator`, created first so it stacks beneath the grid: full `tabBox.screenGeometry`, `backgroundHints: PlasmaCore.Dialog.NoBackground`, content `Rectangle { color: backdropColor with alpha backdropAlpha }`. If the first VM run shows the backdrop above the glass, call `raise()` on the grid dialog once both are visible.

- [ ] **Step 1: VM checks.** Setup: five panes spread over the outputs (`ichor-pane-a..e`, distinct swatch colours), one active on the primary. Open with `vm.key("down","alt")`, `vm.key("tap","tab")`, screenshot, then `vm.key("up","alt")`.
  - `test_cards_are_200_wide_16_apart_with_a_2px_inner_ring`: scanning the row through the selected card's thumb finds the `#d42a35` ring as a 2 px run on both sides of a 200 ±1 wide card; neighbouring cards sit 16 ±1 apart. The ring being the exact opaque colour also proves the glass stacks above the backdrop.
  - `test_selected_card_is_blood_at_22_percent`: a pixel inside the card, away from the thumbnail, equals the glass pixel blended with `rgba(163,18,31,.22)` within 4 (the glass pixel read from an unselected card at the same relative position).
  - `test_thumb_box_is_130_with_a_radius_8_corner`: the box height, and the dark corner arc, match within 1.5 px.
  - `test_label_icon_is_20_and_text_colours_follow_selection`: as Task 6 with `labelIconSize`, ivory selected, fog rest.
  - `test_there_is_no_close_button`: hovering the selected card adds nothing bright in its top-right corner.
  - `test_backdrop_dims_the_active_monitor_only`: outside the glass on the active output a pixel equals `0.7*baseline + 0.3*abyss` within 4; on the other outputs it equals the baseline.
  - `test_a_single_window_still_centres_the_card`: with one window open the card's centre is within 2 px of the output's centre.
  - `test_many_windows_wrap_inside_ninety_percent`: open ten panes; the glass width never exceeds 90% of the output width and the grid shows two rows.
- [ ] **Step 2: run:** FAIL. **Step 3:** implement the backdrop in `generate/switcher.py`'s `main.qml`; add the conflicts entry `switcher card width`: `switcher.card.width = 200` against the `flex:1` arithmetic (194.8). **Step 4: run** `tests/run` and `tests/run --vm`: PASS. **Step 5: commit** "Alt+Tab: measured grid, selection ring and backdrop dim".

### Task 10: Reliability and the record

**Files:** Modify `tests/vm/test_overview.py`, `tests/vm/test_switcher.py`, `tests/vm/test_reliability.py` (effect list), `docs/superpowers/specs/2026-12-15-ichor-rice-design.md`.

- [ ] **Step 1: VM checks:**
  - `test_no_cores_and_no_qml_errors`: `coredumpctl list --since boot` has no `kwin_wayland`; the journal has no line from `ichor_overview`, `org.kde.ichor.overview` or the switcher package containing `Error`/`TypeError`/`ReferenceError`.
  - `test_unplugging_an_output_in_the_overview_does_not_crash`: with the overview open, `kscreen-doctor output.<third>.disable`, wait, close, re-enable; `kwin_wayland` pid unchanged.
  - `test_a_kwin_mismatch_refuses_the_fork`: `dnf --assumeno upgrade kwin` (or `dnf5 repoquery --requires ichor-overview`) shows `kwin = <installed EVR>`; the transaction is refused or holds kwin back.
  - `test_second_install_rebuilds_nothing`: run twice; the second prints `ichor-overview (cached)` or no build line, `changed=0`.
  - `tests/vm/test_reliability.py`: the loaded-effects expectation lists `ichor_overview` and no longer `overview`.
- [ ] **Step 2: run** `tests/run --vm`: FAIL where the lists differ, then fix; rerun the full suite from a reset (`bench.first_install` does the reset): PASS.
- [ ] **Step 3: record** in the spec's "Known differences": the stock Alt+Tab opens on the second window (ruling 14); Overview has no KRunner results (ruling 8); the Overview window thumbnails are the live windows with their real title bars and a 10 px ring radius (rulings 5, 6); the switcher glass grows with the card count (ruling 11); Better Blur DX on the switcher glass and the llvmpipe blur were not asserted (blur is not enabled by default on llvmpipe). Update the line "Overview dims the wallpaper and doesn't blur it" to say the fork dims it as the chart does.
- [ ] **Step 4: commit** "Overview and Alt+Tab: reliability checks and the known differences".

---

## Self-review

- **Spec coverage.** D6 (fork, build model, versionlock, enable, stock off, shortcut and corner, full-bleed dim, 3 px ring, label row, strip, search): Tasks 3-7. D7 (package, grid, backdrop): Tasks 8-9. D8 (one 14 px glass): the switcher glass is the Plasma style's dialog background; its 14 px radius is Plan 04a's, and `switcher.glass.radius` is in the metrics for the check in Task 9. Call 3 (ABI hold) and call 17 (system part writes, session part applies once): Tasks 3, 4, 8. Calls 9 and 16: Tasks 2, 3.
- **Type consistency.** `IchorMetrics` names are defined in Task 2 and used unchanged in Tasks 5-7; `package_id()` feeds `LayoutName` in Tasks 2 and 8; `vm.*` helpers are defined in Task 1 and used in 4-10.
- **Proportion.** About the length of the spec; the visual tasks name checks and interfaces, not QML bodies.
