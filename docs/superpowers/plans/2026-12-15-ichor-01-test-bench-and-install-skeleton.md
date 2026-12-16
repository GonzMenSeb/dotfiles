# Ichor 01: Test Bench and Install Skeleton Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A safe, repeatable loop that resets the Fedora 45 VM, applies this repo with `./install`, and proves the install is reliable. The first real payload is the chart's fonts.

**Architecture:**
- `pc-setup/vm/fedora-vm` gains:
  - a built-in thermal guard and 2 CPUs by default
  - optional multi-head output
  - `session`, `push` and `shot` commands for tests
- This repo gains a bash `install`:
  - preflight checks
  - a system part that runs with no session, made of ordered step files
  - a session part that runs in a live session, or at the next login through a user unit
  - steps report `changed`/`ok`
- Python stdlib tests:
  - host unit tests for the bash logic, using environment overrides
  - a VM reliability suite that drives `fedora-vm`

**Tech Stack:** bash 5, Python 3.10+ (stdlib `unittest`, `subprocess`), QEMU 6.2 with QMP, sysfs hwmon, dnf5, systemd user units, fontconfig.

**Spec:** `docs/superpowers/specs/2026-12-15-ichor-rice-design.md`

## Global Constraints

- Target is Fedora 45 KDE with Plasma/KWin `6.8.4-2.fc45`. `install` stops when the installed `kwin` is not listed in `lock/kwin.tested`.
- Thermal guard: pause at Tctl ≥ 97 °C, resume at ≤ 87 °C. Override with `GUARD_LIMIT` / `GUARD_RESUME`.
- VM: `CPUS=2` by default. Every VM change lives in `pc-setup`, committed and pushed.
- No user, home or host values in code. Use `$HOME`, `$USER` and `id -u`.
- Downloads are pinned by version and sha256 in `lock/downloads.tsv`.
- Nothing edits RPM-owned files under `/usr`. Downloaded fonts go to `/usr/local/share/fonts/ichor/`.
- Comments only where the code cannot say it.
- One VM user at a time. Every agent prompt states whether VM access is allowed.
- Dotfiles commits stay local on branch `ichor` until the user approves a push, because the repo is public.

## Review Focus

1. **`install` run twice at once**, from the login unit and by hand: the second run must wait or exit without changing anything. A lock file in `$XDG_RUNTIME_DIR` covers this (Task 4).
2. **Network drop mid-download:** a partial file must never be treated as cached. Downloads go to a temporary file, are verified, then renamed (Task 5).
3. **`install` run as root or under `sudo`:** must refuse, since `$HOME` would be root's (Task 4).
4. **VM paused by the guard while a test waits on SSH:** waits must use deadlines that grow while the VM is paused, not fixed sleeps (`cmd_session` in Task 2, `vm.py` in Task 7).
5. **A missing `k10temp` on another host:** the guard must fall back to `coretemp` "Package id 0", or warn once and keep running unguarded rather than crash (Task 1).

---

## File Structure

`pc-setup` (separate repo, `~/versioned-code/pc-setup`):
- Modify `vm/fedora-vm`:
  - defaults
  - `ovmf_paths`
  - `qemu_common`
  - `cmd_run`
  - `build_kickstart` `%post`
  - new `thermal_guard`, `cmd_session`, `cmd_push`, `cmd_shot`
  - usage and dispatch
- Create `vm/test/guard_decision.sh`: unit test for the guard's pure decision function.
- Modify `README.md`: the new commands and environment variables.

`dotfiles`:
- `install`: entry point and argument parsing (`--system`, `--session`, `--preflight-only`)
- `lib/common.sh`: logging, `changed`/`ok` counters, `as_root`, lock file
- `lib/preflight.sh`: OS and KWin checks
- `lib/session.sh`: find and export a live Plasma session's environment
- `lib/download.sh`: pinned, verified, cached downloads
- `steps/system/10-fonts.sh`: Geist (dnf) plus Monaspace Neon and MonaspiceNe Nerd Font (downloads)
- `steps/system/90-session-unit.sh`: installs `ichor-session.service`
- `systemd/ichor-session.service`: user unit that runs `install --session` at login
- `lock/kwin.tested`, `lock/downloads.tsv`
- `tests/unit/test_preflight.py`, `tests/unit/test_download.py`, `tests/unit/test_runner.py`
- `tests/vm/vm.py`: wrapper around `fedora-vm`
- `tests/vm/test_reliability.py`
- `tests/run`: runs the unit suite, or the VM suite with `--vm`
- `chart/` (already present): the pinned chart pages

