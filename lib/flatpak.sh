flatpak_pin() {
  local ref=$1 field=$2 column value
  local lock=${ICHOR_FLATPAKS_LOCK:-$ICHOR_REPO/lock/flatpaks.tsv}
  case $field in
    branch) column=2 ;;
    version) column=3 ;;
    commit) column=4 ;;
    *) error "unknown flatpak pin field $field"; return 1 ;;
  esac
  IFS= read -r value < <(awk -F'\t' -v ref="$ref" -v column="$column" '$1 == ref { print $column }' "$lock") ||
    { error "no pinned flatpak named $ref in $lock"; return 1; }
  printf '%s\n' "$value"
}

flatpak_masked() {
  flatpak mask --user | awk -v ref="$1" '$1 == ref { found = 1 } END { exit !found }'
}

ensure_flathub_remote() {
  if flatpak remotes --user --columns=name | awk '$1 == "flathub" { found = 1 } END { exit !found }'; then
    ok "flathub remote"
    return 0
  fi
  flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
  changed "flathub remote"
}

ensure_flatpak_at_pin() {
  local ref=$1 branch commit current
  branch=$(flatpak_pin "$ref" branch) || return 1
  commit=$(flatpak_pin "$ref" commit) || return 1

  if ! flatpak info --user "$ref" >/dev/null 2>&1; then
    flatpak install --user -y --noninteractive flathub "$ref//$branch"
    changed "installed $ref"
  fi

  current=$(flatpak info --user --show-commit "$ref")
  if [[ $current == "$commit" ]]; then
    ok "$ref at its pinned commit"
  else
    if flatpak_masked "$ref"; then
      flatpak mask --user --remove "$ref"
    fi
    if ! flatpak update --user -y --noninteractive --commit="$commit" "$ref"; then
      error "the pinned Flathub commit for $ref is gone: run ./upgrade on the test bench"
      return 1
    fi
    changed "$ref moved to its pinned commit"
  fi

  if flatpak_masked "$ref"; then
    ok "$ref is masked"
  else
    flatpak mask --user "$ref"
    changed "$ref masked"
  fi
}
