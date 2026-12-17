source "$ICHOR_REPO/lib/kconfig.sh"
source "$ICHOR_REPO/lib/greeters.sh"

LOCK_SHELL=org.ichor.lockscreen
LOCK_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor
LOCK_BUILD=$LOCK_STATE/build/$LOCK_SHELL
LOCAL_SHELLS=${ICHOR_LOCAL_SHELLS:-/usr/local/share/plasma/shells}
KWIN_DROPINS=${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/plasma-kwin_wayland.service.d

step_main() {
  local work dropin=$KWIN_DROPINS/ichor-lockscreen.conf reload=0
  work=$(mktemp -d)
  (cd "$ICHOR_REPO" && python3 -m generate.greeter --lockscreen "$work/lockscreen" --shell-id "$LOCK_SHELL")
  render_grain "$work/lockscreen/contents/lockscreen/images/grain.png"
  stage_dir "$work/lockscreen" "$LOCK_BUILD"
  printf '[Service]\nEnvironment=PLASMA_DEFAULT_SHELL=%s\n' "$LOCK_SHELL" >"$work/ichor-lockscreen.conf"
  (cd "$ICHOR_REPO" && python3 -m generate.greeter --lock-settings) >"$work/lock-settings.tsv"

  SYNCED=0
  sync_dir_as_root "$LOCK_BUILD" "$LOCAL_SHELLS/$LOCK_SHELL" "lock screen package $LOCK_SHELL"
  if ((SYNCED)); then restore_labels "$LOCAL_SHELLS/$LOCK_SHELL"; fi

  cmp -s "$work/ichor-lockscreen.conf" "$dropin" || reload=1
  place_file "$work/ichor-lockscreen.conf" "$dropin"
  if ((reload)); then systemctl --user daemon-reload || say "lock screen: the user manager was not reachable; the drop-in applies at the next login"; fi

  apply_settings "$work/lock-settings.tsv"
  rm -rf "$work"
}
