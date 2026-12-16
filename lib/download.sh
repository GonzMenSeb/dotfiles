sha256_of() { sha256sum "$1" | cut -d' ' -f1; }

fetch_pinned() {
  local name=$1 version url sha
  local lock=${ICHOR_DOWNLOADS_LOCK:-$ICHOR_REPO/lock/downloads.tsv}
  IFS=$'\t' read -r version url sha < <(awk -F'\t' -v name="$name" '$1 == name { print $2 "\t" $3 "\t" $4 }' "$lock") ||
    { error "no pinned download named $name in $lock"; return 1; }

  local dir
  dir=$(ichor_cache)/downloads/$name-$version
  local file="$dir/${url##*/}"
  if [[ -f $file && $(sha256_of "$file") == "$sha" ]]; then
    printf '%s\n' "$file"
    return 0
  fi

  mkdir -p "$dir"
  rm -f "$file" "$file.part"
  if ! curl -fsSL --retry 3 -o "$file.part" "$url"; then
    rm -f "$file.part"
    error "could not download $name $version from $url"
    [[ $name == *-rpm ]] && error "the pinned build may have been pruned upstream: run ./upgrade on the test bench"
    return 1
  fi
  if [[ $(sha256_of "$file.part") != "$sha" ]]; then
    rm -f "$file.part"
    error "$name $version does not match its pinned sha256 ($url)"
    return 1
  fi
  mv "$file.part" "$file"
  printf '%s\n' "$file"
}
