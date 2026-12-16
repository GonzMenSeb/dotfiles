# Ichor 06c: Neovim and Claude Code Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** After `install`, `nvim` draws the chart's Neovim figures (hero, syntax rows, mode strip, diff review, Telescope) and Claude Code carries the `custom:ichor` theme, the Ichor status line, spinner verbs and tips in every Claude Code config folder. Rendered cells are compared with the chart's own values, with no tolerance on colours.

**Architecture:**
- **Neovim ships as a system runtime layer, not as `~/.config/nvim`.** `generate/nvimsite.py` assembles one tree, `/usr/local/share/nvim/site`, which Neovim puts on `'runtimepath'` and `'packpath'` by itself. It holds the `ichor` colour scheme, a `plugin/ichor.lua` that applies options and sets up the plugins, the pinned plugins in `pack/ichor/opt/`, four compiled tree-sitter parsers, their queries, and two generated files (`palette.lua`, `after/queries/go/highlights.scm`). The user's own `init.lua` is never read or written, runs first, and wins: Ichor sets an option or a colour scheme only when the user has not.
- **Everything not in Fedora is a pinned file** in `lock/downloads.tsv`: ten plugin tarballs, the nvim-treesitter queries, three grammar tarballs. Parsers are compiled with `gcc` from the grammars' committed `src/parser.c`, so there is no `tree-sitter-cli`, no lazy.nvim and no network at Neovim start.
- **Claude Code** is `GonzMenSeb/claude-code-ichor` (public) fetched at `f489d630b1974d0b50eec96b68dcf48b55c0076b` as a pinned archive through `fetch_pinned` and extracted into the Ichor cache, with the upstream installer's logic ported into `lib/claudecode.sh` so it is idempotent and loops over every config folder.
- **Verification is by rendered cells.** `tests/render/nvimui.py` attaches to `nvim --embed` over msgpack-rpc and records what the TUI would paint, cell by cell. The same checks run on the host against a pinned Neovim 0.13.0 (`tests/run --render`, no VM) and on the VM against Fedora's Neovim. Claude Code's status line is compared cell by cell with the chart's strips.

**Tech Stack:** Lua (Neovim 0.13), Python 3 stdlib plus `msgpack`, node (generator only, never at install), bash, jq, gcc.

**Spec:** `docs/superpowers/specs/2026-12-15-ichor-rice-design.md` (calls 1, 9, 14, 15, 18, 19; Known differences).

Research: `.superpowers/research/06-neovim.md` (section numbers below point into it; Appendices A to C are the tested Lua sources this plan starts from) and `.superpowers/research/06-claude-code.md`. Chart: `chart/terminal.html` `#nv` 2060, `#nv-syntax` 2075, `#nv-review` 2088, script 2102-2455, `#cc` 2587, `#cc-sl` 2597, `#cc-theme` 2664. Values: `spec/surfaces/nv.json`, `nv-syntax.json`, `nv-review.json`, `cc.json`, `cc-sl.json`, `cc-theme.json`, `spec/tokens.json`.

**Depends on:** Plan 03b (`10-fonts.sh` installs MonaspiceNe Nerd Font, which the status line and the lualine caps need; `lib/kconfig.sh` is not used here), Plan 01 (`tests/vm/vm.py`, `bench.first_install`, `bench.seed_user_state`). Nothing from Plans 04 or 05. Ghostty-side behaviour (cursor colours, undercurl thickness, italic faces) belongs to the Ghostty plan and goes on the real-machine checklist in Task 11.

## Global Constraints

- **Values come from `spec/` and the chart** through generators. No hex colour is typed in Lua, shell, Python or tests: `palette.lua` is generated, `colors/ichor.lua` reads it, and tests read `load_surface(...)` or the chart-derived fixture.
- **Neovim:** Fedora's `neovim` (0.13.0-2.fc45 at the time of writing). The chart asks for "0.11 or newer" (`nv.requirement.neovim.min-version`), so the step refuses anything older and says why.
- **No RPM-owned file is edited** and no user file is overwritten: nothing under `~/.config/nvim`; for Claude Code only four keys of `settings.json` are merged, after a backup, through a symlink if there is one.
- **Fonts:** MonaspiceNe Nerd Font in the terminal (`nv.requirement.font`). The caps `U+E0B6`/`U+E0B4` and the status line glyphs `U+F07B`, `U+E0A0`, `U+F1BB` need it.
- **Claude Code:** the CLI itself is not installed here (spec call 18). The status line needs bash 5, jq and git. Theme id `custom:ichor` on the `dark` base.
- **A second `./install` changes nothing:** no recompile, no copy, no settings write, no backup file.
- **The VM is shared:** VM checks run through `tests/run --vm`, one user at a time. Render checks run on the host with `tests/run --render` and never touch the VM.
- Code comments only where essential.

## Rulings

Binding decisions from the brief that apply here:
- **D13** (amended 2026-12-17: the owner made the repo public, so nothing is vendored) `claude-code-ichor` is fetched at `f489d630b1974d0b50eec96b68dcf48b55c0076b` as a pinned archive: `lock/downloads.tsv` row `claude-code-ichor\tf489d630\thttps://github.com/GonzMenSeb/claude-code-ichor/archive/f489d630b1974d0b50eec96b68dcf48b55c0076b.tar.gz\tb3e402eb27f9cccfb942608d461007b6d7907a53c34ae8209d970ec776d9f42d`. `claude_code_ichor_dir` in `lib/claudecode.sh` fetches it with `fetch_pinned` and extracts it once into `$(ichor_cache)/claude-code-ichor-f489d630/`. The files used are `themes/ichor.json`, `statusline.sh`, `settings.ichor.json`, `LICENSE` and `test/run.sh`; the installer's logic is ported (R10). Installing loops over every `~/.claude*` config folder.
- **D14** Neovim uses `cmdheight=0`. Task 5 sets it and Task 6 proves the chart's geometry: 1 bufferline row + 38 editor rows + 1 statusline row = 40 rows, with no row left for a command line (`nv.screen.rows`).
- **D15** Where the chart's code and its caption disagree, the code wins. Applied in R4: the mock tokenizer's name sets (`Client`, `time.`) are implemented as written, and the disagreement is recorded in `spec/conflicts.json`. The torus part of D15 belongs to the graphs plan.
- **D9, D10, D11, D12** do not touch this plan.

Made by this plan (each with its cost if wrong):

