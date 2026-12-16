# Ichor 03: Packages and Lock Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `install` puts the KWin-coupled set on the machine at exact versions and keeps it there:
- patched Klassy and Darkly, built from `packages/`
- Better Blur DX and Rounded Corners, from pinned RPM files
- a versionlock over that set and the Plasma release it was built against

**Architecture:**
- `lib/packages.sh` builds each `packages/<name>/` spec with `rpmbuild` into a cache keyed by every input. Inputs are the spec, the patches, the pinned source, and the installed KWin, Qt and Frameworks. A cache hit skips `builddep` and the compile.
- Built RPMs and the pinned add-on RPMs are served from a local repo, `ichor-local`, and installed by exact NEVRA.
- `generate/versionlock.py` merges the Ichor entries into `/etc/dnf/versionlock.toml` and keeps anyone else's entries.
- On the test bench, `tests/bench/prebuild` runs the same builder in a `fedora:45` container (2 CPUs, thermal pause). The VM therefore finds its RPMs in the cache it is given and never compiles.
- Patches add config keys whose defaults keep upstream behaviour. Plan 03b writes the Ichor values into them from `spec/`.

**Tech Stack:** bash (install steps, lib), Python 3 stdlib with `tomllib` (versionlock merge, tests), rpm-build, createrepo_c, dnf5, Docker (bench only), C++/Qt6 (patches).

**Spec:** `docs/superpowers/specs/2026-12-15-ichor-rice-design.md` (approach B; calls 3, 11; Risks: COPR drift). Research: `.superpowers/research/packages.json` and `.superpowers/research/files/`.

## Global Constraints

- **KWin tested:** `6.8.4-2.fc45` (`lock/kwin.tested`). The Plasma release set is every installed package whose `%{VERSION}` equals kwin's `6.8.4` (87 packages on the VM).
- **Klassy 6.7.4 source:** `https://github.com/paulmcauley/klassy/archive/v6.7.4/klassy-6.7.4.tar.gz`, sha256 `f46642ace2eb2642dce9eabfd04ad7673f2f06a16ee6dffb459a5bccaad1abe6`.
- **Darkly 0.5.49 source:** `https://github.com/Bali10050/Darkly/archive/v0.5.49/Darkly-0.5.49.tar.gz`, sha256 `14e4072d72fe946f4ad095a1a02411a6b0518b03ff065db17cf044553aa3fb03`.
- **Better Blur DX:** `kwin-effects-better-blur-dx-2.6.0-1.20261209_133349git811bce8.fc45.x86_64.rpm`
  - from `https://download.copr.fedorainfracloud.org/results/infinality/kwin-effects-better-blur-dx/fedora-45-x86_64/11464342-kwin-effects-better-blur-dx/`
  - sha256 `8aea7ad81b3191d43d4a2cd6783786cc9326bd2b59cf79c9b183f631ecfd050b`
- **Rounded Corners:** `kwin-effect-roundcorners-0.11.0.13-6.8.4.fc45.x86_64.rpm`
  - from `https://download.copr.fedorainfracloud.org/results/matinlotfali/KDE-Rounded-Corners/fedora-45-x86_64/11480007-kwin-effect-roundcorners/`
  - sha256 `8dfed75942243456f947f57b3b30f51dd84e20ec568617d3b1cccc3a4c11a816`
- **Builds:** Qt6 only. Nothing on the VM uses Qt5: there is no `qt5-qtbase` and no Qt5 styles directory. Release tags are `1.ichor<N>%{?dist}`.
- **Build jobs:** `ICHOR_BUILD_JOBS` (default `nproc`). The bench passes 2.
- **System files:** no edits to files an RPM owns.
  - The local repo lives in `/var/lib/ichor/repo` and `/etc/yum.repos.d/ichor-local.repo`.
  - `/etc/dnf/versionlock.toml` is a `%ghost` meant for users.
- **Second run:** a second `install` makes no dnf transaction and builds nothing.

## Review Focus

