source "$ICHOR_REPO/lib/kconfig.sh"

GHOSTTY_CONFIG=${XDG_CONFIG_HOME:-$HOME/.config}/ghostty
GHOSTTY_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor

step_main() {
  if ! rpm -q ghostty >/dev/null 2>&1; then
    error "ghostty is not installed: the packages step did not run"
    return 1
  fi
  local version
  version=$(ghostty --version | head -n 1)
  if [[ $version != "Ghostty 1.4."* ]]; then
    error "Ghostty 1.4.x is required, found: $version"
    return 1
  fi

  local work include target entry stamp reload=0
  work=$(mktemp -d)
  (cd "$ICHOR_REPO" && python3 -m generate.ghostty --write "$work")
  include=$(cd "$ICHOR_REPO" && python3 -c 'from generate.ghostty import INCLUDE_LINE; print(INCLUDE_LINE)')

  sync_dir "$work/ichor" "$GHOSTTY_CONFIG/ichor" "Ghostty Ichor config"
  place_file "$work/themes/Ichor" "$GHOSTTY_CONFIG/themes/Ichor"

  target=$GHOSTTY_CONFIG/config.ghostty
  if [[ ! -e $target && -e $GHOSTTY_CONFIG/config ]]; then
    target=$GHOSTTY_CONFIG/config
  fi
  ensure_line "$target" "$include"
  if ((LINE_ADDED)); then
    say "ichor: personal Ghostty overrides belong in $GHOSTTY_CONFIG/local.ghostty"
  fi

  entry=${XDG_DATA_HOME:-$HOME/.local/share}/applications/ichor-quick-terminal.desktop
  cmp -s "$work/applications/ichor-quick-terminal.desktop" "$entry" || reload=1
  place_file "$work/applications/ichor-quick-terminal.desktop" "$entry"
  if ((reload)); then
    kbuildsycoca6 >/dev/null 2>&1 || true
  fi

  KCONFIG_NOTIFY=1 apply_settings "$work/settings.tsv"

  stamp=$(content_hash "$work")
  printf '%s\n' "$stamp" >"$work/ghostty.wanted"
  place_file "$work/ghostty.wanted" "$GHOSTTY_STATE/ghostty.wanted"
  find "$work" -delete
}