---

### Task 1: Thermal guard, 2 CPUs, Fedora firmware paths (pc-setup)

**Files:**
- Modify: `~/versioned-code/pc-setup/vm/fedora-vm`: `CPUS` default, `ovmf_paths`, `cmd_run`; new `guard_decision` and `thermal_guard`
- Test: `~/versioned-code/pc-setup/vm/test/guard_decision.sh`

**Interfaces:**
- Produces:
  - `guard_decision <temp_c> <paused:0|1> <limit> <resume>` prints `pause`, `resume` or `hold`
  - `read_cpu_temp` prints integer °C, or returns 1 when no sensor is found
  - `thermal_guard` runs in the background for the life of the QEMU pid and logs to `$STATE/guard.log`

- [ ] **Step 1: Write the failing test**

```bash
#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/../fedora-vm" --source-only
check() { local want=$5; [[ $(guard_decision "$1" "$2" "$3" "$4") == "$want" ]] || { echo "FAIL $*"; exit 1; }; }
check 96 0 97 87 hold
check 97 0 97 87 pause
check 99 1 97 87 hold
check 88 1 97 87 hold
check 87 1 97 87 resume
check 60 0 97 87 hold
fake=$(mktemp -d); mkdir -p "$fake/hwmon3"; echo coretemp >"$fake/hwmon3/name"; echo "Package id 0" >"$fake/hwmon3/temp1_label"; echo 71500 >"$fake/hwmon3/temp1_input"
[[ $(HWMON_ROOT=$fake read_cpu_temp) == 71 ]] || { echo "FAIL coretemp fallback"; exit 1; }
empty=$(mktemp -d); ! HWMON_ROOT=$empty read_cpu_temp >/dev/null || { echo "FAIL no sensor"; exit 1; }
echo PASS
```

- [ ] **Step 2: Run the test and see it fail**

Run: `bash vm/test/guard_decision.sh`
Expected: it fails because `guard_decision` doesn't exist, or `--source-only` isn't supported yet.

- [ ] **Step 3: Implement**
  - `--source-only`: when it is the first argument, the script defines its functions and returns before dispatch.
  - `guard_decision`: as tested.
  - `read_cpu_temp`: read `${HWMON_ROOT:-/sys/class/hwmon}/*/name`:
    - prefer `k10temp`'s `temp1_input`
    - otherwise `coretemp`'s input whose label is `Package id 0`
    - divide by 1000
  - `thermal_guard`:
    - loop every 2 s while `kill -0 $(cat $PIDFILE)`
    - send QMP `stop`/`cont` via the existing `qmp` with one retry
    - append `HH:MM:SS paused|resumed at N C` to `$STATE/guard.log`
    - if `read_cpu_temp` fails, log `no CPU sensor, guard off` once and exit 0
  - `cmd_run`: `GUARD_LIMIT=${GUARD_LIMIT:-97}`, `GUARD_RESUME=${GUARD_RESUME:-87}`. Start `thermal_guard &` after QEMU has written `$PIDFILE`. QEMU runs in the background, the script waits on it, and kills the guard on exit.
  - `CPUS="${CPUS:-2}"`.
  - `ovmf_paths`: add the pair `/usr/share/edk2/ovmf/OVMF_CODE.fd:/usr/share/edk2/ovmf/OVMF_VARS.fd`, and update the die message to name Fedora (`dnf install edk2-ovmf`).

- [ ] **Step 4: Run the unit test**

Run: `bash vm/test/guard_decision.sh`
Expected: `PASS`

- [ ] **Step 5: Verify live (VM allowed)**

Run: `GUARD_LIMIT=40 GUARD_RESUME=35 vm/fedora-vm run &`, wait 20 s, `cat vm/state/guard.log`, then `vm/fedora-vm kill`.
Expected: a `paused at` line, since the host idles above 40 °C. Then run normally and confirm `guard.log` stays quiet below 97 °C.

- [ ] **Step 6: Commit and push (pc-setup)**

```bash
git add vm/fedora-vm vm/test/guard_decision.sh
git commit -m "Add a thermal guard to the test VM and default it to 2 CPUs"
git push
```

### Task 2: Session, push and screenshots inside the guest (pc-setup)

