# Ichor 08: Upgrade Guard and Final Run from Reset Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The reproduced desktop stays correct over time, and one run proves all of it.
- A Fedora or Plasma update can no longer break the look without anyone knowing:
  - `install` refuses an untested KWin.
  - It moves a machine forward only to a Plasma release the bench has tested.
  - A login check sends one notification when the desktop is off the tested state.
  - `upgrade` on the test bench rebuilds the patched packages for a new release and commits the new lock only when everything is green.
- Install speed and idempotence have budgets.
- One gate, `tests/run --vm-full` from `reset`, proves the whole look.
- `pc-setup`'s Ansible applies these dotfiles.

**Architecture:**
- **The lock names a target.**
  - `lock/kwin.tested` keeps every KWin that has passed, oldest first. Lines are only ever appended. The last line is the target.
  - `lock/plasma.tested` holds the target's whole Plasma release set (`name evr`).
  - `steps/system/20-packages.sh` first calls `follow_tested_release`. When the installed KWin is an older tested one, it:
    1. releases the Ichor holds
    2. installs the exact target set in one dnf transaction
    3. lets the existing hold, `package_key` rebuild, install and lock steps run as before
  - A KWin that is not in `kwin.tested` is still refused by preflight. Nothing is ever downgraded.
- **The login guard.**
  - `install --check` runs `generate/guard.py`, outside preflight and outside the install lock. It collects:
    - the installed and running KWin
    - the effects enabled in kwinrc against KWin's loaded effects
    - the decoration plugin and the widget style against `generate.look` rows
  - It sends one desktop notification listing every finding.
  - A user unit, `ichor-guard.service`, runs it at every login. This also covers the case that is silent today: `ichor-session.service` exiting 3 on an untested KWin.
- **`upgrade`** (repo root, test bench only) finds the newest KWin in Fedora 45 (or `updates-testing`). It then:
  1. rewrites the lock: `abi.tested`, the Plasma-version `*-source` rows, the KWin-coupled COPR rows, `kwin.tested` and `plasma.tested`
  2. runs `tests/bench/prebuild`, `tests/run` and `tests/run --vm-full` on a VM updated to current Fedora
  3. commits on green, and restores the lock files otherwise
  - The rewriting logic is pure Python in `generate/lockbump.py`.
- **Performance.** `run_part` times each step. On a fresh path the bench records a stock-Breeze baseline in the same VM run, before `install`:
  - KWin frame render times through `KWIN_LOG_PERFORMANCE_DATA`
  - plasmashell idle CPU and RSS
  - login-to-desktop time

  `tests/vm/test_timing.py` measures the same after install and checks ratios against that baseline. It also checks a wall-clock budget for a no-op install, and that a no-op install touches no file and keeps plasmashell's PID.
- **The look gate.** `tests/run --vm-full` refuses `ICHOR_VM_REUSE` and runs the VM suite through `tests/gate.py`. The gate fails on any skip that is not on `tests/vm/skips.allowed`. A unit test fails when a `spec/surfaces/<id>.json` surface is not referenced by any test outside `tests/unit`, unless it is on that test's short allowlist.
- **The hand-off.** `pc-setup/ansible` gets a minimal `ichor` role:
  1. clones the dotfiles at `main`
  2. runs `./install` as the desktop user, under a sudoers drop-in that exists only for the run
  3. reports `changed` from install's own tally

**Tech Stack:** bash 5, Python 3 stdlib (`configparser`, `json`, `subprocess`, `unittest`), dnf5 and `dnf5 repoquery` in a `fedora:45` container, busctl, KWin D-Bus (`org.kde.kwin.Effects`, `org.kde.KWin.supportInformation`), `org.freedesktop.Notifications`, systemd user units, Ansible (ansible-core on the host), QEMU through `pc-setup/vm/fedora-vm`.

**Spec:** `docs/superpowers/specs/2026-12-15-ichor-rice-design.md`. It binds the following:
- Anti-goals: a silent break after an update; patching core Plasma
- Call 3 (version lock and `upgrade`), call 12 (one entry point, Ansible only clones and runs it), call 17 (system and session parts)
- "Version guard at runtime"
- Tests: Reliability (faked mismatch, `upgrade` dry run on `updates-testing`), Performance (against stock Breeze in the same run, thresholds from a recorded baseline), Look
- Risks: COPR drift, Rounded Corners requiring `kwin = 6.8.4`

**Grounding** (KWin `v6.8.4`, `/tmp/claude-1000/s/784336608249/scratchpad/src/kwin`, branch `Plasma/6.8` at `d9c2c75`):
- **Frame data:**
  - `src/core/renderloop.cpp:26`: `KWIN_LOG_PERFORMANCE_DATA=1` turns the frame log on.
  - `:166-175`: each output writes `kwin perf statistics <output>.csv` in KWin's working directory. Its columns are `target pageflip timestamp,pageflip timestamp,render start,render end,safety margin,refresh duration,vrr,tearing,predicted render time`, in steady-clock ns.
  - `plasma-kwin_wayland.service.in` is the unit that starts KWin.
- **Add-on coupling** (`rpm -qp --requires` on the cached files):
  - Rounded Corners requires `kwin(x86-64) = 6.8.4` and `libkwin.so.6`.
  - Better Blur DX requires `libkwin.so.6` and no `kwin =`; it dropped the pin on 2026-12-09.
  - Both ship `/usr/lib64/qt6/plugins/kwin/effects/plugins/<id>.so`.
- **KWin scripts share the `[Plugins]` keys:** `python3 -m generate.bar --settings` emits `kwinrc Plugins ichor-screensEnabled true`, and that script is not an effect.
- **Effects:** `src/org.kde.kwin.Effects.xml` exposes the properties `loadedEffects`, `listOfEffects` and `activeEffects`, and the methods `isEffectLoaded(s)` and `isEffectSupported(s)` on `/Effects`.
- **Running KWin and decoration:** `src/org.kde.KWin.xml:21` has `supportInformation`.
  - `src/workspace.cpp:1874` writes `KWin version: <x>`.
  - `src/decorations/decorationbridge.cpp:300` writes `Plugin: <id>` under the `Decoration` heading.
