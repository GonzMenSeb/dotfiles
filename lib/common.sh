say() { printf '%s\n' "$*"; }
error() { printf 'ichor: %s\n' "$*" >&2; }

changed() { printf '  changed  %s\n' "$*"; echo changed >>"$ICHOR_TALLY"; }
ok() { printf '  ok       %s\n' "$*"; echo ok >>"$ICHOR_TALLY"; }

tally() { grep -cx "$1" "$ICHOR_TALLY" || true; }

hold_install_lock() {
  exec 9>"${XDG_RUNTIME_DIR:-/tmp}/ichor-install.lock"
  flock -n 9 || { error "another install is running"; return 1; }
}

run_part() {
  local part=$1 step status
  ICHOR_TALLY=$(mktemp)
  say "ichor: $part part"
  for step in "$ICHOR_STEPS/$part"/*.sh; do
    [[ -e $step ]] || continue
    say "$(basename "$step" .sh)"
    # Run as a plain statement: bash ignores set -e inside anything called from && or ||.
    set +e
    (
      set -e
      source "$step"
      step_main
    )
    status=$?
    set -e
    if ((status != 0)); then
      error "$part step $(basename "$step") failed"
      rm -f "$ICHOR_TALLY"
      exit 4
    fi
  done
  say "ichor: $part changed=$(tally changed) ok=$(tally ok)"
  rm -f "$ICHOR_TALLY"
}
