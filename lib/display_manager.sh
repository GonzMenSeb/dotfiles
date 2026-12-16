DM_LINK=${ICHOR_DM_LINK:-/etc/systemd/system/display-manager.service}
SDDM_CONF=${ICHOR_SDDM_CONF:-/etc/sddm.conf}
SDDM_DROPINS=${ICHOR_SDDM_DROPINS:-/etc/sddm.conf.d}
SDDM_DROPIN_NAME=90-ichor.conf

manager_enabled() { [[ $(systemctl is-enabled "$1" 2>/dev/null) == enabled ]]; }

display_manager_unit() { [[ -L $DM_LINK ]] && basename "$(readlink -f "$DM_LINK")"; }

switch_to_sddm() {
  if manager_enabled sddm.service && [[ $(display_manager_unit) == sddm.service ]]; then
    ok "display manager: SDDM"
    return 0
  fi
  if manager_enabled plasmalogin.service; then
    as_root systemctl disable plasmalogin.service >/dev/null
  fi
  as_root systemctl enable sddm.service >/dev/null
  local unit
  unit=$(display_manager_unit) || unit=
  if [[ $unit != sddm.service ]]; then
    error "display-manager.service points at ${unit:-nothing}, not sddm.service"
    return 1
  fi
  changed "display manager: SDDM from the next boot"
}

chosen_theme() {
  awk -F= '/^\[/ { section = $0 } section == "[Theme]" && $1 ~ /^[[:space:]]*Current[[:space:]]*$/ { sub(/^[[:space:]]+/, "", $2); sub(/[[:space:]]+$/, "", $2); value = $2 } END { print value }' "$1"
}

warn_if_theme_overridden() {
  local LC_COLLATE=C file theme
  for file in "$SDDM_DROPINS"/*.conf "$SDDM_CONF"; do
    [[ -f $file ]] || continue
    [[ $file == "$SDDM_CONF" || ${file##*/} > $SDDM_DROPIN_NAME ]] || continue
    theme=$(chosen_theme "$file")
    if [[ -n $theme && $theme != ichor ]]; then
      say "ichor: $file selects the SDDM theme $theme, so the Ichor login screen is not shown"
    fi
  done
}