- **Look rows:** `python3 -m generate.look --settings` already emits:
  - `kdeglobals KDE widgetStyle Darkly`
  - `kwinrc org.kde.kdecoration2 library org.kde.klassy`
  - `kwinrc Plugins better_blur_dxEnabled true`, `kwin4_effect_shapecornersEnabled true`, `blurEnabled false`
- **VM:**
  - `pc-setup/vm/fedora-vm:43` keeps the VM key at `vm/state/id_ed25519`; `:227` holds `ssh_opts` (port 2222).
  - `:216-217` gives the test user `NOPASSWD` sudo, which is VM-only.
- `pc-setup/ansible/` holds only `.gitkeep`.

**Depends on:**
- **Plan 01:** `install`, `run_part`, the `changed`/`ok` tally, `preflight`, `session_env`, the `ichor-session.service` placement in `steps/system/90-session-unit.sh`, `tests/vm/vm.py`, and `tests/vm/bench.py` (`first_install`, `run_install`, `exit_code`).
- **Plan 03:** `lib/lock.sh` (`plasma_release`, `hold_plasma_release`, `apply_versionlock`, `release_versionlock`, `write_versionlock`), `generate/versionlock.py`, `build_package`/`package_key`, `fetch_pinned`, `tests/bench/prebuild`, `lock/abi.tested`, and `test_reliability.py` `test_3` (refusal) and `test_7` (dnf honours an Ichor lock).
- **Plan 03b:** `generate.look.settings()` rows (Grounding).
- **Plans 04b, 04c and 04d:** Plasma-version `*-source` rows in `lock/downloads.tsv` (`download.kde.org/stable/plasma/<version>/…`), and `test_fork_sources_match_the_tested_plasma`, which reads the version from `lock/kwin.tested`.
  - 04d's `ichor_overview` effect, built with `Requires: kwin = <build EVR>`.
- **Plan 04d:** `vm.key`, `vm.pointer`, `vm.outputs`.
- **Plan 05:** SDDM login over QMP in `vm.reboot()`, the `ichor_login` effect, and `plasma-kwin_wayland.service.d/ichor-lockscreen.conf`. Plan 08 adds its own drop-in name and does not touch that one.
- **Plans 06a and 06c:** the zsh/Starship first-prompt, fastfetch and Claude Code status-line budgets. Plan 08 does not repeat them.
- **Plans 06a, 06b, 06c and 07:** their `tests/real-machine/*.md` checklists, which the coverage test counts as references.

Tasks 1-5 do not need 04c-07 merged. Task 6 does.

## Global Constraints

- **Target:** Fedora 45 KDE with Plasma/KWin `6.8.4-2.fc45` today. `lock/kwin.tested` is append-only and its last line is the target. The functions that read it take the last non-empty line.
- **No downgrade, no RPM cache of Fedora packages.** If Fedora no longer offers the target set (fedora-updates keeps only the newest build), `install` stops and says to run `./upgrade` on the test bench.
- **No file an RPM owns is edited.** Ichor writes only:
  - `/etc/dnf/versionlock.toml`, an RPM `%ghost` meant for users
  - `/etc/sudoers.d/90-ichor-install`, which Ansible creates for one run and removes
  - the user's own `~/.config/systemd/user` units
- **No user, home or host values in code.** The Ansible repo URL is a role default variable. The VM user comes from `ssh`/`$HOME`, never a literal.
- **Heavy work goes through the shared lock.** `tests/bench/prebuild` and `tests/run --vm*` each take `ichor-heavy.lock`. `upgrade` calls them one after another and never holds that lock itself, so it cannot deadlock.
- **VM work happens only in Task 6's single final run.** The other tasks add VM modules and unit tests, and run `tests/run` (unit only).
- **Thresholds come from a measurement.** Every budget and ratio constant starts as `None`. A `None` constant fails its test with the measured value in the message. Task 6 writes each constant as the measurement plus 50 % headroom, rounded up, and puts the measured values in the commit message.
- **Comments:** only where the code cannot say it. No docs, journals or spec edits.
- **Personal data:** none in external requests. The Ansible default repo URL is the public dotfiles repo the user already publishes to.

## Parallel lanes

Each file has exactly one owning task, so lanes never edit the same file.

| Lane | Tasks | Notes |
|---|---|---|
| A | Task 1, then Task 3 | Task 3 consumes `tests/bench/release-set` and `generate/release.py` from Task 1. |
| B | Task 2 | |
| C | Task 4 | Owns `tests/vm/bench.py` and `lib/common.sh`, including the `ICHOR_VM_UPDATE` hook that Task 3 uses at run time. |
| D | Task 5 | Spans the dotfiles and pc-setup. |
| final | Task 6 | Runs after lanes A-D and after Plans 04c-07 are merged into `ichor` and from there into this branch. |

Lanes A-D start together. Files that the in-flight plans 04c-07 may also touch:
- `steps/system/20-packages.sh` (Task 1): one call at the top of `step_main`.
- `install` (Task 2): one `--check` branch.
- `lib/common.sh` (Task 4): `run_part` only.
- `tests/vm/bench.py` (Task 4): `_boot_and_install` only.

Keep those hunks small so the Task 6 merge is mechanical.

---

## File Structure