**Files:**
- Modify: `~/versioned-code/pc-setup/vm/fedora-vm`: `build_kickstart` `%post`, new `cmd_session`, `cmd_push`, `cmd_shot`, usage and dispatch
- Modify: `~/versioned-code/pc-setup/README.md`

**Interfaces:**
- Produces:
  - `fedora-vm session`:
    - waits for SSH (up to 300 s of unpaused time)
    - ensures `[Autologin] User=fedora`, `Session=plasma` in `/etc/plasmalogin.conf`, restarting `plasmalogin` through `systemd-run --on-active=2` only if the file changed
    - waits until `/run/user/1000/wayland-*` and `plasmashell` exist
    - prints `WAYLAND_DISPLAY=<socket>`
    - exits 0
  - `fedora-vm push <dir> [dest]`: streams `<dir>` with `tar --exclude=.git --exclude=__pycache__` over SSH into `~/<dest or basename>`, replacing it
  - `fedora-vm shot <out.png>`: in the session environment, `spectacle -b -n -f -o /tmp/ichor-shot.png`, then copies the file back. Works with `GL=1`.
  - Kickstart `%post` writes the same autologin block for future installs.

- [ ] **Step 1: Implement `cmd_session`** as specified. The session environment exported for guest commands: `XDG_RUNTIME_DIR=/run/user/$(id -u)`, `DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus`, `WAYLAND_DISPLAY` set to the first `wayland-[0-9]` socket.
- [ ] **Step 2: Verify:** `vm/fedora-vm reset`, `CPUS=2 vm/fedora-vm run &`, `vm/fedora-vm unlock`, then `vm/fedora-vm session`.
  Expected: prints `WAYLAND_DISPLAY=wayland-…`. Run it a second time: it prints the same and doesn't restart `plasmalogin` (check `systemctl show plasmalogin -p NRestarts` or the journal).
- [ ] **Step 3: Implement `cmd_push` and `cmd_shot`.**
- [ ] **Step 4: Verify:**
  - `vm/fedora-vm push ~/versioned-code/dotfiles`, then `vm/fedora-vm ssh 'ls ~/dotfiles/chart'` shows the 5 html files and no `.git`.
  - `vm/fedora-vm shot /tmp/claude-1000/s/784336608249/scratchpad/s.png` is a non-black 1920-wide PNG: `convert s.png -format %[fx:mean] info:` > 0.01.
  - Repeat the `shot` under `GL=1 vm/fedora-vm run` and expect a non-black image.
- [ ] **Step 5: Add the kickstart `%post` autologin block.** Don't reinstall now; the base image gets the same result from `session`.
- [ ] **Step 6: README:** document `session`, `push`, `shot`, `CPUS`, `GUARD_LIMIT` and `GUARD_RESUME` in the existing style.
- [ ] **Step 7: Commit and push (pc-setup):** `git commit -m "Add session, push and in-guest screenshot commands to the test VM"`, then `git push`.

### Task 3: Multi-head output (pc-setup)

**Files:**
- Modify: `~/versioned-code/pc-setup/vm/fedora-vm`: `qemu_common`, README

**Interfaces:**
- Produces: `OUTPUTS=<n>` (default `1`) adds `max_outputs=<n>` to the `virtio-vga` or `virtio-vga-gl` device. Inside the guest, `kscreen-doctor -o` then lists `n` outputs.

- [ ] **Step 1: Implement** the `OUTPUTS` variable in `qemu_common`.
- [ ] **Step 2: Verify:** `OUTPUTS=3 CPUS=2 vm/fedora-vm run &`, `unlock`, `session`, then `vm/fedora-vm ssh 'kscreen-doctor -j' | python3 -c 'import json,sys;print(len(json.load(sys.stdin)["outputs"]))'`.
  Expected: `3`. If QEMU 6.2's GTK display won't enable heads 2 and 3, record what `kscreen-doctor -o` shows. Then try enabling them in the guest with `kscreen-doctor output.Virtual-2.enable output.Virtual-2.mode.1920x1080@60 output.Virtual-2.position.1920,0`, and fold whatever works into `cmd_session` behind `OUTPUTS>1`.
- [ ] **Step 3: Commit and push (pc-setup):** `git commit -m "Let the test VM show several monitors"`, then `git push`.

### Task 4: Install skeleton: preflight, runner, change reporting (dotfiles)

**Files:**
- Create: `install`, `lib/common.sh`, `lib/preflight.sh`, `lock/kwin.tested`
- Test: `tests/unit/test_preflight.py`, `tests/unit/test_runner.py`, `tests/run`

