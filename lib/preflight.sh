os_release_field() { (source "${ICHOR_OS_RELEASE:-/etc/os-release}" && printf '%s' "${!1:-}"); }

installed_kwin() { rpm -q --qf '%{VERSION}-%{RELEASE}' kwin 2>/dev/null || true; }

preflight() {
  if (($(id -u) == 0)); then
    error "run install as your desktop user, not root: it uses sudo where it needs to"
    return 1
  fi
  if [[ $(os_release_field ID) != fedora || $(os_release_field VERSION_ID) != 45 ]]; then
    error "Ichor needs Fedora 45 (this is $(os_release_field ID) $(os_release_field VERSION_ID))"
    return 1
  fi
  local kwin=${ICHOR_KWIN_VERSION:-$(installed_kwin)}
  if [[ -z $kwin ]]; then
    error "KWin is not installed: Ichor needs Fedora 45 KDE Plasma"
    return 1
  fi
  if ! grep -qxF "$kwin" "$ICHOR_REPO/lock/kwin.tested"; then
    error "KWin $kwin has not passed the Ichor tests (tested: $(paste -sd' ' "$ICHOR_REPO/lock/kwin.tested"))."
    error "Run ./upgrade on the test bench, then pull the new lock."
    return 1
  fi
}
