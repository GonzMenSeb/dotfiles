source "$ICHOR_REPO/lib/plasmoids.sh"
source "$ICHOR_REPO/lib/kconfig.sh"

LAUNCHER_STATE=${XDG_STATE_HOME:-$HOME/.local/state}/ichor
LAUNCHER_BUILD=$LAUNCHER_STATE/build/org.ichor.launcher
KRUNNER_SERVICE=$ICHOR_REPO/dbus/org.kde.krunner.service
KRUNNER_UNIT=$ICHOR_REPO/systemd/ichor-krunner.service

step_main() {
  local work
  work=$(mktemp -d)
  (cd "$ICHOR_REPO" && python3 -m generate.launcher --stage-kickoff "$work/launcher")
  stage_dir "$work/launcher" "$LAUNCHER_BUILD"
  install_plasmoid org.ichor.launcher "$LAUNCHER_BUILD"

  place_file "$KRUNNER_SERVICE" "${XDG_DATA_HOME:-$HOME/.local/share}/dbus-1/services/org.kde.krunner.service"
  place_file "$KRUNNER_UNIT" "${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/ichor-krunner.service"
  (cd "$ICHOR_REPO" && python3 -m generate.launcher --settings) >"$work/settings.tsv"
  apply_settings "$work/settings.tsv"
  (cd "$ICHOR_REPO" && python3 -m generate.launcher --krunner-keys) >"$work/keys"

  {
    printf 'plasmoid %s\n' "$(content_hash "$LAUNCHER_BUILD")"
    printf 'krunner %s\n' "$({
      cat "$KRUNNER_SERVICE" "$KRUNNER_UNIT" "$work/settings.tsv" "$work/keys"
      rpm -q --qf '%{NAME}-%{EVR}\n' ichor-krunner 2>/dev/null || true
    } | sha256sum | cut -d' ' -f1)"
  } >"$work/launcher.wanted"
  place_file "$work/launcher.wanted" "$LAUNCHER_STATE/launcher.wanted"
  rm -rf "$work"
}
