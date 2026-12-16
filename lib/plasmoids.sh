PLASMOID_CHANGED=0

install_plasmoid() {
  local id=$1 staged=$2
  SYNCED=0
  sync_dir "$staged" "${XDG_DATA_HOME:-$HOME/.local/share}/plasma/plasmoids/$id" "plasmoid $id"
  if ((SYNCED)); then
    PLASMOID_CHANGED=1
  fi
}
