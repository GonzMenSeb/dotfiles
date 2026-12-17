source "$ICHOR_REPO/lib/download.sh"
source "$ICHOR_REPO/lib/display_manager.sh"
source "$ICHOR_REPO/lib/greeters.sh"

SDDM_THEMES=${ICHOR_SDDM_THEMES:-/usr/share/sddm/themes}
SYSTEMD_UNITS=${ICHOR_SYSTEMD_UNITS:-/etc/systemd/system}
LIBEXEC=${ICHOR_LIBEXEC:-/usr/local/libexec}
FACTS=${ICHOR_FACTS:-/etc/ichor/greeter-facts.conf}
LOCAL_ICONS=${ICHOR_LOCAL_ICONS:-/usr/local/share/icons}

step_main() {
  local work paths=()
  work=$(mktemp -d)
  mkdir -p "$work/cursor"
  (cd "$ICHOR_REPO" && python3 -m generate.sddmtheme --build "$work/ichor" --facts "$FACTS")
  render_grain "$work/ichor/images/grain.png"
  (cd "$ICHOR_REPO" && python3 -m generate.sddmtheme --dropin) >"$work/$SDDM_DROPIN_NAME"
  (cd "$ICHOR_REPO" && python3 -m generate.sddmtheme --facts-unit) >"$work/ichor-greeter-facts.service"
  tar -xJf "$(fetch_pinned bibata-modern-classic)" -C "$work/cursor"

  SYNCED=0
  sync_dir_as_root "$work/ichor" "$SDDM_THEMES/ichor" "SDDM theme Ichor"
  if ((SYNCED)); then paths+=("$SDDM_THEMES/ichor"); fi

  SYNCED=0
  sync_dir_as_root "$work/cursor/Bibata-Modern-Classic" "$LOCAL_ICONS/Bibata-Modern-Classic" "Bibata Modern Classic for the greeter"
  if ((SYNCED)); then paths+=("$LOCAL_ICONS/Bibata-Modern-Classic"); fi

  PLACED=0
  place_file_as_root "$work/$SDDM_DROPIN_NAME" "$SDDM_DROPINS/$SDDM_DROPIN_NAME"
  if ((PLACED)); then paths+=("$SDDM_DROPINS/$SDDM_DROPIN_NAME"); fi

  PLACED=0
  place_file_as_root "$ICHOR_REPO/systemd/ichor-greeter-facts" "$LIBEXEC/ichor-greeter-facts" 755
  if ((PLACED)); then paths+=("$LIBEXEC/ichor-greeter-facts"); fi

  PLACED=0
  place_file_as_root "$work/ichor-greeter-facts.service" "$SYSTEMD_UNITS/ichor-greeter-facts.service"
  if ((PLACED)); then
    paths+=("$SYSTEMD_UNITS/ichor-greeter-facts.service")
    as_root systemctl daemon-reload
    as_root systemctl enable ichor-greeter-facts.service >/dev/null
    as_root systemctl start ichor-greeter-facts.service
  fi

  if ((${#paths[@]})); then
    restore_labels "${paths[@]}" "$(dirname "$FACTS")"
  fi
  rm -rf "$work"

  switch_to_sddm
  warn_if_theme_overridden
}
