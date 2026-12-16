source "$ICHOR_REPO/lib/download.sh"
source "$ICHOR_REPO/lib/kconfig.sh"

LOOK_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor

place_file() {
  local source=$1 target=$2
  if cmp -s "$source" "$target"; then
    ok "${target/#$HOME/\~}"
    return 0
  fi
  install -D -m 644 "$source" "$target"
  changed "${target/#$HOME/\~}"
}

step_main() {
  ensure_rpms papirus-icon-theme papirus-icon-theme-dark

  LOOK_WORK=$(mktemp -d)
  (cd "$ICHOR_REPO" && python3 -m generate.look --settings) >"$LOOK_WORK/settings.tsv"
  (cd "$ICHOR_REPO" && python3 -m generate.look --colors) >"$LOOK_WORK/Ichor.colors"
  (cd "$ICHOR_REPO" && python3 -m generate.look --fonts-conf) >"$LOOK_WORK/fonts.conf"
  (cd "$ICHOR_REPO" && python3 -m generate.icontheme "$LOOK_WORK/Ichor")

  place_file "$LOOK_WORK/Ichor.colors" "${XDG_DATA_HOME:-$HOME/.local/share}/color-schemes/Ichor.colors"
  place_file "$LOOK_WORK/fonts.conf" "${XDG_CONFIG_HOME:-$HOME/.config}/fontconfig/fonts.conf"
  apply_settings "$LOOK_WORK/settings.tsv"

  local cursor
  cursor=$(fetch_pinned bibata-modern-classic)
  mkdir -p "$LOOK_WORK/cursor"
  tar -xJf "$cursor" -C "$LOOK_WORK/cursor"
  sync_dir_as_root "$LOOK_WORK/cursor/Bibata-Modern-Classic" /usr/local/share/icons/Bibata-Modern-Classic "Bibata Modern Classic cursor"
  sync_dir_as_root "$LOOK_WORK/Ichor" /usr/local/share/icons/Ichor "Ichor icon theme"

  mkdir -p "$LOOK_STATE"
  {
    cat "$LOOK_WORK/settings.tsv" "$LOOK_WORK/Ichor.colors" "$LOOK_WORK/fonts.conf"
    (cd "$LOOK_WORK" && find Ichor cursor -printf '%P %l %s\n' | LC_ALL=C sort)
  } | sha256sum | cut -d' ' -f1 >"$LOOK_WORK/look.wanted"
  place_file "$LOOK_WORK/look.wanted" "$LOOK_STATE/look.wanted"
  rm -rf "$LOOK_WORK"
}