| File | Task | Role |
|---|---|---|
| `generate/release.py` | 1 | `tested_kwin(path)`, `tested_set(path)`, `forward_targets(tested, installed)` |
| `lib/lock.sh` | 1 | adds `follow_tested_release` |
| `lib/session.sh` | 1 | skips the session part while the running KWin is not the installed one |
| `generate/versionlock.py` | 1 | adds `--release-all` |
| `steps/system/20-packages.sh` | 1 | calls `follow_tested_release` first |
| `lock/plasma.tested` | 1 | the target Plasma release set |
| `tests/bench/release-set` | 1 | prints a Fedora 45 release set from a `fedora:45` container |
| `tests/unit/test_release.py`, `tests/unit/test_versionlock.py`, `tests/unit/test_plasmoids.py` | 1 | |
| `tests/vm/test_release.py` | 1 | |
| `generate/guard.py`, `systemd/ichor-guard.service` | 2 | |
| `install`, `steps/system/90-session-unit.sh` | 2 | |
| `tests/unit/test_guard.py`, `tests/vm/test_guard.py` | 2 | |
| `generate/lockbump.py`, `upgrade` | 3 | |
| `tests/bench/prebuild` | 3 | `ICHOR_PREBUILD_TESTING=1` enables `updates-testing` in the container |
| `tests/unit/test_lockbump.py`, `tests/unit/test_upgrade.py` | 3 | |
| `lib/common.sh` | 4 | `run_part` timing |
| `tests/vm/bench.py` | 4 | baseline, `ICHOR_VM_UPDATE` |
| `tests/vm/perf.py`, `tests/vm/test_timing.py`, `tests/unit/test_perf.py` | 4 | |
| `pc-setup/ansible/site.yml`, `pc-setup/ansible/roles/ichor/{defaults,tasks}/main.yml`, `pc-setup/ansible/test/syntax.sh` | 5 | |
| `tests/vm/test_handoff.py` | 5 | |
| `tests/run`, `tests/gate.py`, `tests/vm/skips.allowed` | 6 | |
| `tests/unit/test_coverage.py`, `tests/unit/test_runner.py` | 6 | |
| `tests/vm/test_wallpapers.py` | 6 | the `wallpapers` surface's explicit reference; `generate/wallpapers.py` and `steps/system/50-wallpapers.sh` are already delivered |
| `docs/superpowers/checklist.md` | 6 | ticks line 08 |

---

### Task 1: The tested release, and moving a machine forward to it

**Files:**
- Create: `generate/release.py`, `lock/plasma.tested`, `tests/bench/release-set`, `tests/unit/test_release.py`, `tests/vm/test_release.py`
- Modify: `lib/lock.sh`, `lib/session.sh`, `generate/versionlock.py`, `steps/system/20-packages.sh`, `tests/unit/test_versionlock.py`, `tests/unit/test_session.py`, `tests/unit/test_plasmoids.py` (the `kwin.tested` read at line 338)

**Interfaces:**
- `generate/release.py`:
  - `tested_kwin(path=REPO/"lock/kwin.tested") -> str`: the last non-empty line.
  - `tested_set(path=REPO/"lock/plasma.tested") -> dict[str, str]`: name to EVR.
  - `forward_targets(tested: dict, installed: dict) -> list[str]`: `name-evr` for every name that is installed at a different EVR, sorted. Names that are not installed are left out.
  - CLI:
    - `--target` prints `tested_kwin()`.
    - `--forward` reads installed `name evr` lines on stdin and prints `forward_targets`, one per line.
- `tests/bench/release-set VERSION [--testing]`:
  - Prints `name evr` for the newest build of every Fedora 45 package whose `%{VERSION}` equals `VERSION`, sorted. That is the same rule as `plasma_release` in `lib/lock.sh`.
  - It runs `docker run --rm fedora:45 dnf5 repoquery -q --latest-limit 1 --qf '%{version} %{name} %{evr}\n'`, adding `--enablerepo=updates-testing` with `--testing`.
  - It takes no heavy lock, because it does not compile.
- `python3 -m generate.versionlock --merge FILE --release-all`: drops every `ichor` entry and keeps everyone else's.
- `follow_tested_release` (in `lib/lock.sh`), using `as_root`, `changed`/`ok` and `write_versionlock`:
  - When the installed `kwin` VERSION-RELEASE equals `generate.release --target`: `ok "Plasma release <target>"`.
  - Otherwise, because preflight has already proven the installed KWin is an older tested one:
    1. write the `--release-all` merge
    2. `as_root dnf5 remove -y` the Ichor-pinned packages whose `rpm -q --requires` mentions `kwin` (that covers `kwin(x86-64) = …` and `libkwin.so`). The same step rebuilds and reinstalls them.
    3. `as_root dnf5 install -y <forward targets>` in one transaction, with no `--allowerasing`. A user's package that requires the old KWin therefore fails the transaction instead of being removed.
    4. `changed "Plasma moved to <target>: log out and back in"`
  - If the install transaction fails:
    1. reinstall the removed Ichor packages from `ichor-local`, then re-hold the installed release with `hold_plasma_release`
    2. `error "Fedora no longer offers the tested Plasma <target>: run ./upgrade on the test bench"`
    3. return 1
- `20-packages.sh step_main`: `follow_tested_release` runs right after `ensure_rpms`, before `hold_plasma_release`. Nothing else in the step changes.
- `run_session_part` (`lib/session.sh`): when the running KWin (`KWin version:` from `org.kde.KWin /KWin supportInformation`) differs from the installed `kwin` VERSION, it prints `ichor: session skipped (log out and back in to load KWin <installed>)` and returns 0. Without this, the same `install` run would restart plasmashell and load add-ons built for the new KWin inside the old one. The login unit applies the session part after the re-login.
- `lock/plasma.tested`: the output of `tests/bench/release-set 6.8.4`. It must list `kwin 6.8.4-2.fc45`, which is what the VM runs today.

- [ ] **Step 1: Write the failing tests.**
  - `test_release.py`:
    - `test_target_is_the_last_line` (a two-line fixture)
    - `test_forward_targets_skip_names_not_installed_and_equal_evrs`
    - `test_follow_is_ok_at_the_target`: bash with fake `rpm`, `dnf5` and `sudo` on `PATH`, `ICHOR_VERSIONLOCK` pointing at a temp file. No dnf call; the output says `ok`.
    - `test_follow_moves_an_older_tested_release`: the fake `rpm -qa` reports 6.8.3. One `dnf5 remove` of exactly the KWin-coupled Ichor names, then one `dnf5 install -y` with exactly the differing NEVRs and no `--allowerasing`. The Ichor entries are gone from the versionlock file, and other entries survive.
    - `test_follow_failure_rehold_and_message`: fake `dnf5` exits 1. Expect return 1, stderr naming `./upgrade`, and a versionlock that holds the installed release again.
    - `test_plasma_tested_holds_the_tested_kwin`: `tested_set()["kwin"] == tested_kwin()`.
  - `test_versionlock.py`: `test_release_all_keeps_foreign_entries`.
  - `test_session.py`: `test_session_part_waits_for_a_relogin_after_a_kwin_move` (the fake `busctl` reports `KWin version: 6.8.3`, the fake `rpm` reports 6.8.4; no step runs).
