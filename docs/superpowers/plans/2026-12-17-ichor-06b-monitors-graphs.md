# Ichor 06b: htop, btop, graphs and cava Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** After `install`, htop, btop, gnuplot (3D image and braille block terminal), the two braille scripts and cava draw the chart's `#htop`, `#btop`, `#gr` and `#gr-cava` sections in Ghostty, proven by cells read from a pty and resolved through the installed Ghostty palette, plus a decoded kitty image and one Ghostty pixel.

**Architecture:**
- **Generators, not files.** `generate/monitors.py` writes `htoprc`, `btop.conf` and `ichor.theme`; `generate/graphs.py` writes `ichor.gp`, `latency.gp`, `p95.dat` and the three cava configs. Every colour and number comes from `spec/surfaces/{htop,btop,gr,gr-cava}.json` or from `spec/terminal/chart-data.json`, a committed fixture made by running the chart's own JS in node (the 06c pattern). Mechanism choices the chart does not state are named constants with a Ruling below.
- **User config files are placed by a stamp** (`place_user_config`): backed up only when written, never fought after the user changes them, written again when the generated content changes. Files nobody owns (scripts, samples) go to `/usr/local/share/ichor/graphs` with `sync_dir_as_root`.
- **gnuplot is rebuilt in `packages/`** (design call 11, D15): Fedora's own f45 spec plus `--with-bitmap-terminals`, documentation dropped, built by `build_package`, published to the local repo and held by the versionlock with the KWin set (design call 3).
- **Verification by cells.** `tests/term/capture.py` runs a program in a pty inside the guest and renders it with pyte; the host resolves each cell through Ghostty's colour rules (`src/terminal/style.zig:171-215`) and the palette `ghostty +show-config` reports, and compares with the chart's colour for that role.

**Tech Stack:** bash, Python 3 stdlib (generators, scripts), node (fixture generator only), pyte 0.8.2 in the guest and Pillow on the host (tests only), gnuplot 6.0.4, htop 3.5.3, btop 1.4.7, cava 0.10.2, rpmbuild.

**Spec:** `docs/superpowers/specs/2026-12-15-ichor-rice-design.md` (calls 3, 9, 11, 14, 17; Known differences).

Research: `.superpowers/research/06-htop-btop.md` and `.superpowers/research/06-graphs-cava.md` (section numbers below point into them), `.superpowers/research/packages.json` entry 0 (gnuplot rebuild). Chart: `chart/terminal.html` `#htop` 1000, script 1016-1302; `#btop` 1331, script 1344-1591; `#gr` 1660, `#gr-cava` 1712, script 1750-1944.

**Depends on:**
- Plan 01: `tests/vm/vm.py`, `bench.first_install`, `bench.seed_user_state`, `bench.run_install`.
- Plan 03: `build_package`, `publish_local_repo`, `install_local_rpms`, `apply_versionlock`, `fetch_pinned`.
- Plan 03b: `10-fonts.sh` (MonaspiceNe Nerd Font).
- Plan 04a: `place_file SOURCE TARGET` and `content_hash DIR` in `lib/common.sh`, `tests/vm/pixels.py` (`Picture`), `tests/vm/probe.py`, `vm.windows_where(condition)`. If `grep -n place_file lib/common.sh` finds nothing, run 04a Task 5 first.
- Plan 06a: Ghostty installed with theme `Ichor`. This plan consumes, as `ghostty +show-config` reports them: `palette` 0-15 equal to `spec/tokens.json` `ansi` (= `htop.palette.0..15`), `foreground` = `htop.term.fg`, `bold-color` = `htop.term.fg.bold` (Ruling R1), `TERM=xterm-ghostty` with its terminfo installed.

## Global Constraints

- Fedora 45 KDE, KWin 6.8.4-2.fc45. **htop ≥ 3.5** (`htop.files.htop.min_version` 3.5.0; Nord exists from 3.5.0), **cava 0.10.x**, **btop unpinned**, **gnuplot exact pin and versionlock** (design call 3).
- No hex colour or chart number is typed in shell, Python, gnuplot or tests: generators and tests read `load_surface(...)`, `spec/tokens.json` or `spec/terminal/chart-data.json`.
- No RPM-owned file is edited. A user's existing config is backed up before it is first replaced and never fought afterwards (R2).
- A second `./install` changes nothing: no rebuild, no write, no backup, no dnf transaction.
- The VM is shared: VM checks run through `tests/run --vm`, one user at a time. Everything the VM needs comes from this repo or `pc-setup`.
- Code comments only where essential; names explain the code.

## Rulings

Binding decisions from the brief that apply here:
- **D15** gnuplot stays in `packages/` because only the rebuild gives the `block` braille terminal (Task 7). Where the chart's code and its label disagree the code wins: the torus minor radius is 0.44 and the status line prints `r 0.44` (Task 9); recorded in `spec/conflicts.json` (Task 1).
- **D9-D14** do not touch this plan.

Made by this plan (each with its cost if wrong):

