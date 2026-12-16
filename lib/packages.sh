package_key() {
  local name=$1
  {
    (cd "$ICHOR_REPO/packages/$name" && find . -type f -print0 | sort -z | xargs -0 sha256sum)
    awk -F'\t' -v row="$name-source" '$1 == row' "${ICHOR_DOWNLOADS_LOCK:-$ICHOR_REPO/lock/downloads.tsv}"
    rpm -q --qf '%{NAME}-%{EVR}\n' kwin kdecoration qt6-qtbase kf6-kconfig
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
  mkdir -p "$PACKAGE_WORK/SOURCES"
  cp "$source" "$PACKAGE_WORK/SOURCES/"
  find "$package" -maxdepth 1 -name '*.patch' -exec cp -t "$PACKAGE_WORK/SOURCES/" {} +

  if ! rpmbuild -bb --define "_topdir $PACKAGE_WORK" --define "_smp_ncpus_max ${ICHOR_BUILD_JOBS:-$(nproc)}" \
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
  local rpm stale changes=0
  local -A wanted=()
  as_root install -d -m 755 "$LOCAL_REPO"
  for rpm; do
    wanted[${rpm##*/}]=1
    if ! cmp -s "$rpm" "$LOCAL_REPO/${rpm##*/}"; then
      as_root install -m 644 "$rpm" "$LOCAL_REPO/"
      changes=1
    fi
  done
  for stale in "$LOCAL_REPO"/*.rpm; do
    [[ -e $stale && -z ${wanted[${stale##*/}]:-} ]] || continue
    as_root rm -f "$stale"
    changes=1
  done
  if ((changes)) || [[ ! -d $LOCAL_REPO/repodata ]]; then
    as_root createrepo_c --update -q "$LOCAL_REPO" >/dev/null
    changed "local repo: $# packages"
  else
    ok "local repo: $# packages"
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
