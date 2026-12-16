source "$ICHOR_REPO/lib/plasmashell.sh"

BAR_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor
BAR_SLICES=$BAR_STATE/wallpaper
BAR_WAIT=${ICHOR_BAR_WAIT:-60}
BAR_PASSES=3
BAR_WORK=
KWIN_SCRIPTING=(org.kde.KWin /Scripting org.kde.kwin.Scripting)
SCREENS_SCRIPT=ichor-screens

plan_ops() {
  if ! ichor_generate reconcile --state "$1" --desired "$2" >"$3" 2>"$4"; then
    cat "$4" >&2
    return 1
  fi
}

cut_slices() {
  local state=$1 slices=$2 svg png
  if ! kscreen-doctor -j >"$BAR_WORK/kscreen.json"; then
    error "bar: kscreen-doctor could not list the outputs"
    return 1
  fi
  if ! ichor_generate panorama --state "$state" --kscreen "$BAR_WORK/kscreen.json" --out "$BAR_SLICES" >"$slices"; then
    error "bar: could not cut the wallpaper slices"
    return 1
  fi
  for svg in "$BAR_SLICES"/*.svg; do
    [[ -e $svg ]] || continue
    png=${svg%.svg}.png
    if ! rsvg-convert -o "$png.part" "$svg"; then
      error "bar: rsvg-convert could not render ${svg##*/}"
      return 1
    fi
    mv "$png.part" "$png"
    rm -f "$svg"
  done
}

screens_script_loaded() {
  [[ $(busctl --user call "${KWIN_SCRIPTING[@]}" isScriptLoaded s "$SCREENS_SCRIPT") == "b true" ]]
}

unload_screens_script() {
  local attempt
  busctl --user call "${KWIN_SCRIPTING[@]}" unloadScript s "$SCREENS_SCRIPT" >/dev/null
  for ((attempt = 0; attempt < 50; attempt++)); do
    screens_script_loaded || return 0
    sleep 0.1
  done
  return 1
}

follow_screens() {
  [[ -e $BAR_STATE/screens.wanted ]] || return 0
  if screens_script_loaded; then
    if cmp -s "$BAR_STATE/screens.wanted" "$BAR_STATE/screens.applied"; then
      ok "screens script"
      return 0
    fi
    if ! unload_screens_script; then
      error "bar: KWin did not unload the $SCREENS_SCRIPT script"
      return 1
    fi
  fi
  busctl --user call "${KWIN_SCRIPTING[@]}" start >/dev/null
  if ! screens_script_loaded; then
    error "bar: KWin did not load the $SCREENS_SCRIPT script"
    return 1
  fi
  cp "$BAR_STATE/screens.wanted" "$BAR_STATE/screens.applied"
  changed "screens script loaded"
}

step_main() {
  local state desired slices ops missing result applied=0 pass
  BAR_WORK=$(mktemp -d)
  trap 'discard_work "$BAR_WORK"' EXIT
  state=$BAR_WORK/state.json desired=$BAR_WORK/desired.json slices=$BAR_WORK/slices.json
  ops=$BAR_WORK/ops.js missing=$BAR_WORK/missing

  follow_screens || return 1

  if ! wait_for_shell "$BAR_WAIT" "$state"; then
    ok "bar: no plasmashell yet"
    return 0
  fi

  if [[ -e $BAR_STATE/bar.wanted ]] && ! cmp -s "$BAR_STATE/bar.wanted" "$BAR_STATE/bar.applied"; then
    systemctl --user restart plasma-plasmashell.service
    if ! wait_for_shell "$BAR_WAIT" "$state"; then
      error "bar: plasmashell did not come back within $BAR_WAIT s of its restart"
      return 1
    fi
    cp "$BAR_STATE/bar.wanted" "$BAR_STATE/bar.applied"
    changed "plasmoids loaded (plasmashell restarted)"
  fi

  for ((pass = 0; ; pass++)); do
    cut_slices "$state" "$slices" || return 1
    ichor_generate bar --desired "$state" "$slices" >"$desired"
    if ! plan_ops "$state" "$desired" "$ops" "$missing"; then
      return 1
    fi
    if [[ ! -s $ops ]]; then
      ichor_generate panorama --out "$BAR_SLICES" --prune "$slices" || error "bar: could not prune the wallpaper slices"
      break
    fi
    if ((pass == BAR_PASSES)); then
      error "bar: the layout still differs after $BAR_PASSES passes"
      return 1
    fi
    result=$(plasma_eval "$ops")
    applied=$((applied + $(tr -dc 0-9 <<<"$result")))
    if ! wait_for_shell "$BAR_WAIT" "$state"; then
      error "bar: plasmashell stopped answering while the layout was applied"
      return 1
    fi
  done

  cat "$missing"
  if ((applied > 0)); then
    changed "bar and wallpaper reconciled ($applied)"
  else
    ok "bar and wallpaper"
  fi

  align_desktops
  if ((DESKTOPS_CHANGED)); then
    changed "virtual desktops"
  else
    ok "virtual desktops"
  fi
}
