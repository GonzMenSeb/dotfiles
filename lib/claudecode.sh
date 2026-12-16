source "$ICHOR_REPO/lib/download.sh"

claude_code_ichor_dir() {
  local archive target work file
  archive=$(fetch_pinned claude-code-ichor) || return 1
  target=$(ichor_cache)/claude-code-ichor-$(basename "$archive" .tar.gz | cut -c1-8)
  if [[ ! -d $target ]]; then
    mkdir -p "$(ichor_cache)"
    work=$(mktemp -d "$(ichor_cache)/.claude-code-ichor-XXXXXX")
    tar -xzf "$archive" -C "$work" --strip-components=1
    for file in themes/ichor.json statusline.sh settings.ichor.json LICENSE test/run.sh; do
      [[ -f $work/$file ]] || { error "$archive has no $file"; return 1; }
    done
    mv -T "$work" "$target"
  fi
  printf '%s\n' "$target"
}
