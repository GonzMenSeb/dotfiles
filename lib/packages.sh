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