1. **The pinned add-on URL is gone and nothing is cached** (COPR prunes old builds after 14 days). `install` stops with exit 4 and says to run `./upgrade` on the test bench. It never falls back to another version.
2. **Someone else's versionlock entries:** they survive every run unchanged. Only entries commented `ichor` are rewritten.
3. **A cached build for a different Qt or Frameworks:** the cache key changes, so the plugin is rebuilt rather than loaded against the wrong ABI.
4. **A build that fails halfway:** it leaves no cache entry and nothing in the local repo. The next run starts the build again.
5. **Locks that dnf ignores:** an EVR written in the wrong format would be ignored without a word. A VM test proves `dnf5 check-upgrade` honours an Ichor-written lock.

---

## File Structure

- `lib/packages.sh`: `package_key`, `build_package`, `publish_local_repo`, `install_local_rpms`
- `lib/lock.sh`: `ichor_lock_set`, `apply_versionlock`
- `generate/versionlock.py`: `merge(current: str, ours: list[tuple[str, str]]) -> str`, CLI `--merge FILE` reading `name evr` lines on stdin
- `packages/klassy/{klassy.spec,ichor-shadow.patch,ichor-ring.patch,ichor-titlebar-height.patch}`
- `packages/darkly/{darkly.spec,ichor-radii.patch,ichor-menus.patch}`
- `lock/downloads.tsv`: adds `klassy-source`, `darkly-source`, `better-blur-dx-rpm`, `roundcorners-rpm`
- `steps/system/20-packages.sh`
- `tests/bench/prebuild`: container build for the test bench
- `tests/unit/test_packages.py`, `tests/unit/test_versionlock.py`
- `tests/vm/vm.py`: caches `downloads/` and `rpms/` both ways
- `tests/vm/test_reliability.py`: new package and lock checks

---

### Task 1: Package builder and its cache

**Files:**
- Create: `lib/packages.sh`, `tests/unit/test_packages.py`

**Interfaces:**
- Consumes: `fetch_pinned <name>` (prints a cached path), `as_root`, `changed`/`ok`.
- Produces:
  - `package_key <name>`: prints a sha256 over
    - the sorted file contents under `packages/<name>/`
    - the `<name>-source` row of `lock/downloads.tsv`
    - `rpm -q --qf '%{NAME}-%{EVR}\n' kwin kdecoration qt6-qtbase kf6-kconfig`
  - `build_package <name>`: sets the global `BUILT_DIR` to `${ICHOR_CACHE:-…/ichor}/rpms/<name>-<key>`, which holds the package's binary RPMs, without debuginfo or debugsource.
    - On a hit (`$BUILT_DIR/.complete` exists): calls `ok`, runs no dnf and no rpmbuild.
    - On a miss:
      1. `as_root dnf5 builddep -y <spec>`
      2. `rpmbuild -bb --define "_topdir <tmp>" --define "_smp_ncpus_max ${ICHOR_BUILD_JOBS:-$(nproc)}"`, with the source tarball and patches in `SOURCES`
      3. copy into `$BUILT_DIR.part`, then rename, then touch `.complete`, then call `changed`
    - On failure: removes `.part` and returns non-zero.

- [ ] **Step 1: Write the failing tests** in `tests/unit/test_packages.py`. Each one runs `bash -c 'source lib/common.sh lib/download.sh lib/packages.sh; …'` with fake `rpm`, `rpmbuild`, `dnf5` and `sudo` scripts first on `PATH`. The fakes log their argv to a file, and fake `rpmbuild` writes `RPMS/x86_64/demo-1-1.x86_64.rpm` and `demo-debuginfo-1-1.x86_64.rpm`. Uses a `packages/demo/` tree in a temp `ICHOR_REPO` copy.
  - `test_first_build_runs_builddep_and_rpmbuild_and_caches_without_debuginfo`
  - `test_second_build_is_a_cache_hit_with_no_dnf_or_rpmbuild`
  - `test_key_changes_when_a_patch_changes`
  - `test_key_changes_when_qt_changes`: the fake `rpm` reports a different `qt6-qtbase` EVR.
  - `test_failed_rpmbuild_leaves_no_cache_entry`
  - `test_build_jobs_are_capped`: `ICHOR_BUILD_JOBS=2` reaches rpmbuild as `_smp_ncpus_max 2`.
