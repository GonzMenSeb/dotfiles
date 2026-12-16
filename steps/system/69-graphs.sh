source "$ICHOR_REPO/lib/userconf.sh"

step_main() {
  ensure_rpms cava

  local series version variant work config=${XDG_CONFIG_HOME:-$HOME/.config} shared=${ICHOR_GRAPHS_DIR:-/usr/local/share/ichor/graphs}
  series=$(cd "$ICHOR_REPO" && python3 -m generate.graphs --cava-series)
  version=$(cava -v 2>&1 | grep -oE '[0-9]+(\.[0-9]+)+' | head -n 1)
  if [[ $version != "$series" && $version != "$series".* ]]; then
    error "cava $series.x is required, found ${version:-none}"
    return 1
  fi

  work=$(mktemp -d)
  mkdir "$work/graphs"
  (cd "$ICHOR_REPO" && python3 -m generate.graphs --latency-gp) >"$work/graphs/latency.gp"
  (cd "$ICHOR_REPO" && python3 -m generate.graphs --p95) >"$work/graphs/p95.dat"
  cp "$ICHOR_REPO"/graphs/{braille,torus,mesh}.py "$work/graphs/"
  (cd "$ICHOR_REPO" && python3 -m generate.graphs --script-values) >"$work/graphs/chartvalues.py"
  sync_dir_as_root "$work/graphs" "$shared" "Ichor graph samples"

  link_user_file "$shared/torus.py" "$HOME/bin/torus.py"
  link_user_file "$shared/mesh.py" "$HOME/bin/mesh.py"

  (cd "$ICHOR_REPO" && python3 -m generate.graphs --ichor-gp) >"$work/ichor.gp"
  place_user_config "$work/ichor.gp" "$config/gnuplot/ichor.gp"

  for variant in $(cd "$ICHOR_REPO" && python3 -m generate.graphs --cava-variants); do
    (cd "$ICHOR_REPO" && python3 -m generate.graphs --cava "$variant") >"$work/$variant"
    place_user_config "$work/$variant" "$config/cava/$variant"
  done
  find "$work" -delete
}
