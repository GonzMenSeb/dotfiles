render_grain() {
  ensure_rpms librsvg2-tools
  (cd "$ICHOR_REPO" && python3 -m generate.greeter --grain) | rsvg-convert -f png -o "$1"
}