1. **R1. Ghostty `bold-color = #f2ebe9` (`htop.term.fg.bold`), not `bright`.** The chart's settings row says `bold-is-bright true` (`terminal.html:527`), which Ghostty 1.4 maps to `bold-color = bright`; then bold default text stays the foreground (`style.zig:178-187`). The chart's htop draws bold default text on ivory and says so (`:1009`, `:1042`, legend `:1283`). Only a colour value satisfies both halves of "bold is bright": bright ANSI 0-7 (`style.zig:190-198`) and ivory bold default. Plan 06a owns the line; research `06-ghostty.md` §3.4 proposes `bright`, so the orchestrator must align 06a. Task 1 records the conflict; Task 5 fails if Ghostty reports anything else. *Cost, certain either way:* Ghostty cannot satisfy every figure of the chart. With a colour value, every bold truecolour cell whose colour equals the foreground also turns ivory (`style.zig:204-209`): Neovim's bold-bone current line number and lualine `z` section, and any bold-bone Claude Code strip cell, which the chart draws bone (Known difference, Task 11). With `bright`, htop's CPU bars, swap, load-1, program names and `RUN` lose the ivory step the chart states, and so does the prompt. 06a must emit this line and run before this plan's Task 5.
2. **R2. User config placement by stamp.** No program here has an include or drop-in (htop `Settings.c:415-600`, btop `btop_config.cpp:736-806`, cava `config.c:410-452`), so the whole file is ours to write, carefully: `place_user_config` writes when the wanted content's hash differs from the stamp, backs up a differing existing file first, writes through a symlink, and otherwise leaves the user's later edits alone; a missing file is written again. htoprc stays writable so htop's F2 setup can save. *Cost if wrong:* a user who wants Ichor forced back deletes `~/.local/state/ichor/files/`.
3. **R3. htoprc** (research 1.4): `config_reader_min_version=3`; `color_scheme` = `htop.scheme.number`; `header_layout` = `htop.screen.header_layout`; columns from `htop.screen.columns.N.*` (Task 1) through `METER_OF_LABEL` (`Load`→`LoadAverage`, `Host`→`Hostname`, others verbatim) and modes `Bar`=1, `Text`=2, `Graph`=3, where `Graph Text` means the first meter is a graph and the rest text (`:1159-1164`); `screen:Main` from the fixture's header row through `FIELD_OF_HEADER` (`PRI`→`PRIORITY`, `NI`→`NICE`, `RES`→`M_RESIDENT`, `PRIV`→`M_PRIV`, `S`→`STATE`, `CPU%`→`PERCENT_CPU`, `MEM%`→`PERCENT_MEM`, `TIME+`→`TIME`); `.sort_key` and `.tree_sort_key` = the `SEL` column's field; `.sort_direction=-1`, `.tree_sort_direction=-1` (`▽`); `.tree_view=1` (F5 reads `List`, `htop.fbar.f5.label.tree_mode`); `.tree_view_always_by_pid=0`; `hide_kernel_threads=1`, `hide_userland_threads=1` (grey `thr`/`kthr`, `:1104`); `shadow_other_users=1` (`:1138`); `show_program_path=0` (`:1107-1135`); `highlight_base_name=1` (`:1145`); `highlight_megabytes=1`; `highlight_threads=1`; `header_margin=1` (pad `htop.screen.pad`); `screen_tabs=0`; `detailed_cpu_time=0` (three segments, `:1155`); `cpu_count_from_one=0`; `show_cpu_usage=1`; `show_cpu_frequency=0`; `show_cpu_temperature=0`; `show_cached_memory=1`; `account_guest_in_cpu_meter=0`. Everything else stays htop's default. *Cost if wrong:* one key per line.
4. **R4. btop.conf** (research 2.4): `color_theme = "ichor"`, `theme_background = false`, `truecolor = true`, `graph_symbol = "braille"`, `rounded_corners = true` (`btop.files.conf.settings`, `:1394`); `update_ms` = `btop.cpu.title.interval.ms`; `clock_format = "%H:%M:%S"` (the 24 h sample `22:40:12`; the default `%X` follows the locale); `cpu_single_graph = true` (`:1335`); `show_swap = false`, `swap_disk = false`, `show_io_stat = false`, `io_mode = false`, `show_battery = false`, `show_cpu_watts = false` (the chart draws none of them, `:1465-1473`); `save_config_on_exit = false` (btop otherwise rewrites the whole file on exit, `btop_config.cpp:809-815`). No version header line. *Cost if wrong:* the hidden rows appear again by flipping one key.
5. **R5. The six theme keys the chart never colours** are set by token name, resolved through `btop.token.*`: `proc_pause_bg`, `proc_follow_bg`, `proc_banner_bg`, `followed_bg` = `smoke`; `proc_banner_fg`, `followed_fg` = `ivory`. Left out, btop paints them `#b54040`/`#4040b5` (`btop_theme.cpp:94-99`), against the chart's "red only near saturation". *Cost if wrong:* six names in `UNCHARTED_THEME_TOKENS`.
6. **R6. The gnuplot package** is Fedora's f45 `gnuplot.spec` at dist-git `721ca9c1dc00` with: `--with-bitmap-terminals` added to `configure_opts`; `Release: 3.ichor1%{?ichor_key:.%{ichor_key}}%{?dist}` (sorts above `3.fc45`, below a future `-4`, which the versionlock then holds); the `doc` subpackage, `make -C docs html info`, the psdoc lines, `install-info` and `%{_infodir}` removed, with their BuildRequires (`emacs`, `tex(latex)`, `tex(subfigure.sty)`, `texlive-cm-super`, `tex-tex4ht`, `texinfo`, `/usr/bin/texi2dvi`, `texlive-ec`, `latex2html`); `gcc` and `gcc-c++` added. It still builds `gnuplot` (qt), `gnuplot-wx`, `gnuplot-minimal`, `gnuplot-common` and `gnuplot-latex`, so a machine that already has any of Fedora's builds moves to Ichor's whole set in one transaction. All are published; `gnuplot-minimal` and `gnuplot-common` are installed, plus any sibling already installed. *Cost if wrong:* three compiles on first install (cached afterwards) and the Qt and wxGTK headers left by builddep.
7. **R7. `ichor.gp`**: `set terminal kittycairo scroll size <gr.latency.image.width>,<height> enhanced font "<gr.latency.labels.font.family>,<gr.latency.labels.size>" background rgb "<gr.latency.background>"` (`scroll` because the image "scrolls away with the text", `:1689`; the default `anchor` clears the screen, `cairo.trm:201,1125`); `set palette defined` from the six `gr.latency.palette.*` stops; border and contours `gr.latency.floor.color`, grid `gr.latency.grid.color`, tic and label text `gr.latency.ticks.color`, `set pm3d border lc rgb <gr.latency.facets.color>`.
8. **R8. `latency.gp` sample** (research 1.3; the chart pins none of these, `gr.json` unknowns): `set view <gr.mesh.rotation.x>, <gr.mesh.rotation.z.base>`; `set zrange [0:250]` (the mesh's own scale, `:1797`); `set cbrange [30:240]` (measured from the embedded image's colour box; red starts at 214.8 ms, within 0.5 of `gr.latency.image.red-threshold`); `set contour base`, `set cntrparam levels incremental 50,50,200`; `set pm3d lighting primary 0.5 specular 0.2` (gnuplot's defaults); x tics 0-21 step 3 as `%02.0f`, y tics `Mon`..`Sun`, label `hour`; title `p95 latency · bank proxy pool` in bone and subtitle `hour × weekday · last 28 days · ms` in mute (read off the embedded image); the peak `●` in `gr.latency.peak.color` with a label at Wed 10:00. Not pixel-gated: the chart calls its own image a stand-in (`:1692`); a side-by-side PNG is written for review. *Cost if wrong:* edits to one generated file.
9. **R9. Where graph files go.** `torus.py`, `mesh.py`, `braille.py`, `latency.gp` and `p95.dat` live in `/usr/local/share/ichor/graphs`; `~/bin/torus.py` and `~/bin/mesh.py` are symlinks there, because the chart's commands use those paths (`:1701`, `:1703`); `~/bin` is created if missing (Fedora's `.bashrc` puts it on `PATH` when it exists). A user's own file at either path is left alone with an `ok` line saying so. `ichor.gp` goes to `~/.config/gnuplot/ichor.gp` (`gr.latency.command.script`). *Cost if wrong:* a new `~/bin` directory.
10. **R10. `mesh.py` reads `p95.dat` (24 × 7) and interpolates Catmull-Rom**, clamped at the edges. Measured against the chart's analytic `lat()` at t = 0: 98.8% of the 2190 cells agree on occupancy and the red cells are 6 against 7, one cell apart (bilinear gave 98.1% and 3 against 7). The sampler is injectable so the analytic path is tested for parity too. Animation clocks follow the chart (`:1942`): torus `1.3 + t`, mesh first frame at 0 then `2.857 + t`. Both default to 24 fps (`gr.braille.torus.fps`; the page's 40 ms timer is its shared canvas cadence).
11. **R11. Reduced motion.** `--still` draws one frame (`gr.torus.reduced-motion.t`, `gr.mesh.reduced-motion.t`) and exits; so does `[KDE] AnimationDurationFactor=0` in `kdeglobals` (Plasma's "Animation speed: Instant"), read with `configparser`, and so does a stdout that is not a tty.
12. **R12. cava.** `config` (STOPS, stereo), `config-pulse` (`STOPS_PULSE`, the only pulse evidence in the chart's code, `:1827`) and `config-mono` (`channels = mono`) in `~/.config/cava/`. Sections as cava 0.10.2 reads them (research 4.1): `[general]` `bars`, `bar_width`, `bar_spacing`, `framerate`, `sleep_timer`; `[smoothing]` `monstercat`, `noise_reduction`; `[output]` `method = noncurses`, `channels`, `show_idle_bar_heads = 1`; `[color]` `gradient`, `gradient_count`, `gradient_color_1..8` single-quoted; no `background` key ("background unset", `:1745`); `[input] method = pulse`, `source = auto` (the shipped binary has no pipewire input; research 4). The vertical mirror the chart calls "Pulse (mirrored)" (`:1747`) is impossible: cava 0.10.2 supports other orientations only on sdl and ncurses (`example_files/config` `[output]`). *Cost if wrong:* `config-pulse` changes.
13. **R13. htop's optional grey strips (`kit/ghostty/shell/htop.zsh`) are not shipped.** The chart marks them optional, its escape sequences are unknown (`htop.json` unknowns), and the wrapper would need to detect Herdr, which documents no variable for it. *Cost if wrong:* one zsh function later.
14. **R14. Version floors.** The step refuses htop below `htop.files.htop.min_version` and a cava whose version is not `gr-cava.cava.config.version`'s major.minor, prints why, and writes nothing.
15. **R15. Test-only package** `python3-pyte` is installed in the guest by `bench.seed_user_state`, as 06c does for `python3-msgpack`; it is not installed by `./install`. PNG and WebP decoding happens on the host.
16. **R16. Values the machine decides are not asserted**: the CPU row count (`ceil(nproc/2)` per column), the hostname, btop's sensors, frequency, disks and interface. htop's PID column is 7 wide on Fedora (`kernel.pid_max` 4194304) where the chart draws 5 (`htop.row.pid.width`): header checks compare tokens, not columns (Known difference).
17. **R17. Step numbers** `68-monitors.sh` and `69-graphs.sh` sit after 06c's 66/67; reconcile with 06a's numbers before merging.

## Review Focus

1. **A user who already has `~/.config/htop/htoprc`, `~/.config/btop/btop.conf` or `~/.config/cava/config`**, possibly a symlink into their own dotfiles repo: one backup, the link survives, and a later edit of theirs is kept by the next install. Task 4.
2. **A terminal smaller than the chart** (80 × 24): htop and btop start with the generated config, `torus.py`/`mesh.py` fit the window and print the true dot count, cava's bar count follows the width (80 columns give 40 bars). Tasks 5, 6, 9, 10.
3. **Not a tty or not Ghostty**: `torus.py | cat`, `mesh.py` under `TERM=tmux-256color` or over ssh print plain SGR and braille only (no kitty escapes, no raw-mode crash) and exit by themselves when stdout is not a tty. Task 9.
4. **cava without an audio server** (started over ssh, no PulseAudio socket): it exits within 5 s with its own message instead of hanging. Task 10.
5. **Fedora's gnuplot already installed** (`gnuplot` qt or `gnuplot-wx`) before `./install`, then a Fedora update to `6.0.4-4`: the installed siblings move to the Ichor build in the same transaction, and the update is held. Task 7.

## File Structure

- `generate/surfaces.py`: bracket member access (`TOK['ANSI 12']`) in grounding
- `generate/termchart.py`: `chart_data() -> dict`, CLI `--write` → `spec/terminal/chart-data.json` (committed, drift-tested)
- `generate/monitors.py`: `htoprc() -> str`, `btop_conf() -> str`, `btop_theme() -> str`, `btop_gradient(stops: list[str]) -> list[str]`, constants `METER_OF_LABEL`, `FIELD_OF_HEADER`, `HTOP_RULINGS`, `BTOP_RULINGS`, `UNCHARTED_THEME_TOKENS`; CLI `--htoprc`, `--btop-conf`, `--btop-theme`
- `generate/graphs.py`: `ichor_gp() -> str`, `latency_gp() -> str`, `p95_dat() -> str`, `script_values() -> str`, `cava_config(variant: str) -> str`, `CAVA_VARIANTS = ("config", "config-pulse", "config-mono")`; CLI `--ichor-gp`, `--latency-gp`, `--p95`, `--script-values`, `--cava VARIANT`
- `graphs/braille.py`, `graphs/torus.py`, `graphs/mesh.py`; `graphs/chartvalues.py` is generated at install and git-ignored
- `packages/gnuplot/gnuplot.spec`, `packages/gnuplot/{gnuplot-4.2.0-fonts,gnuplot-make,possible_lua_fix,gnuplot-5.0.0-lua_checkint,gnuplot-5.2.2-doc}.patch`
- `lib/userconf.sh`: `place_user_config SOURCE TARGET [MODE]`, `link_user_file TARGET LINK`
- `lib/packages.sh`: `rpms_to_install DIR NAME...`
- `steps/system/20-packages.sh` (modified), `steps/system/68-monitors.sh`, `steps/system/69-graphs.sh`
- `lock/downloads.tsv`: row `gnuplot-source`
- `tests/run`: `--vm [MODULE...]`
- `tests/term/__init__.py`, `capture.py` (guest), `grid.py`, `ghostty.py`, `kitty.py` (host)
- `tests/unit/test_terminal_spec.py`, `test_termchart.py`, `test_term_kit.py`, `test_userconf.py`, `test_monitors.py`, `test_monitors_step.py`, `test_gnuplot_package.py`, `test_graphs.py`, `test_braille.py`, `test_graphs_step.py`
- `tests/vm/bench.py` (seed), `tests/vm/test_htop.py`, `test_btop.py`, `test_gnuplot.py`, `test_graphs.py`, `test_cava.py`
- `tests/real-machine/monitors-graphs.md`

---

### Task 1: Spec gaps and the two chart conflicts

**Files:**
- Modify: `generate/surfaces.py`, `spec/surfaces/{btop,htop,gr,gr-cava}.json`, `spec/conflicts.json`, `tests/unit/test_surfaces.py`
- Create: `tests/unit/test_terminal_spec.py`

**Interfaces:**
- `generate/surfaces.py`: `MEMBER` also matches `Name['key with spaces']` (and `"..."`), and `member_value` resolves it. Running `python3 -m generate.surfaces` then grounds `btop.gradient.{cached,free,download,upload}.stop2` (expressions like `TOK['ANSI 12']`, line 1351), which moves them from `derived` to `entries`. Commit whatever else the normalizer moves, after reading the diff.
- New entries (file `terminal.html`; the snippet must contain the value as `value_grounded` checks it). Remove any `derived` entry with the same key:

| key | value | line | snippet |
|---|---|---|---|
| `btop.theme.main_bg` | `""` | 1349 | `main_bg:''` |
| `btop.cpu.title.interval.ms` | 1500 | 1445 | `[' 1500ms ',tc]` |
| `btop.cpu.title.clock.sample` | `"22:40:12"` | 1444 | `ttl(S,67,0,[['22:40:12',tc,1]]` |
| `htop.screen.columns.0.meters` / `.0.modes` | `"LeftCPUs, Memory"` / `"Bar Bar"` | 1262 | `['Column 0','LeftCPUs, Memory','Bar Bar']` |
| `htop.screen.columns.1.meters` / `.1.modes` | `"RightCPUs, Swap"` / `"Bar Bar"` | 1262 | `['Column 1','RightCPUs, Swap','Bar Bar']` |
| `htop.screen.columns.2.meters` / `.2.modes` | `"CPU, Tasks, Load, Uptime, Host, Clock"` / `"Graph Text"` | 1262 | `['Column 2','CPU, Tasks, Load, Uptime, Host, Clock','Graph Text']` |
| `gr.latency.background` | `#0b0a0c` | 1822 | `['#0b0a0c','Background','void']` |
| `gr.latency.facets.color` | `#121014` | 1822 | `['#121014','Facet edges','crypt']` |
| `gr.latency.floor.color` | `#5c5459` | 1822 | `['#5c5459','Floor, border, contours','mute']` |
| `gr.latency.grid.color` | `#2e292f` | 1822 | `['#2e292f','Grid','seam']` |
| `gr.latency.ticks.color` | `#8f8589` | 1822 | `['#8f8589','Tick labels','fog']` |
| `gr.latency.peak.color` | `#d42a35` | 1822 | `['#d42a35','Peak marker','arterial']` |
| `gr.latency.palette.ash.position` | 0 | 1821 | `[0,'#1a171b']` |
| `gr.latency.palette.arterial.position` | 1 | 1821 | `[1,'#d42a35']` |
| `gr.latency.labels.font.family` | `"MonaspiceNe Nerd Font"` | 525 | `['font-family','MonaspiceNe Nerd Font','Monaspace Neon with Nerd Font icons']` |
| `gr.latency.image.scrolls` | `"scrolls away with the text like any output"` | 1689 | the sentence |
| `gr.torus.anim.offset` / `gr.mesh.anim.offset` | 1.3 / 2.857 | 1942 | `fn===torus?1.3+t:t+2.857` |
| `gr-cava.gradient.pulse.stop.1` .. `.8` | the eight `STOPS_PULSE` hex in order | 1827 | the whole `const STOPS_PULSE=[...]` text |

- `spec/conflicts.json`, two entries:
  - topic `"bold default colour"`: side 527 snippet `['bold-is-bright','true','Bold text in the bright colour; htop and the prompt rely on it']` (says: Ghostty's bold-is-bright, which Ghostty 1.4 maps to `bold-color = bright`, leaving bold default text in the foreground colour); side 1009 snippet `bold default text on ivory`. Ruling: R1.
  - topic `"torus minor radius"`: side 1702 `r 0.42`, side 1782 `r0=0.44`. Ruling: D15, the code wins; `torus.py` prints the radius it draws.

- [ ] **Step 1: Write the failing tests** in `tests/unit/test_terminal_spec.py`:
  - `test_btop_gradient_ends_are_grounded`: `load_surface("btop")` has the four `stop2` keys equal to `btop.token.ansi_12`, `ansi_7`, `ansi_10`, `ansi_13`
  - `test_btop_background_is_empty_and_interval_is_the_title`: `main_bg == ""`, `btop.cpu.title.interval.ms == 1500`
  - `test_htop_columns`: the six column entries as in the table
  - `test_gnuplot_colours_and_positions`: the six `gr.latency.*` colours equal the `tokens.json` palette values for void, crypt, mute, seam, fog, art; the six palette positions are `0, 0.34, 0.66, 0.85, 0.88, 1` in colour order ash, mute, fog, bone, blood, arterial
  - `test_cava_pulse_stops`: eight values; stops 1-6 equal `gr-cava.gradient.stop.1..6`, stops 7 and 8 equal `gr-cava.gradient.stop.8`
  - `test_both_conflicts_recorded`: topics present, two sides each, each with a `ruling`
  - in `tests/unit/test_surfaces.py`: `test_bracket_members_resolve` (an entry with `expression` `TOK['ANSI 12']` on line 1351 is grounded to `#929fc6`)
- [ ] **Step 2: Run** `python3 -m unittest tests.unit.test_terminal_spec tests.unit.test_surfaces -v`. Expected: FAIL (`KeyError`, bracket test fails).
- [ ] **Step 3: Implement** the bracket form in `surfaces.py`, add the entries and conflicts, run `python3 -m generate.surfaces`.
- [ ] **Step 4: Run** `tests/run`. Expected: OK, including `test_committed_surfaces_are_normalized` and `test_every_conflict_side_is_grounded`.
- [ ] **Step 5: Commit** "Spec: btop gradient ends, htop columns, gnuplot colours, cava pulse stops; bold and torus conflicts".

### Task 2: The chart's terminal data, extracted by running the chart

**Files:**
- Create: `generate/termchart.py`, `spec/terminal/chart-data.json`, `tests/unit/test_termchart.py`

**Interfaces:**
- `chart_data() -> dict` runs chart script text in node (`node -e` with the program on stdin; node is a generator dependency only). Extraction is by marker text, not line numbers:
  - htop: from the `const PAL0=` line (`PAL0`, `PALG`, `FG`, `FGI`, `TBG` precede the role table and `sty` needs them) to the line before `const thumbScr`, with a stub `document` (`getElementById` returns null)
  - btop: the `const TOK=` line through the `const G={};` line
  - graphs: from `const CW=7.8` to the line before `/* colour legends */`, then the `const STOPS=` line through the end of `function cavaGradient`; `setup` is replaced by `id => ({cols: +COLS, rows: +ROWS, W: COLS*2, H: ROWS*4})` with 73 × 30 (`gr.braille.torus.cols/rows`), and `draw` by a function that stores the buffer
- Keys:
  - `htop.slots`: `{ROLE: {"f": int | "g" | null, "k": int | null, "bold": bool}}` for every role of `SCH.nord`
  - `htop.roles`: `{ROLE: {"fg": "#hex", "bg": "#hex" | null, "bold": bool}}` from `sty(role, SCH.nord, PAL0)`
  - `htop.hero`: 40 rows `{"text": str, "roles": [ROLE, ...]}` from `heroScr(false)`; braille cells (`br`) become the character `chr(0x2800 + bits)` using the chart's dot layout
  - `btop.gradients`: `{name: [101 "#hex"]}` from `G`
  - `cava.ramps`: `{"config": {"18": [...], "40": [...]}, "config-pulse": {...}}` from `cavaGradient(STOPS|STOPS_PULSE, n)`, as `#hex`
  - `graphs.torus`: 30 rows × 73 `[bits, "#hex" | null]` after `torus(<gr.torus.reduced-motion.t>)`; colour is `rgb()`'s truncation (`c|0`)
  - `graphs.mesh`: the same after `mesh(<gr.mesh.reduced-motion.t>)`
  - `graphs.lat`: 24 rows (hours 0-23) × 7 (days 0-6) floats from `lat(h, d)`
- CLI `python3 -m generate.termchart --write` writes `spec/terminal/chart-data.json` (sorted keys, indent 1).

- [ ] **Step 1: Write the failing tests** in `tests/unit/test_termchart.py` (all read the committed fixture; only the last needs node):
  - `test_htop_role_colours_follow_the_legend`: `HDR` and `SEL` are `htop.palette.0` on `htop.palette.6`; `CNORM`, `PBASE`, `RUN`, `L1` are `htop.term.fg.bold`, bold; `CSYS` and `M1` are `htop.palette.11`; `HOST` and `PGIG` are `htop.palette.14`; `PSHD`, `L15`, `MSHD` are `htop.palette.8`; `CNICE`, `L5`, `M2` are `htop.term.fg`, not bold; `FKEY` has `bg` null
  - `test_htop_hero_geometry`: row `htop.screen.colheader.row` starts with `  PID USER`; row 39 starts with `F1Help`; row 5 at column 85 reads `Tasks: `; the `▽` cell has role `SEL`
  - `test_btop_gradients`: nine names, 101 colours each; `cpu[0] == btop.gradient.cpu.stop0`, `cpu[50] == stop1`, `cpu[100] == stop2`
  - `test_cava_ramp_matches_the_research`: `config["18"]` is the 18 colours of research 4.2, bottom to top, first `gr-cava.gradient.stop.1`, last `gr-cava.gradient.stop.8`
  - `test_braille_frames`: torus and mesh are 30 × 73; the mesh has red cells (`gr.canvas.red.rgb`); `graphs.lat[10][2]` rounds to 233
  - `test_fixture_matches_generator`: `skipUnless(shutil.which("node"))`; `chart_data() == json.loads(fixture)`
- [ ] **Step 2: Run** `python3 -m unittest tests.unit.test_termchart -v`. Expected: FAIL (no fixture).
- [ ] **Step 3: Implement `chart_data()`**, write the fixture. Do not port the chart's JS to Python here.
- [ ] **Step 4: Run** `tests/run`. Expected: OK.
- [ ] **Step 5: Commit** "Chart terminal data: htop roles and screen, btop gradients, cava ramps, braille frames".

### Task 3: Terminal test kit: pty capture, cell grid, Ghostty colour rules, kitty images

**Files:**
- Create: `tests/term/__init__.py`, `tests/term/capture.py`, `tests/term/grid.py`, `tests/term/ghostty.py`, `tests/term/kitty.py`, `tests/unit/test_term_kit.py`
- Modify: `tests/run`, `tests/vm/bench.py`

**Interfaces:**
- `tests/run --vm [MODULE...]`: with module names, runs only those (`unittest -v MODULE...`); without, discovers as now.
- `bench.seed_user_state` also runs `rpm -q python3-pyte >/dev/null || sudo dnf install -y -q python3-pyte` (R15).
- `capture.py` (runs in the guest, imports pyte lazily): `capture(argv: list[str], cols: int, rows: int, env: dict, sends: list[tuple[float, bytes]], snapshots: list[float], timeout: float, fifo: tuple[str, str] | None = None, cwd: str | None = None) -> dict`. It forks a pty of `cols × rows`, feeds bytes from `sends` at their times, renders the stream into a `pyte.Screen`, records a snapshot at each time, waits for exit up to `timeout` (then SIGTERM), and returns `{"exit": int | None, "raw": base64, "snapshots": [{"at": s, "cells": [[[ch, fg, bg, bold], ...]]}]}`. Colours are encoded `"default"`, a slot number 0-15 (from `pyte.graphics.FG_ANSI`, `FG_AIXTERM`, `BG_ANSI`, `BG_AIXTERM`, names inverted, never typed) or `"#rrggbb"` (pyte's hex). `fifo = (path, "silence" | "noise")` creates the FIFO and writes 16-bit stereo frames to it from a thread. CLI: `python3 -m tests.term.capture --cols C --rows R [--cwd DIR] [--env K=V]... [--send SECONDS:TEXT]... [--snapshot SECONDS]... [--timeout S] [--fifo PATH:KIND] -- ARGV...` prints the JSON (`TEXT` takes `\e`, `\r`, `\n` escapes).
- `grid.py` (host): `Grid.from_capture(obj, index=-1)`, `text(row) -> str`, `cell(row, col) -> Cell(ch, fg, bg, bold)`, `find(text) -> (row, col) | None`, `row_of(prefix) -> int | None`.
- `ghostty.py` (host): `GhosttyColours(palette: list[str], foreground: str, background: str, bold_color: str | None)` with `fg(cell) -> "#hex"` and `bg(cell) -> "#hex" | None`, implementing `style.zig:171-215`: default fg + bold → `bold_color` when it is a colour, else `foreground`; slot `i < 8` + bold + any `bold_color` → `palette[i + 8]`; rgb equal to `foreground` + bold + a colour `bold_color` → that colour; bg `"default"` → None. `parse_show_config(text) -> GhosttyColours` reads `palette = N=#hex`, `foreground`, `background`, `bold-color` lines.
- `kitty.py` (host): `images(raw: bytes) -> list[tuple[dict, bytes]]`: groups `ESC _ G <keys>;<base64> ESC \` chunks by `m=1` continuation into whole payloads; keys of the first chunk as a dict.

- [ ] **Step 1: Write the failing tests** in `tests/unit/test_term_kit.py` (host, no pyte):
  - `test_resolver_reproduces_the_chart_for_every_nord_role`: with `GhosttyColours(htop.palette.0..15, htop.term.fg, htop.term.bg, htop.term.fg.bold)`, a cell made from each `htop.slots` entry (`f` `"g"` → slot 8, null → `"default"`; `k` likewise; `bold`) resolves to that role's `htop.roles` `fg` and `bg`. Expected mismatches: 0.
  - `test_bright_bold_colour_loses_the_ivory_step`: with `bold_color="bright"`, `CNORM` resolves to `htop.term.fg`, not `htop.term.fg.bold` (documents R1)
  - `test_rgb_equal_to_foreground_turns_bold_colour`: a bold `#d9cfcf` cell resolves to `htop.term.fg.bold` (the R1 side effect)
  - `test_show_config_parser`: a sample with 16 palette lines, `foreground`, `bold-color = #f2ebe9`
  - `test_kitty_chunks_join`: a synthetic stream of three chunks (`a=T,f=100,m=1`, `m=1`, `m=0`) around plain text gives one payload equal to the original bytes and keys `{"a": "T", "f": "100", "m": "1"}`
  - `test_grid_round_trip`: a hand-made capture object gives `text`, `cell`, `find`, `row_of`
- [ ] **Step 2: Run** `python3 -m unittest tests.unit.test_term_kit -v`. Expected: FAIL.
- [ ] **Step 3: Implement** the four modules, the `tests/run` option and the seed line.
- [ ] **Step 4: Run** `tests/run`. Expected: OK. `capture.py` is exercised on the VM from Task 5 on.
- [ ] **Step 5: Commit** "Terminal test kit: pty capture with pyte, Ghostty colour rules, kitty image chunks".

### Task 4: Placing user config files by stamp

**Files:**
- Create: `lib/userconf.sh`, `tests/unit/test_userconf.py`

**Interfaces:**
- `place_user_config SOURCE TARGET [MODE]` (default 644). Stamp: `${XDG_STATE_HOME:-$HOME/.local/state}/ichor/files/<sha256 of TARGET's path>`, holding the sha256 of SOURCE when it was last written.
  - TARGET missing: write (creating directories), stamp, `changed "<target with ~>"`.
  - Stamp equals SOURCE's hash: `ok`, file untouched, even if the user changed it.
  - Otherwise: if TARGET exists and differs from SOURCE, copy it to `TARGET.ichor-backup-<YYYYmmdd-HHMMSS>`; write SOURCE's bytes through TARGET (a symlink stays a symlink; its target gets the content); stamp; `changed`. If TARGET already equals SOURCE, stamp and `ok`.
  - A TARGET that cannot be written: `error` naming it, nothing else touched, return 1.
- `link_user_file TARGET LINK`: LINK missing → `ln -s`, `changed`; LINK already that symlink → `ok`; anything else → `ok "<link with ~> is yours; left alone"`.

- [ ] **Step 1: Write the failing tests** in `tests/unit/test_userconf.py` (real bash; `HOME`, `XDG_STATE_HOME` in temp dirs; `ICHOR_TALLY` read for `changed`/`ok`):
  - `test_first_write_into_an_empty_home`
  - `test_second_run_changes_nothing`: `ok`, mtime unchanged, no backup
  - `test_existing_file_is_backed_up_once_then_replaced`
  - `test_a_later_user_edit_is_kept`: edit after the first run; second run `ok`, edit intact
  - `test_new_generated_content_is_written_again_with_a_backup_of_the_edit`
  - `test_a_symlinked_config_keeps_its_link` (Review Focus 1)
  - `test_a_deleted_file_comes_back`
  - `test_unwritable_target_is_reported` (read-only parent directory)
  - `test_link_user_file_cases`: missing, ours, a user's regular file left alone
- [ ] **Step 2: Run** `python3 -m unittest tests.unit.test_userconf -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `lib/userconf.sh`.
- [ ] **Step 4: Run** `tests/run`. Expected: OK.
- [ ] **Step 5: Commit** "Place user config files by stamp: back up once, never fight a later edit".

### Task 5: htop

**Files:**
- Create: `generate/monitors.py` (htop part), `steps/system/68-monitors.sh`, `tests/unit/test_monitors.py`, `tests/unit/test_monitors_step.py`, `tests/vm/test_htop.py`

**Interfaces:**
- Consumes: `load_surface("htop")`, `spec/terminal/chart-data.json` (`htop.hero` row `htop.screen.colheader.row` for the fields, row 39 for the F5 label), `place_user_config`, `capture`, `Grid`, `GhosttyColours`, `parse_show_config`, `vm.windows_where`, `Picture`.
- `htoprc() -> str`: the R3 keys, one per line, `header_layout` before the `column_meters_*` lines, `screen:Main=` followed by its `.` keys (`Settings.c:557-612`).
- `steps/system/68-monitors.sh` `step_main`: `ensure_rpms htop`; R14 check on `htop --version`; generate into a temp dir; `place_user_config <tmp>/htoprc "${XDG_CONFIG_HOME:-$HOME/.config}/htop/htoprc"`.

- [ ] **Step 1: Write the failing unit tests:**
  - `tests/unit/test_monitors.py`:
    - `test_htoprc_scheme_and_layout`: `color_scheme=7` from `htop.scheme.number`, `header_layout=three_33_34_33`, and `header_layout` precedes `column_meters_0`
    - `test_htoprc_columns`: `column_meters_0=LeftCPUs Memory`, `column_meter_modes_0=1 1`, `column_meters_1=RightCPUs Swap`, `column_meter_modes_1=1 1`, `column_meters_2=CPU Tasks LoadAverage Uptime Hostname Clock`, `column_meter_modes_2=3 2 2 2 2 2`; each column has as many modes as meters
    - `test_htoprc_screen_follows_the_chart_header`: `screen:Main=PID USER PRIORITY NICE M_RESIDENT M_PRIV STATE PERCENT_CPU PERCENT_MEM TIME Command`, then `.sort_key=PERCENT_CPU`, `.tree_sort_key=PERCENT_CPU`, `.sort_direction=-1`, `.tree_sort_direction=-1`, `.tree_view=1`, `.tree_view_always_by_pid=0`
    - `test_htoprc_rulings`: every R3 key with its value
    - `test_no_hex_or_chart_number_is_typed`: `generate/monitors.py` contains no `#[0-9a-fA-F]{6}`
  - `tests/unit/test_monitors_step.py` (fake `rpm`, `dnf`, `sudo`, `htop` on `PATH`, the pattern of `tests/unit/test_session_look.py`):
    - `test_first_run_places_htoprc` and `test_second_run_changes_nothing`
    - `test_old_htop_is_refused_and_nothing_written`: fake `htop --version` prints `htop 3.4.1`; exit non-zero, message names 3.5.0, no file
- [ ] **Step 2: Write the failing VM checks** in `tests/vm/test_htop.py` (`first_install()`; capture `htop` at `htop.screen.cols` × `htop.screen.rows` with `LANG=C.UTF-8`, `TERM=xterm-ghostty`, a snapshot at 3.0 s, then `q`, timeout 10; resolve every cell with `parse_show_config(vm.ssh("ghostty +show-config").stdout)`):
  - `test_ghostty_gives_the_htop_palette` (consumes 06a; R1): palette 0-15 equal `htop.palette.N`, foreground `htop.term.fg`, bold-color `htop.term.fg.bold`; `infocmp xterm-ghostty` exits 0. Unverified: that `ghostty +show-config` prints theme-supplied `palette` and `bold-color` lines. Confirm it first; if it does not, read them from the `Ichor` theme file and the main config instead, and ledger the change.
  - `test_htop_is_new_enough_and_exits_cleanly`: version ≥ 3.5.0; exit code 0
  - `test_header_row_and_sort_column`: the row of `htop.screen.colheader.row` holds the chart header's tokens in order (`▽` stripped; R16); every cell's resolved colours equal `htop.roles.HDR`; the `▽` cell follows `CPU%` and resolves as `SEL`
  - `test_function_bar`: row 39's text equals the fixture's row 39; `F1`..`F10` cells resolve as `FKEY` (bg None), label cells as `FBAR`
  - `test_meter_column_two`: at the coordinates where the fixture's `htop.hero` rows hold `CPU` (row `htop.screen.graph.row`), `Tasks: `, `Load average: `, `Uptime: `, `Hostname: ` and `Time: ` (rows `htop.screen.*.row`, the third header column), the guest's rows hold the same captions; captions resolve as `MTXT`; the hostname value as `HOST`; the clock value as `CLOCK` and matches `\d\d:\d\d:\d\d`; the three load figures as `L1`, `L5`, `L15`; the graph's bottom row braille cells as `G2`
  - `test_memory_and_cpu_bars`: on row `1 + ceil(nproc --all / 2)` the `Mem` caption at column `htop.screen.pad`, `[` and `]` as `BBRD`, the first `|` as `M1`, and the empty track as `BSHD`
  - `test_process_rows`: the first process row is selected (`SEL` pair across the row); the row whose command is `htop` has its basename as `PBASE` and its state `R` as `RUN`; on a row owned by root (USER `root`, not selected) the USER and Command cells resolve as `PSHD` (`shadow_other_users`); tree glyph cells `├`, `└`, `─` resolve as `PTREE`
  - `test_htop_does_not_rewrite_its_config`: the htoprc sha256 is the same before and after the capture
  - `test_small_terminal_starts` (Review Focus 2): 80 × 24, exit 0, row 23 starts with `F1Help`
  - `test_the_strip_is_cyan_in_ghostty`: start the probe as `tests/vm/test_glass.py` does; `(nohup ghostty --title=ichor-htop -e htop >/dev/null 2>&1 &)` in the session; `vm.windows_where('w.caption == "ichor-htop"')`; `vm.shot`; in the window's lowest 40 px, at a column 60 px inside the right edge, a run of rows equal to `htop.palette.6` within 3 per channel is one cell high, `gr.terminal.font.line_height` (the chart's 8 × 20 px cell, `:526`) ± 1 px (explicit cell backgrounds are opaque, `background-opacity-cells` defaults to false); close the window after
  - `test_second_install_changes_nothing_here`: the `68-monitors` section of a second `run_install()` has only `ok` lines
- [ ] **Step 3: Run** `python3 -m unittest tests.unit.test_monitors tests.unit.test_monitors_step -v`. Expected: FAIL.
- [ ] **Step 4: Implement** `htoprc()`, its CLI flag and the step. Run `tests/run`: OK.
- [ ] **Step 5: Run** `tests/run --vm tests.vm.test_htop`. Expected: PASS. A failing `test_ghostty_gives_the_htop_palette` on `bold-color` is the R1 dependency on 06a: stop and report it, do not weaken the check.
- [ ] **Step 6: Commit** "htop: scheme 7 layout from the chart, checked cell by cell through Ghostty's palette".

### Task 6: btop

**Files:**
- Modify: `generate/monitors.py`, `steps/system/68-monitors.sh`, `tests/unit/test_monitors.py`, `tests/unit/test_monitors_step.py`
- Create: `tests/vm/test_btop.py`

**Interfaces:**
- `btop_theme() -> str`: one `theme[key]="value"` per line (btop keeps only the first per line, `btop_theme.cpp:388-426`): `main_bg` = `btop.theme.main_bg`; the 14 plain keys from `btop.theme.*`; for each of `cpu temp used available cached free download upload process`, `<name>_start/_mid/_end` from `btop.gradient.<name>.stop0/1/2`; the six R5 keys from `UNCHARTED_THEME_TOKENS` through `btop.token.<name>`.
- `btop_conf() -> str`: the R4 keys as `name = value` (strings quoted, bools lowercase).
- `btop_gradient(stops) -> list[str]`: btop's own 101-step integer interpolation (`btop_theme.cpp:305-352`: 50 steps start→mid, 50 mid→end, `start + (i - offset) * (end - start) / 50` truncated).
- Step additions: `ensure_rpms btop`; place `btop.conf` and `themes/ichor.theme` under `${XDG_CONFIG_HOME:-$HOME/.config}/btop/` with `place_user_config`.

- [ ] **Step 1: Write the failing unit tests** (in the two existing files):
  - `test_theme_covers_every_key_btop_knows`: the 48 key names of research 2.1 each appear exactly once
  - `test_theme_values_come_from_the_spec`: each plain key equals its `btop.theme.*`; the R5 keys equal `btop.token.smoke` / `btop.token.ivory`
  - `test_btop_gradients_reproduce_the_chart`: for each of the nine names, `btop_gradient(stops)` is within 1 per channel of `btop.gradients[name]` at all 101 steps (research 2.1: truncation against `Math.round`)
  - `test_btop_conf_rulings`: the R4 lines; `update_ms = 1500`; no line starts with `#?`
  - `test_step_places_both_btop_files` and the second-run check
- [ ] **Step 2: Write the failing VM checks** in `tests/vm/test_btop.py` (capture `btop` at `btop.screen.cols` × `btop.screen.rows`, `LANG=C.UTF-8`, `TERM=xterm-ghostty`; snapshots at 4.0 s, then `\e[B` (down) at 4.5 s, a snapshot at 6.0 s, then `q`):
  - `test_no_cell_has_a_background_before_selection` (`btop.theme.main_bg`, theme_background off): every cell of the first snapshot has `bg == "default"`
  - `test_boxes_titles_and_hotkeys`: `╭` at (0, 0) and the `─` runs of the cpu box are `btop.theme.cpu_box`; `cpu` is `btop.theme.title` and bold; `¹` is `btop.theme.hi_fg`
  - `test_title_clock_and_interval`: the cpu box title holds `\d\d:\d\d:\d\d` and `1500ms`
  - `test_meter_blocks`: unfilled `■` cells are `btop.theme.meter_bg`
  - `test_graph_cells_use_the_cpu_gradient`: every braille cell in the cpu graph area has an fg in `btop_gradient(cpu stops)` or `btop.theme.inactive_fg`
  - `test_selected_row`: in the second snapshot exactly one row has `bg == btop.theme.selected_bg`, and its text cells are `btop.theme.selected_fg` and bold
  - `test_no_swap_or_io_rows`: the mem box has no `Swap` text and no `IO%` text
  - `test_btop_does_not_rewrite_its_config`: `btop.conf` sha256 unchanged after the capture
  - `test_small_terminal_starts` (Review Focus 2): 80 × 24, exit 0
  - `test_second_install_changes_nothing_here`
- [ ] **Step 3: Run** `python3 -m unittest tests.unit.test_monitors tests.unit.test_monitors_step -v`. Expected: FAIL.
- [ ] **Step 4: Implement** and run `tests/run`: OK.
- [ ] **Step 5: Run** `tests/run --vm tests.vm.test_btop`. Expected: PASS.
- [ ] **Step 6: Commit** "btop: Ichor theme with the chart's nine gradients, transparent, braille".

### Task 7: gnuplot rebuilt with the block terminal

**Files:**
- Create: `packages/gnuplot/gnuplot.spec`, the five patches, `tests/unit/test_gnuplot_package.py`, `tests/vm/test_gnuplot.py`
- Modify: `lock/downloads.tsv`, `lib/packages.sh`, `steps/system/20-packages.sh`, `tests/unit/test_packages.py`

**Interfaces:**
- Lock row: `gnuplot-source	6.0.4	https://downloads.sourceforge.net/gnuplot/gnuplot-6.0.4.tar.gz	458d94769625e73d5f6232500f49cbadcb2b183380d43d2266a0f9701aeb9c5b` (checked 2026-12-16; its sha512 equals Fedora's `sources` file, `086e109c…0ce98a75`).
- Patches copied byte for byte from `https://src.fedoraproject.org/rpms/gnuplot.git` branch `f45`, commit `721ca9c1dc00`: `gnuplot-4.2.0-fonts.patch`, `gnuplot-make.patch`, `possible_lua_fix.patch`, `gnuplot-5.0.0-lua_checkint.patch`, `gnuplot-5.2.2-doc.patch`. `build_package` copies every `*.patch` into `SOURCES`. The spec names `possible_lua_fix.patch` as `Patch3:` by file name, not by URL.
- `gnuplot.spec`: that commit's spec changed as R6 says, with a `%changelog` entry naming the changes.
- `rpms_to_install DIR NAME...`: prints each non-debug RPM path in DIR whose `%{NAME}` is in NAME... or is installed now (`rpm -q NAME`).
- `20-packages.sh`: builds `klassy darkly gnuplot`; `published` gets every built RPM and the two pinned add-ons; `wanted` gets klassy's and darkly's RPMs, the add-ons, and `rpms_to_install "$BUILT_DIR" gnuplot-minimal gnuplot-common` for gnuplot. `publish_local_repo "${published[@]}"`, `install_local_rpms "${wanted[@]}"`, `apply_versionlock "${wanted[@]}"`.

- [ ] **Step 1: Write the failing unit tests:**
  - `tests/unit/test_gnuplot_package.py`:
    - `test_configure_opts_enable_bitmap_terminals`: the `configure_opts` definition contains `--with-bitmap-terminals` once
    - `test_release_carries_the_ichor_key`: `Release:` matches `3\.ichor1%\{\?ichor_key:\.%\{ichor_key\}\}%\{\?dist\}`
    - `test_no_documentation_toolchain`: no BuildRequires names `emacs`, `tex`, `texlive`, `texinfo`, `texi2dvi` or `latex2html`; no `%package doc`; `gcc` and `gcc-c++` present
    - `test_patches_are_present_and_applied`: each `PatchN:` file exists in `packages/gnuplot/` and is applied in `%prep`
    - `test_source_matches_the_lock`: `Source0`'s file name equals the lock url's basename
  - `tests/unit/test_packages.py`:
    - `test_rpms_to_install_takes_named_and_installed_siblings` (Review Focus 5): a directory of fake `gnuplot`, `gnuplot-wx`, `gnuplot-minimal`, `gnuplot-common`, `gnuplot-latex`, `gnuplot-debuginfo` RPMs with `gnuplot-wx` installed gives `gnuplot-common`, `gnuplot-minimal`, `gnuplot-wx`
    - `test_packages_step_publishes_all_and_installs_the_wanted`: with the fakes, `createrepo_c` sees every RPM, `dnf5 install` only the wanted ones, and the versionlock merge gets the wanted names
- [ ] **Step 2: Write the failing VM checks** in `tests/vm/test_gnuplot.py`:
  - `test_the_ichor_build_is_installed_and_held` (Review Focus 5): `rpm -q gnuplot-minimal gnuplot-common` show `.ichor1.`; both appear in `/etc/dnf/versionlock.toml` at the installed EVR
  - `test_block_and_kittycairo_exist`: `gnuplot -e 'set term' 2>&1` lists `block` and `kittycairo`
  - `test_block_braille_draws`: `gnuplot -e 'set term block braille ansirgb size 73,30; plot sin(x)'` prints U+2800-U+28FF characters and `\e[38;2;`
  - `test_second_install_reuses_the_cache`: the second `run_install()` prints `gnuplot (cached)` and no `built`
- [ ] **Step 3: Run** `python3 -m unittest tests.unit.test_gnuplot_package tests.unit.test_packages -v`. Expected: FAIL.
- [ ] **Step 4: Implement** the spec, lock row, `rpms_to_install` and the step change. Run `tests/run`: OK.
- [ ] **Step 5: Build on the VM:** `tests/run --vm tests.vm.test_gnuplot`. The build has never run on Fedora (research packages.json: "steps 1-6 unverified"). If builddep or `%files` fails, fix the spec from the log, ledger each change in `.superpowers/sdd/<plan>/progress.md`, and keep the R6 constraints. A likely first failure is `gnuplot-latex`'s `%{_texmf_vendor}` without TeX installed: check `rpm --eval '%{_texmf_vendor}'` in the build; if it does not expand, use the literal path from `configure_opts`, or drop the latex subpackage and record the cost against Review Focus 5. Expected: PASS, and the host cache then holds the RPMs (`pull_cache`).
- [ ] **Step 6: Commit** "gnuplot rebuilt from Fedora's spec with the block terminal, held with the KWin set".

### Task 8: gnuplot's Ichor settings and the latency sample

**Files:**
- Create: `generate/graphs.py` (gnuplot part), `steps/system/69-graphs.sh`, `tests/unit/test_graphs.py`, `tests/unit/test_graphs_step.py`, `tests/vm/test_graphs.py`

**Interfaces:**
- `ichor_gp() -> str` (R7), `latency_gp() -> str` (R8, reads `p95.dat` from the current directory), `p95_dat() -> str`: 24 blocks (hours 0-23) of 7 lines `hour day value` from `graphs.lat`, blank line between blocks, values to two decimals.
- `69-graphs.sh` `step_main` (gnuplot part): build `$work/graphs/` with `latency.gp` and `p95.dat`; `sync_dir_as_root "$work/graphs" "${ICHOR_GRAPHS_DIR:-/usr/local/share/ichor/graphs}" "Ichor graph samples"`; `place_user_config <tmp>/ichor.gp "${XDG_CONFIG_HOME:-$HOME/.config}/gnuplot/ichor.gp"`. Task 9 adds the scripts to the same directory before the sync.
- The VM checks use `kitty.images` and `Picture`.

- [ ] **Step 1: Write the failing unit tests** in `tests/unit/test_graphs.py`:
  - `test_terminal_line`: `ichor_gp()` has `set terminal kittycairo scroll size 900,560`, the font `"MonaspiceNe Nerd Font,9"`, `background rgb "#0b0a0c"`, all from the spec keys of R7
  - `test_palette_is_the_charts_six_stops`: the `set palette defined (...)` pairs equal the `gr.latency.palette.*` position/colour pairs in order
  - `test_line_colours`: border, grid, tics and pm3d border lines carry `gr.latency.floor.color`, `.grid.color`, `.ticks.color`, `.facets.color`
  - `test_red_starts_at_215`: from `latency_gp()`'s `cbrange [a:b]`, `a + gr.latency.palette.blood.position * (b - a)` is within 0.5 of `gr.latency.image.red-threshold`
  - `test_view_follows_the_mesh`: `set view 60, 34`, from `gr.mesh.rotation.*`
  - `test_p95_dat_shape_and_peak`: 24 blocks of 7 lines; the maximum is at hour 10, day 2 and rounds to 233
  - `tests/unit/test_graphs_step.py`: first run places `ichor.gp` and syncs the samples (fake `sudo`, `ICHOR_GRAPHS_DIR` in a temp dir); second run changes nothing
- [ ] **Step 2: Write the failing VM checks** in `tests/vm/test_graphs.py` (class `Gnuplot`):
  - `test_kitty_image_is_the_chart_size`: capture `gnuplot -e "load '~/.config/gnuplot/ichor.gp'" latency.gp` with `--cwd /usr/local/share/ichor/graphs` (148 × 40, `--timeout 20`); `kitty.images(raw)` gives one image with keys `a=T`, `f=100`; decoded, it is `gr.latency.image.width × height`
  - `test_it_scrolls_with_the_text`: the raw stream before the first image has no `\e[2J` and no `\e[H`
  - `test_image_colours`: pixel (2, 2) equals `gr.latency.background` exactly; at least 20 pixels lie within 6 per channel of `gr.latency.peak.color` and at least 20 within 6 of `gr.latency.palette.blood.color`; the PNG and the chart's embedded WebP (decoded from `terminal.html`, scaled to 900 × 560) are written side by side to `tests/out/latency-side-by-side.png` for review
  - `test_palette_function_hits_the_stops`: `gnuplot -e "load '~/.config/gnuplot/ichor.gp'; set cbrange [0:1]; print sprintf('%06x', palette(P))"` for each stop position P gives that stop's colour within 1 per channel (if `palette()` needs a plot first, `splot x` to `set term dumb` before printing)
  - `test_block_braille_with_the_ichor_palette`: `load` ichor.gp, `set term block braille ansirgb size 73,30`, `splot 'p95.dat' with pm3d` prints braille and `38;2` sequences
- [ ] **Step 3: Run** `python3 -m unittest tests.unit.test_graphs tests.unit.test_graphs_step -v`. Expected: FAIL.
- [ ] **Step 4: Implement** and run `tests/run`: OK.
- [ ] **Step 5: Run** `tests/run --vm tests.vm.test_graphs`. Expected: PASS.
- [ ] **Step 6: Commit** "gnuplot: Ichor palette and kittycairo settings, the p95 latency sample".

### Task 9: The braille torus and mesh

**Files:**
- Create: `graphs/braille.py`, `graphs/torus.py`, `graphs/mesh.py`, `tests/unit/test_braille.py`
- Modify: `generate/graphs.py`, `.gitignore`, `steps/system/69-graphs.sh`, `tests/unit/test_graphs_step.py`, `tests/vm/test_graphs.py`

**Interfaces:**
- `braille.py`: `Canvas(cols, rows)` with `put(x, y, z, rgb)` (the chart's `put`, `BIT` layout from `gr.canvas.dot.grid.*`) and `cells() -> list[list[tuple[int, str | None]]]`; `ramp(stops, t)`; `encode(cells, previous=None) -> str` (one `\e[38;2;r;g;bm` per colour change, braille `chr(0x2800 + bits)`, a space for empty cells, `\e[0m` at line ends; with `previous`, moves the cursor up `rows` lines first); `run(frame, status, fps, still)` (hide cursor, redraw in place, `q` or Ctrl-C quits from raw-mode stdin, restores the terminal and shows the cursor on every exit path); `reduced_motion() -> bool` (R11); `pane_size(default) -> (cols, rows)` from the terminal minus one status row.
- `script_values() -> str`: a Python module of named constants from `gr.torus.*`, `gr.mesh.*`, `gr.canvas.*`, `gr.braille.*` (ramps parsed from their `[r,g,b]` strings), written by `python3 -m generate.graphs --script-values` as `chartvalues.py` next to the scripts, so the scripts hold no chart literals. `graphs/chartvalues.py` goes into `.gitignore`.
- `torus.py`: `frame(t, cols, rows) -> cells` (the chart's `torus`, `:1782-1791`, `r0` = `gr.torus.minor.radius`); status `torus  R 1.00  r 0.44   <fps> fps   <W> × <H> dots   q quit` in palette slot 8 (`\e[90m`); flags `--fps N` (default `gr.braille.torus.fps`), `--still`, `--size COLSxROWS`.
- `mesh.py`: `frame(t, cols, rows, sample) -> cells` (the chart's `mesh`, `:1795-1817`), `sample = analytic` for tests or `catmull_rom(grid)` for `p95.dat` (R10); `read_p95(path) -> list[list[float]]`; status `p95.dat  24 × 7   hidden lines   ` in slot 8, `●` in `gr.braille.mesh.peak-marker.color`, then `Wed 10:00  233 ms` in slot 7 (`\e[37m`), the peak found from the data; positional `PATH`, flags `--hidden` (default and only mode), `--fps`, `--still`, `--size`.
- Step: copy the three scripts into `$work/graphs/` and generate `chartvalues.py` there before the sync; `mkdir -p ~/bin`; `link_user_file /usr/local/share/ichor/graphs/torus.py ~/bin/torus.py` and the same for `mesh.py`.

- [ ] **Step 1: Write the failing tests** in `tests/unit/test_braille.py` (host; the scripts imported from a temp copy of `graphs/` with `chartvalues.py` generated into it):
  - `test_torus_matches_the_chart`: `frame(gr.torus.reduced-motion.t, 73, 30)` against `graphs.torus`: at least 99.5% of cells have equal bits, and where both are lit the colours differ by at most 1 per channel (libm against V8)
  - `test_analytic_mesh_matches_the_chart`: `skipUnless(shutil.which("node"))`; run `mesh.frame` once with a recording sampler, evaluate the chart's own `lat` source (extracted as in Task 2) in node at every recorded `(h, d)`, run again with that lookup, and apply the same bounds against `graphs.mesh`. No `lat` constant is typed in Python.
  - `test_p95_mesh_stays_close` (R10): with `catmull_rom(read_p95(...))`, at least 98% of cells agree on lit/unlit against `graphs.mesh`; the red cells differ by at most 2 and each lies within 1 cell of a chart red cell
  - `test_status_lines`: the torus status reads `torus  R 1.00  r 0.44   24 fps   146 × 120 dots   q quit` (D15); the mesh status text, stripped of SGR, reads `p95.dat  24 × 7   hidden lines   ● Wed 10:00  233 ms`
  - `test_dot_count_follows_the_size` (Review Focus 2): at 40 × 12 the torus status says `80 × 48 dots`
  - `test_not_a_tty_prints_one_frame` (Review Focus 3): `python3 torus.py | cat` exits 0 within 2 s with 30 + 1 lines and no `\e_G`
  - `test_still_flag_and_reduced_motion`: `--still` and a `kdeglobals` with `[KDE] AnimationDurationFactor=0` (via `XDG_CONFIG_HOME`) each draw one frame and exit
  - `test_scripts_hold_no_chart_literals`: no `#[0-9a-fA-F]{6}` and none of `0.44`, `0.55`, `3.6`, `215` in `graphs/*.py`
  - `test_graphs_step.py`: `test_links_into_bin`, `test_a_users_own_torus_is_left_alone`
- [ ] **Step 2: Write the failing VM checks** in `tests/vm/test_graphs.py` (class `Braille`):
  - `test_torus_in_a_pty`: capture `python3 ~/bin/torus.py` at 73 × 31 with `TERM=xterm-ghostty`, a snapshot at 1.5 s, then `q`; exit 0; rows 0-29 hold only braille or spaces; every lit cell's fg is `#rrggbb` (truecolour); row 30 starts with `torus  R 1.00  r 0.44`; the raw stream ends with `\e[?25h`
  - `test_mesh_still_in_a_pty`: capture `python3 ~/bin/mesh.py p95.dat --still` in `/usr/local/share/ichor/graphs`: at least 98% lit/unlit agreement with `graphs.mesh`, red cells as in the unit test, the `●` cell fg `gr.braille.mesh.peak-marker.color`
  - `test_plain_terminal`: under `TERM=tmux-256color` the output carries no `\e_G` (Review Focus 3)
- [ ] **Step 3: Run** `python3 -m unittest tests.unit.test_braille tests.unit.test_graphs_step -v`. Expected: FAIL.
- [ ] **Step 4: Implement** and run `tests/run`: OK.
- [ ] **Step 5: Run** `tests/run --vm tests.vm.test_graphs`. Expected: PASS.
- [ ] **Step 6: Commit** "Braille torus and latency mesh, drawn with the chart's rules".

### Task 10: cava

**Files:**
- Modify: `generate/graphs.py`, `steps/system/69-graphs.sh`, `tests/unit/test_graphs.py`, `tests/unit/test_graphs_step.py`
- Create: `tests/vm/test_cava.py`

**Interfaces:**
- `cava_config(variant) -> str` for `CAVA_VARIANTS` (R12): values from `gr-cava.cava.config.*`, stops from `gr-cava.gradient.stop.N` (`config`, `config-mono`) or `gr-cava.gradient.pulse.stop.N` (`config-pulse`), `gradient_count` = `gr-cava.cava.config.gradient_count`.
- Step: `ensure_rpms cava`; R14 version check on `cava -v`; `place_user_config` each variant to `${XDG_CONFIG_HOME:-$HOME/.config}/cava/<variant>`.

- [ ] **Step 1: Write the failing unit tests:**
  - `test_cava_keys_sit_in_the_sections_cava_reads`: parse with `configparser`; `[general]` holds `bars`, `bar_width`, `bar_spacing`, `framerate`, `sleep_timer`; `[smoothing]` holds `monstercat`, `noise_reduction`; `[output]` `method = noncurses`, `channels`, `show_idle_bar_heads = 1`; `[color]` `gradient`, `gradient_count`, `gradient_color_1..8`; `[input]` `method = pulse`, `source = auto`; no `background`
  - `test_values_and_stops_come_from_the_spec`: each value equals its `gr-cava.cava.config.*` entry; the stops are quoted `'#rrggbb'` in order
  - `test_three_variants`: `config-pulse` differs from `config` only in `gradient_color_7`; `config-mono` only in `channels = mono`
  - step: three files placed, second run `ok`; a cava reporting `0.11.0` is refused
- [ ] **Step 2: Write the failing VM checks** in `tests/vm/test_cava.py` (each capture uses a copy of the installed config with `[input] method = fifo`, `source = /tmp/ichor-cava.fifo`, run as `cava -p <copy>`, `TERM=xterm-ghostty`, at `gr-cava.pane.columns` × `gr-cava.pane.rows`):
  - `test_silence_draws_the_idle_floor`: `--fifo /tmp/ichor-cava.fifo:silence`, snapshot at 2 s: the bottom row has `▁` on every even column 0..146, nothing on odd columns, i.e. `gr-cava.pane.bars` bars; their fg is `cava.ramps.config.18[0]`
  - `test_noise_colours_each_row_from_the_ramp`: `:noise`, snapshot at 3 s: every non-space cell in row `r` from the bottom has fg `cava.ramps.config.18[r]`; at least one bar reaches the top three rows
  - `test_silence_stops_drawing`: `:silence`, no output bytes between `gr-cava.cava.config.sleep_timer + 1` and `+ 3` seconds
  - `test_pulse_variant_ramp`: the same noise run with `config-pulse` gives `cava.ramps.config-pulse.18`
  - `test_narrow_pane`: at 80 columns the silence floor has 40 heads (Review Focus 2)
  - `test_without_an_audio_server` (Review Focus 4): the installed `config` with `PULSE_SERVER=unix:/nonexistent` exits within 5 s. This tests cava's own error path: if cava hangs instead, the check asserts the observed behaviour and it becomes a Known difference; the config is not changed for it.
  - `test_second_install_changes_nothing_here`
- [ ] **Step 3: Run** `python3 -m unittest tests.unit.test_graphs tests.unit.test_graphs_step -v`. Expected: FAIL.
- [ ] **Step 4: Implement** and run `tests/run`: OK.
- [ ] **Step 5: Run** `tests/run --vm tests.vm.test_cava`. Expected: PASS.
- [ ] **Step 6: Commit** "cava: stereo one-cell bars with the chart's eight-stop row ramp".

### Task 11: Known differences, the real-machine checklist, the whole suite

**Files:**
- Modify: `docs/superpowers/specs/2026-12-15-ichor-rice-design.md` (Known differences), `docs/superpowers/journal.md` (the R1 dependency on 06a and the rulings, one line each)
- Create: `tests/real-machine/monitors-graphs.md`

**Interfaces:**
- Known differences, each with its chart line and the source that proves it:
  - Ghostty `bold-color` (R1): bold truecolour cells equal to the foreground render ivory (`style.zig:204-209`)
  - htop: the `, ` separators after `thr` and `kthr` are grey (`:1104`, `TasksMeter.c:50,55`); PID is 7 wide on Fedora (`:1137`, R16); capability-bearing processes show a bold cyan user (`Process.c:795`)
  - btop: the `%` after a figure is `main_fg` (`:1451`, `btop_draw.cpp:845-846`); `Load avg:` (`:1458`, `:933-940`); uptime sits inside the cpu graph (`:1450`, `:822-829`); `▼`/`▲` and speeds are `main_fg` (`:1488-1490`, `:1548-1558`); the command column is not dimmer than the program (`:1531`, `:2080-2086`); one mini-graph colour per row (`:1539`, `:2137-2138`); dim braille behind core and process graphs (`:888`, `:2137`); title words are bold whole or not at all (`:1478-1480`, `:1483-1484`)
  - gnuplot: `block braille` averages a cell's colour, so it cannot draw "nearest dot wins" (`:1694`, `block.trm` help); the chart's "gnuplot 5.4 and newer" is 6.0 (`RELEASE_NOTES:236-249`)
  - cava: no vertical mirror in noncurses (`:1747`, R12)
  - VM-only: sensors, frequency, CPU rows, hostname (R16)
- Checklist items (spec call 18): htop in Ghostty with bold default text ivory, btop's red only on a pinned core, the kitty image scrolling with the text and sharp at 900 × 560, the braille panes inside Herdr and tmux, cava on real music (ember from about 60% of the height, red only in the top three rows), `torus.py` stopping under "Animation speed: Instant".

- [ ] **Step 1: Write** the Known differences and the checklist.
- [ ] **Step 2: Run the whole suite:** `tests/run` and `tests/run --vm`. Expected: all OK, and a second `./install` reports `changed=0` for `20-packages`, `68-monitors` and `69-graphs`.
- [ ] **Step 3: Commit** "Monitors and graphs: Known differences and the real-machine checklist".
