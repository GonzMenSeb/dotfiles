source "$ICHOR_REPO/lib/userconf.sh"

step_main() {
  local work config=${XDG_CONFIG_HOME:-$HOME/.config}
  work=$(mktemp -d)
  mkdir "$work/graphs"
  (cd "$ICHOR_REPO" && python3 -m generate.graphs --latency-gp) >"$work/graphs/latency.gp"
  (cd "$ICHOR_REPO" && python3 -m generate.graphs --p95) >"$work/graphs/p95.dat"
  sync_dir_as_root "$work/graphs" "${ICHOR_GRAPHS_DIR:-/usr/local/share/ichor/graphs}" "Ichor graph samples"

  (cd "$ICHOR_REPO" && python3 -m generate.graphs --ichor-gp) >"$work/ichor.gp"
  place_user_config "$work/ichor.gp" "$config/gnuplot/ichor.gp"
  find "$work" -delete
}
