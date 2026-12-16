source "$ICHOR_REPO/lib/kconfig.sh"

LOOK_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor
PLASMA_CHANGEICONS=${PLASMA_CHANGEICONS:-/usr/libexec/plasma-changeicons}

effects() {
  busctl --user call org.kde.KWin /Effects org.kde.kwin.Effects "$@" >/dev/null
}

reapply() {
  local tool=$1 file=$2 group=$3 key=$4 stock=$5 wanted=$6
  if [[ $(kreadconfig6 --file "$file" --group "$group" --key "$key") == "$wanted" ]]; then
    "$tool" "$stock" >/dev/null
  fi
  "$tool" "$wanted" >/dev/null
}

step_main() {
  if [[ ! -e $LOOK_STATE/look.wanted ]] || cmp -s "$LOOK_STATE/look.wanted" "$LOOK_STATE/look.applied"; then
    ok "look already applied to this session"
    return 0
  fi

  if [[ -n $(kreadconfig6 --file kdeglobals --group General --key AccentColor) ]]; then
    kwriteconfig6 --file kdeglobals --group General --key AccentColor --delete
  fi
  reapply plasma-apply-colorscheme kdeglobals General ColorScheme BreezeDark Ichor
  (cd "$ICHOR_REPO" && python3 -m generate.look --settings) | grep -P '^kdeglobals\tColors:' >"$LOOK_STATE/colors.tsv"
  apply_settings "$LOOK_STATE/colors.tsv" >/dev/null
  rm -f "$LOOK_STATE/colors.tsv"

  reapply plasma-apply-cursortheme kcminputrc Mouse cursorTheme breeze_cursors Bibata-Modern-Classic
  reapply "$PLASMA_CHANGEICONS" kdeglobals Icons Theme breeze Ichor
  effects unloadEffect s blur
  for effect in better_blur_dx kwin4_effect_shapecorners; do
    effects loadEffect s "$effect"
    effects reconfigureEffect s "$effect"
  done
  busctl --user call org.kde.KWin /KWin org.kde.KWin reconfigure >/dev/null
  dbus-send --session --type=signal /KDEPlatformTheme org.kde.KDEPlatformTheme.refreshFonts
  dbus-send --session --type=signal /KGlobalSettings org.kde.KGlobalSettings.notifyChange int32:2 int32:0

  cp "$LOOK_STATE/look.wanted" "$LOOK_STATE/look.applied"
  changed "look applied to this session"
}
