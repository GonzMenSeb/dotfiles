source "$ICHOR_REPO/lib/download.sh"
source "$ICHOR_REPO/lib/packages.sh"
source "$ICHOR_REPO/lib/lock.sh"

step_main() {
  ensure_rpms rpm-build createrepo_c dnf5-plugins python3

  hold_plasma_release

  local name file rpms=()
  for name in klassy darkly ichor-notifications ichor-krunner ichor-overview; do
    build_package "$name"
    rpms+=("$BUILT_DIR"/*.rpm)
  done
  for name in better-blur-dx-rpm roundcorners-rpm; do
    file=$(fetch_pinned "$name")
    rpms+=("$file")
  done

  local locked=("${rpms[@]}")
  file=$(fetch_pinned ghostty-rpm)
  rpms+=("$file")
  ensure_rpms gtk4-layer-shell

  publish_local_repo "${rpms[@]}"
  install_local_rpms "${rpms[@]}"
  apply_versionlock "${locked[@]}"
}