**Interfaces:**
- Produces:
  - `install [--system|--session|--preflight-only]`. With no flag it runs the system part, then the session part if `session_env` succeeds.
  - Exit codes:
    - `0` ok
    - `2` usage
    - `3` preflight refused
    - `4` a step failed
    - `5` another install is running
  - Last line of output: `ichor: <part> changed=<N> ok=<M>`.
  - Step files are sourced bash defining `step_main`, which calls `changed "<what>"` or `ok "<what>"` for each item.
  - `as_root <cmd…>` runs `sudo -n` when non-root. If sudo needs a password, it prompts once on a TTY or fails with exit 4 and a clear message.
  - Overrides for tests only: `ICHOR_OS_RELEASE` (default `/etc/os-release`), `ICHOR_KWIN_VERSION` (default from `rpm -q --qf '%{VERSION}-%{RELEASE}' kwin`), `ICHOR_STEPS` (default `<repo>/steps`).
- `lock/kwin.tested` contains exactly `6.8.4-2.fc45`.

- [ ] **Step 1: Write the failing tests**

```python
class Preflight(unittest.TestCase):
    def test_refuses_non_fedora_45(self):
        r = run_install("--preflight-only", os_release="ID=ubuntu\nVERSION_ID=22.04\n", kwin="6.8.4-2.fc45")
        self.assertEqual(r.returncode, 3)
        self.assertIn("Fedora 45", r.stderr)

    def test_refuses_untested_kwin(self):
        r = run_install("--preflight-only", os_release=FEDORA45, kwin="6.8.5-1.fc45")
        self.assertEqual(r.returncode, 3)
        self.assertIn("6.8.5-1.fc45", r.stderr)
        self.assertIn("upgrade", r.stderr)

    def test_accepts_tested_kwin(self):
        r = run_install("--preflight-only", os_release=FEDORA45, kwin="6.8.4-2.fc45")
        self.assertEqual(r.returncode, 0)

    def test_refuses_root(self):
        r = run_install("--preflight-only", os_release=FEDORA45, kwin="6.8.4-2.fc45", as_uid0=True)
        self.assertEqual(r.returncode, 3)

class Runner(unittest.TestCase):
    def test_reports_changed_and_ok(self):
        r = run_install("--system", steps={"system/10-a.sh": 'step_main(){ changed "a"; ok "b"; }'})
        self.assertEqual(r.returncode, 0)
        self.assertTrue(r.stdout.rstrip().endswith("ichor: system changed=1 ok=1"))

    def test_runs_steps_in_name_order(self):
        r = run_install("--system", steps={"system/20-b.sh": 'step_main(){ ok "second"; }',
                                           "system/10-a.sh": 'step_main(){ ok "first"; }'})
        self.assertLess(r.stdout.index("first"), r.stdout.index("second"))

    def test_failing_step_stops_with_4(self):
        r = run_install("--system", steps={"system/10-a.sh": 'step_main(){ false; }',
                                           "system/20-b.sh": 'step_main(){ ok "never"; }'})
        self.assertEqual(r.returncode, 4)
        self.assertNotIn("never", r.stdout)

    def test_second_concurrent_run_exits_5(self):
        with held_lock(runtime_dir) as _:
            r = run_install("--system", runtime_dir=runtime_dir, steps={"system/10-a.sh": 'step_main(){ changed "a"; }'})
        self.assertEqual(r.returncode, 5)
        self.assertNotIn("changed=1", r.stdout)
```

- `run_install` (in `tests/unit/helpers.py`) writes the fixtures to a temp dir and sets `ICHOR_*` and `XDG_RUNTIME_DIR` to temp paths.
- `as_uid0` runs the command under `unshare -r`, a user namespace that makes `id -u` report 0.
- `held_lock(runtime_dir)` is a context manager that holds `flock` on `<runtime_dir>/ichor-install.lock` from a `flock -x <file> sleep 30` subprocess and kills it on exit.
- `FEDORA45 = "ID=fedora\nVERSION_ID=45\nVARIANT_ID=kde\n"`.

- [ ] **Step 2: Run the tests and see them fail**

