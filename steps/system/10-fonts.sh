source "$ICHOR_REPO/lib/download.sh"

FONT_ROOT=/usr/local/share/fonts/ichor

step_main() {
  ensure_rpms vercel-geist-fonts vercel-geist-mono-fonts unzip

  local work
  work=$(mktemp -d)
  trap 'rm -rf "$work"' EXIT

  mkdir -p "$work/neon" "$work/monaspice"
  unzip -qq -j "$(fetch_pinned monaspace-static)" 'Static Fonts/Monaspace Neon/*.otf' -d "$work/neon"
  tar -xJf "$(fetch_pinned nerd-monaspace)" -C "$work/monaspice" --wildcards 'MonaspiceNeNerdFont-*.otf'

  sync_dir_as_root "$work/neon" "$FONT_ROOT/monaspace-neon" "Monaspace Neon v1.400"
  sync_dir_as_root "$work/monaspice" "$FONT_ROOT/monaspice-ne-nf" "MonaspiceNe Nerd Font v3.5.1"
  if ((SYNCED)); then
    as_root fc-cache -f "$FONT_ROOT"
  fi
}
