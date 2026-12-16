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
