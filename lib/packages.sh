package_key() {
  local name=$1 abi
  {
    (cd "$ICHOR_REPO/packages/$name" && find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum)
    awk -F'\t' -v row="$name-source" '$1 == row' "${ICHOR_DOWNLOADS_LOCK:-$ICHOR_REPO/lock/downloads.tsv}"
    rpm -q --qf '%{NAME}-%{EVR}\n' kwin kdecoration qt6-qtbase kf6-kconfig
    if [[ -f $ICHOR_REPO/packages/$name/abi.rpms ]]; then
      read -ra abi <"$ICHOR_REPO/packages/$name/abi.rpms"
      rpm -q --qf '%{NAME}-%{EVR}\n' "${abi[@]}"
    fi
  } | sha256sum | cut -c1-16
}

BUILT_DIR=
build_package() {
  local name=$1 key source
  local package=$ICHOR_REPO/packages/$name
  key=$(package_key "$name")
  BUILT_DIR=$(ichor_cache)/rpms/$name-$key
  if [[ -e $BUILT_DIR/.complete ]]; then
    ok "$name (cached)"
    return 0
  fi

  source=$(fetch_pinned "$name-source")
  PACKAGE_WORK=$(mktemp -d)
  if ! as_root dnf5 builddep -y "$package/$name.spec" >"$PACKAGE_WORK/builddep.log" 2>&1; then
    tail -n 20 "$PACKAGE_WORK/builddep.log" >&2
    rm -rf "$PACKAGE_WORK"
    error "could not install the build dependencies of $name"
    return 1
  fi
  key=$(package_key "$name")
  BUILT_DIR=$(ichor_cache)/rpms/$name-$key
  mkdir -p "$PACKAGE_WORK/SOURCES"
  cp "$source" "$PACKAGE_WORK/SOURCES/"
  (cd "$package" && find . -type f ! -name '*.spec' -exec cp --parents -t "$PACKAGE_WORK/SOURCES/" {} +)

  if ! rpmbuild -bb --define "_topdir $PACKAGE_WORK" --define "_smp_ncpus_max ${ICHOR_BUILD_JOBS:-$(nproc)}" --define "ichor_key $key" \
    "$package/$name.spec" >"$PACKAGE_WORK/build.log" 2>&1; then
    tail -n 40 "$PACKAGE_WORK/build.log" >&2
    rm -rf "$PACKAGE_WORK"
    error "could not build $name (rpmbuild failed)"
    return 1
  fi

  rm -rf "$BUILT_DIR.part"
  mkdir -p "$BUILT_DIR.part"
  find "$PACKAGE_WORK/RPMS" -name '*.rpm' ! -name '*-debuginfo-*' ! -name '*-debugsource-*' -exec cp -t "$BUILT_DIR.part" {} +
  touch "$BUILT_DIR.part/.complete"
  rm -rf "$BUILT_DIR"
  mv "$BUILT_DIR.part" "$BUILT_DIR"
  rm -rf "$PACKAGE_WORK"
  changed "built $name"
}

LOCAL_REPO=${ICHOR_LOCAL_REPO:-/var/lib/ichor/repo}
LOCAL_REPO_FILE=${ICHOR_LOCAL_REPO_FILE:-/etc/yum.repos.d/ichor-local.repo}

publish_local_repo() {
  local rpm stale wanted
  wanted=$(for rpm; do printf '%s %s\n' "$(sha256_of "$rpm")" "${rpm##*/}"; done | LC_ALL=C sort)
  if [[ $(cat "$LOCAL_REPO/.published" 2>/dev/null) == "$wanted" && -d $LOCAL_REPO/repodata ]]; then
    ok "local repo: $# packages"
  else
    as_root install -d -m 755 "$LOCAL_REPO"
    for stale in "$LOCAL_REPO"/*.rpm; do
      [[ -e $stale ]] && as_root rm -f "$stale"
    done
    as_root install -m 644 "$@" "$LOCAL_REPO/"
    as_root createrepo_c --update -q "$LOCAL_REPO" >/dev/null
    printf '%s\n' "$wanted" | as_root tee "$LOCAL_REPO/.published" >/dev/null
    changed "local repo: $# packages"
  fi

  local definition
  definition=$(printf '%s\n' '[ichor-local]' 'name=Ichor local packages' "baseurl=file://$LOCAL_REPO" 'enabled=1' 'gpgcheck=0' \
    'metadata_expire=0' 'skip_if_unavailable=1')
  if [[ $(cat "$LOCAL_REPO_FILE" 2>/dev/null) != "$definition" ]]; then
    printf '%s\n' "$definition" | as_root tee "$LOCAL_REPO_FILE" >/dev/null
    changed "ichor-local repo definition"
  fi
}

install_local_rpms() {
  local rpm nevra missing=() names=()
  for rpm; do
    nevra=$(rpm -qp --qf '%{NAME}-%{EVR}.%{ARCH}' "$rpm")
    if ! rpm -q "$nevra" >/dev/null 2>&1; then
      missing+=("$nevra")
      names+=("$(rpm -qp --qf '%{NAME}' "$rpm")")
    fi
  done
  if ((${#missing[@]} == 0)); then
    ok "Ichor packages installed"
    return 0
  fi
  release_versionlock "${names[@]}"
  as_root dnf5 install -y -q "${missing[@]}"
  changed "installed ${missing[*]}"
}

rpms_to_install() {
  local dir=$1 rpm name
  shift
  for rpm in "$dir"/*.rpm; do
    [[ -e $rpm && $rpm != */*-debuginfo-* && $rpm != */*-debugsource-* ]] || continue
    name=$(rpm -qp --qf '%{NAME}' "$rpm")
    if [[ " $* " == *" $name "* ]] || rpm -q "$name" >/dev/null 2>&1; then
      printf '%s\n' "$rpm"
    fi
  done
}
