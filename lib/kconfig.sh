KCONFIG_CHANGED=0

ensure_kconfig() {
  local file=$1 key=$2 value=$3 group
  shift 3
  local groups=()
  for group; do groups+=(--group "$group"); done
  [[ $(kreadconfig6 --file "$file" "${groups[@]}" --key "$key" --default $'\x1fichor-unset') == "$value" ]] && return 0
  kwriteconfig6 ${KCONFIG_NOTIFY:+--notify} --file "$file" "${groups[@]}" --key "$key" -- "$value"
  KCONFIG_CHANGED=1
}

apply_settings() {
  local table=$1 file group key value before
  local -A touched=()
  while IFS=$'\t' read -r file group key value; do
    before=$KCONFIG_CHANGED
    KCONFIG_CHANGED=0
    IFS=/ read -ra groups <<<"$group"
    ensure_kconfig "$file" "$key" "$value" "${groups[@]}"
    ((KCONFIG_CHANGED)) && touched[$file]=1
    ((before)) && KCONFIG_CHANGED=1
    [[ -n ${touched[$file]+x} ]] || touched[$file]=0
  done <"$table"
  for file in $(printf '%s\n' "${!touched[@]}" | sort); do
    if ((touched[$file])); then changed "$file"; else ok "$file"; fi
  done
}
