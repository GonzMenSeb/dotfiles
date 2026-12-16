source "$ICHOR_REPO/lib/download.sh"

claude_code_ichor_dir() {
  if [[ -n ${ICHOR_CLAUDE_CODE_DIR:-} ]]; then
    printf '%s\n' "$ICHOR_CLAUDE_CODE_DIR"
    return 0
  fi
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

claude_config_dirs() {
  local candidates=() dir
  [[ -z ${CLAUDE_CONFIG_DIR:-} ]] || candidates+=("${CLAUDE_CONFIG_DIR%/}")
  candidates+=("$HOME/.claude")
  for dir in "$HOME"/.claude*; do
    if [[ -e $dir/settings.json || -e $dir/.claude.json ]]; then
      candidates+=("$dir")
    fi
  done
  printf '%s\n' "${candidates[@]}" | awk '!seen[$0]++'
}

place_claude_file() {
  local source=$1 target=$2 mode=$3
  if cmp -s "$source" "$target" && [[ $(stat -L -c %a "$target") == "$mode" ]]; then
    ok "${target/#$HOME/\~}"
    return 0
  fi
  install -D -m "$mode" "$source" "$target" || { error "cannot write $target"; return 1; }
  changed "${target/#$HOME/\~}"
}

check_claude_settings() {
  local settings=$1 real
  [[ -e $settings ]] || return 0
  real=$(readlink -f "$settings")
  [[ -w $real ]] || { error "$settings is read-only: the Ichor settings were not merged into it"; return 1; }
  [[ ! -s $real ]] || jq -e 'type == "object"' "$real" >/dev/null 2>&1 ||
    { error "$settings is not valid JSON or not an object: fix it or move it away first"; return 1; }
}

write_claude_settings() {
  local settings=$1 wanted=$2 real temp mode merged backup number=1
  real=$(readlink -f "$settings") && [[ -n $real ]] || { error "cannot resolve $settings"; return 1; }
  if [[ -s $real ]]; then
    merged=$(jq -s '.[0] * .[1]' "$real" <(printf '%s' "$wanted"))
  else
    merged=$(printf '%s' "$wanted" | jq .)
  fi || { error "could not merge the Ichor settings into $settings"; return 1; }

  if [[ -e $real ]]; then
    backup=$settings.ichor-backup-$(date +%Y%m%d-%H%M%S)
    while [[ -e $backup ]]; do
      backup=$settings.ichor-backup-$(date +%Y%m%d-%H%M%S)-$((number++))
    done
    cp -p "$real" "$backup" || { error "could not back up $settings"; return 1; }
    say "  backup   ${backup/#$HOME/\~}"
  fi

  temp=$(mktemp "$real.ichor-XXXXXX") || { error "cannot write next to $settings"; return 1; }
  mode=$([[ -e $real ]] && stat -c %a "$real" || echo 644)
  printf '%s\n' "$merged" >"$temp" && chmod "$mode" "$temp" && mv -f "$temp" "$real" ||
    { rm -f "$temp"; error "could not write $settings"; return 1; }
}

install_claude_dir() {
  local dir=$1 source settings=$1/settings.json wanted hash stamp pending=1 label
  command -v jq >/dev/null || { error "jq is missing: cannot merge the Ichor settings into $settings"; return 1; }
  source=$(claude_code_ichor_dir) || return 1
  wanted=$(jq -c --arg command "$dir/ichor/statusline.sh" \
    '{theme, statusLine, spinnerVerbs, spinnerTipsOverride} | .statusLine.command = $command' "$source/settings.ichor.json") ||
    { error "cannot read $source/settings.ichor.json"; return 1; }
  hash=$(printf '%s' "$wanted" | sha256sum | cut -d' ' -f1)
  stamp=${XDG_STATE_HOME:-$HOME/.local/state}/ichor/claude/$(printf '%s' "$dir" | sha256sum | cut -d' ' -f1).applied
  if [[ -e $settings && $(cat "$stamp" 2>/dev/null) == "$hash" ]]; then
    pending=0
  else
    check_claude_settings "$settings" || return 1
  fi

  place_claude_file "$source/themes/ichor.json" "$dir/themes/ichor.json" 644 || return 1
  place_claude_file "$source/statusline.sh" "$dir/ichor/statusline.sh" 755 || return 1

  label="${settings/#$HOME/\~}"
  if ((pending)); then
    write_claude_settings "$settings" "$wanted" || return 1
    mkdir -p "$(dirname "$stamp")" && printf '%s\n' "$hash" >"$stamp" || { error "could not record $stamp"; return 1; }
    changed "$label"
  else
    ok "$label"
  fi
}