- [ ] **Step 2:** Run `python3 -m unittest tests.unit.test_packages`. Expected: FAIL (`lib/packages.sh` missing).
- [ ] **Step 3:** Implement `lib/packages.sh`. Report through `BUILT_DIR` and the tally only, never through return codes used with `&&`.
- [ ] **Step 4:** Run `tests/run`. Expected: OK.
- [ ] **Step 5:** Commit "Package builder with an input-keyed RPM cache".

### Task 2: Bench prebuild in a container

**Files:**
- Create: `tests/bench/prebuild`
- Modify: `tests/vm/vm.py` (`push_cache`/`pull_cache` carry `downloads/` and `rpms/`)

**Interfaces:**
- `tests/bench/prebuild [name...]`: defaults to every `packages/*/`.
  1. Runs `docker run --rm --cpus 2 -e ICHOR_BUILD_JOBS=2` on `fedora:45`, mounting the repo read-only and `$ICHOR_HOST_CACHE` as the cache.
  2. Installs `kwin kdecoration qt6-qtbase kf6-kconfig rpm-build dnf5-plugins` in the container.
  3. Refuses with exit 3 unless the container's kwin EVR is in `lock/kwin.tested`.
  4. Calls `build_package` for each name.
  - While the container runs, a watcher reads `read_cpu_temp`/`guard_decision` from `fedora-vm --source-only`. It runs `docker pause` at 97 °C and `docker unpause` at 87 °C, logging to `$ICHOR_HOST_CACHE/prebuild-guard.log`.
- `vm.push_cache()` copies the host cache's `downloads/` and `rpms/` into the guest's `~/.cache/ichor/`, and `pull_cache()` copies them back.

- [ ] **Step 1: Write the failing test** `tests/unit/test_vm_wait.py::CacheSync::test_push_cache_sends_downloads_and_rpms`. Point a fake `fedora-vm` at a temp dir and assert both trees arrive.
- [ ] **Step 2:** Run it. Expected: FAIL.
- [ ] **Step 3:** Implement the `vm.py` change and `tests/bench/prebuild`. Container work runs as root, which `as_root` already handles.
- [ ] **Step 4:** Run `tests/run`. Expected: OK. Then run `tests/bench/prebuild demo`, which uses a `packages/demo` fixture passed via `ICHOR_PACKAGES`. Expected: an RPM under the host cache, and the guard log exists.
- [ ] **Step 5:** Commit "Bench prebuild: the install's own builder in a fedora:45 container".

### Task 3: Klassy, patched

**Files:**
- Create: `packages/klassy/klassy.spec` and the three patches
- Modify: `lock/downloads.tsv`

**Interfaces:**
- Produces: the `klassy` RPM. Each new key's default keeps Klassy's stock behaviour.
  - `[ShadowStyle]`:
    - `ShadowCss` (Bool, default false)
    - `ShadowCssOffsetYActive/Inactive`, `ShadowCssBlurActive/Inactive`, `ShadowCssSpreadActive/Inactive` (Int)
    - When `ShadowCss=true`, `createShadowObject` draws one shadow of that offset, blur and spread. The geometry is from the research: overlap = −spread, offset = (0, offsetY), radius = max(0, corner radius + spread).
  - `[Windeco] ButtonOutlineWidth` (Double, default 0, meaning stock 1.001 cosmetic): when > 0, the ring pen is `width × scale`, inset by `width/2`, so the outer diameter equals the ring size.
  - `[TitleBarSpacing] TitleBarHeightFromButtons` (Bool, default false): when true, the title bar height is the padded button size plus the margins, without the font height.
- Spec: start from the research's `klassy-ichor.spec`.
  - Remove the KF5 and Qt5 BuildRequires.
  - Add `-DBUILD_QT5=OFF`.
  - Drop the `libklassycommon5`/`klassy5.so` `%files` lines.
  - Set `Release: 1.ichor1%{?dist}`.

