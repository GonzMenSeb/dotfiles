VERSIONLOCK=${ICHOR_VERSIONLOCK:-/etc/dnf/versionlock.toml}

ichor_lock_set() {
  local rpm
  {
    plasma_release
    for rpm; do
      rpm -q --qf '%{NAME} %{EVR}\n' "$(rpm -qp --qf '%{NAME}' "$rpm")"
    done
  } | sort -u
}

write_versionlock() {
  local merged=$1 label=$2
  if [[ $(cat "$VERSIONLOCK" 2>/dev/null) == "$merged" ]]; then
    ok "$label"
    return 0
  fi
  printf '%s\n' "$merged" | as_root tee "$VERSIONLOCK" >/dev/null
  changed "$label"
}

apply_versionlock() {
  local set merged
  set=$(ichor_lock_set "$@")
  if ! merged=$(cd "$ICHOR_REPO" && python3 -m generate.versionlock --merge "$VERSIONLOCK" <<<"$set"); then
    error "could not merge the Ichor pins into $VERSIONLOCK"
    return 1
  fi
  write_versionlock "$merged" "versionlock: $(wc -l <<<"$set") packages held"
}

plasma_release() {
  local kwin_version
  kwin_version=$(rpm -q --qf '%{VERSION}' kwin)
  rpm -qa --qf '%{VERSION} %{NAME} %{EVR}\n' | awk -v version="$kwin_version" '$1 == version { print $2, $3 }'
}

hold_plasma_release() {
  local set merged
  set=$(plasma_release | LC_ALL=C sort -u)
  if ! merged=$(cd "$ICHOR_REPO" && python3 -m generate.versionlock --merge "$VERSIONLOCK" --hold <<<"$set"); then
    error "could not hold the Plasma release in $VERSIONLOCK"
    return 1
  fi
  write_versionlock "$merged" "Plasma release held"
}

release_versionlock() {
  [[ -e $VERSIONLOCK ]] || return 0
  local merged
  if ! merged=$(cd "$ICHOR_REPO" && python3 -m generate.versionlock --merge "$VERSIONLOCK" --release "$@" </dev/null); then
    error "could not release $* in $VERSIONLOCK"
    return 1
  fi
  write_versionlock "$merged" "versionlock released for $*"
}

release_coupled_addons() {
  local rpm name coupled
  coupled="^(libkwin\\.so|($(plasma_release | awk '{print $1}' | paste -sd'|'))(\\(x86-64\\))? = )"
  for rpm in "${LOCAL_REPO:-${ICHOR_LOCAL_REPO:-/var/lib/ichor/repo}}"/*.rpm; do
    [[ -e $rpm ]] || continue
    name=$(rpm -qp --qf '%{NAME}' "$rpm")
    rpm -q "$name" >/dev/null 2>&1 && rpm -q --requires "$name" | grep -qE "$coupled" && printf '%s\n' "$name"
  done || true
}

follow_tested_release() {
  local target forward addons restore merged
  target=$(cd "$ICHOR_REPO" && python3 -m generate.release --target)
  if [[ $(rpm -q --qf '%{VERSION}-%{RELEASE}' kwin) == "$target" ]]; then
    ok "Plasma release $target"
    return 0
  fi

  mapfile -t forward < <(plasma_release | (cd "$ICHOR_REPO" && python3 -m generate.release --forward))
  mapfile -t addons < <(release_coupled_addons)
  restore=()
  ((${#addons[@]} == 0)) || mapfile -t restore < <(rpm -q --qf '%{NAME}-%{EVR}.%{ARCH}\n' "${addons[@]}")

  merged=$(cd "$ICHOR_REPO" && python3 -m generate.versionlock --merge "$VERSIONLOCK" --release-all </dev/null) || {
    error "could not release the Ichor holds in $VERSIONLOCK"
    return 1
  }
  write_versionlock "$merged" "Ichor holds released for Plasma $target"

  if { ((${#addons[@]} == 0)) || as_root dnf5 remove -y "${addons[@]}"; } && as_root dnf5 install -y "${forward[@]}"; then
    changed "Plasma moved to $target: log out and back in"
    return 0
  fi
  ((${#restore[@]} == 0)) || as_root dnf5 install -y "${restore[@]}" || true
  hold_plasma_release || true
  error "Fedora no longer offers the tested Plasma $target: run ./upgrade on the test bench"
  return 1
}