- [ ] **Step 2:** Run `tests/run`. Expected: FAIL.
- [ ] **Step 3:** Implement `generate/release.py`, `--release-all`, `follow_tested_release` and the one-line change to `20-packages.sh`. Then:
  - Write `tests/bench/release-set` and generate `lock/plasma.tested` with it.
  - Change `test_plasmoids.py:338` to `tested_kwin().split("-")[0]`.
- [ ] **Step 4:** Write `tests/vm/test_release.py`. It runs in Task 6, never now.
  - `test_installed_release_is_the_tested_one`: every `name evr` of the guest's `plasma_release` (run through `ssh` with `lib/lock.sh` sourced) appears in `lock/plasma.tested`.
  - `test_a_tested_release_is_kept`: the install output (`bench.first_install()`) has `ok       Plasma release 6.8.4-2.fc45` and no `Plasma moved`.
- [ ] **Step 5:** Run `tests/run`. Expected: OK.
- [ ] **Step 6:** Commit "Install follows the tested Plasma release and never past it", then push.

### Task 2: The login guard

**Files:**
- Create: `generate/guard.py`, `systemd/ichor-guard.service`, `tests/unit/test_guard.py`, `tests/vm/test_guard.py`
- Modify: `install` (adds `--check`), `steps/system/90-session-unit.sh` (places both login units)

**Interfaces:**
- `generate/guard.py`:
  - `findings(facts: dict, expected: dict) -> list[str]` is pure. `facts` keys:
    - `os` (ID and VERSION_ID)
    - `kwin_installed`
    - `kwin_running`: `KWin version:` from `supportInformation`
    - `decoration`: `Plugin:` under the `Decoration` heading
    - `enabled`: the `[Plugins]` keys of `$XDG_CONFIG_HOME/kwinrc` that end in `Enabled` and are `true`, read with `configparser` (`strict=False`, `interpolation=None`, `optionxform=str`)
    - `available`: `listOfEffects`
    - `supported`: the `isEffectSupported` answers for the enabled ones
    - `loaded`: `loadedEffects`
    - `shipped`: the effect ids Ichor ships, i.e. the `<id>.so` basenames under `qt6/plugins/kwin/effects/plugins/` in `rpm -qlp /var/lib/ichor/repo/*.rpm`
    - `newest`: the newest `kwin` EVR in dnf's cached metadata (`dnf5 repoquery -C -q --latest-limit 1 --qf '%{evr}' kwin`), or empty when there is no cache
    - `widget_style`: kdeglobals `[KDE] widgetStyle`
  - `expected` keys:
    - `tested`: all of `kwin.tested`
    - `target`: `tested_kwin()`
    - `decoration` and `widget_style`: from the `generate.look.settings()` rows for `kwinrc org.kde.kdecoration2 library` and `kdeglobals KDE widgetStyle`, never typed by hand
  - Each finding is one sentence, and each says what to run. They are:
    1. not Fedora 45
    2. installed KWin not tested ("run ./upgrade on the test bench, then git pull && ./install")
    3. installed KWin older than the target ("run ./install")
    4. running KWin version different from the installed one ("log out and back in")
    5. an effect that is enabled, available and supported but not loaded (named)
    6. a shipped effect that is enabled but missing from `listOfEffects` (named). Enabled keys that are neither available nor shipped are KWin scripts such as `ichor-screens`, or the user's own, and are ignored.
    7. the decoration plugin is not the expected one
    8. the widget style is not the expected one
    9. a newer KWin than the installed one is available and held ("KWin <newest> is held until the bench tests it: run ./upgrade on the test bench"). This covers the anti-goal "KWin held back without explanation".
  - `collect() -> dict` gathers the facts with `busctl --user -j` calls:
    - `org.kde.KWin /Effects org.kde.kwin.Effects` for the properties and `isEffectSupported`
    - `org.kde.KWin /KWin org.kde.KWin supportInformation`
    - `rpm -q --qf '%{VERSION}-%{RELEASE}' kwin`
    - the config files
  - `notify(lines) -> int`: one `org.freedesktop.Notifications.Notify` call through `busctl --user`. App name `Ichor`, icon `dialog-warning`, summary "Ichor: the desktop is off its tested state", body = the lines, timeout 0 (stays). It returns the notification id.
  - Finding 9 alone notifies once per held EVR. The last notified EVR is kept in `${XDG_STATE_HOME:-~/.local/state}/ichor/held.notified`. Every other finding notifies at every login until it is fixed.
  - CLI `python3 -m generate.guard [--notify]`:
    - prints each finding, or `ichor: guard ok`
    - exit 0 when there are none, 1 otherwise
    - With `--notify` and findings, it sends exactly one notification and prints `ichor: notified <id>`.
- `install --check`:
  - handled before `preflight` and without `hold_install_lock`, so an untested KWin is still reported
  - calls `session_env`; without a session it prints `ichor: guard skipped (no Plasma session)` and returns 0
  - then `exec`s `python3 -m generate.guard --notify` from `$ICHOR_REPO`
  - `usage` lists the new mode
- `systemd/ichor-guard.service`:
  - `Type=oneshot`
  - `After=ichor-session.service plasma-plasmashell.service`
  - `PartOf=graphical-session.target`
  - `ExecStart=@ICHOR_REPO@/install --check`
  - `SuccessExitStatus=1`, so a found problem is reported and not counted as a unit failure
  - `[Install] WantedBy=plasma-workspace.target`
- `90-session-unit.sh` places both units the way it places `ichor-session.service` today. That is a loop over the two names, one `daemon-reload` when either changed, and one `changed`/`ok` line per unit.

