PLASMASHELL_POLL=${PLASMASHELL_POLL:-0.5}
DESKTOP_MANAGER=(org.kde.KWin /VirtualDesktopManager org.kde.KWin.VirtualDesktopManager)
DESKTOPS_CHANGED=0

ichor_generate() {
  (cd "$ICHOR_REPO" && python3 -m "generate.$1" "${@:2}")
}

plasma_eval() {
  local reply
  reply=$(busctl --user -j call org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell evaluateScript s "$(<"$1")") || return 1
  python3 -c 'import json,sys; print(json.load(sys.stdin)["data"][0])' <<<"$reply"
}

wait_for_shell() {
  local seconds=$1 state=$2 script dump previous="" status=1
  local deadline=$((SECONDS + seconds))
  script=$(mktemp)
  ichor_generate reconcile --dump >"$script"
  while ((SECONDS <= deadline)); do
    if dump=$(plasma_eval "$script" 2>/dev/null) && [[ -n $dump ]]; then
      printf '%s\n' "$dump" >"$state"
      if [[ $dump == "$previous" ]] && ichor_generate reconcile --ready "$state"; then
        status=0
        break
      fi
      previous=$dump
    else
      previous=""
    fi
    sleep "$PLASMASHELL_POLL"
  done
  rm -f "$script"
  return "$status"
}

desktop_property() {
  local reply
  reply=$(busctl --user -j get-property "${DESKTOP_MANAGER[@]}" "$1") || return 1
  python3 -c 'import json,sys; print(json.load(sys.stdin)["data"])' <<<"$reply"
}

desktop_ids() {
  local reply
  reply=$(busctl --user -j get-property "${DESKTOP_MANAGER[@]}" desktops) || return 1
  python3 -c 'import json,sys; print(*[desktop[1] for desktop in json.load(sys.stdin)["data"]], sep="\n")' <<<"$reply"
}

align_desktops() {
  local wanted rows have id ids
  DESKTOPS_CHANGED=0
  read -r wanted rows < <(ichor_generate bar --desktops)
  have=$(desktop_property count)
  while ((have < wanted)); do
    busctl --user call "${DESKTOP_MANAGER[@]}" createDesktop us "$have" ""
    have=$((have + 1))
    DESKTOPS_CHANGED=1
  done
  if ((have > wanted)); then
    mapfile -t ids < <(desktop_ids)
    for id in "${ids[@]:wanted}"; do
      busctl --user call "${DESKTOP_MANAGER[@]}" removeDesktop s "$id"
    done
    DESKTOPS_CHANGED=1
  fi
  if (($(desktop_property rows) != rows)); then
    busctl --user set-property "${DESKTOP_MANAGER[@]}" rows u "$rows"
    DESKTOPS_CHANGED=1
  fi
}