1. **R1. Delivery is a system site tree, not a user config.** Files go to `/usr/local/share/nvim/site` with `sync_dir_as_root`, like the fonts and the icon theme. Neovim has no include or drop-in for `init.lua`, and the rule forbids overwriting a user's file, so the layer runs after the user's `init.lua` and yields to it: `ichor.options.apply` writes an option only when `nvim_get_option_info2(name, {}).was_set` is false, and `colorscheme ichor` runs only when `vim.g.colors_name` is nil. *Cost if wrong:* a user who wants Ichor to override their own options sets `vim.g.colors_name = nil` and the options themselves; a wholesale `~/.config/nvim` would need a different task 4 and 8.
2. **R2. No lazy.nvim.** Spec call 15 says "lazy.nvim with a committed lockfile". The brief's rule for anything not in Fedora (url + sha256 in `lock/downloads.tsv`, no network at run time) outranks it, and `lock/downloads.tsv` is the lockfile. Plugins are `pack/ichor/opt/<name>` and `ichor.plugins` calls `packadd` in dependency order. *Cost if wrong:* swapping in lazy.nvim touches Task 4 and `lua/ichor/plugins.lua` only.
3. **R3. The nvim-treesitter plugin is not installed.** Only its `runtime/queries/{go,printf,hcl,terraform}` are taken from the pinned tarball, the layout `:TSInstall` produces (research section 12 measured exactly that). Parsers are compiled from `stefanvanburen/tree-sitter-go@228db229`, `tree-sitter-grammars/tree-sitter-printf@ec4e5674` and `tree-sitter-grammars/tree-sitter-hcl@64ad6278` (the same tarball also holds the `terraform` dialect in `dialects/terraform`), the revisions nvim-treesitter's `parsers.lua` pins at `194492ac`. Highlighting starts from a `FileType` autocmd calling `vim.treesitter.start` under `pcall`. *Cost if wrong:* installing the plugin later means one more pin and an `:TSUpdate` that needs `tree-sitter-cli`.
4. **R4. The chart's tokenizer sets become Go queries.** The chart colours `Client`, `Checker`, `Upstream`, `Duration`, `Context`, `Pool`, `RWMutex`, `Time`, `CancelFunc` ivory after a dot, and `http time context fmt errors sync sort` fog before a dot (`terminal.html:2109-2111, 2152, 2356`). `generate/nvimsite.go_queries()` writes them as an `after/queries/go/highlights.scm` extension at priority 130, which also beats gopls semantic tokens (125). That reproduces all 807 hero characters without gopls (research measured 761 with plain tree-sitter, 801 with gopls). When gopls is present it generalises to every package. *Cost if wrong:* a field named like one of the nine type names renders ivory instead of fog; delete the two query blocks.
5. **R5. gopls and golangci-lint-langserver are not installed here** (spec call 15: `pc-setup`'s dev tools). `ichor.lsp` calls `vim.lsp.enable` for `gopls` and `golangci_lint_ls` only when the binary is on `PATH`. The `@lsp.type.*` overrides from research section 4.3 ship regardless.
6. **R6. No key mappings and no auto-open.** The chart names no key (`nv-review.json` unknowns). `:Telescope live_grep` is the chart's picker (R7), `:Neotree` opens the tree, and `K` is Neovim's own hover. *Cost if wrong:* three `vim.keymap.set` lines.
7. **R7. `:Telescope live_grep` is the Ichor-styled one.** `pickers.live_grep` is configured with `disable_devicons`, a memoised-per-cwd Ichor `entry_maker` (path fog, `:l:c:` mute, text bone), and the layout from the chart (`layout_config.horizontal.preview_width = 0.55`, `height = 0.8`, `prompt_prefix = "❯ "`).
8. **R8. Chart-silent groups use research section 11's picks** (`CurSearch`, `MatchParen`, `Todo`, `SpellBad`, `LspReference*`, the `@markup.*` family and so on). Tests assert only values the chart states; the picks are reviewed, not asserted.
9. **R9. What a terminal cannot draw is a Known difference** (research section 10): float shadows and 1ch padding, 6 px corners, the hairline under the hover rule, underline thickness, git-sign bar geometry, gutter-wide diff washes, SVG icon shapes. Task 7 adds them to the spec with chart citations.
10. **R10. Claude Code installer port.** Upstream `install.sh` backs up and rewrites `settings.json` on every run, handles one folder, and would force `theme` back after the user changed it. The port keeps its jq merge (`install.sh:91-113`: `theme`, `statusLine`, `spinnerVerbs`, `spinnerTipsOverride` over the existing keys) and its file modes, but writes settings once per change, backs up only when it writes, and records a per-folder stamp so a later `/theme` choice is not fought. Files (`themes/ichor.json`, `ichor/statusline.sh`) are always kept in sync. `--no-pulse` and `--no-spinner` are not carried over: the chart draws the heartbeat and the verbs. *Cost if wrong:* a user who wants the key forced back deletes the stamp.
11. **R11. Folder discovery (spec call 19).** In order: `$CLAUDE_CONFIG_DIR` when set; `$HOME/.claude` always (created if missing); every other directory matching `$HOME/.claude*` that contains `settings.json` or `.claude.json`. Plain files such as `~/.claude.json` and empty directories are skipped. A backup directory that matches is themed too, which is harmless.
12. **R12. `statusLine.command` is the absolute path of that folder's copy**, as upstream does, so each account folder is self-contained. `refreshInterval` is 1 and `padding` 0 (chart: "status line refreshed every second").
13. **R13. Timing budget from a baseline.** The chart says "about 15 to 20 ms a run" (`terminal.html:2671`); the VM check asserts the median of 20 runs against a budget recorded from the first measurement (Task 11), not against the chart's prose.
14. **R14. Real-machine checks.** Mode-line colours, truecolor passthrough in Ghostty, theme discovery in `CLAUDE_CONFIG_DIR` folders, the trust-dialog gate, the mascot colour, the shimmer timing and Ghostty-side drawing of the Neovim cursor and undercurls go on `tests/real-machine/neovim-claude-code.md` (spec call 18).
15. **R15. Host render tests use a pinned Neovim 0.13.0 tarball** (`neovim-linux-test`, test-only, never installed). The VM repeats the checks with Fedora's build, so a Fedora patch release cannot hide a difference.
16. **R16. Extension beyond the chart:** none of the Ichor Lua adds a mapping, a plugin the chart does not draw, or a colour outside the 24 tokens, the 16 ANSI colours, the four diff washes and the `#1d191e` hairline.

## Review Focus

1. **A user who already has `~/.config/nvim/init.lua`** with their own options and colour scheme: their settings win, nothing of theirs is rewritten, and Ichor's plugins still load. Tasks 5 and 8.
2. **No Go parser, no git repo, no gopls, a tiny terminal:** opening a plain-text file in an 80x24 window outside any repository starts without an error message; `nvim -d`, `nvim .` and a Go file without `gopls` do the same. Tasks 5, 6 and 7.
3. **A plugin directory that fails to load** (a pin removed or corrupt): Neovim still starts, the other plugins still configure, and one message names the broken plugin. Task 6.
4. **`settings.json` that is invalid JSON, read-only, a symlink into a repo, or missing**, and a `~/.claude*` entry that is not a config folder (`~/.claude.json`, an empty directory): never half-written, the symlink survives, and the other folders are still themed. Task 10.
5. **A Claude Code folder added after the first install** (`~/.claude-account3` created by logging in) is themed by the next `./install`, and a user who changed `theme` since then keeps their choice. Tasks 10 and 11.

## File Structure

- `generate/nvcells.py`: `chart_data() -> dict`, CLI `--write`
- `generate/nvimsite.py`: `PLUGINS`, `PARSERS`, `source_names() -> list[str]`, `palette_lua() -> str`, `go_queries() -> str`, `build(target: Path, sources: dict[str, Path], compiler: str = "gcc") -> None`, CLI `--sources`, `--palette`, `--go-queries`, `--build DIR NAME=PATH...`
- `generate/claudechart.py`: `theme_tokens() -> dict[str, str]`, `spinner_verbs() -> list[str]`, `hero_tip() -> str`, `strips() -> dict[str, list[list[list]]]`, CLI `--write`
- `spec/nvim/chart-data.json`, `spec/claude/chart-data.json`: committed generator output, drift-tested
- `nvim/site/`: `colors/ichor.lua`, `plugin/ichor.lua`, `lua/ichor/{init,options,diagnostics,foldtext,plugins,statusline,telescope,lsp}.lua`, `lua/lualine/themes/ichor.lua`. Generated at build time and not committed: `lua/ichor/palette.lua`, `after/queries/go/highlights.scm`.
- `lock/downloads.tsv`: the `claude-code-ichor` row (D13)
- `lib/claudecode.sh`: `claude_config_dirs`, `install_claude_dir DIR`
- `steps/system/66-neovim.sh`, `steps/system/67-claude-code.sh`
- `lock/downloads.tsv`: 16 rows (Task 4)
- `tests/run` (`--render`), `tests/render/{__init__,pinned,nvimui,scene,scenes,site,ansicells}.py`, `tests/render/checks_{syntax,chrome,review}.py` (mixins shared with the VM), `tests/render/test_{rig,site,scheme,chrome,review}.py`
- `tests/unit/test_nvim_spec.py`, `test_nvcells.py`, `test_nvimsite.py`, `test_nvimui_grid.py`, `test_neovim_step.py`, `test_claude_pin.py`, `test_claudechart.py`, `test_claudecode.py`
- `tests/vm/test_neovim.py`, `tests/vm/test_claude_code.py`, `tests/vm/bench.py` (seed `python3-msgpack`)
- `tests/real-machine/neovim-claude-code.md`

---

### Task 1: Spec gaps and the one chart conflict

**Files:**
- Modify: `spec/surfaces/nv.json`, `spec/surfaces/nv-review.json`, `spec/conflicts.json`
- Test: `tests/unit/test_nvim_spec.py`

**Interfaces:**
- Produces three entries, each with `file`, `line` and `snippet` so `value_grounded` accepts it (pick `expression`, `bindings` or `counted` as `tests/unit/test_surfaces.py` shows):
  - `nv.screen.rows` = 40, expression `ROWS+2`, bindings `{"ROWS": 38}`, `terminal.html:2285` (`const W=1240,H=940,ROWS=38;`), meaning one bufferline row, 38 editor rows, one statusline row and no command-line row (`nv.bufferline.height` 20, `nv.statusline.height` 20, `nv.terminal.row.height` 20).
  - `nv.diagnostic.virtual-text.prefix` = `"●"` and `nv.diagnostic.virtual-text.gap` = 2, `terminal.html:2224` (`  ● ${esc(dg.msg)}`).
  - `nv-review.diff.fold.text.long` = `"+--- 17 lines: package proxy"` (`2363`) and `nv-review.diff.fold.text.short` = `"+---  6 lines: // Len reports how many upstreams the pool holds."` (`2381`).
- Produces a `spec/conflicts.json` entry, topic `"go field names in the hero"`, sides: `terminal.html:2317` (`@variable.member, @property, @module` fog, example `c.Retries  up.Host`) and `terminal.html:2111` (`types:S('Checker Upstream Duration Client ...')` with the rule at `2152` that colours a name after a dot ivory). Ruling text: the code wins (D15); Task 4 implements it.

- [ ] **Step 1: Write the failing tests** in `tests/unit/test_nvim_spec.py`:
  - `test_screen_rows`: `load_surface("nv")["nv.screen.rows"] == 40`
  - `test_virtual_text_shape`: prefix `"●"`, gap `2`
  - `test_fold_text_examples`: both strings, byte for byte
  - `test_conflict_recorded`: the entry exists, has two sides, and every side's `snippet` occurs on its `line` of `chart/terminal.html` (the same grounding `test_surfaces.test_every_conflict_side_is_grounded` applies; run it too)
- [ ] **Step 2: Run** `python3 -m unittest tests.unit.test_nvim_spec tests.unit.test_surfaces -v`. Expected: FAIL (`KeyError`).
- [ ] **Step 3: Add the entries and the conflict.** Keep the surface files normalized (`test_committed_surfaces_are_normalized`).
- [ ] **Step 4: Run** `tests/run`. Expected: OK.
- [ ] **Step 5: Commit** "Spec: Neovim screen rows, virtual text shape, fold text, Go field-name conflict".

### Task 2: The chart's Neovim data, extracted

**Files:**
- Create: `generate/nvcells.py`, `spec/nvim/chart-data.json`, `tests/unit/test_nvcells.py`

**Interfaces:**
- Produces `chart_data() -> dict` by running the chart's own script in node (extract the text from `const S=a=>` to the line before `const hlLine`, plus `const GO=[`..`const GOOV=...;`, `TREE`, the diff data `R` after `const DF=`, the grep data `RES`, and the syntax-table `R` after `/* ---------- syntax table + share bar`), keys:
  - `go`: the 41 hero lines, tabs kept
  - `go_overrides`: `GOOV`
  - `tree`: the `TREE` entries (`root`, `dir`, `open`, `n`, `im`, `g`, `cur`)
  - `hero_cells`: for hero lines 4..41, one list per line, one `[char, "#hex"]` per non-space character of the code, tabs expanded to 4 columns, colours mapped from the chart CSS classes at `terminal.html:1991-1992` (`k f s n e t cn tb m mod o p c v`); the column index is the position in the expanded line
  - `sets`: `{"mods": [...], "types": [...]}` as the chart ends up with them (including `sort`, added at `2356`), sorted
  - `syntax_rows`: `[{"groups": ["@keyword", "Keyword"], "hex": "#b46b9e"}, ...]` from the 13 syntax rows, parentheticals stripped, the two non-syntax rows (`DiagnosticError`, `Cursor`) kept with their colour
  - `diff_rows`: `R` as written; `grep_rows`: `RES` as written
- CLI `python3 -m generate.nvcells --write` writes `spec/nvim/chart-data.json`. Node is a generator dependency only; nothing at install time reads it.

- [ ] **Step 1: Write the failing tests** in `tests/unit/test_nvcells.py`:
  - `test_hero_has_807_visible_characters`: `sum(len(line) for line in hero_cells) == 807`
  - `test_class_colours_follow_the_chart_css`: on hero line 12 `DefaultTimeout` is `#f2ebe9` and `const` is `#b46b9e`; line 4 `"context"` is all `#7f9a6a`; line 12 `time` is `#8f8589`; the `4` is `#c46a3c`; on line 33 the first `Client` is `#f2ebe9` (the tokenizer rule) while line 16 `Client` is `#8f8589` (the `_first` override)
  - `test_sets_hold_the_chart_names`: `types == sorted("Checker Upstream Duration Client Context Pool RWMutex Time CancelFunc".split())`; `mods` contains `http time context fmt errors sync sort`
  - `test_syntax_rows_have_the_chart_colours`: the `@keyword` row is `#b46b9e`; the row containing `@variable.member` also names `@property` and `@module` with `#8f8589`; `@comment` is `#5c5459`
  - `test_tree_and_grep_data`: `len(grep_rows) == 7`, the last row is `internal/proxy/health.go` line `23`; the tree's current file is `health.go`
  - `test_committed_fixture_matches_the_generator`: `skipUnless(shutil.which("node"))`; `chart_data() == json.loads(spec/nvim/chart-data.json)`
- [ ] **Step 2: Run** `python3 -m unittest tests.unit.test_nvcells -v`. Expected: FAIL.
- [ ] **Step 3: Implement `chart_data()`** with a small node script passed on stdin (`node -e` reading the chart text); do not reimplement the tokenizer in Python. Write the fixture.
- [ ] **Step 4: Run** `tests/run`. Expected: OK.
- [ ] **Step 5: Commit** "Chart Neovim data extracted by running the chart's own tokenizer".

### Task 3: A rig that reads rendered cells without the VM

**Files:**
- Modify: `tests/run`, `lock/downloads.tsv`
- Create: `tests/render/__init__.py`, `tests/render/pinned.py`, `tests/render/nvimui.py`, `tests/render/scene.py`, `tests/unit/test_nvimui_grid.py`, `tests/render/test_rig.py`

**Interfaces:**
- `lock/downloads.tsv` row: `neovim-linux-test	v0.13.0	https://github.com/neovim/neovim/releases/download/v0.13.0/nvim-linux-x86_64.tar.gz	c5729f72f4e1928b5a986237f6b9e0751471724734389c3d6110dab857a805a0`.
- `tests/run --render` runs `unittest discover -s tests/render -t . -v`.
- `pinned.fetch(name: str) -> Path`: calls the bash `fetch_pinned` (sourcing `lib/common.sh`, `lib/download.sh`) and raises on failure; never skips. `pinned.host_nvim() -> Path`: extracts `neovim-linux-test` once into `ichor_cache/test-nvim/<sha>/` and returns `bin/nvim`.
- `nvimui.Cell(ch, fg, bg, sp, bold, italic, underline, undercurl, reverse)`, a frozen dataclass; `fg`, `bg`, `sp` are `"#rrggbb"` or `None` (terminal default).
- `nvimui.Grid(rows, cols)`: `apply(events: list)` consumes `redraw` batches (`default_colors_set`, `hl_attr_define`, `grid_resize`, `grid_line` with `repeat` and `hl_id` carry-over, `grid_clear`, `grid_scroll`); `cell(row, col) -> Cell`; `text(row) -> str`; `runs(row) -> list[Run]` (consecutive cells with equal attributes: `Run(text, fg, bg, bold, italic, underline, undercurl)`); `to_json()` and `Grid.from_json()`.
- `nvimui.run_scene(scene: dict, nvim: str | Path = "nvim", env: dict | None = None) -> Grid`. Scene keys: `rows`, `cols`, `args` (extra nvim arguments), `cwd`, `config` (`{"init.lua": text}` written to a fresh `XDG_CONFIG_HOME/nvim`), `setup` (list of `{"ex": "..."}`, `{"lua": "..."}` or `{"keys": "..."}` steps), `settle` (seconds of redraw silence, default 0.4), `timeout` (default 20). Environment: `XDG_CONFIG_HOME`, `XDG_STATE_HOME`, `XDG_DATA_HOME` fresh temp dirs; `XDG_DATA_DIRS` from `env` or untouched.
- `python3 -m tests.render.scene` reads a scene as JSON on stdin and prints the grid as JSON (the VM tests run it in the guest).

- [ ] **Step 1: Write the failing unit tests** in `tests/unit/test_nvimui_grid.py` with canned event batches (no Neovim):
  - `test_hl_attr_define_and_grid_line_make_cells`: `rgb_attr` `{foreground: 0xd9cfcf, background: 0x121014, bold: True}` gives that cell `fg == "#d9cfcf"`, `bg == "#121014"`, `bold`
  - `test_repeat_and_missing_hl_id_carry_forward`
  - `test_default_colours_become_none`: a cell with attribute id 0 and no Normal background has `bg is None`
  - `test_runs_merge_equal_attributes`
  - `test_json_round_trip`
- [ ] **Step 2: Write the failing render tests** in `tests/render/test_rig.py` (real Neovim):
  - `test_a_cell_carries_its_highlight`: setup `lua vim.api.nvim_set_hl(0,'Normal',{fg='#d9cfcf',bg='#121014'})` and `call setline(1,'hi')`; `cell(0,0) == Cell('h', '#d9cfcf', '#121014', None, False, False, False, False, False)`
  - `test_bold_and_undercurl_flags` (`nvim_set_hl` with `bold`, `undercurl`, `sp`)
  - `test_late_redraws_are_waited_for` (a `vim.defer_fn` 200 ms after the last step must show up)
  - `test_scene_cli_prints_the_same_grid`
- [ ] **Step 3: Run** `python3 -m unittest tests.unit.test_nvimui_grid tests.render.test_rig -v`. Expected: FAIL (modules missing).
- [ ] **Step 4: Implement** `pinned.py`, `nvimui.py` (a minimal msgpack-rpc client over `subprocess.Popen([nvim, "--embed", ...])`, `nvim_ui_attach(cols, rows, {ext_linegrid: True, rgb: True})`, request ids, quiescence by `flush` events), `scene.py`, the `--render` branch in `tests/run`, and the lock row.
- [ ] **Step 5: Run** `tests/run` and `tests/run --render`. Expected: OK.
- [ ] **Step 6: Commit** "Render rig: read Neovim's painted cells through the UI protocol, on the host".

### Task 4: The site builder

**Files:**
- Modify: `lock/downloads.tsv`
- Create: `generate/nvimsite.py`, `tests/render/site.py`, `tests/unit/test_nvimsite.py`, `tests/render/test_site.py`

**Interfaces:**
- `lock/downloads.tsv` rows (name, version, url, sha256; every url is `https://github.com/<repo>/archive/<full commit>.tar.gz`):

| name | repo | commit | sha256 |
|---|---|---|---|
| `nvim-lualine` | nvim-lualine/lualine.nvim | `221ce6b2d999187044529f49da6554a92f740a96` | `0bb7ae9af7c16ce56292f0fb38f57dfbdd48a071a5f08e0bff8bed6b9b02006b` |
| `nvim-bufferline` | akinsho/bufferline.nvim | `655133c3b4c3e5e05ec549b9f8cc2894ac6f51b3` | `54cbd0337c20c736e6b88c3fd5d288257f93304180e668f1b40016bbea9d23c4` |
| `nvim-neo-tree` | nvim-neo-tree/neo-tree.nvim | `0375b1b63cf86310840abe85cd55aa2a4317bba3` | `d010c012a88a38c23cb9762a723525d76c9692cacbe6cf471faf1a15f451fcdb` |
| `nvim-telescope` | nvim-telescope/telescope.nvim | `1e1bab730218eaf97fce743be3f56e51075928ac` | `3740b5d6499412bc053477745d467024904b773bae6ec14e21fcc18b46f5767d` |
| `nvim-gitsigns` | lewis6991/gitsigns.nvim | `af9d944f1975414b5642cc189fb80af65f04d547` | `d534a2466e5b7bd7cb8c10a7880172fd04c3ad5fba5baa2b048f8a32e79332c1` |
| `nvim-indent-blankline` | lukas-reineke/indent-blankline.nvim | `241f445e6b6e71880a5c535d450e36d9e85c9f61` | `523e3e23f15292987784959ea8788eb918d61fe6db99e8208419ae9b2ee82e2f` |
| `nvim-lspconfig` | neovim/nvim-lspconfig | `4a70d93bc331b7f6625072a3a688b3c2fffe0189` | `7c45d49295a5e64fc6be43b36f6fdfd5888b22fbdcdff5172565965435050d92` |
| `nvim-treesitter-queries` | nvim-treesitter/nvim-treesitter | `194492ac65136f5ad94e1815624cc8c2c59851c1` | `2392114fdd2733948a8b934b43099455be6dba42b318f6bdfba53e3d37a1cb2c` |
| `nvim-plenary` | nvim-lua/plenary.nvim | `74b06c6c75e4eeb3108ec01852001636d85a932b` | `d9e7562417b49f4c9c0bf6f7edeb1d798665d967dbfaad428b893c28f36478ba` |
| `nvim-nui` | MunifTanjim/nui.nvim | `10fc361835c856ba4233ef5ea135b919bf3dce97` | `06c5fef8af450928e62f93f8fecb015b14084e0c6d9b83b52352b09a9611f018` |
| `nvim-web-devicons` | nvim-tree/nvim-web-devicons | `a4ae0b8c865d28e45eb364168ec0548cc54ab82b` | `d10112407edbaeb43ccbe07f17eb1a92d245a1f7cb619d0fffe9c2bca282d042` |
| `ts-go` | stefanvanburen/tree-sitter-go | `228db229cbf039a2adddb7c74fae11a45c11cbc4` | `6b3869727ebcd414f90b582d364ae79b30a9e1a5bf72a3aaa6169720beab4718` |
| `ts-printf` | tree-sitter-grammars/tree-sitter-printf | `ec4e5674573d5554fccb87a887c97d4aec489da7` | `6ce2466de5eb157e05c198c00f1814bb37cd75f9a74df8bb29dd7cbe1d0b6563` |
| `ts-hcl` | tree-sitter-grammars/tree-sitter-hcl | `64ad62785d442eb4d45df3a1764962dafd5bc98b` | `b71a0efe45b2aef5e91410d8d4ce15d107be47bc1f729752efae53c60d2d1158` |

  The version column is the first 7 characters of the commit. The sha256 values were computed from the live archives on 2026-12-16; Step 1 re-verifies them.
- `PLUGINS`: ordered `[("plenary", "nvim-plenary"), ("nui", "nvim-nui"), ("web-devicons", "nvim-web-devicons"), ("lualine", ...), ("bufferline", ...), ("neo-tree", ...), ("telescope", ...), ("gitsigns", ...), ("indent-blankline", ...), ("lspconfig", ...)]` (pack directory name, lock name).
- `PARSERS`: `{"go": ("ts-go", ""), "printf": ("ts-printf", ""), "hcl": ("ts-hcl", ""), "terraform": ("ts-hcl", "dialects/terraform")}`. `source_names()` is the 14 lock names above, in a stable order.
- `palette_lua()`: a Lua module returning every `tokens.json` palette token by name, `hairline` (the colour inside `nv.bufferline.buffer.separator`), `diff_add`, `diff_change`, `diff_text`, `diff_delete` (`nv-review.diff.added.background`, `.changed.background`, `.changed-text.background`, `.missing.background`), and `ansi = {[0] = ..., ...}` with the 16 ANSI colours.
- `go_queries()`: `;; extends` then two blocks at `(#set! priority 130)`: `(selector_expression operand: (identifier) @module)` with `#any-of?` over `sets.mods`, and `(selector_expression field: (field_identifier) @type)` with `#any-of?` over `sets.types`, both read from `spec/nvim/chart-data.json`.
- `build(target, sources, compiler="gcc")`, `sources` maps lock names to downloaded files. It writes into `target`: a copy of `nvim/site/`; the generated `lua/ichor/palette.lua` and `after/queries/go/highlights.scm`; `pack/ichor/opt/<dir>/` per `PLUGINS` (the tarball's single top directory stripped); `queries/<lang>/` for the four languages from the queries tarball's `runtime/queries/<lang>/`; `parser/<lang>.so` per `PARSERS`, compiled as `<compiler> -shared -fPIC -O2 -g0 -I <src> <src>/parser.c [<src>/scanner.c] -o parser/<lang>.so`.
- `tests/render/site.py: built_site() -> Path` builds once per process into `ichor_cache/render-site/<key>` from the real pinned downloads and returns the directory to use as `XDG_DATA_DIRS/nvim/site` (i.e. returns the `share` directory containing `nvim/site`).

- [ ] **Step 1: Write the failing unit tests** in `tests/unit/test_nvimsite.py` (synthetic tarballs, and a fake `gcc` script that logs its arguments and writes the `-o` file):
  - `test_lock_rows_are_complete`: every name in `source_names()` has a row with a 64-hex sha and a `github.com` archive url
  - `test_palette_values_come_from_the_spec`: all 24 token values equal `spec/tokens.json`; `hairline == "#1d191e"`; the four diff washes equal `#1a2019 #17181f #272a38 #110d10`; `ansi` has 16 entries and `ansi[0] == "#121014"`, `ansi[15] == "#f2ebe9"`
  - `test_static_sources_hold_no_hex_literal`: no file under `nvim/site` matches `#[0-9a-fA-F]{6}` (the one allowed exception is none)
  - `test_go_queries_are_the_charts_sets`: the output contains `"Client"` inside a `field_identifier` block and `"http"` inside an `operand` block, and `(#set! priority 130)` twice
  - `test_build_lays_out_the_tree`: plugin directories under `pack/ichor/opt/`, queries for four languages, one `.so` per language
  - `test_terraform_compiles_from_the_dialect_directory`: the logged gcc line for `terraform` has `-I .../dialects/terraform/src`
  - `test_build_is_deterministic`: two builds into two directories have equal file trees and bytes
- [ ] **Step 2: Write the failing render test** in `tests/render/test_site.py`: `test_real_parsers_and_queries_load`: with `built_site()`, a scene runs `lua for _,l in ipairs{'go','printf','hcl','terraform'} do assert(vim.treesitter.language.add(l)) end`, and `vim.treesitter.query.get('go','highlights')` and `...('go','injections')` are non-nil; the output cell text of a marker line proves it ran.
- [ ] **Step 3: Run** `python3 -m unittest tests.unit.test_nvimsite tests.render.test_site -v`. Expected: FAIL.
- [ ] **Step 4: Add the lock rows, implement `generate/nvimsite.py`, `tests/render/site.py`.** Create `nvim/site/` with only a placeholder `lua/ichor/init.lua` returning `{}` so `build` has something to copy; later tasks fill it.
- [ ] **Step 5: Re-verify the pins:** download each archive once and compare `sha256sum` with the table (the unit test for fetch_pinned already covers the mechanism); run `tests/run` and `tests/run --render`. Expected: OK.
- [ ] **Step 6: Commit** "Neovim site tree: pinned plugins, compiled parsers, generated palette and Go queries".

### Task 5: Colour scheme, options and diagnostics

**Files:**
- Create: `nvim/site/colors/ichor.lua`, `nvim/site/plugin/ichor.lua`, `nvim/site/lua/ichor/{init,options,diagnostics,foldtext}.lua`, `tests/render/scenes.py`, `tests/render/checks_syntax.py`, `tests/render/test_scheme.py`

**Interfaces:**
- `colors/ichor.lua`: starts from research Appendix A (lines 323-582 of `06-neovim.md`, tested on 0.13.0) with these changes: it reads `require('ichor.palette')` and has no hex literal; everything else (the `terminal_color_0..15` loop, the explicit `PmenuSel`, `LspReferenceTarget = {}`, the `@lsp.type.variable` and `@lsp.type.string` clears, `@lsp.typemod.type.defaultLibrary` link, the Telescope, NeoTree, BufferLine and GitSigns groups) stays. It never calls `syntax reset` or `syntax off`.
- `lua/ichor/options.lua`: `apply(options: table<string, any>)` writes each option only when `not vim.api.nvim_get_option_info2(name, {}).was_set`; `defaults` lists the options below.
- Options (research Appendix B and section 3): `termguicolors`, `number`, `numberwidth=4`, `signcolumn='yes:1'`, `cursorline`, `laststatus=3`, `showmode=false`, **`cmdheight=0`** (D14), `winborder='rounded'`, `wrap=false`, `tabstop=4`, `shiftwidth=4`, `guicursor='n-v-c-sm:block,i-ci-ve:ver25,r-cr-o:hor20,t:block-TermCursor'`, `fillchars` adds `diff='╱'` and `fold=' '`, `diffopt` swaps `inline:char` for `inline:simple` and adds `foldcolumn:0`, `foldtext='v:lua.ichor_foldtext()'`.
- `lua/ichor/foldtext.lua`: global `ichor_foldtext()` returning `string.format('+---%3d lines: %s', foldend - foldstart + 1, getline(foldstart))` (matches `nv-review.diff.fold.text.*`).
- `lua/ichor/diagnostics.lua`: `vim.diagnostic.config` with `virtual_text = {spacing = 1, prefix = "●"}`, signs `✕` (error) and `▲` (warning), underline on. Spacing is 1 because the extmark starts one cell after the last character (research 5).
- `lua/ichor/init.lua`: `setup()` calls options, diagnostics, a `FileType` autocmd running `pcall(vim.treesitter.start, buf)`, the cursorline autocmds (focused window only, off in diff windows, research Appendix B), then `plugins.setup()` from Task 6 when it exists (`pcall(require, ...)`). `plugin/ichor.lua` is `require('ichor').setup()` and, when `vim.g.colors_name == nil`, `vim.cmd.colorscheme('ichor')`.
- `scenes.py`: `hero_project(root: Path) -> Path` writes the chart's project from `chart-data.json` (`tree` as directories and files; `health.go` is `go`; other files are one line), runs `git init`, commits with HEAD differing from the working tree so that gitsigns shows added on lines 18 and 38, changed on 28 and 29, a deletion tick at 36, and marks `main.tf` and `pool.go` modified and `TODO.md` untracked (`tree[].g`). `syntax_scene(project) -> dict` returns a scene opening `internal/proxy/health.go` with `topline=4`, 39 rows by 120 columns.
- `checks_syntax.py`: `class SyntaxChecks` (a mixin; the host class and the VM class provide `self.grid(scene) -> Grid`).

- [ ] **Step 1: Write the failing checks** in `checks_syntax.py`, run on the host by `test_scheme.py`:
  - `test_every_hero_character_has_the_charts_colour`: for each line `n` in 4..41 and each `[char, hex]` in `hero_cells`, the grid cell at row `n - 4`, column `6 + index` has that `char` and `fg == hex`. Expected mismatches: 0 of 807.
  - `test_every_syntax_row_group_has_the_charts_colour`: for each `syntax_rows` entry, every group name resolves through `nvim_get_hl(0, {name = g, link = false}).fg` to `hex` (rows `DiagnosticError` and `Cursor` check `DiagnosticError` and `Cursor.bg` only)
  - `test_comments_are_italic`
  - `test_gutter_geometry`: the first code character of a line sits at column `nv.editor.sign.width + nv.editor.number.width + nv.editor.gap.width` = 6; line numbers have `fg == mute`; the current line's number is `bold` and `bone` on `crypt`
  - `test_cursorline_covers_sign_number_and_text`: every cell of the cursor row has `bg == crypt`, and no other row does
  - `test_visual_selection_is_clot_and_keeps_syntax_colours`
  - `test_end_of_buffer_tildes_are_seam`
  - `test_diagnostics_draw_like_the_chart`: with `vim.diagnostic.set` for line 33 (warning, `bodyclose: response body must be closed`, columns of `c.Client.Do(req)`) and line 38 (error, `undefined: sleepCtx`): sign cells `▲` copper and `✕` alarm in column 0; the code cells under the diagnostic have `undercurl` and `sp` copper / alarm with unchanged `fg`; the text after the code on those rows is two spaces, `●`, a space, the message, in copper / alarm
  - `test_fold_text_matches_the_chart`: `ichor_foldtext()` over a 17-line fold starting at `package proxy` returns `+--- 17 lines: package proxy`, and 6 lines gives `+---  6 lines: ...`
  - `test_cmdheight_is_zero`: option value 0
  - `test_a_users_own_settings_win` (in `test_scheme.py`): a scene whose `config` `init.lua` sets `vim.o.tabstop = 8` and `vim.cmd.colorscheme('habamax')` ends with `tabstop == 8` and `colors_name == 'habamax'`, while `numberwidth` is still 4
  - `test_a_plain_file_in_a_small_terminal_is_quiet` (Review Focus 2): 80x24, a one-line text file outside any repository, `:messages` is empty and no error text is on screen
- [ ] **Step 2: Run** `python3 -m unittest tests.render.test_scheme -v`. Expected: FAIL.
- [ ] **Step 3: Implement the Lua** from the research appendices with the changes above; `ichor.plugins` does not exist yet and is guarded.
- [ ] **Step 4: Run** `tests/run --render`. Expected: OK (807 of 807).
- [ ] **Step 5: Commit** "Ichor colour scheme and options: the hero's 807 characters match the chart".

### Task 6: The hero's chrome: statusline, bufferline, tree, signs, guides

**Files:**
- Create: `nvim/site/lua/ichor/{plugins,statusline,lsp}.lua`, `nvim/site/lua/lualine/themes/ichor.lua`, `tests/render/checks_chrome.py`, `tests/render/test_chrome.py`
- Modify: `nvim/site/lua/ichor/init.lua`, `tests/render/scenes.py`

**Interfaces:**
- `lua/ichor/plugins.lua`: `setup()` runs `packadd` for each `PLUGINS` directory in order and configures each one under its own `pcall`; a failure becomes one `vim.notify` naming the plugin (Review Focus 3). Setups start from research Appendix B:
  - lualine: `theme = 'ichor'`, `globalstatus = true`, `component_separators = ''`, `section_separators = {left = '\u{e0b4}', right = '\u{e0b6}'}`; `lualine_a` mode with `separator = {left = '\u{e0b6}', right = '\u{e0b4}'}`; `lualine_b` branch with icon `\u{f418}`; `lualine_c` filename `path = 1` with `padding = {left = 1, right = 0}` and symbols `''`, then the modified dot as its own component (`●`, `color = {fg = palette.bone}`, `padding = 0`); `lualine_x` diagnostics (`sources = {'nvim_diagnostic'}`, `sections = {'error','warn'}`, symbols `✕ ` and `▲ `), filetype without icons, encoding; `lualine_y` progress; `lualine_z` position as `line:charcol` with both separators. Colours come from `require('ichor.palette')`, never literals.
  - `lua/lualine/themes/ichor.lua`: from Appendix C, `bone`, `fog`, ... all from `ichor.palette`; modes `normal`, `insert`, `visual`, `replace`, `command`, `inactive` as `nv-syntax.mode.*`.
  - bufferline: `indicator = {style = 'underline'}`, `separator_style = 'thin'`, `buffer_close_icon = '×'`, `modified_icon = '●'`, `color_icons = false`, offset `{filetype = 'neo-tree', text = 'Explorer', text_align = 'center', separator = true}`.
  - neo-tree: `window.width = 32`, `filesystem.follow_current_file.enabled = true`, git symbols `M` and `U` only, `align = 'right'`.
  - gitsigns defaults; indent-blankline `indent = {char = '▏'}`, `scope = {show_start = false, show_end = false}`.
- `lua/ichor/lsp.lua`: for each of `gopls`, `golangci_lint_ls`, `vim.lsp.enable` only if `vim.fn.executable(<cmd>) == 1` (R5).
- `scenes.py`: `hero_scene(project) -> dict`, 40 rows by 150 columns: opens `health.go`, `topline=4`, cursor on line 23 column 28, `:Neotree show`, loads `pool.go`, `main.tf`, `README.md` into buffers, injects the two diagnostics (Task 5), waits for gitsigns.
- `checks_chrome.py`: `class ChromeChecks` mixin using `self.grid(scene)`.

- [ ] **Step 1: Write the failing checks:**
  - `test_the_screen_has_no_command_line_row` (D14): 40 rows; row 0 is the bufferline (`bg == crypt`), row 39 is the statusline (bone-on-smoke mode block), and no row below the statusline exists
  - `test_statusline_runs_match_the_chart`: reading `runs(39)` in order: cap `U+E0B6` in `smoke` on `crypt`, ` NORMAL ` bold in `nv.statusline.mode.normal.foreground` on `.background`, cap `U+E0B4` `smoke` on `ash`, the branch section `fog` on `ash`, cap `ash` on `crypt`, the path `internal/proxy/health.go` in `fog` on `crypt`, `●` `bone`, then on `crypt` `✕ 1` in `alarm`, `▲ 1` in `copper`, two spaces, `go`, two spaces, `utf-8` in `fog`, then the `y` section `56%` `fog` on `ash` between caps, and the `z` section `23:28` (`nv.cursor.hero.statusline.position`) bold bone on smoke between caps. Six caps in total.
  - `test_mode_blocks_follow_nv_syntax`: feeding `i`, `v`, `V`, `R` and `:` and reading the mode block cells gives `bg`/`fg` equal to `nv-syntax.mode.{insert,visual,visual-line,replace,command}.{background,foreground}` and the labels `INSERT VISUAL V-LINE REPLACE COMMAND`
  - `test_inactive_statusline_colours`: the lualine theme table's `inactive` sections are `mute` on `crypt`
  - `test_bufferline_row`: `bg == crypt` across the row; the `Explorer` label sits centred over the first 32 columns in `fog`; `health.go` is `ivory` with `underline` and `sp == bone`; the other buffer names are `mute`; `●` is shown for the modified buffer; the separator glyphs are `#1d191e`-coloured (`hairline`)
  - `test_tree_rows`: 32 columns wide, then one separator column in `seam`; the root `edge-proxies` is `bone` bold; the current file row `health.go` is `ivory` bold on `smoke`; directories `fog`; files `bone`; `M` in `dusk` and `U` in `lichen` right-aligned; indent markers `seam`
  - `test_signs_follow_the_chart`: column 0 of lines 18 and 38's neighbours: `┃` lichen on 18, `┃` dusk on 28 and 29, `▁` `ox` on 36, and a diagnostic sign (`✕` alarm) on line 38 instead of the git sign
  - `test_indent_guides`: `▏` cells in `seam` at the tab stops of nested lines and in `mute` for the current scope
  - `test_lsp_servers_enable_only_when_present`: with `PATH` lacking gopls, `vim.lsp.is_enabled('gopls')` is false and `:messages` is empty
  - `test_a_broken_plugin_does_not_stop_the_rest` (in `test_chrome.py`): build a copy of the site tree without `pack/ichor/opt/telescope`, start Neovim, expect exit code 0, a message naming `telescope`, and lualine's statusline still drawn
- [ ] **Step 2: Run** `python3 -m unittest tests.render.test_chrome -v`. Expected: FAIL.
- [ ] **Step 3: Implement** the Lua files and the scene.
- [ ] **Step 4: Run** `tests/run --render`. Expected: OK.
- [ ] **Step 5: Commit** "Hero chrome: lualine caps, bufferline, neo-tree, git signs, indent guides".

### Task 7: The review figures: hover, diff and Telescope

**Files:**
- Create: `nvim/site/lua/ichor/telescope.lua`, `tests/render/checks_review.py`, `tests/render/test_review.py`
- Modify: `nvim/site/lua/ichor/plugins.lua`, `tests/render/scenes.py`, `docs/superpowers/specs/2026-12-15-ichor-rice-design.md` (Known differences)

**Interfaces:**
- `lua/ichor/telescope.lua`: `entry_maker(line)` builds, memoised per `vim.uv.cwd()`, `make_entry.gen_from_vimgrep({cwd = cwd})` and replaces `display` so the row is `path` (`IchorGrepPath` fog), `:lnum:col:` (`IchorGrepPos` mute) and the text (default bone), as Appendix B. `plugins.lua` configures `telescope.setup({defaults = {prompt_prefix = '❯ ', layout_config = {horizontal = {preview_width = 0.55, height = 0.8}}}, pickers = {live_grep = {disable_devicons = true, entry_maker = <the function above>}}})`.
- `scenes.py`: `hover_scene(project)` opens the hero and calls `vim.lsp.util.open_floating_preview` with the chart's hover text (`terminal.html` 2286: the `func WithTimeout(parent Context, timeout time.Duration) (Context, CancelFunc)` signature, a rule line `---`, three sentences, the `context.WithTimeout on pkg.go.dev` link) as markdown; `diff_scene(root)` writes `pool.go` twice from `diff_rows` (the left and right texts, the two fold blocks padded with 16 and 5 filler lines whose first lines are `package proxy` and `// Len reports how many upstreams the pool holds.`) and opens `nvim -d` 150x34 with a `:terminal` split of 12 rows below; `grep_scene(project)` opens the hero, runs `:Telescope live_grep default_text=Timeout`, 149x34.
- `checks_review.py`: `class ReviewChecks` mixin.

- [ ] **Step 1: Write the failing checks:**
  - hover: `test_hover_float_colours`: the float cells have `bg == ash`, border glyph cells `fg == seam` and `bg == ash`, text `bone`; the signature line is highlighted by the Go parser (`func` plum, `WithTimeout` dusk, `Context` ivory); the link label is `fog` with `underline` and `sp == mute`; the float starts one row below the cursor line (chart `top:(23-4+1)*20`)
  - diff: `test_diff_washes`: right-pane cells on added lines have `bg == #1a2019`, changed lines `#17181f`, changed words `#272a38`; the left filler rows are `╱` with `fg == seam` and `bg == #110d10`; the folded rows show `+--- 17 lines: package proxy` and `+---  6 lines: // Len reports how many upstreams the pool holds.` in `mute` on `crypt`; row 23's changed words are exactly `var out []Upstream` on the left and `out := make([]Upstream, 0, len(p.upstreams))` on the right, and row 18's only changed words are `.` and `,` (`inline:simple`); the signs are `┃` lichen on the added right lines and `┃` dusk on changed; the terminal split has no number or sign column and its `terminal_color_*` ANSI colours equal `tokens.json` ansi
  - Telescope: `test_telescope_structure_and_colours`: titles ` Results `, ` Live Grep `, ` Grep Preview ` in `fog` on `ash`; border glyph cells `seam` on `ash`; the prompt marker `❯` is `art` (`#d42a35`) and the typed text `ivory`; the counter is `mute`; the selected row has `bg == smoke`, caret `> ` in `fog`, text `ivory`; matched letters `ivory` bold; unselected rows have path `fog`, `:l:c:` `mute`, text `bone`; the preview is syntax-coloured and its matches `ivory` on `seam`; box geometry is 119 columns wide with the preview at 55% (`nv-review.find.telescope.layout.width`, `.preview.width.percent`) at 149 columns. The number of result rows is recorded, not asserted: the chart lists 7 and the real project may list 8 because the comment on `health.go` line 11 also contains `Timeout`.
  - `test_the_quiet_reviews` (Review Focus 2): `nvim -d` of two identical files, `nvim .` in a directory, and a Go file without gopls each start with empty `:messages`
- [ ] **Step 2: Run** `python3 -m unittest tests.render.test_review -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `telescope.lua`, the `plugins.lua` additions and the scenes. Anything a check proves impossible is not weakened: add it to the spec's Known differences with the chart line as evidence, as the research did for R9: float shadow and 1ch padding (`terminal.html:2001`), 6 px corners (`2001`), the hover rule as a seam line (`2003`), underline thickness and offset (`1963`, `1996`), insert-bar thickness (`1995`), diff and cursorline washes beyond the text area (`2394`), neo-tree `├` markers and level-1 rows (`1970`, `2195`), SVG icon shapes (`2169-2178`), git-sign bar geometry (`1987`), per-column colours on Telescope's selected row and whole-row preview fill (`2438-2443`).
- [ ] **Step 4: Run** `tests/run --render`. Expected: OK.
- [ ] **Step 5: Commit** "Review figures: hover, side-by-side diff and Telescope live grep".

### Task 8: Install Neovim

**Files:**
- Create: `steps/system/66-neovim.sh`, `tests/unit/test_neovim_step.py`, `tests/vm/test_neovim.py`
- Modify: `tests/vm/bench.py` (seed `python3-msgpack`)

**Interfaces:**
- `steps/system/66-neovim.sh` (`step_main`), in this order: `ensure_rpms neovim git ripgrep gcc tar jq`; refuse when `nvim --version` reports below 0.11 with `error "Neovim <v> is older than 0.11, which the chart needs"` and write nothing; `fetch_pinned` every name from `python3 -m generate.nvimsite --sources`; a cache key `sha256(source shas, nvim/ tree, generate/nvimsite.py, spec/nvim/chart-data.json, rpm -q neovim gcc EVRs)`; build into `$(ichor_cache)/nvim-site/<key>` once (a `.complete` marker, as `build_package` does); `sync_dir_as_root` it to `${ICHOR_NVIM_SITE:-/usr/local/share/nvim/site}` with label `Ichor Neovim site`. A second run reports only `ok` and starts no compiler.
- `tests/vm/bench.py`: `seed_user_state` also runs `rpm -q python3-msgpack >/dev/null || sudo dnf install -y -q python3-msgpack` (the guest runs `tests.render.scene`).

- [ ] **Step 1: Write the failing unit tests** in `tests/unit/test_neovim_step.py` (fake `rpm`, `dnf`, `sudo`, `nvim`, `gcc`, `curl` on `PATH`; `ICHOR_CACHE`, `ICHOR_NVIM_SITE` in temp directories; the pattern of `tests/unit/test_session_look.py`):
  - `test_first_run_builds_and_installs`: `changed` lines, a `parser/go.so` in the target, the compiler called four times
  - `test_second_run_changes_nothing_and_compiles_nothing`
  - `test_an_old_neovim_is_refused_and_nothing_is_written`: fake `nvim --version` prints `NVIM v0.10.4`; exit non-zero, message contains `0.11`, the target is empty
  - `test_a_changed_static_file_rebuilds`: editing a file under `nvim/site` changes the key; the compiler runs again
  - `test_a_pin_with_the_wrong_sha_stops_the_step` (a corrupt cached download)
- [ ] **Step 2: Write the failing VM checks** in `tests/vm/test_neovim.py` (`first_install()`; the checks run `cd ~/dotfiles && python3 -m tests.render.scene` in the guest and parse the JSON grid; mixin classes from Tasks 5 to 7 provide the assertions with `self.grid(scene)` implemented over `vm.ssh`):
  - `test_neovim_is_fedoras_and_new_enough`: `rpm -q neovim` is installed and `nvim --version` >= 0.11
  - `SyntaxChecks`, `ChromeChecks`, `ReviewChecks` against Fedora's Neovim, with the site at `/usr/local/share/nvim/site` and no `XDG_DATA_DIRS` override
  - `test_the_users_init_lua_is_untouched_and_wins`: seed `~/.config/nvim/init.lua` setting `tabstop = 8` and `colorscheme habamax`, run the second `./install`, the file is byte-identical, a scene still shows both; remove the seed afterwards
  - `test_tui_paints_truecolour_in_a_pty`: start `nvim` on the hero file under a pty (`python3 -c 'import pty; ...'`, `TERM=xterm-256color`, `COLORTERM=truecolor`, 150x40), wait for output, expect `ESC[38;2;217;207;207m` (bone) in the stream, then send `:q` and expect exit code 0
  - `test_second_install_changes_nothing_here`: the `66-neovim` section of a second `run_install()` has only `ok` lines and `dnf history` has no new transaction
- [ ] **Step 3: Run** `python3 -m unittest tests.unit.test_neovim_step -v`. Expected: FAIL.
- [ ] **Step 4: Implement the step.** Run `tests/run`; Expected: OK.
- [ ] **Step 5: Run `tests/run --vm`.** Expected: the new checks PASS. A difference between Fedora's Neovim and the host's pinned 0.13.0 is a finding, not a retry: record it under Task 7's Known differences or fix the Lua.
- [ ] **Step 6: Commit** "Install Neovim: system site tree with pinned plugins and compiled parsers".

### Task 9: Claude Code pinned and the chart's expectations

**Files:**
- Modify: `lock/downloads.tsv`. Create: `lib/claudecode.sh` (`claude_code_ichor_dir` only; Task 10 adds the installer), `generate/claudechart.py`, `spec/claude/chart-data.json`, `tests/render/ansicells.py`, `tests/unit/test_claude_pin.py`, `tests/unit/test_claudechart.py`

**Interfaces:**
- `claude_code_ichor_dir` prints the extracted directory, fetching `https://github.com/GonzMenSeb/claude-code-ichor/archive/f489d630b1974d0b50eec96b68dcf48b55c0076b.tar.gz` (sha256 `b3e402eb27f9cccfb942608d461007b6d7907a53c34ae8209d970ec776d9f42d`) through `fetch_pinned` the first time and extracting it under `$(ichor_cache)`; later calls only print it. Host unit tests point `ICHOR_CACHE` at `~/.cache/ichor-vm`, the cache the VM suite already pushes, so the archive is downloaded once.
- `ansicells.parse(text: str) -> list[list[Cell]]` with `Cell(ch, fg, bold)`: handles SGR `0`, `1`, `22`, `38;2;r;g;b`, `39`, one line per list.
- `claudechart.theme_tokens()`: the 27 `(name, hex)` pairs of the chart's `GROUPS` (`terminal.html:2817-2821`), resolving `K.x` from the `K` block that precedes it. `spinner_verbs()`: the chart's `VERBS` (15). `hero_tip()`: the text after `Ichor tip:` in the hero (`2762`). `strips()`: for each `<!--sl:NAME-->` strip (14 names: `mid narrow tiny fresh ctx-warm ctx-near limit-close cache-cooling cache-cold worktree beat-0 beat-1 beat-2 beat-3`) the rows as `[char, "#hex" | null, bold]` cells; `<i class="cc-g cc-g-X">` glyphs become the real characters: `dir` U+F07B, `branch` U+E0A0, `tree` U+F1BB, `up` U+21E1, `dn` U+21E3, `on` U+2501, `off` U+2500, `dot` U+25CF, `ring` U+25CB (the chart draws vector stand-ins, `terminal.html:2473-2491`; the characters are the script's, `statusline.sh`); `font-weight:600` is bold.
- `spec/claude/chart-data.json` from `python3 -m generate.claudechart --write`.

- [ ] **Step 1: Add the lock row** exactly as D13 gives it.
- [ ] **Step 2: Write the failing tests:**
  - `tests/unit/test_claude_pin.py` (each test reads the files from `claude_code_ichor_dir`):
    - `test_pin_is_the_charted_commit`: the lock row's URL names commit `f489d630b1974d0b50eec96b68dcf48b55c0076b`, and the extracted directory holds the five files
    - `test_theme_has_the_charts_tokens`: for every `theme_tokens()` pair, `themes/ichor.json` `overrides[name] == hex`, `base == "dark"`, `name == "Ichor"`; every override value is `#rrggbb`
    - `test_spinner_verbs_are_the_charts`: `settings.ichor.json` `spinnerVerbs.verbs == spinner_verbs()` and `mode == "replace"`
    - `test_tips_and_status_line_settings`: `spinnerTipsOverride.label == "Ichor tip"`, five tips, the first tip's `text == hero_tip()`; `theme == "custom:ichor"`; `statusLine.refreshInterval == 1`, `padding == 0`, `type == "command"`
    - `test_every_chart_strip_is_what_the_script_prints`: copy the extracted directory to a temp directory, run `ICHOR_FIX=<temp> bash test/run.sh`, parse each `test/out/<name>.ansi` with `ansicells.parse`, and require equality with `strips()[name]` for all 14 names, comparing `ch` always, `fg` and `bold` only on non-space cells
    - `test_the_width_check_passes`: the run prints `width check:` and `all fit`
  - `tests/unit/test_claudechart.py`: `test_fixture_matches_generator`, `test_27_tokens`, `test_14_strips_each_with_two_rows_except_fresh_and_tiny_rules` (assert the real counts the generator yields and that `fresh` is shorter), `test_ansi_parser_handles_truecolor_and_bold`
- [ ] **Step 3: Run** `python3 -m unittest tests.unit.test_claude_pin tests.unit.test_claudechart -v`. Expected: FAIL.
- [ ] **Step 4: Implement** `claudechart.py` and `ansicells.py`, and `claude_code_ichor_dir`, and write the fixture.
- [ ] **Step 5: Run** `tests/run`. Expected: OK, with the 14 strips equal to the script's output (research did this comparison by script; this makes it a gate).
- [ ] **Step 6: Commit** "Pin claude-code-ichor at f489d630 and gate it on the chart's strips".

### Task 10: The Claude Code installer, for every config folder

**Files:**
- Create: `lib/claudecode.sh`, `steps/system/67-claude-code.sh`, `tests/unit/test_claudecode.py`

**Interfaces:**
- `claude_config_dirs`: prints one folder per line in the order of R11, de-duplicated.
- `install_claude_dir DIR`: `DIR/themes/ichor.json` (mode 644) and `DIR/ichor/statusline.sh` (mode 755) are placed by content comparison (`changed` or `ok`, never touched when equal). Then, only when the stamp `${XDG_STATE_HOME:-$HOME/.local/state}/ichor/claude/<sha256 of DIR>.applied` differs from the hash of the wanted keys (pinned `settings.ichor.json` with `statusLine.command = DIR/ichor/statusline.sh`): back up `settings.json` as `settings.json.ichor-backup-<YYYYmmdd-HHMMSS>` (only when it exists), merge with `jq -s '.[0] * .[1]'`, write through a symlink, update the stamp. Invalid JSON, a read-only file or a missing `jq` print `error "..."` naming the file, change nothing for that folder and make the step exit non-zero after the other folders are done.
- `steps/system/67-claude-code.sh`: `ensure_rpms jq git` then `install_claude_dir` for each folder.

- [ ] **Step 1: Write the failing tests** in `tests/unit/test_claudecode.py` (real bash, jq, git on the host; `HOME`, `XDG_STATE_HOME` and `CLAUDE_CONFIG_DIR` in temp directories; `ICHOR_TALLY` read for `changed`/`ok`):
  - `test_first_install_into_an_empty_home`: `~/.claude/{themes/ichor.json,ichor/statusline.sh,settings.json}`; the four keys; `statusLine.command == "$HOME/.claude/ichor/statusline.sh"`; the script is executable; no backup
  - `test_second_install_changes_nothing`: `changed=0`, the files' bytes and mtimes unchanged, no backup file
  - `test_other_keys_survive_and_the_old_file_is_backed_up_once`: seed `{"permissions": {"allow": ["Bash(ls)"]}, "env": {"A": "1"}, "statusLine": {"type": "command", "command": "old"}}`; after install those keys are intact, the old `statusLine` is replaced, exactly one backup exists and it holds `"command": "old"`
  - `test_a_later_theme_choice_is_not_fought`: after install set `theme` to `dark`; a second run leaves `dark`
  - `test_new_pinned_content_reapplies`: change the pinned `settings.ichor.json` (temp copy via `ICHOR_CLAUDE_CODE_DIR`) and the keys are merged again
  - `test_symlinked_settings_keep_their_link`: `settings.json` is a symlink into a temp repo; after install the link still points there and the target holds the merge
  - `test_invalid_json_is_refused`: the file is unchanged, the message names it, other folders were themed, the exit code is non-zero
  - `test_read_only_settings_are_refused`
  - `test_discovery_follows_the_rule`: with `CLAUDE_CONFIG_DIR=$TMP/custom`, `~/.claude-account2/settings.json`, `~/.claude-account3/.claude.json`, an empty `~/.claude-empty`, a file `~/.claude.json`: the folders are `custom`, `~/.claude`, `~/.claude-account2`, `~/.claude-account3`, in that order, and the empty directory and the file are skipped
  - `test_a_folder_added_later_is_themed`: install, create `~/.claude-account4/settings.json`, install again, only that folder `changed`
  - `test_missing_jq_is_reported`: a `PATH` without `jq` fails with a message naming it
- [ ] **Step 2: Run** `python3 -m unittest tests.unit.test_claudecode -v`. Expected: FAIL.
- [ ] **Step 3: Implement** the library and the step.
- [ ] **Step 4: Run** `tests/run`. Expected: OK.
- [ ] **Step 5: Commit** "Install Claude Code theme and status line into every config folder, idempotently".

### Task 11: Claude Code on the VM, the checklist and the Known differences

**Files:**
- Create: `tests/vm/test_claude_code.py`, `tests/real-machine/neovim-claude-code.md`
- Modify: `docs/superpowers/specs/2026-12-15-ichor-rice-design.md` (Known differences)

**Interfaces:**
- The VM check copies the guest's extracted `claude-code-ichor` directory to a guest temp directory, runs `bash test/run.sh` with Fedora's bash 5.3 and jq 1.8 (research ran only bash 5.1 and jq 1.6), reads the `.ansi` files back with `vm.ssh("cat ...")`, and compares them with `strips()` through `ansicells.parse`.
- The budget lives in `tests/vm/test_claude_code.py` as `STATUSLINE_BUDGET_MS`, set from the first measurement (median of 20 runs of `mid.json` with `ICHOR_SL_NOCACHE=1`, times 2, rounded up to a multiple of 5). The chart's "15 to 20 ms" (`terminal.html:2671`) is quoted next to it in the failure message.

- [ ] **Step 1: Write the failing checks** in `tests/vm/test_claude_code.py`:
  - `test_the_folder_is_themed_by_the_first_install`: `~/.claude/themes/ichor.json`, `~/.claude/ichor/statusline.sh` (executable) and `settings.json` with `theme == "custom:ichor"` exist for the test user
  - `test_every_chart_strip_is_what_fedoras_tools_print`: 14 of 14 equal
  - `test_the_width_check_passes_on_fedora`
  - `test_status_line_time_is_inside_the_baseline`: median of 20 runs under `STATUSLINE_BUDGET_MS`
  - `test_the_theme_follows_the_chart`: the guest's `themes/ichor.json` equals the host's `theme_tokens()` for all 27 tokens
  - `test_a_second_config_folder_is_themed`: create `~/.claude-account2/settings.json` with one unrelated key, run `run_install()`, the folder is themed and the key kept; remove the folder after
  - `test_second_install_changes_nothing_here`: the `67-claude-code` section of a second `run_install()` has only `ok` lines
- [ ] **Step 2: Run** `tests/run --vm`. Expected: FAIL (no budget, folder checks not yet written).
- [ ] **Step 3: Set the budget** from a measurement, write the checklist `tests/real-machine/neovim-claude-code.md` (the six Claude Code items of research 4 plus: Ghostty draws the Neovim insert bar 2 px, undercurl 1 px 3 px below, italic comments, the six caps as round ends), and add to the spec's Known differences: Claude Code's shimmer timing and welcome-box layout are native (`terminal.html:2670`), `selectionBg` applies only in fullscreen rendering, `clawd_body`/`clawd_background` are undocumented tokens that a future Claude Code may ignore, `prefers-reduced-motion` cannot reach the status line script (set `ICHOR_SL_PULSE=0`), glyph shapes come from the Nerd Font, not the chart's vectors.
- [ ] **Step 4: Run the whole suite:** `tests/run`, `tests/run --render`, `tests/run --vm`. Expected: all OK, and the second `./install` reports `changed=0` for both new steps.
- [ ] **Step 5: Commit** "Claude Code on the VM: strips, timing, extra folders; real-machine checklist and Known differences".
