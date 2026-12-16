source "$ICHOR_REPO/lib/download.sh"

NVIM_SITE=${ICHOR_NVIM_SITE:-/usr/local/share/nvim/site}
NVIM_MINIMUM=0.11

require_new_neovim() {
  local version
  version=$(nvim --version | sed -n '1s/^NVIM v\([0-9.]*\).*/\1/p')
  if [[ $(printf '%s\n%s\n' "$NVIM_MINIMUM" "$version" | sort -V | head -n1) != "$NVIM_MINIMUM" ]]; then
    error "Neovim $version is older than $NVIM_MINIMUM, which the chart needs"
    return 1
  fi
}

build_nvim_site() {
  local names name file pairs=() key
  mapfile -t names < <(cd "$ICHOR_REPO" && python3 -m generate.nvimsite --sources)
  for name in "${names[@]}"; do
    file=$(fetch_pinned "$name")
    pairs+=("$name=$file")
  done

  key=$({
    (cd "$ICHOR_REPO" && python3 -m generate.nvimsite --key)
    rpm -q --qf '%{NAME}-%{EVR}\n' neovim gcc
  } | sha256sum | cut -c1-16)
  NVIM_BUILT=$(ichor_cache)/nvim-site/$key
  if [[ -e $NVIM_BUILT/.complete ]]; then
    ok "Ichor Neovim site (cached)"
    return 0
  fi

  local work
  mkdir -p "$(ichor_cache)/nvim-site"
  work=$(mktemp -d "$(ichor_cache)/nvim-site/.build-XXXXXX")
  (cd "$ICHOR_REPO" && python3 -m generate.nvimsite --build "$work/site" "${pairs[@]}")
  touch "$work/.complete"
  mv -T "$work" "$NVIM_BUILT"
  changed "built the Ichor Neovim site"
}

step_main() {
  ensure_rpms neovim git ripgrep gcc tar jq
  require_new_neovim
  build_nvim_site
  sync_dir_as_root "$NVIM_BUILT/site" "$NVIM_SITE" "Ichor Neovim site"
}
