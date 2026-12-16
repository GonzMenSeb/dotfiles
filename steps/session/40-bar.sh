source "$ICHOR_REPO/lib/plasmashell.sh"

BAR_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor
BAR_WAIT=${ICHOR_BAR_WAIT:-60}
BAR_PASSES=3
BAR_WORK=

plan_ops() {
  if ! ichor_generate reconcile --state "$1" --desired "$2" >"$3" 2>"$4"; then
    cat "$4" >&2
    return 1
  fi
}

step_main() {
  local state desired slices ops missing result applied=0 pass
  BAR_WORK=$(mktemp -d)
  trap 'discard_work "$BAR_WORK"' EXIT
  state=$BAR_WORK/state.json desired=$BAR_WORK/desired.json slices=$BAR_WORK/slices.json
  ops=$BAR_WORK/ops.js missing=$BAR_WORK/missing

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

  echo '{}' >"$slices"
  for ((pass = 0; ; pass++)); do
    ichor_generate bar --desired "$state" "$slices" >"$desired"
    if ! plan_ops "$state" "$desired" "$ops" "$missing"; then
      return 1
    fi
    if [[ ! -s $ops ]]; then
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
