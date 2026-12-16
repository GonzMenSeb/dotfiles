source "$ICHOR_REPO/lib/kconfig.sh"

LOOK_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor

effects() {
  busctl --user call org.kde.KWin /Effects org.kde.kwin.Effects "$@" >/dev/null
}

step_main() {
  if [[ ! -e $LOOK_STATE/look.wanted ]] || cmp -s "$LOOK_STATE/look.wanted" "$LOOK_STATE/look.applied"; then
    ok "look already applied to this session"
    return 0
  fi

  if [[ $(kreadconfig6 --file kdeglobals --group General --key ColorScheme) == Ichor ]]; then
    plasma-apply-colorscheme BreezeDark >/dev/null
  fi
  plasma-apply-colorscheme Ichor >/dev/null
  (cd "$ICHOR_REPO" && python3 -m generate.look --settings) | grep -P '^kdeglobals\tColors:' >"$LOOK_STATE/colors.tsv"
  apply_settings "$LOOK_STATE/colors.tsv" >/dev/null
  rm -f "$LOOK_STATE/colors.tsv"

  plasma-apply-cursortheme Bibata-Modern-Classic >/dev/null
  /usr/libexec/plasma-changeicons Ichor >/dev/null
  effects unloadEffect s blur
  effects loadEffect s better_blur_dx
  effects loadEffect s kwin4_effect_shapecorners
  busctl --user call org.kde.KWin /KWin org.kde.KWin reconfigure >/dev/null
  dbus-send --session --type=signal /KDEPlatformTheme org.kde.KDEPlatformTheme.refreshFonts
  dbus-send --session --type=signal /KGlobalSettings org.kde.KGlobalSettings.notifyChange int32:2 int32:0

  cp "$LOOK_STATE/look.wanted" "$LOOK_STATE/look.applied"
  changed "look applied to this session"
}