- [ ] **Step 1:** Add `klassy-source` to `lock/downloads.tsv` (Global Constraints).
- [ ] **Step 2:** Write the spec and the three patches, adding the kcfg entries to `libbreezecommon/breezesettingsdata.kcfg`.
- [ ] **Step 3:** Run `tests/bench/prebuild klassy`. Expected:
  - rpmbuild exits 0
  - `rpm -qpl` lists `/usr/lib64/qt6/plugins/org.kde.kdecoration3/org.kde.klassy.so`
  - `strings` on `libklassycommon6` finds `ShadowCssBlurActive`, `ButtonOutlineWidth` and `TitleBarHeightFromButtons`
- [ ] **Step 4:** Commit "Klassy 6.7.4 with CSS shadows, a ring width and a font-independent title bar".

### Task 4: Darkly, patched

**Files:**
- Create: `packages/darkly/darkly.spec`, `ichor-radii.patch`, `ichor-menus.patch`
- Modify: `lock/downloads.tsv`

**Interfaces:**
- Produces: the `darkly` RPM, with `darkly6.so` installed under `/usr/lib64/qt6/plugins/styles/`. Each new key's default keeps Darkly's stock behaviour.
- `ichor-radii.patch`, `[Common]`:
  - `ControlRadius` (Int, default −1 = stock): push buttons, line edits, spin boxes and combos.
  - `CheckBoxRadius` (Int, default −1 = stock).
  - These replace the call sites the research lists (darklyhelper.cpp: 829, 1045, 1159, 1275; darklystyle.cpp: 6039).
