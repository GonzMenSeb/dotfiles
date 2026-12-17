source "$ICHOR_REPO/lib/claudecode.sh"

step_main() {
  ensure_rpms jq git

  local dir failed=0
  while IFS= read -r dir; do
    install_claude_dir "$dir" || failed=1
  done < <(claude_config_dirs)
  return "$failed"
}