- [ ] **Step 1: Write the failing tests** in `test_guard.py`:
  - `findings` cases:
    - `test_healthy_has_no_findings`
    - `test_untested_kwin_says_upgrade`
    - `test_older_tested_kwin_says_install`
    - `test_running_differs_says_relogin`
    - `test_enabled_effect_not_loaded_is_named`
    - `test_enabled_but_unsupported_effect_is_ignored`
    - `test_shipped_effect_missing_from_kwin_is_reported` (the plugin file is gone)
    - `test_enabled_script_key_is_ignored` (`ichor-screensEnabled=true`, not available, not shipped)
    - `test_held_kwin_notifies_once_per_evr` (two runs with the same `newest`: one `Notify`; a new `newest`: a second one)
    - `test_wrong_decoration`
    - `test_wrong_widget_style`
    - `test_expected_values_come_from_look_rows`
  - `test_check_runs_without_preflight`: `install --check` with `ICHOR_KWIN_VERSION=9.9.9-1.fc45` and a fake session (fake `pgrep`, `busctl`, `rpm` and `python3` shim on `PATH`) exits 1 and prints the untested-KWin finding. It neither takes nor waits for the install lock.
  - `test_one_notification_for_many_findings`: the fake `busctl` logs one `Notify` call.
  - `test_session_unit_step_places_both_units` and `test_second_placement_is_ok`: temp `XDG_CONFIG_HOME`, fake `systemctl`.
- [ ] **Step 2:** Run `tests/run`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Write `tests/vm/test_guard.py`. It runs in Task 6.
  - `test_healthy_session_has_no_findings`: `install --check` in the session prints `ichor: guard ok` and exits 0.
  - `test_faked_mismatch_notifies_once`: with `ICHOR_KWIN_VERSION=9.9.9-1.fc45`, exit 1, exactly one `ichor: notified <id>` with id > 0.
  - `test_unloaded_effect_is_found`:
    1. `unloadEffect better_blur_dx`
    2. `--check` names it
    3. `loadEffect` it back and assert `isEffectLoaded`
  - `test_guard_unit_runs_at_login`: `systemctl --user start ichor-guard` succeeds, and the journal of that unit holds `ichor: guard ok`.
  - `test_packagekit_offers_no_held_package`:
    1. With a fake held pin on a package that `dnf5 check-upgrade` lists (the `test_7` method in `test_reliability.py`), `pkcon -p get-updates` must not list it.
    2. Restore the versionlock file in a `finally`.
    3. Skip with the reason "no pending upgrade to hold" when nothing is pending. That reason is allowlisted in Task 6.

    This decides whether Discover's offline updates honour the lock. If the test fails in Task 6, the guard still catches the result at the next login, and Task 6 Step 5 handles the fix.
- [ ] **Step 5:** Run `tests/run`. Expected: OK.
- [ ] **Step 6:** Commit "A login guard that says when the desktop is off its tested state", then push.

### Task 3: `upgrade` on the test bench

**Files:**
- Create: `generate/lockbump.py`, `upgrade` (executable), `tests/unit/test_lockbump.py`, `tests/unit/test_upgrade.py`
- Modify: `tests/bench/prebuild` (the `ICHOR_PREBUILD_TESTING` switch)

**Interfaces:**
- `generate/lockbump.py` (pure functions, plus a CLI the script calls):
  - `bump_abi(lines: list[str], newest: dict[str, str]) -> list[str]`: each `name-evr` line of `lock/abi.tested` gets the newest EVR of its name. A name missing from `newest` raises `LookupError(name)`.
  - `plasma_source_rows(rows, old_version) -> list[row]`: the `lock/downloads.tsv` rows whose version equals `old_version` and whose URL contains `/stable/plasma/<old_version>/`.
  - `bumped_source(row, new_version, sha256) -> row`: the version and the URL path segment and file name move to `new_version`, with the new sha256.
  - `fedora_sha512(sources_text, file_name) -> str | None`: parses Fedora dist-git `sources` lines of the form `SHA512 (<file>) = <hex>`.
  - `copr_project(url) -> tuple[str, str] | None`: `(owner, project)` from `https://download.copr.fedorainfracloud.org/results/<owner>/<project>/…`.
  - `bumped_copr(row, location, sha256) -> row`: the version is the RPM file's `%{VERSION}-%{RELEASE}`.
  - `kwin_coupled(requires_lines) -> bool`: true when a requirement names `kwin(` / `kwin =` or `libkwin.so`.
  - `pins_other_kwin(requires_lines, version) -> bool`: true when an exact `kwin… = <v>` requirement names a `<v>` other than `version`.
