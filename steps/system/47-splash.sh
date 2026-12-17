source "$ICHOR_REPO/lib/kconfig.sh"
source "$ICHOR_REPO/lib/greeters.sh"

SPLASH_PACKAGE=org.ichor.desktop
SPLASH_EFFECT=ichor_login
SPLASH_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor
SPLASH_BUILD=$SPLASH_STATE/build
LOCAL_LOOK_AND_FEEL=${ICHOR_LOCAL_LOOK_AND_FEEL:-/usr/local/share/plasma/look-and-feel}
LOCAL_EFFECTS=${ICHOR_LOCAL_EFFECTS:-/usr/local/share/kwin/effects}

step_main() {
  local work paths=()
  work=$(mktemp -d)
  (cd "$ICHOR_REPO" && python3 -m generate.lookandfeel --build "$work/$SPLASH_PACKAGE")
  render_grain "$work/$SPLASH_PACKAGE/contents/splash/images/grain.png"
  (cd "$ICHOR_REPO" && python3 -m generate.lookandfeel --login-effect "$work/$SPLASH_EFFECT")
  stage_dir "$work/$SPLASH_PACKAGE" "$SPLASH_BUILD/$SPLASH_PACKAGE"
  stage_dir "$work/$SPLASH_EFFECT" "$SPLASH_BUILD/$SPLASH_EFFECT"
  (cd "$ICHOR_REPO" && python3 -m generate.lookandfeel --settings) >"$work/splash-settings.tsv"

  SYNCED=0
  sync_dir_as_root "$SPLASH_BUILD/$SPLASH_PACKAGE" "$LOCAL_LOOK_AND_FEEL/$SPLASH_PACKAGE" "splash package $SPLASH_PACKAGE"
  if ((SYNCED)); then paths+=("$LOCAL_LOOK_AND_FEEL/$SPLASH_PACKAGE"); fi

  SYNCED=0
  sync_dir_as_root "$SPLASH_BUILD/$SPLASH_EFFECT" "$LOCAL_EFFECTS/$SPLASH_EFFECT" "login effect $SPLASH_EFFECT"
  if ((SYNCED)); then paths+=("$LOCAL_EFFECTS/$SPLASH_EFFECT"); fi

  if ((${#paths[@]})); then restore_labels "${paths[@]}"; fi

  apply_settings "$work/splash-settings.tsv"
  { content_hash "$SPLASH_BUILD/$SPLASH_PACKAGE"; content_hash "$SPLASH_BUILD/$SPLASH_EFFECT"; } | sha256sum | cut -d' ' -f1 >"$work/splash.wanted"
  place_file "$work/splash.wanted" "$SPLASH_STATE/splash.wanted"
  rm -rf "$work"
}