Run: `tests/run`
Expected: all tests fail (`install` doesn't exist).

- [ ] **Step 3: Implement**
  - `install`, `lib/common.sh` and `lib/preflight.sh` with `set -euo pipefail`.
  - Lock with `flock -n` on `$XDG_RUNTIME_DIR/ichor-install.lock`.
  - `tests/run` runs `python3 -m unittest discover -s tests/unit -t .`, or the VM suite with `--vm`.
- [ ] **Step 4: Run the tests and see them pass**

Run: `tests/run`
Expected: `OK`

- [ ] **Step 5: Commit**

```bash
git switch -c ichor
git add install lib/common.sh lib/preflight.sh lock/kwin.tested tests/unit tests/run chart docs
git commit -m "Install skeleton: preflight, ordered steps, change reporting"
```

### Task 5: Pinned downloads and the fonts step (dotfiles)

**Files:**
- Create: `lib/download.sh`, `lock/downloads.tsv`, `steps/system/10-fonts.sh`
- Test: `tests/unit/test_download.py`

**Interfaces:**
- Consumes: `changed`, `ok`, `as_root` (Task 4).
- Produces:
  - `fetch_pinned <name>` prints the path of the verified file in `${ICHOR_CACHE:-${XDG_CACHE_HOME:-$HOME/.cache}/ichor}/downloads/<name>-<version>/<basename>`.
    - It downloads to `<path>.part`, checks the sha256 and renames.
    - A cached file is re-verified before use.
    - On a mismatch it deletes the file and fails.
  - `lock/downloads.tsv` is tab-separated `name version url sha256`, with no header.
  - Fonts land in `/usr/local/share/fonts/ichor/monaspace-neon/` and `/usr/local/share/fonts/ichor/monaspice-ne-nf/`. The fonts step runs `fc-cache` only when it changed something.

- [ ] **Step 1: Write the failing tests**
  - `test_verified_download_is_cached`: a `file://` URL with the correct sha. The first call creates the file. The second call works even after the source is deleted.
  - `test_wrong_sha_fails_and_leaves_nothing`: exit ≠ 0, and neither the final file nor `.part` exists.
  - `test_corrupted_cache_is_refetched`: after flipping a byte in the cached file, the call succeeds again from the source.
  - `test_unknown_name_fails`.
- [ ] **Step 2: Run** `tests/run`. Expected: the 4 new tests fail.
- [ ] **Step 3: Implement `lib/download.sh`** with `curl -fL --retry 3` and `sha256sum -c`.
- [ ] **Step 4: Pin the real downloads.** Download each on the host, run `sha256sum`, and write the rows:
  - `monaspace-static	v1.400	https://github.com/githubnext/monaspace/releases/download/v1.400/monaspace-static-v1.400.zip	<sha>`
  - `nerd-monaspace	v3.5.1	https://github.com/ryanoasis/nerd-fonts/releases/download/v3.5.1/Monaspace.tar.xz	<sha>`
- [ ] **Step 5: Implement `steps/system/10-fonts.sh`:**
  - `as_root dnf install -y vercel-geist-fonts vercel-geist-mono-fonts` only when `rpm -q` says they are missing.
  - Extract only `Static Fonts/Monaspace Neon/*.otf` and `MonaspiceNeNerdFont-*.otf`.
  - Compare with `cmp` against the installed files, so an unchanged set reports `ok`.
- [ ] **Step 6: Run** `tests/run`. Expected: `OK`.
- [ ] **Step 7: Commit:** `git commit -m "Pinned downloads and the chart's fonts"`.

### Task 6: Session part and login unit (dotfiles)

**Files:**
- Create: `lib/session.sh`, `systemd/ichor-session.service`, `steps/system/90-session-unit.sh`
- Modify: `install` (session part)

**Interfaces:**
- Produces:
  - `session_env` exports `XDG_RUNTIME_DIR`, `DBUS_SESSION_BUS_ADDRESS` and `WAYLAND_DISPLAY` for the current user's running Plasma session. It returns 1 when `pgrep -u "$(id -u)" -x plasmashell` finds nothing.
  - The unit is `ichor-session.service`:
    - `Type=oneshot`
    - `ExecStart=<repo>/install --session`, with the absolute repo path written in at install time
    - `After=plasma-plasmashell.service`, `WantedBy=plasma-workspace.target`

    Verify both target names on the VM with `systemctl --user list-units 'plasma*'`, and adjust if they differ.
  - `install --session` with no session prints `ichor: session skipped (no Plasma session)` and exits 0.

- [ ] **Step 1: Write the failing unit test** `test_session_part_skips_without_session`: `install --session` with an empty `XDG_RUNTIME_DIR` and no plasmashell exits 0 and prints the skip line.
- [ ] **Step 2: Run** `tests/run`. Expected: the new test fails.
- [ ] **Step 3: Implement** the files above. The unit step reports `ok` when the installed unit file is identical and already enabled.
- [ ] **Step 4: Run** `tests/run`. Expected: `OK`.
- [ ] **Step 5: Commit:** `git commit -m "Session part and the login unit that runs it"`.

### Task 7: VM reliability suite (dotfiles; VM allowed, one user)

**Files:**
- Create: `tests/vm/vm.py`, `tests/vm/test_reliability.py`

**Interfaces:**
- Consumes:
  - `fedora-vm` commands from Tasks 1–3, through `PC_SETUP` (default: the `pc-setup` folder next to this repo)
  - `install` exit codes and the summary line from Task 4
- Produces: `vm.py`:
  - `reset()`, `boot(outputs=1)`, `session()`, `push(path)`, `ssh(cmd, check=True) -> CompletedProcess`, `reboot()`, `shot(path)`, `halt()`
  - `push_cache()` / `pull_cache()`: sync `~/.cache/ichor/downloads` both ways with a host cache at `${ICHOR_HOST_CACHE:-$XDG_CACHE_HOME/ichor-vm}`
  - Waits use deadlines that don't count time spent paused (from `guard.log`).

- [ ] **Step 1: Write the tests.** The class fixture runs: reset, boot, session, push the repo, push the cache.
  - `test_fresh_install_succeeds`: `~/dotfiles/install` exits 0. The summary has `changed=` ≥ 1.
  - `test_second_install_changes_nothing`: exits 0 with `system changed=0` and `session changed=0`, and `dnf history list | wc -l` is unchanged.
  - `test_untested_kwin_is_refused_untouched`:
    - Run with `ICHOR_KWIN_VERSION=9.9.9-1.fc45`; expect exit 3.
    - The file `/usr/local/share/fonts/ichor` keeps the same mtime and contents (compare `find -printf '%p %T@\n'` before and after).
  - `test_fonts_visible`: `fc-list` lists the families `Geist`, `Geist Mono`, `Monaspace Neon` and `MonaspiceNe Nerd Font`.
  - `test_session_unit_runs_at_login`:
    - reboot, unlock, session
    - `systemctl --user show ichor-session -p Result` is `Result=success`
    - the journal holds `ichor: session changed=0`
  - `tearDownClass`: pull the cache, then halt.
- [ ] **Step 2: Run:** `tests/run --vm`.
  Expected: all pass. Fix any failure in its owning task's files and re-run. `guard.log` may show pauses, and they must not fail tests.
- [ ] **Step 3: Commit:** `git commit -m "VM reliability suite: fresh, repeat, refusal, fonts, login unit"`.

---

## Later plans (written when each starts, in this order)

1. **02 Spec.** Extract `spec/` from `chart/` (tokens, ANSI, geometry, per-app tables). Export the 60 glyphs, 15 app tiles and the mark. Pixel and geometry assertion helpers for look tests.
2. **03 Desktop core.** `packages/` (Klassy shadow patch, Darkly radius patch, gnuplot `--with-bitmap-terminals`), the COPR add-ons and the versionlock. Colour scheme, Plasma style (glass tints), Darkly and Klassy settings, Rounded Corners, Better Blur DX, cursor, icon theme, font settings.
3. **04 Shell surfaces.** Plasmoids (pager, clock, vitals, launcher if needed), per-monitor bars, KRunner, tray, notifications/OSD, Overview, Alt+Tab, sliding popups, animation speed, panorama slices.
4. **05 Lock, login, splash.** The SDDM switch and theme, the lock-screen mechanism chosen by test, the splash in the Global Theme, the SDDM reboot test.
5. **06 Terminal.** Ghostty (config, theme, CSS, quick terminal and the F12 check), zsh/Starship/`ichor.zsh`, fastfetch layouts, htop, btop, cava, graphs, Neovim.
6. **07 Apps.** `herdr-ichor` and `claude-code-ichor` at pinned commits (every Claude folder), Spotify Flatpak masked, Spicetify `color.ini` and `user.css`.
7. **08 Guard, upgrade, performance, look.** The login version guard, `upgrade` on the test bench, the performance suite against Breeze, the look gate, the real-machine checklist, and the `pc-setup` Ansible handoff.