- `upgrade [--testing] [--dry-run]`:
  1. **Refuse** when `git status --porcelain lock packages` is not empty.
  2. **Target.** `new` is the newest `kwin` EVR from `dnf5 repoquery` in `fedora:45`, with `updates-testing` when `--testing` is given.
     - If `new` is already in `lock/kwin.tested`, print `ichor: KWin <new> is already tested` and exit 0.
     - If `rpmdev-vercmp`-style ordering puts `new` older than the target, refuse. Compare with `rpm --eval '%{lua: print(rpm.vercmp("a","b"))}'` in the container.
  3. **Lock rewrite** in the working tree:
     - `lock/abi.tested`: `bump_abi` over the container's `name evr` for those names.
     - `*-source` rows:
       1. `plasma_source_rows` for the old VERSION
       2. download each new URL into a fresh `mktemp -d`
       3. check its sha512 against `https://src.fedoraproject.org/rpms/<package>/raw/f45/f/sources` (`<package>` is the file name without `-<version>.tar.xz`); a missing or different entry stops the run
       4. `bumped_source` with the computed sha256
     - `*-rpm` rows with a COPR URL, in the container:
       1. `dnf5 copr enable -y <owner>/<project>`, then `dnf5 repoquery --latest-limit 1 --location` and `--requires` for the row's package name
       2. a row is KWin-coupled when `kwin_coupled` holds for its cached RPM (`rpm -qp --requires`). Other rows are left alone (for example Ghostty).
       3. a coupled row always takes the newest build. If that build `pins_other_kwin`, stop: `COPR <owner>/<project> has no build for KWin <new> yet`. Better Blur DX has no pin, so the VM gate's effects-loaded checks decide for it.
       4. download, hash, then `bumped_copr`
     - Append `new` to `lock/kwin.tested`.
     - Write `lock/plasma.tested` from `tests/bench/release-set <VERSION> [--testing]`.
  4. **Gate**, one command after another, never holding the heavy lock itself:
     1. `tests/bench/prebuild`, with `ICHOR_PREBUILD_TESTING=1` under `--testing` (`prebuild` then adds `--enablerepo=updates-testing` to its container `dnf` install of `abi.tested`)
     2. `tests/run`
     3. `ICHOR_VM_UPDATE=<stable|testing> tests/run --vm-full`
  5. **Outcome:**
     - On any failure: `git checkout -- lock` (the lock files only; `packages/` patches are the builder's to fix), then exit with that step's status.
     - With `--dry-run`: restore `lock` the same way and print `ichor: upgrade to <new> passed (dry run)`.
     - Otherwise: commit `lock/` as "Lock: Plasma <new> tested".
- On a real machine, the result reaches it as `git pull && ./install` (Task 1's forward move).

- [ ] **Step 1: Write the failing tests.**
  - `test_lockbump.py`:
    - one test per function above, plus `test_kde_row_moves_version_url_and_sha`
    - `test_non_plasma_rows_untouched`: klassy, darkly and the fonts keep their rows
    - `test_ghostty_like_rpm_without_kwin_is_left`
    - `test_roundcorners_like_rpm_for_old_kwin_stops`
    - `test_better_blur_like_rpm_without_pin_is_coupled_and_bumped` (requires only `libkwin.so.6()(64bit)`)
  - `test_upgrade.py` (bash, with a fake `docker` and `curl` on `PATH` and a temp git clone of the repo):
    - `test_dirty_lock_is_refused`
    - `test_already_tested_is_a_no_op`
    - `test_missing_copr_build_restores_the_lock`: the tree is clean after a non-zero exit
    - `test_dry_run_restores_the_lock`: the fake gate commands succeed through `ICHOR_UPGRADE_PREBUILD`/`ICHOR_UPGRADE_RUN` overrides, which default to the real `tests/bench/prebuild` and `tests/run`
- [ ] **Step 2:** Run `tests/run`. Expected: FAIL.
- [ ] **Step 3:** Implement `generate/lockbump.py` and `upgrade`. Container calls share one helper. Downloads go into one `mktemp -d` that is removed by a trap, never through `rm -rf` on a variable that may be empty.
- [ ] **Step 4:** Run `tests/run`. Expected: OK. Then run `./upgrade --dry-run` against the real Fedora repos without the gate, using `ICHOR_UPGRADE_PREBUILD=true ICHOR_UPGRADE_RUN=true`.
  - Expected today: `KWin 6.8.4-2.fc45 is already tested`.
  - If Fedora has moved on, the printed rewrite lists only the rows above.
- [ ] **Step 5:** Commit "upgrade: rebuild and retest for a new Plasma, commit the lock only on green", then push.

### Task 4: Install timing, idempotence and performance against stock Breeze

**Files:**
- Create: `tests/vm/perf.py`, `tests/vm/test_timing.py`, `tests/unit/test_perf.py`
- Modify: `lib/common.sh` (`run_part`), `tests/vm/bench.py` (`_boot_and_install`)

**Interfaces:**
- **`run_part` timing:**
  - Each step's header line stays. After the step, it prints `  took     <ms> ms`.
  - The summary becomes `ichor: <part> changed=N ok=M in <s.s>s`.
  - Timing uses `$EPOCHREALTIME`. Existing output regexes (`test_reliability.py`) keep matching.
- **`tests/vm/perf.py`** (functions run on the host; the measurements are made over `vm.ssh`/`vm.in_session`):
  - `DROPIN = "~/.config/systemd/user/plasma-kwin_wayland.service.d/ichor-perf.conf"`, containing `[Service]` and `Environment=KWIN_LOG_PERFORMANCE_DATA=1`.
  - `frame_times(csv_text, since_ns) -> list[float]`: ms of `render end − render start` for rows with `render start ≥ since_ns` and `end > start`.
  - `p95(values)`.
  - `cpu_share(stat_before, stat_after, ticks, seconds)`: from `/proc/<pid>/stat` utime+stime.
  - `measure() -> dict` collects:
    - `frames_p95_ms`, over a fixed workload sent with `vm.key`: Alt+F1 open 3 s, Esc; Meta+W 3 s, Esc; Alt held with Tab tapped, 3 s, release. The CSV is found with `find ~ -maxdepth 1 -name 'kwin perf statistics *.csv'`, and its path is checked, not assumed.
    - `shell_cpu`, over 30 s idle with the pointer parked
    - `shell_rss_kb` from `VmRSS`
    - `login_s`: `plasma-plasmashell.service ActiveEnterTimestampMonotonic` minus the system `user@<uid>.service ExecMainStartTimestampMonotonic`, both from `systemctl show`
- **`bench._boot_and_install`**, fresh path only:
  - `ICHOR_VM_UPDATE=stable|testing`: after `vm.session()`, run `sudo dnf5 upgrade -y --refresh`, adding `--enablerepo=updates-testing` for `testing`.
  - `ICHOR_VM_BASELINE=1` (set by Task 6's `tests/run --vm-full`):
    1. write `DROPIN`
    2. `vm.reboot()` (one reboot also serves the update)
    3. `perf.measure()` into the module global `BASELINE`, which `bench.baseline()` returns
  - The reuse path never records a baseline.
  - This reboot happens before `install`, so Plasma Login Manager's autologin still logs in. `vm.reboot()` must not wait for an SDDM greeter here; check this against Plan 05's `vm.reboot()` at the Task 6 merge.
- **`tests/vm/test_timing.py`.** It sorts after `test_reliability.py` and reboots itself (Plan 05 R17).
  - `setUpClass`: `first_install()`, then `vm.reboot()`, then `perf.measure()`.
  - Constants, `None` until Task 6: `FRAMES_RATIO`, `SHELL_CPU_RATIO`, `SHELL_RSS_RATIO`, `LOGIN_RATIO`, `NOOP_INSTALL_S`.
  - Without a baseline, every ratio test skips with "no stock baseline (run tests/run --vm-full)".
  - `test_frames_against_breeze`, `test_shell_idle_cpu_against_breeze`, `test_shell_memory_against_breeze`, `test_login_against_breeze`: Ichor ≤ ratio × stock.
  - `test_noop_install_budget`: a third `run_install()`, both parts' `in <s>s` summed ≤ `NOOP_INSTALL_S`.
  - `test_noop_install_touches_nothing`: `touch /tmp/ichor-mark`, then `run_install()`, then `find` with `-newer /tmp/ichor-mark` over the Ichor targets must print nothing. Those targets are:
    - `/usr/local/share`, `/var/lib/ichor`
    - `/etc/dnf/versionlock.toml`, `/etc/yum.repos.d/ichor-local.repo`, `/etc/sddm.conf.d`
    - `~/.local/state/ichor`, `~/.config/systemd/user`, `~/.local/share/plasma`, `~/.local/share/kwin`, `~/.config/ichor`

    A later plan that writes a new root adds it here.
  - `test_noop_install_keeps_plasmashell`: `pgrep -x plasmashell` is the same before and after.
  - Each test prints its measured values, so Task 6 can write the constants.

- [ ] **Step 1: Write the failing tests** in `test_perf.py`:
  - `test_frame_times_from_kwin_csv`, against a fixture with the exact header from Grounding
  - `test_p95`
  - `test_cpu_share`
  - `test_run_part_prints_step_and_part_times`: runs `run_part` over two fake steps in a temp `ICHOR_STEPS`
  - `test_existing_summary_regexes_still_match`
- [ ] **Step 2:** Run `tests/run`. Expected: FAIL.
- [ ] **Step 3:** Implement `run_part` timing, `perf.py`, the two bench hooks and `test_timing.py`.
- [ ] **Step 4:** Run `tests/run`. Expected: OK.
- [ ] **Step 5:** Commit "Install timings, a stock Breeze baseline and performance ratios against it", then push.

### Task 5: The pc-setup Ansible hand-off

**Files:**
- Create in `../pc-setup`: `ansible/site.yml`, `ansible/roles/ichor/defaults/main.yml`, `ansible/roles/ichor/tasks/main.yml`, `ansible/test/syntax.sh`
- Remove: `ansible/.gitkeep`
- Create here: `tests/vm/test_handoff.py`

**Interfaces:**
- **`site.yml`:** `hosts: all`, `gather_facts: true`, `roles: [ichor]`.
- **Role defaults:**
  - `ichor_repo: https://github.com/GonzMenSeb/dotfiles.git`
  - `ichor_version: main`
  - `ichor_dir: "{{ ansible_env.HOME }}/dotfiles"`

  `ichor_dir` is a stable path, because `install` bakes it into the user units through `@ICHOR_REPO@`.
- **Role tasks:** the connection user is the desktop user, and `install` refuses root.
  1. `ansible.builtin.dnf: name=git state=present`, with `become: true`.
  2. `ansible.builtin.git`: `repo`, `version`, `dest: "{{ ichor_dir }}"`, `update: true`, `force: false`, `become: false`. Local edits fail the play rather than being overwritten.
  3. Before the drop-in exists, a root task runs `systemd-run --on-active=2h --unit=ichor-install-sudo-expiry rm -f /etc/sudoers.d/90-ichor-install`, so an interrupted play cannot leave it behind. Then a `block` with `become: true` places `/etc/sudoers.d/90-ichor-install` containing `{{ ansible_user_id }} ALL=(ALL) NOPASSWD: ALL`, mode `0440`, `validate: visudo -cf %s`. Then, with `become: false`, `ansible.builtin.command: "{{ ichor_dir }}/install"` is registered as `ichor`, with:
     - `changed_when: ichor.stdout is search('ichor: (system|session) changed=[1-9]')`
     - `failed_when: ichor.rc != 0`

     The `always:` branch removes the drop-in with `become: true`.
  4. `ansible.builtin.debug: var: ichor.stdout_lines`, only when changed.
  - On the real machine the play runs with `-K`, so become has the user's password. Install's own sudo then works through the drop-in.
  - With no Plasma session (straight after the kickstart), install prints `ichor: session skipped (no Plasma session)`. That is expected: the session part applies at the first login.
- **`ansible/test/syntax.sh`:** `ansible-playbook --syntax-check -i localhost, site.yml`, run from `ansible/`.
- **`tests/vm/test_handoff.py`.** It runs in Task 6, after `first_install()`.
  - `setUpClass`:
    1. `git bundle create <mktemp -d>/ichor.bundle HEAD` on the host, then `vm.push` that folder as `handoff`
    2. write a temp inventory: `127.0.0.1 ansible_port=2222 ansible_user=<guest user from vm.ssh("id -un")> ansible_ssh_private_key_file=<PC_SETUP>/vm/state/id_ed25519 ansible_ssh_common_args='-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null'`
    3. extra vars `ichor_repo=<guest $HOME>/handoff/ichor.bundle`, `ichor_version=<git rev-parse HEAD>`, `ichor_dir=<guest $HOME>/ichor-handoff`
  - `test_1_first_play_applies`: `ansible-playbook` exits 0, the recap has `changed=` ≥ 1, and the install output shows `ichor: system changed=`.
  - `test_2_second_play_changes_nothing`: the recap has `changed=0` and `failed=0`.
  - `test_3_sudo_drop_in_is_gone`: `sudo test ! -e /etc/sudoers.d/90-ichor-install`.
  - `test_4_units_point_at_the_clone`: the user `ichor-session.service` `ExecStart` contains `ichor-handoff/install`.
  - `tearDownClass`:
    1. run `~/dotfiles/install`, so the units point back at the bench copy and later modules stay order-independent
    2. remove `~/ichor-handoff` and `~/handoff` with literal paths
    3. remove the host temp dir through the trap of its `mktemp -d`

- [ ] **Step 1:** Write `ansible/test/syntax.sh` and run it. Expected: FAIL (no `site.yml`).
- [ ] **Step 2:** Write the playbook and the role. Run `syntax.sh`. Expected: OK.
- [ ] **Step 3:** Commit in pc-setup "Ansible applies the Ichor dotfiles", then push pc-setup.
- [ ] **Step 4:** Write `tests/vm/test_handoff.py`. Run `tests/run`, which only imports it. Expected: OK.
- [ ] **Step 5:** Commit here "VM check of the pc-setup hand-off", then push.

### Task 6: The look gate and the final run from reset

**Files:**
- Create: `tests/gate.py`, `tests/vm/skips.allowed`, `tests/unit/test_coverage.py`, `tests/vm/test_wallpapers.py`
- Modify: `tests/run`, `tests/unit/test_runner.py`, the `None` constants in `tests/vm/test_timing.py`, `docs/superpowers/checklist.md`

**Interfaces:**
- **`tests/run --vm-full`:**
  - Exits 2 with `tests/run: the gate starts from reset; unset ICHOR_VM_REUSE` when `ICHOR_VM_REUSE` is set.
  - Otherwise it exports `ICHOR_VM_BASELINE=1` and runs `flock "$heavy_lock" "$python" -m tests.gate`.
  - `--vm` is unchanged.
- **`tests/gate.py`:**
  - Runs `unittest` discovery over `tests/vm`, verbose, with a result class that keeps every skip as `(test id, reason)`.
  - `tests/vm/skips.allowed` holds tab-separated rows: `test id glob`, `reason substring`, and the checklist path or `known difference` that justifies it.
  - The process exits non-zero when any test fails or errors, or when any skip matches no allowlist row. The unlisted skips are printed.
  - At the end it prints the real-machine checklists to work through: `tests/real-machine/*.md`, by path.
- **`skips.allowed` admission rule:** a row is added only when its reason names a `tests/real-machine/*.md` item or a Known difference. A unit test in `test_runner.py` enforces this by checking that each row's third column is an existing checklist path or the literal `known difference`.
- **`skips.allowed`** starts with only these rows:
  - `tests.vm.test_reliability.Reliability.test_7_*`, `no pending upgrade to hold`, `known difference`
  - `tests.vm.test_guard.*.test_packagekit_*`, `no pending upgrade to hold`, `known difference`
- **`test_coverage.py`:**
  - `test_every_surface_is_checked`: every `spec/surfaces/<id>.json` id has an explicit reference in at least one file under `tests/` outside `tests/unit` (VM modules, `tests/term`, `tests/render`, `tests/real-machine`).
    - An explicit reference is `load_surface("<id>")`, `surfaces/<id>.json`, or a quoted spec key that starts with `<id>.`.
    - A bare word does not count. Ids such as `type`, `icons`, `palette`, `windows`, `menus`, `geometry` and `wallpapers` are ordinary words.
  - The exceptions live in one dict in the test, `{id: reason}`. They start empty and get an entry only when the reason is that the surface is not a desktop surface (the chart's own page chrome). Every entry is printed when the test runs.
  - **`wallpapers` is delivered, so it is covered, not an exception.**
    - `steps/system/50-wallpapers.sh` runs `generate.wallpapers`, which turns each `wallpapers/ichor-<id>-3840x2160.jpg` into the Plasma wallpaper package `ichor-<id>` (`metadata.json` with `KPlugin.Name` from `wallpapers.wallpaper.<id>.name`, `contents/images/3840x2160.jpg`). The step places each one with `sync_dir_as_root` at `/usr/local/share/wallpapers/ichor-<id>`.
    - `tests/vm/test_wallpapers.py` is its explicit reference. It calls `load_surface("wallpapers")` and checks in the guest, after `first_install()`, that each of the 19 `ichor-<id>` packages is placed and that its `metadata.json` `Name` equals the spec value.

- [ ] **Step 1: Write the failing tests.**
  - `test_runner.py`:
    - `test_vm_full_refuses_reuse`
    - `test_vm_full_sets_the_baseline_flag`, using a fake `python` on `PATH`
  - Also in `test_runner.py`:
    - `test_unlisted_skip_fails_the_gate`
    - `test_listed_skip_passes`
    - `test_failure_fails_the_gate`, each over a temp `tests/vm`-like package
  - `test_coverage.py`.
  - `tests/vm/test_wallpapers.py`, run only in Step 4.
- [ ] **Step 2:** Run `tests/run`. Expected: FAIL. Implement until `test_runner` passes. `test_coverage` may stay red until Step 3.
- [ ] **Step 3: Merge.**
  - Wait until checklist lines 04c to 07 are ticked and their branches are merged into `ichor`.
  - Then merge `ichor` into `ichor-plan08`, resolving the small hunks listed under Parallel lanes.
  - Run `tests/run`. Expected: OK, `test_coverage` included.
  - If a surface has no check anywhere, `test_coverage` fails. If no plan owns that surface, stop and report it as an open decision. Do not allowlist a desktop surface to make the gate pass. `wallpapers` is owned by `50-wallpapers.sh` and checked by `test_wallpapers.py`, so it is never that decision.
- [ ] **Step 4: The final run.**
  1. `tests/bench/prebuild` (foreground; it waits on the shared lock)
  2. `tests/run`
  3. `tests/run --vm-full`
  4. `./upgrade --dry-run --testing`, but only if `dnf5 repoquery --enablerepo=updates-testing` in `fedora:45` shows a KWin newer than the target. Otherwise record that none exists.
  - Expected the first time: only the `None` constants of `test_timing.py` fail, each printing its measurement.
  - The `--testing` dry run also passes when it stops cleanly at the COPR step with the lock restored: COPR chroots build against stable, so a testing KWin usually has no add-on build yet. Record which outcome happened.
- [ ] **Step 5: Fix and record.**
  - Write each `None` constant as the measurement plus 50 % headroom, rounded up.
  - Fix any other failure in the files of the plan that owns it.
  - If `test_packagekit_offers_no_held_package` fails, find which backend PackageKit uses on the guest (`pkcon backend-details`).
    - Make it honour the same held set from `lib/lock.sh` through that backend's own exclude configuration, written by `write_versionlock`'s caller as an Ichor-owned drop-in.
    - Prove it with the same test.
  - Rerun `tests/run --vm-full` from reset until it is green with no unlisted skip.
- [ ] **Step 6:** Tick `08 Upgrade guard, final run from reset` in `docs/superpowers/checklist.md`. Commit "Final run from reset: the look gate is green" with the measured performance values in the message, then push.
