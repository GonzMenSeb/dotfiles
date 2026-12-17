source "$ICHOR_REPO/lib/download.sh"
source "$ICHOR_REPO/lib/packages.sh"
source "$ICHOR_REPO/lib/lock.sh"

step_main() {
  ensure_rpms rpm-build createrepo_c dnf5-plugins python3

  follow_tested_release
  hold_plasma_release
  ensure_rpms sddm kde-settings-sddm "sddm-wayland-plasma-$(rpm -q --qf '%{EVR}' plasma-workspace)"

  local name file gnuplot_rpms rpms=()
  for name in klassy darkly htop ichor-notifications ichor-krunner ichor-overview; do
    build_package "$name"
    rpms+=("$BUILT_DIR"/*.rpm)
  done
  local published=("${rpms[@]}")
  build_package gnuplot
  published+=("$BUILT_DIR"/*.rpm)
  mapfile -t gnuplot_rpms < <(rpms_to_install "$BUILT_DIR" gnuplot-minimal gnuplot-common)
  rpms+=("${gnuplot_rpms[@]}")
  for name in better-blur-dx-rpm roundcorners-rpm; do
    file=$(fetch_pinned "$name")
    rpms+=("$file")
    published+=("$file")
  done

  local locked=("${rpms[@]}")
  file=$(fetch_pinned ghostty-rpm)
  rpms+=("$file")
  published+=("$file")
  ensure_rpms gtk4-layer-shell

  publish_local_repo "${published[@]}"
  install_local_rpms "${rpms[@]}"
  apply_versionlock "${locked[@]}"
}