- `ichor-menus.patch`, `[Style]` (the chart's `menus.json` values arrive through these in Plan 03b):
  - `MenuBackgroundColor` (Color with alpha; invalid by default = stock Base plus `MenuOpacity`)
  - `MenuOutlineColor` (Color; invalid = stock)
  - `MenuHoverColor` (Color; invalid = stock focus colour) and `MenuHoverInset` (Bool, default true)
  - `MenuFramePadding` (Int, −1 = stock 4)
  - `MenuSeparatorMargin` (Int, −1 = stock)
  - `MenuItemSidePadding` (Int, −1 = stock), `MenuIconSize` (Int, −1 = stock), `MenuIconTextGap` (Int, −1 = stock)
  - `MenuShortcutColor` and `MenuShortcutHoverColor` (Color; invalid = stock)
  - `MenuShadowCss` (Bool, default false) with `MenuShadowOffsetY`, `MenuShadowBlur`, `MenuShadowSpread` (Int) and `MenuShadowOpacity` (Int, percent), for the menu tiles in darklyshadowhelper.cpp
- Spec: the deltacopy template from the research.
  - `%bcond kf5 0`, so it is Qt6 only.
  - `Release: 1.ichor1%{?dist}`.

- [ ] **Step 1:** Add `darkly-source` to `lock/downloads.tsv`.
- [ ] **Step 2:** Write the spec and both patches, with kcfg entries in `kstyle/darkly.kcfg`.
- [ ] **Step 3:** Run `tests/bench/prebuild darkly`. Expected:
  - rpmbuild exits 0
  - `rpm -qpl` lists `darkly6.so`
  - `strings darkly6.so` finds `ControlRadius`, `MenuHoverColor` and `MenuShadowBlur`
- [ ] **Step 4:** Commit "Darkly 0.5.49 with per-control radii and configurable menus".

### Task 5: Pinned add-ons, the local repo and the lock

**Files:**
- Create: `lib/lock.sh`, `generate/versionlock.py`, `tests/unit/test_versionlock.py`
- Modify: `lib/packages.sh` (`publish_local_repo`, `install_local_rpms`), `lock/downloads.tsv`, `tests/unit/test_packages.py`

**Interfaces:**
- `publish_local_repo <rpm>...`:
  1. Copies the RPMs that differ into `/var/lib/ichor/repo`.
  2. Runs `createrepo_c --update` only when something was copied.
  3. Writes `/etc/yum.repos.d/ichor-local.repo` with `name=Ichor local packages`, `baseurl=file:///var/lib/ichor/repo`, `enabled=1`, `gpgcheck=0`, `metadata_expire=0` and `skip_if_unavailable=1`, only when its content differs.
- `install_local_rpms <rpm>...`: installs every file whose `%{NAME}-%{EVR}.%{ARCH}` is not already installed, in one `as_root dnf5 install -y` transaction.
- `ichor_lock_set`: prints `name evr` lines for every installed package whose `%{VERSION}` equals kwin's, plus `klassy darkly kwin-effects-better-blur-dx kwin-effect-roundcorners`. It uses `%{EVR}`.
- `merge(current, ours)`:
  - keeps every `[[packages]]` entry whose `comment` is not `ichor`
  - replaces the rest with one entry per `ours` row: `comment = "ichor"`, condition `evr = <evr>`
  - output is deterministic: `version = "1.0"` first, then the others' entries, then the Ichor entries sorted by name
- `apply_versionlock`: writes the merged file with `as_root install -m 644` only when it differs.

- [ ] **Step 1:** Add `better-blur-dx-rpm` and `roundcorners-rpm` to `lock/downloads.tsv`.
- [ ] **Step 2: Write the failing tests:**
  - `test_versionlock.py`:
    - `test_empty_file_gets_version_and_ichor_entries`
    - `test_other_entries_survive_unchanged`
    - `test_ichor_entries_are_replaced_not_duplicated`
    - `test_merge_is_idempotent`
    - `test_output_parses_with_tomllib`
  - `test_packages.py`:
    - `test_publish_copies_once_and_runs_createrepo_once`
    - `test_install_local_rpms_skips_installed_nevras`
    - `test_missing_pinned_rpm_stops_with_the_upgrade_hint` (a `file://` URL that does not exist and an empty cache: exit non-zero, stderr names `./upgrade`)
- [ ] **Step 3:** Run them. Expected: FAIL.
- [ ] **Step 4:** Implement. `fetch_pinned`'s failure message for `*-rpm` names gains "the pinned build may have been pruned upstream: run ./upgrade on the test bench".
- [ ] **Step 5:** Run `tests/run`. Expected: OK.
- [ ] **Step 6:** Commit "Serve pinned and built RPMs from a local repo; lock the Plasma release with them".

### Task 6: The packages step, proven on the VM

**Files:**
- Create: `steps/system/20-packages.sh`
- Modify: `tests/vm/test_reliability.py`

**Interfaces:**
- `20-packages.sh step_main`, in order:
  1. `ensure_rpms rpm-build createrepo_c dnf5-plugins`
  2. `build_package klassy` and `build_package darkly`
  3. `fetch_pinned better-blur-dx-rpm` and `fetch_pinned roundcorners-rpm`
  4. `publish_local_repo` over all four
  5. `install_local_rpms` over the same files
  6. `apply_versionlock`

- [ ] **Step 1:** Run `tests/bench/prebuild`, which fills the host cache.
- [ ] **Step 2: Write the failing VM checks** in `test_reliability.py`:
  - `test_1`: `rpm -q klassy darkly kwin-effects-better-blur-dx kwin-effect-roundcorners` succeeds. The Klassy and Darkly releases contain `ichor`, and the add-ons are the pinned EVRs.
  - `test_2`: the second install adds no line to `dnf5 history list`, and its output has no `built`.
  - `test_6_lock_covers_the_plasma_release`: `dnf5 versionlock list` names kwin, kdecoration, plasma-workspace and all four Ichor packages.
  - `test_7_dnf_honours_an_ichor_lock`:
    1. Pick a package that `dnf5 check-upgrade` lists, using the VM's current upgrades.
    2. Add an Ichor-format entry for it, through `generate.versionlock` with its installed EVR.
    3. Expected: `check-upgrade` no longer lists it.
    4. Restore the file.
  - `test_8_addon_plugins_resolve`: `ldd` on the four plugin `.so` files shows no `not found`.
  - `test_9_other_locks_survive`: write a foreign entry, rerun install, and the entry is still there.
- [ ] **Step 3:** Run `tests/run --vm`. Expected: the new checks fail before the step exists.
- [ ] **Step 4:** Write `steps/system/20-packages.sh`.
- [ ] **Step 5:** Run `tests/run --vm`. Expected: OK. The guest compiled nothing (the step output says `cached`).
- [ ] **Step 6:** Commit "Packages step: Ichor builds and add-ons installed, held with Plasma".
